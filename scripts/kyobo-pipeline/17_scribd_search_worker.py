"""Consume catalog checkpoint independently of catalog discovery.
Only metadata from an explicitly authorized search endpoint or user-supplied response files.
No document page requests, download, login or access-control bypass.
"""
import json,os,sqlite3,time,re,hashlib
from pathlib import Path
from urllib.parse import urlsplit
from importlib.util import spec_from_file_location,module_from_spec
import requests

spec=spec_from_file_location("pool",Path(__file__).with_name("16_scribd_candidate_pool.py"));pool=module_from_spec(spec);spec.loader.exec_module(pool)
out=Path("scribd-out");out.mkdir(exist_ok=True)
source=Path(os.getenv("CATALOG_INPUT","prior/catalog_records.json"))
if not source.exists():source=Path("prior/normalized_catalog.json")
books=json.loads(source.read_text())
db=sqlite3.connect(out/"scribd_pool.sqlite3")
db.executescript("""
CREATE TABLE IF NOT EXISTS jobs(query_key TEXT PRIMARY KEY,query TEXT,status TEXT,attempts INTEGER DEFAULT 0,last_error TEXT);
CREATE TABLE IF NOT EXISTS book_links(identity_key TEXT,query_key TEXT,original_title TEXT,PRIMARY KEY(identity_key,query_key));
CREATE TABLE IF NOT EXISTS candidates(query_key TEXT,document_id TEXT,result_rank INTEGER,title TEXT,reader_url TEXT,page_count INTEGER,description TEXT,image_url TEXT,match_status TEXT,PRIMARY KEY(query_key,document_id));
""")
old=Path("scribd-prior/scribd_pool.sqlite3")
if old.exists() and not db.execute("SELECT count(*) FROM jobs").fetchone()[0]:
    previous=sqlite3.connect(old);previous.backup(db);previous.close()
for b in books:
    title=pool.search_title(b.get("title"))
    if not title:continue
    q=pool.key(title)
    ident=b.get("identity_key") or b.get("sale_product_id") or b.get("product_code") or hashlib.sha256(title.encode()).hexdigest()
    db.execute("INSERT OR IGNORE INTO jobs(query_key,query,status) VALUES(?,?,'pending')",(q,title))
    db.execute("INSERT OR IGNORE INTO book_links VALUES(?,?,?)",(ident,q,b["title"]))
db.commit()
def save(q,payload):
    rows=pool.top10(payload)
    db.execute("DELETE FROM candidates WHERE query_key=?",(q,))
    for x in rows:
        u=x.get("reader_url") or ""
        p=urlsplit(u)
        if p.scheme!="https" or not (p.hostname=="scribd.com" or (p.hostname or "").endswith(".scribd.com")) or not p.path.startswith("/document/"):continue
        db.execute("INSERT INTO candidates VALUES(?,?,?,?,?,?,?,?,?)",(q,x["document_id"],x["result_rank"],x["title"],u,x["page_count"],x["description"],x["image_url"],"not_reviewed"))
    n=db.execute("SELECT count(*) FROM candidates WHERE query_key=?",(q,)).fetchone()[0]
    db.execute("UPDATE jobs SET status=?,last_error=NULL WHERE query_key=?",("candidates_ready" if n else "no_result",q))
    db.commit()
imports=0;requests_sent=0;reason=None
for f in sorted(Path("search-responses").glob("*.json")):
    try:
        data=json.loads(f.read_text());q=pool.key(data.get("originalQuery") or data.get("query"))
        if db.execute("SELECT 1 FROM jobs WHERE query_key=? AND status='pending'",(q,)).fetchone():save(q,data);imports+=1
    except (ValueError,KeyError,TypeError):continue
raw=os.getenv("SCRIBD_SEARCH_SOURCE","")
if not raw:reason="authorized_search_source_not_configured"
else:
    try:
        cfg=json.loads(raw)
        if cfg.get("authorized") is not True or not cfg.get("authorization_reference"):raise ValueError("authorization_reference_missing")
        url=cfg["url"];p=urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError("invalid_search_source")
        if cfg.get("method","GET")!="GET":raise ValueError("GET_only")
        # An approved service endpoint, not an invented public API contract.
        fixed=cfg.get("fixed_parameters",{});query_param=cfg.get("query_parameter","query")
        sess=requests.Session()
        if os.getenv("SCRIBD_SEARCH_TOKEN"):sess.headers["Authorization"]="Bearer "+os.environ["SCRIBD_SEARCH_TOKEN"]
        batch=min(100,max(1,int(os.getenv("SCRIBD_QUERY_BUDGET","30"))))
        for q,title in db.execute("SELECT query_key,query FROM jobs WHERE status='pending' ORDER BY attempts,rowid LIMIT ?",(batch,)).fetchall():
            params={**fixed,query_param:title}
            db.execute("UPDATE jobs SET attempts=attempts+1 WHERE query_key=?",(q,));db.commit()
            try:
                requests_sent+=1
                r=sess.get(url,params=params,timeout=20,allow_redirects=False)
                if r.status_code in (401,403,429):reason="access_or_rate_limit_"+str(r.status_code);db.execute("UPDATE jobs SET last_error=? WHERE query_key=?",(reason,q));db.commit();break
                if r.status_code!=200:raise ValueError("http_"+str(r.status_code))
                save(q,r.json())
            except (requests.RequestException,ValueError,KeyError,TypeError) as e:
                db.execute("UPDATE jobs SET last_error=? WHERE query_key=?",(type(e).__name__,q));db.commit()
            time.sleep(2)
    except (ValueError,KeyError,TypeError) as e:reason=str(e)
summary={"catalog_input_rows":len(books),"search_jobs":db.execute("SELECT count(*) FROM jobs").fetchone()[0],"status_counts":dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status")),"candidate_count":db.execute("SELECT count(*) FROM candidates").fetchone()[0],"supplied_responses_imported":imports,"live_requests":requests_sent,"source_status":reason or "configured","pdf_downloads":0,"ai_verified":0}
(out/"scribd_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False))
db.close()
