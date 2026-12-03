"""Data-only coordinator. No provider requests and no commands from inbox."""
import json,sqlite3,hashlib,re,unicodedata,shutil
from pathlib import Path
from urllib.parse import urlsplit
from importlib.util import spec_from_file_location,module_from_spec
from datetime import datetime,timezone
out=Path("local-coordinator-out");out.mkdir(exist_ok=True)
base=Path("base-catalog")
records=json.loads((base/"catalog_records.json").read_text())
state=json.loads((base/"catalog_state.json").read_text())
routes=set(json.loads((base/"catalog_routes.json").read_text()))
exhausted=set(state["exhausted"]);pages=state["pages"]
spec=spec_from_file_location("pool",Path(__file__).with_name("16_scribd_candidate_pool.py"))
pool=module_from_spec(spec);spec.loader.exec_module(pool)
def taskid(kind,value):return kind+"-"+hashlib.sha256(value.encode()).hexdigest()
def clean(v,limit=500):return str(v or "").strip()[:limit] if isinstance(v,(str,int)) else ""
def isbn(v):
    v=re.sub(r"[\s-]","",clean(v))
    return v if re.fullmatch(r"97[89]\d{10}",v) and sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(v))%10==0 else ""
def positive(v,lo,hi):return type(v) is int and lo<=v<=hi
def document_url(v,doc):
    try:
        p=urlsplit(v)
        if p.scheme=="https" and p.netloc in ("www.scribd.com","scribd.com") and re.match(r"^/document/"+doc+r"(?:/|$)",p.path):return "https://"+p.netloc+p.path
    except (ValueError,TypeError):pass
    return ""
def image_url(v):
    try:
        p=urlsplit(v or "")
        if p.scheme=="https" and p.hostname and p.hostname.endswith(".scribdassets.com") and not p.username and not p.password:return p.scheme+"://"+p.hostname+p.path
    except (ValueError,TypeError):pass
    return ""
batches=[]
for f in sorted(Path("local-client-inbox").glob("*.json")):
    if f.stat().st_size>1000000:continue
    try:
        v=json.loads(f.read_text(encoding="utf-8"))
        if isinstance(v,dict) and v.get("version")==1 and isinstance(v.get("results"),list) and len(v["results"])<=40:
            batches.extend(x for x in v["results"] if isinstance(x,dict))
    except (ValueError,OSError):pass
accepted_k=0;accepted_s=0;invalid=0;duplicates=0
for x in batches:
    if x.get("kind")!="kyobo":continue
    u=x.get("category_url");n=x.get("page");per=x.get("per");rows=x.get("rows");count=x.get("response_count")
    if not isinstance(u,str) or u not in routes or not positive(n,1,100000) or x.get("task_id")!=taskid("kyobo",u+"|"+str(n)) or per!=20 or not positive(count,0,per) or not isinstance(rows,list) or len(rows)>count or (count and not rows):
        invalid+=1;continue
    if n in pages.get(u,[]):duplicates+=1;continue
    code=u.split("/")[-2]
    if x.get("category_code")!=code or x.get("sort")!="sel":invalid+=1;continue
    new=[];positions=set();ok=True
    for d in rows:
        if not isinstance(d,dict):ok=False;break
        i=d.get("position");title=clean(d.get("title"));prod=clean(d.get("sale_product_id"),100);pc=clean(d.get("product_code"),100)
        if not positive(i,1,count) or i in positions or not title:ok=False;break
        positions.add(i);rank=(n-1)*per+i
        ident="product:"+prod if prod else "code:"+pc if pc else "observation:"+u+":"+str(rank)
        new.append({"identity_key":ident,"category_url":u,"rank":rank,"rank_verified":True,"api_page":n,"api_per":per,"api_sort":"sel","response_position":i,"title":title,"contributor_display":clean(d.get("contributor_display")),"publisher":clean(d.get("publisher")),"isbn":isbn(d.get("isbn")),"isbn_candidate":isbn(pc),"sale_product_id":prod,"product_code":pc,"release_date":clean(d.get("release_date"),30),"category_code_observed":code,"observed_at":datetime.now(timezone.utc).isoformat()})
    if not ok:invalid+=1;continue
    records=[r for r in records if not (r.get("category_url")==u and r.get("api_page")==n)]+new
    pages.setdefault(u,[]).append(n);state["errors"].pop(u,None)
    if count<per:exhausted.add(u)
    accepted_k+=1
shutil.copyfile("base-scribd/scribd_pool.sqlite3",out/"scribd_pool.sqlite3")
db=sqlite3.connect(out/"scribd_pool.sqlite3")
for r in records:
    title=pool.search_title(r.get("title"))
    if not title:continue
    q=pool.key(title);ident=r.get("identity_key") or r.get("sale_product_id") or r.get("product_code") or taskid("title",title)
    db.execute("INSERT OR IGNORE INTO jobs(query_key,query,status) VALUES(?,?,'pending')",(q,title))
    db.execute("INSERT OR IGNORE INTO book_links VALUES(?,?,?)",(ident,q,r["title"]))
