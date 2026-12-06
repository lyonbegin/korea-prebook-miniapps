#!/usr/bin/env python3
"""Import the saved GitHub Pages catalog and verify live local API readback."""
import argparse
import asyncio
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.metadata_ingest import ingest_saved_catalog_snapshot


def get_api_json(base_url, path):
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        headers={"Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def verify_api_readback(base_url, sample_event, sample_doctor):
    result = {"base_url": base_url, "ok": False}
    if not sample_event:
        result["error"] = "No event with a stored option is available for API readback"
        return result
    if not sample_doctor:
        result["error"] = "No doctor linked to a hospital is available for API readback"
        return result

    event_id = str(sample_event["original_event_id"])
    option_key = str(sample_event["source_option_key"])
    doctor_id = str(sample_doctor["original_doctor_id"])
    hospital_id = str(sample_doctor["original_hospital_id"])

    try:
        status, event = get_api_json(base_url, f"/catalog/events/{event_id}")
        options = event.get("options") or []
        event_option_ok = any(str(row.get("source_option_key")) == option_key for row in options)
        result["event"] = {
            "id": event_id,
            "http": status,
            "options_returned": len(options),
            "sample_option_key": option_key,
            "sample_option_present": event_option_ok,
            "ok": status == 200 and str(event.get("original_event_id")) == event_id and event_option_ok,
        }
    except Exception as exc:
        result["event"] = {"id": event_id, "ok": False, "error": str(exc)[:240]}

    try:
        status, hospital = get_api_json(base_url, f"/catalog/hospitals/{hospital_id}")
        doctors = hospital.get("doctors") or []
        linked_doctor_ok = any(str(row.get("original_doctor_id")) == doctor_id for row in doctors)
        result["hospital"] = {
            "id": hospital_id,
            "http": status,
            "doctors_returned": len(doctors),
            "sample_doctor_id": doctor_id,
            "sample_doctor_present": linked_doctor_ok,
            "ok": status == 200 and str(hospital.get("original_hospital_id")) == hospital_id and linked_doctor_ok,
        }
    except Exception as exc:
        result["hospital"] = {"id": hospital_id, "ok": False, "error": str(exc)[:240]}

    try:
        status, doctor = get_api_json(base_url, f"/catalog/doctors/{doctor_id}")
        result["doctor"] = {
            "id": doctor_id,
            "http": status,
            "hospital_id": hospital_id,
            "ok": status == 200
                 and str(doctor.get("original_doctor_id")) == doctor_id
                 and str(doctor.get("original_hospital_id")) == hospital_id,
        }
    except Exception as exc:
        result["doctor"] = {"id": doctor_id, "ok": False, "error": str(exc)[:240]}

    result["ok"] = all(result.get(key, {}).get("ok") for key in ("event", "hospital", "doctor"))
    return result


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--details-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    pool = await asyncpg.create_pool(
        dsn=os.environ["DATABASE_URL"],
        min_size=1,
        max_size=4,
        command_timeout=60,
    )
    try:
        summary = await ingest_saved_catalog_snapshot(
            pool,
            catalog_path=args.catalog,
            details_dir=args.details_dir,
        )

        # Audit metadata in the restored raw-response cache. Never print body bytes.
        async with pool.acquire() as conn:
            try:
                cache_count = await conn.fetchval(
                    "SELECT COUNT(*) FROM unni_clone.original_response_cache"
                )
                by_service = await conn.fetch(
                    """SELECT upstream_service, COUNT(*) AS records,
                              COALESCE(SUM(size_bytes), 0) AS bytes
                       FROM unni_clone.original_response_cache
                       GROUP BY upstream_service ORDER BY upstream_service"""
                )
                by_type = await conn.fetch(
                    """SELECT COALESCE(response_headers->>'content-type', 'unknown') AS mime_type,
                              COUNT(*) AS records
                       FROM unni_clone.original_response_cache
                       GROUP BY 1 ORDER BY 1"""
                )
                event_related = await conn.fetchval(
                    """SELECT COUNT(*) FROM unni_clone.original_response_cache
                       WHERE upstream_url ILIKE '%events%'
                          OR upstream_url ILIKE '%service-offers%'
                          OR upstream_url ILIKE '%search-view%'
                          OR upstream_url ILIKE '%hospitals%'
                          OR upstream_url ILIKE '%doctors%'"""
                )
                cache_samples = await conn.fetch(
                    """SELECT upstream_service,
                              split_part(upstream_url, '?', 1) AS path,
                              COALESCE(response_headers->>'content-type', 'unknown') AS mime_type,
                              status_code, size_bytes, stored_at
                       FROM unni_clone.original_response_cache
                       WHERE upstream_url ILIKE '%events%'
                          OR upstream_url ILIKE '%service-offers%'
                          OR upstream_url ILIKE '%search-view%'
                          OR upstream_url ILIKE '%hospitals%'
                          OR upstream_url ILIKE '%doctors%'
                       ORDER BY stored_at DESC LIMIT 50"""
                )
                summary["existing_response_cache"] = {
                    "available": True,
                    "records": cache_count,
                    "event_hospital_doctor_related_records": event_related,
                    "by_service": [dict(row) for row in by_service],
                    "by_content_type": [dict(row) for row in by_type],
                    "sample_paths": [dict(row) for row in cache_samples],
                }
            except asyncpg.UndefinedTableError:
                summary["existing_response_cache"] = {
                    "available": False,
                    "reason": "original_response_cache table is absent from the restored dump",
                }

            sample_event = await conn.fetchrow(
                """SELECT e.original_event_id, o.source_option_key
                   FROM unni_clone.events e
                   JOIN unni_clone.event_options o
                     ON o.original_event_id=e.original_event_id
                   ORDER BY e.original_event_id, o.display_order
                   LIMIT 1"""
            )
            sample_doctor = await conn.fetchrow(
                """SELECT original_doctor_id, original_hospital_id
                   FROM unni_clone.doctors
                   WHERE original_hospital_id IS NOT NULL
                   ORDER BY original_doctor_id
                   LIMIT 1"""
            )

        base_url = os.getenv("UNNI_API_URL", "http://127.0.0.1:8000").rstrip("/")
        summary["api_readback"] = verify_api_readback(
            base_url, dict(sample_event) if sample_event else None,
            dict(sample_doctor) if sample_doctor else None,
        )
    finally:
        await pool.close()

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("SAVED_SNAPSHOT_IMPORT", json.dumps(summary, ensure_ascii=False), flush=True)

    if summary["after"]["events"] < summary["processed"]["events"]:
        raise SystemExit("Saved event rows failed PostgreSQL readback")
    if summary["after"]["event_options"] < summary["processed"]["event_options"]:
        raise SystemExit("Saved event options failed PostgreSQL readback")
    if summary["after"]["doctors"] < summary["processed"]["doctors"]:
        raise SystemExit("Saved doctor rows failed PostgreSQL readback")
    if summary["processed"]["events"] == 0 or summary["processed"]["event_options"] == 0:
        raise SystemExit("Saved snapshot import produced no event/option records")
    if not summary["api_readback"]["ok"]:
        raise SystemExit("One or more event/option/hospital/doctor API readbacks failed")


if __name__ == "__main__":
    asyncio.run(main())
