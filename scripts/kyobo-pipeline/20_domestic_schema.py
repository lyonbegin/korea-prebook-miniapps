"""Domestic-only schema and offline migration. No provider or browser requests."""
import argparse,datetime,json,re,sqlite3,unicodedata
from pathlib import Path
from urllib.parse import urlsplit

CATALOG_SQL="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schema_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS categories(code TEXT PRIMARY KEY CHECK(length(code)>=2 AND code NOT GLOB '*[^0-9]*'),label TEXT,home_url TEXT,list_url TEXT,depth INTEGER NOT NULL,inventory_state TEXT NOT NULL DEFAULT 'pending' CHECK(inventory_state IN ('pending','observed','verified_leaf','needs_review')),display_total INTEGER CHECK(display_total>=0),updated_at TEXT);
CREATE TABLE IF NOT EXISTS category_edges(parent_code TEXT NOT NULL REFERENCES categories(code),child_code TEXT NOT NULL REFERENCES categories(code),source TEXT NOT NULL,observed_at TEXT,PRIMARY KEY(parent_code,child_code),CHECK(parent_code<>child_code));
CREATE TABLE IF NOT EXISTS books(identity_key TEXT PRIMARY KEY,title TEXT NOT NULL CHECK(length(title)>0),sale_product_id TEXT,product_code TEXT,contributor_display TEXT,publisher TEXT,isbn_reported TEXT,isbn_candidate TEXT,isbn_verified INTEGER NOT NULL DEFAULT 0 CHECK(isbn_verified IN (0,1)),release_date TEXT,product_category_code TEXT,metadata_json TEXT NOT NULL,observed_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS books_sale_id ON books(sale_product_id) WHERE sale_product_id IS NOT NULL AND sale_product_id<>'';
CREATE TABLE IF NOT EXISTS catalog_pages(category_code TEXT NOT NULL REFERENCES categories(code),page INTEGER NOT NULL CHECK(page>0),sort TEXT NOT NULL CHECK(sort='sel'),page_size INTEGER NOT NULL CHECK(page_size>0),row_count INTEGER NOT NULL CHECK(row_count>=0 AND row_count<=page_size),display_total INTEGER CHECK(display_total>=0),observed_at TEXT,source TEXT NOT NULL,PRIMARY KEY(category_code,page,sort));
CREATE TABLE IF NOT EXISTS rankings(category_code TEXT NOT NULL,page INTEGER NOT NULL,sort TEXT NOT NULL CHECK(sort='sel'),position INTEGER NOT NULL CHECK(position>0),rank INTEGER NOT NULL CHECK(rank>0),identity_key TEXT NOT NULL REFERENCES books(identity_key),observation_json TEXT NOT NULL,PRIMARY KEY(category_code,page,sort,position),FOREIGN KEY(category_code,page,sort) REFERENCES catalog_pages(category_code,page,sort));
CREATE INDEX IF NOT EXISTS rankings_book ON rankings(identity_key);
CREATE TABLE IF NOT EXISTS jobs(job_id TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('inventory','catalog_page')),category_code TEXT NOT NULL REFERENCES categories(code),page INTEGER CHECK(page>0),status TEXT NOT NULL CHECK(status IN ('pending','running','completed','partial','failed','blocked')),attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),updated_at TEXT,last_error TEXT,UNIQUE(kind,category_code,page));
CREATE INDEX IF NOT EXISTS jobs_ready ON jobs(status,kind,page,category_code);
CREATE TABLE IF NOT EXISTS legacy_category_state(category_code TEXT PRIMARY KEY REFERENCES categories(code),exhausted_reported INTEGER NOT NULL CHECK(exhausted_reported IN (0,1)),state_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS job_events(event_id INTEGER PRIMARY KEY,job_id TEXT NOT NULL REFERENCES jobs(job_id),time_utc TEXT NOT NULL,event TEXT NOT NULL,detail_json TEXT);
"""
SEARCH_SQL="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schema_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(query_key TEXT PRIMARY KEY,query TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('pending','running','candidates_ready','no_result','partial','failed','blocked')),attempts INTEGER NOT NULL DEFAULT 0,last_error TEXT,updated_at TEXT,source_document_count INTEGER CHECK(source_document_count>=0));
CREATE TABLE IF NOT EXISTS book_links(identity_key TEXT NOT NULL,query_key TEXT NOT NULL REFERENCES jobs(query_key),original_title TEXT NOT NULL,PRIMARY KEY(identity_key,query_key));
CREATE TABLE IF NOT EXISTS candidates(query_key TEXT NOT NULL REFERENCES jobs(query_key),document_id TEXT NOT NULL,result_rank INTEGER NOT NULL CHECK(result_rank>0),title TEXT NOT NULL,reader_url TEXT NOT NULL,page_count INTEGER CHECK(page_count>0),image_url TEXT,metadata_json TEXT NOT NULL,match_status TEXT NOT NULL DEFAULT 'not_reviewed',PRIMARY KEY(query_key,document_id),UNIQUE(query_key,result_rank));
CREATE TRIGGER IF NOT EXISTS candidate_max10 BEFORE INSERT ON candidates WHEN NOT EXISTS(SELECT 1 FROM candidates WHERE query_key=NEW.query_key AND document_id=NEW.document_id) AND (SELECT count(*) FROM candidates WHERE query_key=NEW.query_key)>=10 BEGIN SELECT RAISE(ABORT,'candidate_limit_10'); END;
CREATE TABLE IF NOT EXISTS job_events(event_id INTEGER PRIMARY KEY,query_key TEXT NOT NULL REFERENCES jobs(query_key),time_utc TEXT NOT NULL,event TEXT NOT NULL,detail_json TEXT);
"""
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def js(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def code_from_url(u):
    p=urlsplit(u);m=re.fullmatch(r"/category/domestic/([0-9]+)/(?:home|all)",p.path)
    return m[1] if p.scheme=="https" and p.hostname=="store.kyobobook.co.kr" and m else None
def category(db,code,label=None):
    if not re.fullmatch(r"\d{2,}",code):raise ValueError("invalid category")
    base="https://store.kyobobook.co.kr/category/domestic/"+code
    db.execute("INSERT INTO categories(code,label,home_url,list_url,depth) VALUES(?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET label=COALESCE(excluded.label,categories.label)",(code,label,base+"/home",base+"/all",len(code)//2))
def title_key(title):
    # Preserve complete title and edition/volume. Share search only for equal normalized titles.
    query=" ".join(str(title).split())
    return " ".join(unicodedata.normalize("NFKC",query).split()).casefold(),query
def open_db(path,ddl):
    db=sqlite3.connect(path,timeout=10);db.executescript(ddl);db.execute("PRAGMA journal_mode=WAL");db.execute("INSERT OR REPLACE INTO schema_meta VALUES('version','1')");return db
def init(out):
    out.mkdir(parents=True,exist_ok=True)
    return open_db(out/"kyobo.sqlite3",CATALOG_SQL),open_db(out/"scribd.sqlite3",SEARCH_SQL)
def seed_inventory(db,probe):
    if not probe:return
    for filename in ("domestic-top-inventory.json","domestic-middle-inventory.json"):
        p=probe/filename
        if not p.exists():continue
        s=json.loads(p.read_text())
        for code,item in s.get("top",{}).items():category(db,code,item.get("label"))
        for code,item in s.get("visited",{}).items():
            category(db,code,item.get("label"))
            db.execute("UPDATE categories SET inventory_state='observed' WHERE code=?",(code,))
            db.execute("INSERT OR REPLACE INTO jobs(job_id,kind,category_code,status,updated_at) VALUES(?,'inventory',?,'completed',?)",("inventory:"+code,code,now()))
            for child,v in item.get("children",{}).items():
                category(db,child,v.get("label"))
                db.execute("INSERT OR IGNORE INTO category_edges VALUES(?,?,?,?)",(code,child,filename,now()))
                db.execute("INSERT OR IGNORE INTO jobs(job_id,kind,category_code,status) VALUES(?,'inventory',?,'pending')",("inventory:"+child,child))
def import_records(db,sdb,records,source):
    groups={}
    for r in records:
        code=code_from_url(r.get("category_url",""))
        if not code:continue
        if r.get("api_sort")!="sel" or r.get("rank_verified") is not True:raise ValueError("unverified ranking in import")
        page,per,pos=int(r["api_page"]),int(r["api_per"]),int(r["response_position"])
        if not 1<=pos<=per or r["rank"]!=(page-1)*per+pos:raise ValueError("rank mismatch")
        category(db,code)
        groups.setdefault((code,page,per),[]).append(r)
    for (code,page,per),rows in groups.items():
        positions={r["response_position"] for r in rows}
        if len(positions)!=len(rows):raise ValueError("duplicate positions")
        observed=max((r.get("observed_at") or "" for r in rows),default="")
        db.execute("INSERT OR IGNORE INTO catalog_pages VALUES(?,?,'sel',?,?,NULL,?,?)",(code,page,per,len(rows),observed,source))
        for r in rows:
            ident=r["identity_key"];title=r["title"]
            db.execute("""INSERT OR IGNORE INTO books VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(ident,title,r.get("sale_product_id"),r.get("product_code"),r.get("contributor_display"),r.get("publisher"),r.get("isbn"),r.get("isbn_candidate") or r.get("isbn_normalized"),int(r.get("isbn_verified") is True),r.get("release_date"),r.get("product_category_code"),js(r),r.get("observed_at")))
            db.execute("INSERT OR IGNORE INTO rankings VALUES(?,?,'sel',?,?,?,?)",(code,page,r["response_position"],r["rank"],ident,js(r)))
            q,t=title_key(title)
            sdb.execute("INSERT OR IGNORE INTO jobs(query_key,query,status) VALUES(?,?,'pending')",(q,t))
            sdb.execute("INSERT OR IGNORE INTO book_links VALUES(?,?,?)",(ident,q,title))
        db.execute("INSERT OR IGNORE INTO jobs(job_id,kind,category_code,page,status,updated_at) VALUES(?,'catalog_page',?,?,'completed',?)",(f"page:{code}:{page}",code,page,observed))
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--legacy",type=Path);p.add_argument("--probe",type=Path);a=p.parse_args()
    db,sdb=init(a.out);seed_inventory(db,a.probe)
    if a.legacy:
        routes=json.loads((a.legacy/"catalog_routes.json").read_text())
        state=json.loads((a.legacy/"catalog_state.json").read_text())
        for u in routes:
            c=code_from_url(u)
            if c:category(db,c);db.execute("INSERT OR IGNORE INTO legacy_category_state VALUES(?,?,?)",(c,int(u in state["exhausted"]),js({"pages":state["pages"].get(u,[]),"error":state.get("errors",{}).get(u)})))
        records=json.loads((a.legacy/"catalog_records.json").read_text())
        import_records(db,sdb,records,"legacy_run_47207870938")
    for c, in db.execute("SELECT code FROM categories").fetchall():
        if not db.execute("SELECT 1 FROM catalog_pages WHERE category_code=? AND page=1",(c,)).fetchone():
            db.execute("INSERT OR IGNORE INTO jobs(job_id,kind,category_code,page,status) VALUES(?,'catalog_page',?,1,'pending')",(f"page:{c}:1",c))
    db.commit();sdb.commit()
    for conn in (db,sdb):
        assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    count=lambda conn,t:conn.execute("SELECT count(*) FROM "+t).fetchone()[0]
    result={"categories":count(db,"categories"),"observed_edges":count(db,"category_edges"),"books":count(db,"books"),"pages":count(db,"catalog_pages"),"rankings":count(db,"rankings"),"kyobo_jobs":dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status")),"search_jobs":count(sdb,"jobs"),"book_search_links":count(sdb,"book_links"),"candidates":count(sdb,"candidates"),"integrity":"ok","provider_requests":0}
    if a.legacy:
        result["legacy_recorded_pages"]=sum(len(v) for u,v in state["pages"].items() if code_from_url(u))
        result["legacy_pages_without_rows"]=result["legacy_recorded_pages"]-result["pages"]
        assert result["books"]==3239 and result["rankings"]==3948 and result["pages"]==200,result
    db.close();sdb.close();(a.out/"schema-summary.json").write_text(js(result),encoding="utf-8")
    print("DOMESTIC_SCHEMA_RESULT "+js(result),flush=True)
if __name__=="__main__":main()