for x in batches:
    if x.get("kind")!="scribd":continue
    q=x.get("query_key");title=x.get("query");rows=x.get("rows");count=x.get("source_document_count")
    if not isinstance(q,str) or not isinstance(title,str) or x.get("task_id")!=taskid("scribd",q) or pool.key(title)!=q or not isinstance(rows,list) or len(rows)>10 or not positive(count,0,1000000) or len(rows)>count or (count and not rows):
        invalid+=1;continue
    job=db.execute("SELECT status FROM jobs WHERE query_key=?",(q,)).fetchone()
    if not job:invalid+=1;continue
    if job[0] in ("candidates_ready","no_result"):duplicates+=1;continue
    vals=[];seen=set();ranks=set();ok=True
    for d in rows:
        if not isinstance(d,dict):ok=False;break
        doc=clean(d.get("id"),40);rank=d.get("result_rank");title2=clean(d.get("title"));u=document_url(d.get("reader_url"),doc) if re.fullmatch(r"\d+",doc) else ""
        if not u or not title2 or doc in seen or not positive(rank,1,count) or rank in ranks:ok=False;break
        seen.add(doc);ranks.add(rank)
        vals.append((q,doc,rank,title2,u,d.get("pageCount") if positive(d.get("pageCount"),1,100000) else None,None,image_url(d.get("image_url")),"not_reviewed"))
    if not ok:invalid+=1;continue
    db.executemany("INSERT OR REPLACE INTO candidates VALUES(?,?,?,?,?,?,?,?,?)",vals)
    db.execute("UPDATE jobs SET status=?,attempts=attempts+1,last_error=NULL WHERE query_key=?",("candidates_ready" if vals else "no_result",q))
    accepted_s+=1
db.commit()
state["exhausted"]=sorted(exhausted)
def nextpage(u):
    p=set(pages.get(u,[]));n=1
    while n in p:n+=1
    return n
kyobo=[]
for u in sorted(routes-exhausted,key=lambda u:(nextpage(u),len(u.split("/")[-2]),u))[:50]:
    n=nextpage(u)
    kyobo.append({"kind":"kyobo","task_id":taskid("kyobo",u+"|"+str(n)),"category_url":u,"page":n,"sort":"sel"})
scribd=[{"kind":"scribd","task_id":taskid("scribd",q),"query_key":q,"query":t} for q,t in db.execute("SELECT query_key,query FROM jobs WHERE status='pending' ORDER BY rowid LIMIT 100")]
jobs={"version":1,"kyobo":kyobo,"scribd":scribd}
catalog=sqlite3.connect(out/"catalog.sqlite3")
catalog.executescript("CREATE TABLE books(identity_key TEXT PRIMARY KEY,title TEXT,metadata_json TEXT);CREATE TABLE rankings(category_url TEXT,rank INTEGER,identity_key TEXT,PRIMARY KEY(category_url,rank));")
for r in records:
    ident=r.get("identity_key") or "product:"+str(r.get("sale_product_id") or r.get("product_code") or r["category_url"]+":"+str(r.get("rank")))
    catalog.execute("INSERT OR REPLACE INTO books VALUES(?,?,?)",(ident,r["title"],json.dumps(r,ensure_ascii=False)))
    if r.get("rank_verified"):catalog.execute("INSERT OR REPLACE INTO rankings VALUES(?,?,?)",(r["category_url"],r["rank"],ident))
catalog.commit()
summary={"catalog_rows":len(records),"unique_books":catalog.execute("SELECT count(*) FROM books").fetchone()[0],"categories_with_pages":len(pages),"categories_exhausted":len(exhausted),"search_status":dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status")),"candidates":db.execute("SELECT count(*) FROM candidates").fetchone()[0],"accepted_kyobo_pages":accepted_k,"accepted_scribd_queries":accepted_s,"duplicate_results":duplicates,"invalid_results":invalid,"next_kyobo_jobs":len(kyobo),"next_scribd_jobs":len(scribd),"provider_requests_on_actions":0}
catalog.close();db.close()
# Preserve the real search sample separately; it must never be treated as a
# successful search for an unrelated catalog title.
evidence_path=Path(__file__).with_name("scribd-search-evidence.json")
if evidence_path.exists():
    evidence=json.loads(evidence_path.read_text(encoding="utf-8"))
    observed=evidence["rows"]
    assert len(observed)==10 and [r["result_rank"] for r in observed]==list(range(1,11))
    (out/"scribd_reference_search.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf-8")
    summary["reference_search_query"]=evidence["query"]
    summary["reference_search_candidates"]=len(observed)
    summary["reference_search_excluded_from_catalog_match_count"]=True
    summary["pc_search_status"]=evidence["pc_search_status"]
    summary["github_browser_diagnostic"]=evidence["github_browser_test"]
summary["pc_result_ingestion_status"]="results_received" if accepted_k or accepted_s else "no_new_accepted_pc_results"
for n,v in [("jobs",jobs),("catalog_records",records),("catalog_state",state),("catalog_routes",sorted(routes)),("summary",summary)]:
    (out/(n+".json")).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False))
