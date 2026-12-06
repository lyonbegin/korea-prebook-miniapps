"""Additive public catalog reference storage. No raw HTML, credentials, or patient data."""
import json
import re
from urllib.parse import urljoin, urlsplit, parse_qsl
from bs4 import BeautifulSoup

SCHEMA = """
CREATE TABLE IF NOT EXISTS unni_clone.catalog_page_refs (
 source_path TEXT PRIMARY KEY, page_type TEXT NOT NULL,
 observed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS unni_clone.catalog_link_refs (
 source_path TEXT NOT NULL REFERENCES unni_clone.catalog_page_refs(source_path),
 target_path TEXT NOT NULL, observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(source_path,target_path)
);
CREATE TABLE IF NOT EXISTS unni_clone.article_refs (
 original_article_id TEXT PRIMARY KEY, canonical_url TEXT NOT NULL,
 public_title TEXT, observed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS unni_clone.region_refs (
 original_region_id TEXT PRIMARY KEY, parent_region_id TEXT,
 public_name TEXT NOT NULL, observed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS unni_clone.observed_category_events (
 category_id BIGINT NOT NULL REFERENCES unni_clone.categories(category_id),
 original_event_id TEXT NOT NULL, source_path TEXT NOT NULL,
 observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(category_id,original_event_id,source_path)
);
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
DETAIL=re.compile(r"^/us/(events|hospitals|doctors)/([0-9]+)$")
ARTICLE=re.compile(r"^/us/contents/([a-zA-Z0-9-]{8,80})$")
LIST=re.compile(r"^/us(?:/(?:events|hospitals|contents|district-filter|search))?$")
REGION=re.compile(r"^N[0-9]{2,10}$")
QUERY_KEYS={"q","categoryId","category","district","districtName","page","pageNumber","cursor","offset","s","returnToHome"}
MEDIA_HOSTS={"image2.gnsister.com","unni.app","env.gnsister.com"}
SENSITIVE=re.compile(r"(?:token|session|secret|password|auth|cookie|email|phone|patient|user|member|key|signature)",re.I)

def clean(value,limit=240):
    return re.sub(r"\s+"," ",str(value or "")).strip()[:limit]
def allowed_path(path):
    return bool(DETAIL.fullmatch(path) or ARTICLE.fullmatch(path) or LIST.fullmatch(path))
def safe_link(href):
    if not href:return None
    u=urlsplit(urljoin("https://unni.app",href))
    if u.scheme!="https" or u.hostname!="unni.app" or not allowed_path(u.path):return None
    # Search queries can contain personal input. Keep canonical path only,
    # unless a verified numeric category or public region selector is present.
    if u.query:
        from urllib.parse import urlencode
        pairs=[]
        for k,v in parse_qsl(u.query):
            if k=="categoryId" and v.isdigit():pairs.append((k,v))
            elif k=="district" and all(REGION.fullmatch(x) for x in v.split(",")):pairs.append((k,v))
            elif k in ("page","pageNumber","offset") and v.isdigit():pairs.append((k,v))
        return u.path+("?" + urlencode(pairs) if pairs else "")
    return u.path
def image_ref(src):
    if not src:return None
    u=urlsplit(urljoin("https://unni.app",src))
    if u.scheme!="https" or u.hostname not in MEDIA_HOSTS or u.username or u.password:return None
    if u.hostname=="unni.app" and not u.path.startswith("/images/"):return None
    if re.search(r"/(?:review-login|avatar|patient|user|member|auth|profile-private)(?:/|[._-]|$)",u.path,re.I):return None
    if any(SENSITIVE.search(k) for k,v in parse_qsl(u.query)):return None
    return u._replace(fragment="").geturl()[:2000]
def extract(path,query,body):
    if not allowed_path(path) or not body or len(body)>4*1024*1024:return None
    soup=BeautifulSoup(body,"html.parser")
    main=soup.find("main")
    if main is None:return None
    detail=DETAIL.fullmatch(path)
    article=ARTICLE.fullmatch(path)
    links=sorted({v for a in main.select("a[href]") if (v:=safe_link(a["href"]))})
    images=[]
    if detail or article:
        images=sorted({v for a in main.select("img[src], img[data-src]") if (v:=image_ref(a.get("src") or a.get("data-src")))})
    regions=[]
    if path=="/us/district-filter":
        tag=soup.select_one("script#__NEXT_DATA__")
        try:
            data=json.loads(tag.string or tag.get_text())["props"]["pageProps"]["data"]["district"]["cityList"]
            for city in data:
                code=str(city.get("code",""));name=clean(city.get("name"))
                if REGION.fullmatch(code) and name:
                    regions.append((code,None,name))
                    for item in city.get("neighborhoodVicinityList",[]):
                        i=str(item.get("id",""));n=clean(item.get("name"))
                        if REGION.fullmatch(i) and n:regions.append((i,code,n))
        except (AttributeError,KeyError,TypeError,ValueError):pass
    category=None
    for k,v in parse_qsl(query):
        if path=="/us/events" and k=="categoryId" and v.isdigit():category=int(v)
    title=clean(main.find("h1").get_text(" ",strip=True)) if main.find("h1") else None
    return {"page":safe_link(path+("?" + query if query else "")),"kind":detail[1] if detail else "article" if article else "list",
            "detail":(detail[1],detail[2]) if detail else None,"article":article[1] if article else None,
            "title":title,"links":links,"images":images,"regions":regions,"category":category}

async def persist(pool,path,query,body):
    facts=extract(path,query,body)
    if facts is None:return
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("""INSERT INTO unni_clone.catalog_page_refs(source_path,page_type) VALUES($1,$2)
                ON CONFLICT(source_path) DO UPDATE SET observed_at=now()""",facts["page"],facts["kind"])
            for link in facts["links"]:
                await conn.execute("""INSERT INTO unni_clone.catalog_link_refs(source_path,target_path) VALUES($1,$2)
                    ON CONFLICT(source_path,target_path) DO UPDATE SET observed_at=now()""",facts["page"],link)
                m=DETAIL.fullmatch(urlsplit(link).path)
                if facts["category"] is not None and m and m[1]=="events":
                    await conn.execute("""INSERT INTO unni_clone.observed_category_events(category_id,original_event_id,source_path)
                      SELECT category_id,$2,$3 FROM unni_clone.categories WHERE category_id=$1
                      ON CONFLICT(category_id,original_event_id,source_path) DO UPDATE SET observed_at=now()""",facts["category"],m[2],facts["page"])
            if facts["article"]:
                await conn.execute("""INSERT INTO unni_clone.article_refs(original_article_id,canonical_url,public_title)
                    VALUES($1,$2,$3) ON CONFLICT(original_article_id) DO UPDATE SET
                    public_title=COALESCE(EXCLUDED.public_title,unni_clone.article_refs.public_title),observed_at=now()""",
                    facts["article"],"https://unni.app"+path,facts["title"])
            if facts["detail"] or facts["article"]:
                kind,i=facts["detail"] or ("article",facts["article"])
                for url in facts["images"]:
                    await conn.execute("""INSERT INTO unni_clone.media_assets(entity_type,original_entity_id,source_url,license_status)
                        VALUES($1,$2,$3,'unverified') ON CONFLICT(entity_type,original_entity_id,source_url) DO NOTHING""",kind,i,url)
            for i,parent,name in facts["regions"]:
                await conn.execute("""INSERT INTO unni_clone.region_refs(original_region_id,parent_region_id,public_name)
                    VALUES($1,$2,$3) ON CONFLICT(original_region_id) DO UPDATE SET public_name=EXCLUDED.public_name,observed_at=now()""",i,parent,name)
            await conn.execute("""INSERT INTO unni_clone.event_categories(original_event_id,category_id)
                SELECT DISTINCT e.original_event_id,c.category_id FROM unni_clone.observed_category_events c
                JOIN unni_clone.events e ON e.original_event_id=c.original_event_id ON CONFLICT DO NOTHING""")
