#!/usr/bin/env python3
"""Import previously collected, non-sensitive public catalog discovery evidence.

This script consumes a GitHub Actions artifact already stored in the repository's
Actions history. It does not contact the source website or fetch detail pages.
"""
import argparse
import asyncio
import json
import os
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit, parse_qsl

import asyncpg

SCHEMA = """
CREATE TABLE IF NOT EXISTS unni_clone.catalog_discovery_batches (
 evidence_run_id BIGINT PRIMARY KEY,
 artifact_id BIGINT NOT NULL,
 source_commit TEXT NOT NULL,
 attempted_events INTEGER NOT NULL,
 attempted_hospitals INTEGER NOT NULL,
 unique_event_ids INTEGER NOT NULL,
 unique_hospital_ids INTEGER NOT NULL,
 verified_hospitals INTEGER NOT NULL,
 failed_attempts INTEGER NOT NULL,
 listed_event_total INTEGER,
 listed_hospital_total INTEGER,
 verified_pagination INTEGER NOT NULL,
 unvisited_pagination INTEGER NOT NULL,
 complete BOOLEAN NOT NULL,
 limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
 pagination_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
 imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS unni_clone.catalog_discovery_attempts (
 evidence_run_id BIGINT NOT NULL REFERENCES unni_clone.catalog_discovery_batches(evidence_run_id) ON DELETE CASCADE,
 attempt_index INTEGER NOT NULL,
 entity_type TEXT NOT NULL CHECK(entity_type IN ('events','hospitals')),
 original_entity_id TEXT NOT NULL,
 source_http_status INTEGER,
 cache_status TEXT,
 sql_http_status INTEGER,
 sql_verified BOOLEAN NOT NULL DEFAULT FALSE,
 related_count INTEGER,
 options_count INTEGER,
 source_title TEXT,
 sql_id TEXT,
 sql_title TEXT,
 fetched_at TIMESTAMPTZ,
 imported_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(evidence_run_id,attempt_index)
);
CREATE INDEX IF NOT EXISTS idx_catalog_discovery_attempt_entity
 ON unni_clone.catalog_discovery_attempts(entity_type,original_entity_id);
CREATE TABLE IF NOT EXISTS unni_clone.catalog_discovery_links (
 evidence_run_id BIGINT NOT NULL REFERENCES unni_clone.catalog_discovery_batches(evidence_run_id) ON DELETE CASCADE,
 target_path TEXT NOT NULL,
 target_kind TEXT NOT NULL,
 target_id TEXT,
 imported_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(evidence_run_id,target_path)
);
"""

SENSITIVE = re.compile(r"(?:token|session|secret|password|auth|cookie|email|phone|patient|user|member|signature)", re.I)
DETAIL = re.compile(r"^/us/(events|hospitals)/([0-9]+)$")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_jsonl(path):
    rows = []
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError as exc:
            raise ValueError(f"Invalid JSONL at line {line_no}: {exc}") from exc
    return rows


def _int_or_none(value):
    if value is None or value == "":
        return None
    return int(value)


