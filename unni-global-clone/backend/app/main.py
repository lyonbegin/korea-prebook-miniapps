"""UNNI public-data gateway: return upstream immediately, persist raw responses afterward.

No endpoint discovery, authentication bypass, scraping, or private-data caching.
Only configured, fixed upstream hosts may be contacted.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask
from .catalog_schema import CATALOG_SCHEMA
from .subcategories import SUBCATEGORY_ROWS
from .metadata_ingest import ingest_public_metadata
from .catalog_refs import SCHEMA as REFERENCE_SCHEMA, allowed_path as reference_path, persist as persist_refs
from .inquiries import router as inquiry_router, INQUIRY_SCHEMA

log = logging.getLogger("unni.cache")

# Fixed, reviewed hosts; these are APK-sourced candidates, NOT validated public APIs.
# Do not add arbitrary user-supplied origins or forward browser-provided target URLs.
UPSTREAMS = {
    "public-web": "https://unni.app",
    "mobile-bff": "https://mobile-bff.gangnamunni.com",
    "service-offer": "https://kuiperbelt-event.gangnamunni.com",
    "hospital-detail": "https://kuiperbelt-hospital.gangnamunni.com",
    "doctor": "https://mobile-bff.gangnamunni.com",
}
SAFE_REQUEST_HEADERS = (
    "accept", "accept-language", "x-language", "x-country-code", "x-platform",
    "x-app-version", "x-client-version", "x-region", "x-accept-language", "content-type", "devicetype",
)
SAFE_RESPONSE_HEADERS = (
    "content-type", "content-encoding", "content-language", "etag", "last-modified", "vary",
)
PRIVATE_PATH = re.compile(
    r"(^|/)(?:auth|login|token|session|member|user|account|my|profile|"
    r"consultation|consult|reservation|appointment|payment|order|chat|notification|"
    r"message|patient|medical-record)(?:/|$)", re.I
)
PRIVATE_QUERY_KEY = re.compile(
    r"(?:token|session|secret|password|auth|cookie|key|email|phone|user|member|patient|"
    r"consultation|reservation|order|payment|identity)", re.I
)
CACHE_TYPES = ("text/html", "application/json", "application/problem+json", "image/webp", "image/png", "image/jpeg")
MAX_CACHE_BYTES = int(os.getenv("MAX_CACHE_BYTES", str(4 * 1024 * 1024)))

SCHEMA = """
CREATE SCHEMA IF NOT EXISTS unni_clone;
CREATE TABLE IF NOT EXISTS unni_clone.original_response_cache (
  cache_key TEXT PRIMARY KEY,
  upstream_service TEXT NOT NULL,
  upstream_url TEXT NOT NULL,
  request_variant JSONB NOT NULL,
  status_code INTEGER NOT NULL,
  response_headers JSONB NOT NULL,
  raw_body BYTEA NOT NULL,
  size_bytes BIGINT NOT NULL,
  stored_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_original_cache_service ON unni_clone.original_response_cache(upstream_service);
"""


@dataclass
class Captured:
    chunks: list[bytes] = field(default_factory=list)
    size: int = 0
    completed: bool = False
    overflow: bool = False

    def append(self, chunk: bytes) -> None:
        if self.overflow:
            return
        self.size += len(chunk)
        if self.size > MAX_CACHE_BYTES:
            self.chunks.clear()
            self.overflow = True
            return
        self.chunks.append(chunk)


def request_variant(request: Request) -> dict[str, str]:
    """Only public representation selectors. User tokens are not part of public cache keys."""
    return {key: request.headers.get(key, "") for key in SAFE_REQUEST_HEADERS}


PUBLIC_SEARCH_SORTS = {"RECOMMENDATION", "LATEST_STARTS_AT", "LOWEST_DISCOUNTED_COST", "HIGHEST_DISCOUNT_RATE", "HIGHEST_DISCOUNTED_COST", "HIGHEST_RATING_COUNT", "EARLIEST_ENDS_AT", "HIGHEST_POPULARITY", "HIGHEST_RATING_AMOUNT"}

def safe_public_search_post(service: str, decoded_path: str, request: Request, body: bytes) -> bool:
    """Allow only anonymous, bounded public service-offer listing POSTs."""
    if service != "public-web" or decoded_path != "api/solar/display/search-view/web/service-offers" or request.url.query:
        return False
    if request.headers.get("authorization") or request.headers.get("cookie") or request.headers.get("proxy-authorization"):
        return False
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return False
    if len(body) > 16 * 1024:
        return False
    try:
        payload = json.loads(body)
    except (ValueError, TypeError):
        return False
    if not isinstance(payload, dict) or set(payload) != {"keyword", "filters", "pagination"}:
        return False
    keyword = payload.get("keyword")
    filters = payload.get("filters")
    pagination = payload.get("pagination")
    if keyword != "" or filters != {"hospital": {}}:
        return False
    if len(json.dumps(filters, ensure_ascii=False).encode("utf-8")) > 8192:
        return False
    def private_key(value):
        if isinstance(value, dict):
            return any(PRIVATE_QUERY_KEY.search(str(k)) or private_key(v) for k, v in value.items())
        if isinstance(value, list):
            return any(private_key(v) for v in value)
        return False
    if private_key(filters):
        return False
    if not isinstance(pagination, dict) or set(pagination) != {"pageIndex", "pageSize", "sort"}:
        return False
    index, size, sort = pagination.get("pageIndex"), pagination.get("pageSize"), pagination.get("sort")
    return (isinstance(index, int) and not isinstance(index, bool) and 0 <= index <= 100
            and isinstance(size, int) and not isinstance(size, bool) and 1 <= size <= 20
            and sort in PUBLIC_SEARCH_SORTS)

def safe_public_request(request: Request, decoded_path: str) -> bool:
    if request.method != "GET" or PRIVATE_PATH.search(decoded_path):
        return False
    if request.headers.get("authorization") or request.headers.get("cookie") or request.headers.get("proxy-authorization"):
        return False
    if any(PRIVATE_QUERY_KEY.search(key) for key, _ in parse_qsl(request.url.query, keep_blank_values=True)):
        return False
    # Proxy and trace headers are never forwarded upstream.
    # Only explicit user-identity/auth headers bypass the shared public-data cache.
    if any(k in {"x-user-id", "x-session-id", "x-api-key", "x-auth-token",
                 "x-personalization", "x-device-id", "x-patient-id"}
           for k in request.headers):
        return False
    return True


def public_response(upstream: httpx.Response, variant: dict[str, str]) -> bool:
    if upstream.status_code != 200:
        return False
    cc = upstream.headers.get("cache-control", "").lower()
    mime = upstream.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    # Public static images may set tracking cookies; cookie headers are not stored
    # or forwarded to browsers. Personalized JSON/HTML remain uncached.
    if "set-cookie" in upstream.headers and not (mime.startswith("image/") and "public" in cc):
        return False
    if "private" in cc or "no-store" in cc:
        return False
    if mime not in CACHE_TYPES and not mime.endswith("+json"):
        return False
    vary = upstream.headers.get("vary", "")
    if any(h.strip().lower() not in (*SAFE_REQUEST_HEADERS, "accept-encoding")
           for h in vary.split(",") if h.strip()):
        return False
    size = upstream.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_CACHE_BYTES:
        return False
    return True


def filtered_response_headers(headers: Any) -> dict[str, str]:
    return {k: headers[k] for k in SAFE_RESPONSE_HEADERS if k in headers}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pg = None
    # A PostgreSQL URL is optional for local development. If unavailable, stay transparent:
    # upstream streaming still functions, but readiness clearly reports cache disabled.
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        import asyncpg
        try:
            pool = await asyncpg.create_pool(dsn=db_url, min_size=1, max_size=5, timeout=8)
            async with pool.acquire() as conn:
                await conn.execute(SCHEMA)
                await conn.execute(INQUIRY_SCHEMA)
                # This creates only unni_clone.* objects in the existing DB.
                # Keep raw-response proxy available if catalog migration fails.
                try:
                    await conn.execute(CATALOG_SCHEMA)
                    await conn.execute(REFERENCE_SCHEMA)
                    await conn.executemany("INSERT INTO unni_clone.categories(category_id,parent_category_id,name_en,source_path) VALUES ($1,$2,$3,$4) ON CONFLICT(category_id) DO NOTHING", SUBCATEGORY_ROWS)
                except Exception:
                    log.exception("UNNI catalog migration failed; response cache remains available")
            app.state.pg = pool
        except Exception:
            log.exception("PostgreSQL unavailable: fail-open proxy, caching disabled")
    try:
        yield
    finally:
        if app.state.pg is not None:
            await app.state.pg.close()


app = FastAPI(title="UNNI public-data transparent write-behind cache", lifespan=lifespan)
app.include_router(inquiry_router)
origins = [s.strip() for s in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",") if s.strip()]
if "https://lyonbegin.github.io" not in origins:
    origins.append("https://lyonbegin.github.io")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "HEAD", "POST", "DELETE"],
                   allow_headers=["*"], expose_headers=["x-data-source", "x-cache"])


@app.get("/health")
async def health(request: Request):
    pg = getattr(request.app.state, "pg", None)
    table_ok = False
    if pg is not None:
        try:
            table_ok = await pg.fetchval("SELECT to_regclass('unni_clone.original_response_cache') IS NOT NULL")
        except Exception:
            log.exception("DB table readiness check failed")
    return {"ok": True, "cache": "postgresql" if pg else "not_connected",
            "db_table_ready": bool(table_ok), "db_table": "unni_clone.original_response_cache",
            "policy": "MISS=stream origin first; database save after transfer; HIT=return raw bytes from PostgreSQL",
            "configured_services": list(UPSTREAMS)}



@app.get("/cache/status")
async def cache_status(request: Request):
    """Non-sensitive proof that the existing PostgreSQL table is receiving writes."""
    pool = getattr(request.app.state, "pg", None)
    if pool is None:
        raise HTTPException(status_code=503, detail="PostgreSQL unavailable")
    data = await pool.fetchrow(
        "SELECT count(*) AS rows, coalesce(sum(size_bytes), 0) AS bytes "
        "FROM unni_clone.original_response_cache"
    )
    return {"ok": True, "table": "unni_clone.original_response_cache",
            "rows": int(data["rows"]), "stored_bytes": int(data["bytes"])}




@app.get("/catalog/status")
async def catalog_status(request: Request):
    """Read-only counts; do not report a seeded catalog as fully acquired data."""
    pool = getattr(request.app.state, "pg", None)
    if pool is None:
        raise HTTPException(status_code=503, detail="PostgreSQL unavailable")
    tables = ("categories", "hospitals", "doctors", "events", "event_options", "option_price_history", "media_assets", "source_provenance")
    counts = {}
    for table in tables:
        try:
            counts[table] = int(await pool.fetchval("SELECT count(*) FROM unni_clone." + table))
        except Exception as exc:
            counts[table] = None
    for table in ("catalog_page_refs","catalog_link_refs","article_refs","region_refs","observed_category_events","event_categories","catalog_discovery_batches","catalog_discovery_attempts","catalog_discovery_links"):
        try:
            counts[table] = int(await pool.fetchval("SELECT count(*) FROM unni_clone." + table))
        except Exception:
            counts[table] = None
    counts["top_level_categories"] = await pool.fetchval("SELECT count(*) FROM unni_clone.categories WHERE parent_category_id IS NULL")
    counts["subcategories"] = await pool.fetchval("SELECT count(*) FROM unni_clone.categories WHERE parent_category_id IS NOT NULL")
    return {"ok": True, "database": "PostgreSQL configured by DATABASE_URL",
            "schema": "unni_clone", "records": counts,
            "source": "14 verified primary categories plus 88 public subcategories; original no-store HTML is not cached",
            "full_catalog_imported": False}



@app.get("/catalog/events/{event_id}/price-history")
async def event_price_history(event_id: int, request: Request):
    """Chronological price changes from actually visited public event options.
    Do not imply these observations form a complete history of the source.
    """
    pool=getattr(request.app.state,"pg",None)
    if pool is None:
        raise HTTPException(status_code=503,detail="PostgreSQL unavailable")
    rows=await pool.fetch("""SELECT h.source_option_key,o.original_option_id,o.display_order,
            h.observed_at,h.usd_sale_price,h.usd_original_price,h.local_krw,h.discount_percent
            FROM unni_clone.option_price_history h
            JOIN unni_clone.event_options o ON o.source_option_key=h.source_option_key
            WHERE o.original_event_id=$1
            ORDER BY h.observed_at DESC,h.id DESC LIMIT 250""",str(event_id))
    return {"event_id":str(event_id),"source":"public factual observations",
      "complete_source_history":False,"price_changes":[dict(row) for row in rows]}


@app.get("/catalog/events/{event_id}")
async def catalog_event(event_id: int, request: Request):
    """Read verified public factual metadata, not protected marketing HTML."""
    pool=getattr(request.app.state,"pg",None)
    if pool is None:raise HTTPException(status_code=503,detail="PostgreSQL unavailable")
    row=await pool.fetchrow("""SELECT original_event_id,original_hospital_id,public_title,
           source_url,public_rating,public_review_count,min_price,currency,fetched_at
           FROM unni_clone.events WHERE original_event_id=$1""",str(event_id))
    if row is None:raise HTTPException(status_code=404,detail="Event not ingested")
    options=await pool.fetch("""SELECT source_option_key,original_option_id,display_order,
       public_name,local_price,currency,public_attributes
       FROM unni_clone.event_options WHERE original_event_id=$1 ORDER BY display_order""",str(event_id))
    result=dict(row)
    result["options"]=[dict(o) for o in options]
    for o in result["options"]:
        if isinstance(o["public_attributes"],str):
            o["public_attributes"]=json.loads(o["public_attributes"])
    result["note"]="Unlicensed/unknown full product text and private data are not retained"
    return result


@app.get("/catalog/hospitals/{hospital_id}")
async def catalog_hospital(hospital_id: int, request: Request):
    pool=getattr(request.app.state,"pg",None)
    if pool is None:raise HTTPException(status_code=503,detail="PostgreSQL unavailable")
    row=await pool.fetchrow("""SELECT original_hospital_id,name,source_url,city,address,
       public_rating,public_review_count,attributes,fetched_at
       FROM unni_clone.hospitals WHERE original_hospital_id=$1""",str(hospital_id))
    if row is None:raise HTTPException(status_code=404,detail="Clinic not ingested")
    events=await pool.fetch("""SELECT original_event_id,public_title,min_price,currency
       FROM unni_clone.events WHERE original_hospital_id=$1 ORDER BY original_event_id""",str(hospital_id))
    doctors=await pool.fetch("""SELECT original_doctor_id,display_name
       FROM unni_clone.doctors WHERE original_hospital_id=$1""",str(hospital_id))
    result=dict(row)
    if isinstance(result.get("attributes"),str):
        result["attributes"]=json.loads(result["attributes"])
    result["events"]=[dict(x) for x in events]
    result["doctors"]=[dict(x) for x in doctors]
    return result


@app.get("/catalog/doctors/{doctor_id}")
async def catalog_doctor(doctor_id: int, request: Request):
    pool=getattr(request.app.state,"pg",None)
    if pool is None:raise HTTPException(status_code=503,detail="PostgreSQL unavailable")
    row=await pool.fetchrow("""SELECT original_doctor_id,original_hospital_id,
       display_name,source_url,public_attributes,fetched_at
       FROM unni_clone.doctors WHERE original_doctor_id=$1""",str(doctor_id))
    if row is None:raise HTTPException(status_code=404,detail="Doctor not ingested")
    result=dict(row)
    if isinstance(result.get("public_attributes"),str):
        result["public_attributes"]=json.loads(result["public_attributes"])
    return result


@app.api_route("/gateway/{service}/{rest:path}", methods=["GET", "POST"])
async def gateway(service: str, rest: str, request: Request):
    if service not in UPSTREAMS:
        raise HTTPException(status_code=404, detail="Unknown upstream service")
    # Raw URL path/query preserves original parameter order, encoding and key identity.
    raw_path = request.scope.get("raw_path", request.url.path.encode()).decode("ascii", "surrogateescape")
    prefix = f"/gateway/{service}/"
    if not raw_path.startswith(prefix):
        raise HTTPException(status_code=400, detail="Invalid gateway path")
    suffix = raw_path[len(prefix):]
    decoded = unquote(suffix)
    if (len(suffix) > 2048 or len(request.url.query) > 4096 or not suffix
            or decoded.startswith("/") or "\\" in decoded
            or any(part in (".", "..") for part in decoded.split("/"))
            or any(ch in decoded for ch in "\r\n\0")):
        raise HTTPException(status_code=400, detail="Invalid upstream path")
    query = request.scope.get("query_string", b"").decode("ascii", "surrogateescape")
    source_url = UPSTREAMS[service] + "/" + suffix + ("?" + query if query else "")
    if urlsplit(source_url).hostname != urlsplit(UPSTREAMS[service]).hostname:
        raise HTTPException(status_code=400, detail="Invalid host")

    body = b""
    if request.method == "POST":
        body = await request.body()
        if not safe_public_search_post(service, decoded, request, body):
            raise HTTPException(status_code=405, detail="Only the bounded anonymous public search POST is allowed")
    elif request.method != "GET":
        raise HTTPException(status_code=405, detail="Method not allowed")

    variant = request_variant(request)
    cache_key = hashlib.sha256(json.dumps(
        {"service": service, "path": suffix, "query": query, "variant": variant},
        ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()
    pool = getattr(request.app.state, "pg", None)
    can_cache = safe_public_request(request, decoded)
    if can_cache and pool is not None:
        try:
            record = await pool.fetchrow(
                "SELECT status_code, response_headers, raw_body, stored_at FROM unni_clone.original_response_cache WHERE cache_key=$1",
                cache_key,
            )
            if record:
                stored_headers = record["response_headers"]
                headers = json.loads(stored_headers) if isinstance(stored_headers, str) else dict(stored_headers)
                headers.update({"x-cache": "HIT", "x-data-source": "postgresql"})
                return Response(content=bytes(record["raw_body"]), status_code=record["status_code"], headers=headers)
        except Exception:
            log.exception("Cache read failed, continue with upstream")

    # Open upstream before returning the StreamingResponse so original status and
    # headers can be delivered unmodified (except transport/hop-by-hop fields).
    client = httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(30.0, connect=8.0))
    outbound_headers = {h: request.headers[h] for h in SAFE_REQUEST_HEADERS if h in request.headers}
    outbound_headers["accept-encoding"] = "identity"
    try:
        if request.method == "POST":
            outbound_headers["content-type"] = "application/json"
            outbound_headers["devicetype"] = "WEB"
            outbound_headers.setdefault("x-accept-language", "en-US")
        upstream = await client.send(client.build_request(request.method, source_url, headers=outbound_headers, content=body if request.method == "POST" else None), stream=True)
    except httpx.HTTPError:
        await client.aclose()
        raise HTTPException(status_code=502, detail="Origin unavailable")
    should_store = bool(can_cache and pool is not None and public_response(upstream, variant))
    # Only public, anonymous event/clinic/doctor pages. No-store HTML is never
    # written to the response cache; factual metadata may be parsed transiently.
    should_ingest = bool(
        can_cache and pool is not None and service == "public-web"
        and re.match(r"^us/(events|hospitals|doctors)/\d+$", suffix)
        and upstream.status_code == 200
        and upstream.headers.get("content-type", "").lower().startswith("text/html")
    )
    should_reference = bool(can_cache and pool is not None and service == "public-web"
        and reference_path("/" + suffix) and upstream.status_code == 200
        and upstream.headers.get("content-type", "").lower().startswith("text/html"))
    if can_cache and pool is not None and not should_store:
        log.warning("Public response cache bypass: service=%s status=%d set_cookie=%s cache_control=%s content_type=%s vary=%s",
                    service, upstream.status_code, "set-cookie" in upstream.headers,
                    upstream.headers.get("cache-control", "")[:80],
                    upstream.headers.get("content-type", "")[:80],
                    upstream.headers.get("vary", "")[:80])
    captured = Captured()

    async def bytes_to_client():
        try:
            async for chunk in upstream.aiter_raw():
                if should_store or should_ingest or should_reference:
                    captured.append(chunk)
                yield chunk
            captured.completed = True
        finally:
            await upstream.aclose()
            await client.aclose()


    async def save_after_response():
        # Called AFTER final streaming chunk; never blocks the first paint.
        if pool is None or not captured.completed or captured.overflow:
            return
        body = b"".join(captured.chunks)
        if should_ingest:
            try:
                await ingest_public_metadata(pool, "/" + suffix, query, body)
            except Exception:
                log.exception("Public factual metadata ingestion failed; response was already sent")
        if should_reference:
            try:
                await persist_refs(pool, "/" + suffix, query, body)
            except Exception:
                log.exception("Public reference ingestion failed")
        if should_store:
            try:
                await pool.execute(
                    """INSERT INTO unni_clone.original_response_cache
                       (cache_key, upstream_service, upstream_url, request_variant,
                        status_code, response_headers, raw_body, size_bytes)
                       VALUES ($1,$2,$3,$4::jsonb,$5,$6::jsonb,$7,$8)
                       ON CONFLICT(cache_key) DO NOTHING""",
                    cache_key, service, source_url, json.dumps(variant), upstream.status_code,
                    json.dumps(filtered_response_headers(upstream.headers)), body, captured.size,
                )
            except Exception:
                log.exception("Background response cache insert failed; response was already sent")

    headers = filtered_response_headers(upstream.headers)
    headers.update({"x-cache": "MISS" if should_store else "BYPASS", "x-data-source": "origin"})
    return StreamingResponse(bytes_to_client(), status_code=upstream.status_code, headers=headers,
                             background=BackgroundTask(save_after_response))