def _datetime_or_none(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _listed_total(metadata, route, suffix):
    fields = metadata.get(route, {}).get("pagination_fields", [])
    for field in fields:
        if str(field.get("path", "")).endswith(suffix):
            try:
                return int(field.get("value"))
            except (TypeError, ValueError):
                return None
    return None


def prepare_evidence(discovered, summary, attempts, pagination):
    if not isinstance(discovered, dict) or not isinstance(summary, dict):
        raise ValueError("Discovery evidence must contain JSON objects")
    if not isinstance(pagination, dict) or not isinstance(pagination.get("metadata"), dict):
        raise ValueError("Pagination evidence metadata is missing")

    expected = summary.get("attempted") or {}
    counts = {"events": 0, "hospitals": 0}
    attempt_keys = set()
    normalized_attempts = []
    for index, row in enumerate(attempts, 1):
        kind = str(row.get("kind") or "")
        identifier = str(row.get("id") or "")
        if kind not in counts or not identifier.isdigit():
            raise ValueError(f"Invalid attempt record at index {index}")
        counts[kind] += 1
        attempt_keys.add((kind, identifier))
        normalized_attempts.append({
            "attempt_index": index,
            "entity_type": kind,
            "original_entity_id": identifier,
            "source_http_status": _int_or_none(row.get("source_status")),
            "cache_status": str(row.get("cache") or "")[:40] or None,
            "sql_http_status": _int_or_none(row.get("sql_http")),
            "sql_verified": bool(row.get("sql_verified", False)),
            "related_count": _int_or_none(row.get("related")),
            "options_count": _int_or_none(row.get("options")),
            "source_title": str(row.get("source_title") or "")[:500] or None,
            "sql_id": str(row.get("sql_id") or "")[:100] or None,
            "sql_title": str(row.get("sql_title") or "")[:500] or None,
            "fetched_at": _datetime_or_none(row.get("fetched_at")),
        })

    if counts != {"events": int(expected.get("events", -1)), "hospitals": int(expected.get("hospitals", -1))}:
        raise ValueError(f"Attempt counts mismatch: observed={counts}, expected={expected}")
    if len(attempt_keys) != len(attempts):
        raise ValueError("Duplicate kind/id attempt found; preserve and review before import")

    refs = set(attempt_keys)
    for item in discovered.get("ids") or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("Malformed discovered ID entry")
        kind, identifier = str(item[0]), str(item[1])
        if kind not in counts or not identifier.isdigit():
            raise ValueError("Discovered IDs must be numeric event or hospital IDs")
        refs.add((kind, identifier))

    link_rows = []
    seen_links = set()
    for raw in discovered.get("links") or []:
        link = str(raw or "")
        parsed = urlsplit(link)
        query_keys = [key for key, _ in parse_qsl(parsed.query)]
        if (not link.startswith("/us") or parsed.scheme or parsed.netloc
                or any(SENSITIVE.search(key) for key in query_keys)):
            raise ValueError(f"Unsafe discovery link rejected: {link[:160]}")
        if link in seen_links:
            continue
        seen_links.add(link)
        match = DETAIL.fullmatch(parsed.path)
        target_kind = match.group(1) if match else (parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else "root")
        target_id = match.group(2) if match else None
        link_rows.append((link, target_kind, target_id))

    article_paths = []
    for raw in discovered.get("articles") or []:
        path = str(raw or "")
        if not path.startswith("/us/contents/") or SENSITIVE.search(path):
            raise ValueError(f"Unsafe article reference rejected: {path[:160]}")
        article_paths.append(path)

    metadata = pagination["metadata"]
    verified_pagination = len(summary.get("verified_pagination") or [])
    unvisited_pagination = len(discovered.get("unvisited_pagination") or [])
    unique_counts = {
        "events": len({identifier for kind, identifier in refs if kind == "events"}),
        "hospitals": len({identifier for kind, identifier in refs if kind == "hospitals"}),
    }
    return {
        "attempts": normalized_attempts,
        "refs": sorted(refs),
        "links": link_rows,
        "article_paths": sorted(set(article_paths)),
        "attempt_counts": counts,
        "unique_counts": unique_counts,
        "verified_hospitals": int((summary.get("sql_verified") or {}).get("hospitals", 0)),
        "failed_attempts": len(summary.get("failed") or []),
        "verified_pagination": verified_pagination,
        "unvisited_pagination": unvisited_pagination,
        "complete": bool(summary.get("complete", False)),
        "limitations": summary.get("limitations") or [],
        "pagination_metadata": metadata,
        "listed_event_total": _listed_total(metadata, "/us/events", "serviceOfferPagination.recordsTotal"),
        "listed_hospital_total": _listed_total(metadata, "/us/hospitals", "recordsTotal"),
        "first_page_event_ids": int(metadata.get("/us/events", {}).get("ids", 0)),
        "first_page_hospital_ids": int(metadata.get("/us/hospitals", {}).get("ids", 0)),
    }


async def import_evidence(pool, plan, run_id, artifact_id, source_commit):
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA)
        before = {
            "catalog_page_refs": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_page_refs"),
            "catalog_discovery_attempts": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_discovery_attempts WHERE evidence_run_id=$1", run_id),
            "catalog_discovery_links": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_discovery_links WHERE evidence_run_id=$1", run_id),
        }

        async with conn.transaction():
            await conn.execute(
                """INSERT INTO unni_clone.catalog_discovery_batches
                   (evidence_run_id,artifact_id,source_commit,attempted_events,attempted_hospitals,
                    unique_event_ids,unique_hospital_ids,verified_hospitals,failed_attempts,
                    listed_event_total,listed_hospital_total,verified_pagination,unvisited_pagination,
                    complete,limitations,pagination_metadata)
                   VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15::jsonb,$16::jsonb)
                   ON CONFLICT(evidence_run_id) DO UPDATE SET
                    artifact_id=EXCLUDED.artifact_id,source_commit=EXCLUDED.source_commit,
                    attempted_events=EXCLUDED.attempted_events,attempted_hospitals=EXCLUDED.attempted_hospitals,
                    unique_event_ids=EXCLUDED.unique_event_ids,unique_hospital_ids=EXCLUDED.unique_hospital_ids,
                    verified_hospitals=EXCLUDED.verified_hospitals,failed_attempts=EXCLUDED.failed_attempts,
                    listed_event_total=EXCLUDED.listed_event_total,listed_hospital_total=EXCLUDED.listed_hospital_total,
                    verified_pagination=EXCLUDED.verified_pagination,unvisited_pagination=EXCLUDED.unvisited_pagination,
                    complete=EXCLUDED.complete,limitations=EXCLUDED.limitations,
                    pagination_metadata=EXCLUDED.pagination_metadata""",
                run_id, artifact_id, source_commit,
                plan["attempt_counts"]["events"], plan["attempt_counts"]["hospitals"],
                plan["unique_counts"]["events"], plan["unique_counts"]["hospitals"],
                plan["verified_hospitals"], plan["failed_attempts"],
                plan["listed_event_total"], plan["listed_hospital_total"],
                plan["verified_pagination"], plan["unvisited_pagination"], plan["complete"],
                json.dumps(plan["limitations"], ensure_ascii=False),
                json.dumps(plan["pagination_metadata"], ensure_ascii=False),
            )

            for kind, identifier in plan["refs"]:
                page_type = "event" if kind == "events" else "hospital"
                path = f"/us/{kind}/{identifier}"
                await conn.execute(
                    """INSERT INTO unni_clone.catalog_page_refs(source_path,page_type)
                       VALUES($1,$2) ON CONFLICT(source_path) DO UPDATE SET page_type=EXCLUDED.page_type""",
                    path, page_type,
                )

            for path in plan["article_paths"]:
                await conn.execute(
                    """INSERT INTO unni_clone.catalog_page_refs(source_path,page_type)
                       VALUES($1,'article') ON CONFLICT(source_path) DO NOTHING""",
                    path,
                )

            await conn.executemany(
                """INSERT INTO unni_clone.catalog_discovery_attempts
                   (evidence_run_id,attempt_index,entity_type,original_entity_id,source_http_status,
                    cache_status,sql_http_status,sql_verified,related_count,options_count,
                    source_title,sql_id,sql_title,fetched_at)
                   VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                   ON CONFLICT(evidence_run_id,attempt_index) DO UPDATE SET
                    entity_type=EXCLUDED.entity_type,original_entity_id=EXCLUDED.original_entity_id,
                    source_http_status=EXCLUDED.source_http_status,cache_status=EXCLUDED.cache_status,
                    sql_http_status=EXCLUDED.sql_http_status,sql_verified=EXCLUDED.sql_verified,
                    related_count=EXCLUDED.related_count,options_count=EXCLUDED.options_count,
                    source_title=EXCLUDED.source_title,sql_id=EXCLUDED.sql_id,
                    sql_title=EXCLUDED.sql_title,fetched_at=EXCLUDED.fetched_at""",
                [
                    (run_id, row["attempt_index"], row["entity_type"], row["original_entity_id"],
                     row["source_http_status"], row["cache_status"], row["sql_http_status"],
                     row["sql_verified"], row["related_count"], row["options_count"],
                     row["source_title"], row["sql_id"], row["sql_title"], row["fetched_at"])
                    for row in plan["attempts"]
                ],
            )

            await conn.executemany(
                """INSERT INTO unni_clone.catalog_discovery_links
                   (evidence_run_id,target_path,target_kind,target_id)
                   VALUES($1,$2,$3,$4)
                   ON CONFLICT(evidence_run_id,target_path) DO UPDATE SET
                    target_kind=EXCLUDED.target_kind,target_id=EXCLUDED.target_id""",
                [(run_id, path, kind, identifier) for path, kind, identifier in plan["links"]],
            )

        after = {
            "catalog_page_refs": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_page_refs"),
            "event_page_refs": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_page_refs WHERE page_type='event'"),
            "hospital_page_refs": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_page_refs WHERE page_type='hospital'"),
            "catalog_discovery_attempts": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_discovery_attempts WHERE evidence_run_id=$1", run_id),
            "catalog_discovery_links": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_discovery_links WHERE evidence_run_id=$1", run_id),
            "catalog_discovery_batches": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.catalog_discovery_batches WHERE evidence_run_id=$1", run_id),
            "events": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.events"),
            "hospitals": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.hospitals"),
            "doctors": await conn.fetchval("SELECT COUNT(*) FROM unni_clone.doctors"),
        }

    expected_attempts = len(plan["attempts"])
    expected_links = len(plan["links"])
    if after["catalog_discovery_attempts"] != expected_attempts:
        raise RuntimeError("Discovery attempt audit did not read back completely")
    if after["catalog_discovery_links"] != expected_links:
        raise RuntimeError("Discovery link references did not read back completely")
    if after["catalog_discovery_batches"] != 1:
        raise RuntimeError("Discovery batch manifest did not read back")
    if after["event_page_refs"] < plan["attempt_counts"]["events"]:
        raise RuntimeError("Event detail references did not read back")
    if after["hospital_page_refs"] < plan["attempt_counts"]["hospitals"]:
        raise RuntimeError("Hospital detail references did not read back")

    return {
        "evidence_run_id": run_id,
        "artifact_id": artifact_id,
        "source_commit": source_commit,
        "source_complete": plan["complete"],
        "attempt_counts": plan["attempt_counts"],
        "unique_reference_counts": plan["unique_counts"],
        "verified_hospitals_in_source_evidence": plan["verified_hospitals"],
        "failed_attempts_in_source_evidence": plan["failed_attempts"],
        "listed_totals_from_saved_page_metadata": {
            "events": plan["listed_event_total"],
            "hospitals": plan["listed_hospital_total"],
            "first_page_event_ids": plan["first_page_event_ids"],
            "first_page_hospital_ids": plan["first_page_hospital_ids"],
        },
        "pagination": {
            "verified": plan["verified_pagination"],
            "unvisited": plan["unvisited_pagination"],
        },
        "links_imported": expected_links,
        "article_paths_imported_or_preserved": len(plan["article_paths"]),
        "before": before,
        "after": after,
        "limitations": plan["limitations"],
        "external_requests": 0,
    }


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--discovered", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--attempts", required=True)
    parser.add_argument("--pagination", required=True)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--artifact-id", required=True, type=int)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    plan = prepare_evidence(
        load_json(args.discovered),
        load_json(args.summary),
        load_jsonl(args.attempts),
        load_json(args.pagination),
    )
    pool = await asyncpg.create_pool(
        dsn=os.environ["DATABASE_URL"], min_size=1, max_size=4, command_timeout=60
    )
    try:
        result = await import_evidence(pool, plan, args.run_id, args.artifact_id, args.source_commit)
    finally:
        await pool.close()

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("DISCOVERY_EVIDENCE_IMPORT", json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
