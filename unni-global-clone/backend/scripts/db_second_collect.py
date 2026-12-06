"""DB-first public factual catalog acquisition via existing UNNI ingestion API.
No login, private records, raw no-store HTML retention, or deployment changes.
Every discovered numeric ID has a SQL readback result; HTTP success is not proof of storage.
"""
import concurrent.futures as cf
import json, os, re, time, threading
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit, urljoin, parse_qs, urlencode, parse_qsl
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.subcategories import SUBCATEGORY_ROWS
import requests
from bs4 import BeautifulSoup

API=os.getenv("UNNI_API_URL","http://127.0.0.1:8000").rstrip("/")
ORIGIN="https://unni.app"
OUT=Path("db-first-evidence")
OUT.mkdir(exist_ok=True)
SESSION=threading.local()
HEADERS={"Accept":"text/html","Accept-Language":"en"}
KINDS=("events","hospitals","doctors")
ID=re.compile(r"^/us/(events|hospitals|doctors)/([0-9]+)$")
ARTICLE=re.compile(r"^/us/contents/[^/]+$")
MAX_DETAIL=int(os.environ.get("UNNI_MAX_DETAIL","600"))
LOCK=threading.Lock()
SOURCE_LOCK=threading.Lock()
STOP=threading.Event()
BLOCKED={401,403,429}  # Access denials stop acquisition; HTTP 307 is recorded per-page and skipped.
def session():
    if not hasattr(SESSION,"http"):
        SESSION.http=requests.Session()
    return SESSION.http
def call(path, html=False):
    return session().get(API+path,headers=HEADERS if html else {"Accept":"application/json"},timeout=(10,35),allow_redirects=False)
def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
def record(name,value):
    with LOCK:
        with (OUT/name).open("a",encoding="utf-8") as f:f.write(json.dumps(value,ensure_ascii=False)+"\n")
def status():
    r=call("/catalog/status");r.raise_for_status();return r.json()
def canonical(href):
    if not href:return None
    u=urlsplit(urljoin(ORIGIN,href))
    if u.scheme!="https" or u.hostname!="unni.app":return None
    return u.path+("?" + u.query if u.query else "")
def scan(html,route):
    soup=BeautifulSoup(html,"html.parser")
    found=set();article=set();links=set();paging=set()
    for a in soup.find_all(["a","link"],href=True):
        p=canonical(a["href"])
        if not p:continue
        u=urlsplit(p);m=ID.fullmatch(u.path)
        if m:found.add((m[1],m[2]))
        elif ARTICLE.fullmatch(u.path):article.add(u.path)
        if u.path.startswith("/us"):links.add(p)
        if u.path==urlsplit(route).path and p!=route:
            q=parse_qs(u.query)
            rel=a.get("rel") or []
            if "next" in rel or any(k.lower() in {"page","pagenumber","cursor","offset","nextcursor"} for k in q):
                paging.add(p)
    shape=[]
    tag=soup.select_one("script#__NEXT_DATA__")
    if tag:
        try:
            tree=json.loads(tag.string or tag.get_text())
            def walk(x,p="",depth=0):
                if depth>12 or len(shape)>300:return
                if isinstance(x,dict):
                    for k,v in x.items():
                        np=p+"."+k
                        if re.search(r"page|cursor|offset|total|hasnext|size|count",k,re.I) and isinstance(v,(int,bool,str,type(None))):
                            shape.append({"path":np,"value":str(v)[:100]})
                        if isinstance(v,(dict,list)):walk(v,np,depth+1)
                elif isinstance(x,list) and x:walk(x[0],p+"[0]",depth+1)
            walk(tree)
        except Exception:pass
    title=soup.title.get_text(" ",strip=True) if soup.title else ""
    return found,article,links,paging,{"title":title,"pagination_fields":shape,"pagination_links":sorted(paging)}
def get_source(path):
    with SOURCE_LOCK:
        if STOP.is_set(): raise SystemExit("Source access halted; see access-stop.jsonl")
        r=call("/gateway/public-web"+path,html=True)
        if r.status_code in BLOCKED:
            STOP.set()
            record("access-stop.jsonl",{"path":path,"status":r.status_code})
            raise SystemExit(f"Source access halted: HTTP {r.status_code}")
        if r.status_code == 307:
            # A single public detail URL may redirect to a non-canonical route.
            # Do not follow it or retry; record and skip only this record so
            # unrelated, independently accessible public SSR pages can proceed.
            record("redirect-skip.jsonl",{"path":path,"status":r.status_code,"location":r.headers.get("location")})
        return r
def main():
    # Wait for additive reference migration, not for a different database.
    for _ in range(36):
        try:
            readiness=status()["records"]
            if readiness.get("catalog_page_refs") is not None:break
        except Exception:pass
        time.sleep(5)
    else:raise SystemExit("Reference SQL schema not ready; do not collect without storage")
    baseline=status();save("baseline.json",baseline);print("DB_BASELINE",json.dumps(baseline),flush=True)
    seed_path=Path(os.environ.get("UNNI_SEED","/tmp/unni-db-pages/unni/snapshot/catalog.json"))
    found=set();article=set();links=set()
    if seed_path.exists():
        seed=json.loads(seed_path.read_text())
        for p in seed.get("items",{}):
            m=ID.fullmatch("/us"+p.split("?")[0])
            if m:found.add((m[1],m[2]))
            elif ARTICLE.fullmatch("/us"+p.split("?")[0]):article.add("/us"+p.split("?")[0])
        print("SAVED_SEED",dict(Counter(k for k,i in found)),"articles",len(article),flush=True)
    cat={"Lifting":419,"Skin":411,"Botox":415,"Filler":416,"Rhinoplasty":412,"Eye":413,"Face Contour":414,"Breast":421,"Body":422,"Hair":418,"Hair Removal":537,"K-Med":417,"Dental":420,"Others":423}
    roots=["/us","/us/events","/us/hospitals","/us/contents","/us/district-filter?returnToHome=true"]
    roots += ["/us/events?"+urlencode({"q":n,"categoryId":i}) for n,i in cat.items()]
    roots += [row[3] for row in SUBCATEGORY_ROWS]
    if seed_path.exists():
        for region in seed.get("district",{}).get("districtGroups",{}).get("regions",[]):
            for x in [region]+region.get("items",[]):
                code=x.get("id") or x.get("code")
                if code and not x.get("isPreparing"):
                    for kind in ("events","hospitals"):
                        roots.append("/us/"+kind+"?"+urlencode({"district":code}))
    visited=set(); fingerprints={}; list_errors=[]; discovered_meta={}
    def read_list(p):
        row={"route":p}
        ids=set();arts=set();ls=set();pg=set()
        try:
            r=get_source(p);row.update(status=r.status_code,bytes=len(r.content))
            if r.ok and "text/html" in r.headers.get("content-type",""):
                ids,arts,ls,pg,meta=scan(r.text,p)
                row.update(meta,ids=len(ids),articles=len(arts))
            else:row["error"]="non-success or non-html response"
        except Exception as e:row["error"]=str(e)[:240]
        record("list-discovery.jsonl",row)
        return p,ids,arts,ls,pg,row
    def apply(result):
        p,ids,arts,ls,pg,row=result
        visited.add(p);found.update(ids);article.update(arts);links.update(ls)
        fingerprints[p]=ids if urlsplit(p).path!="/us/contents" else arts
        discovered_meta[p]=row
        if row.get("error"):list_errors.append(row)
        return pg
    q=deque(dict.fromkeys(roots))
    while q and len(visited)<700:
        batch=[]
        while q and len(batch)<12:
            p=q.popleft()
            if p not in visited and p not in batch:batch.append(p)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(read_list,batch):
                q.extend(x for x in sorted(apply(result)) if x not in visited)
        if len(visited)%24<12:print("LIST_PROGRESS",len(visited),"unique",dict(Counter(k for k,i in found)),flush=True)
    # Probe standard public URL selectors, never claim a selector works unless
    # two consecutive pages produce distinct, nonempty ID sets.
    def with_query(base,key,value):
        u=urlsplit(base);pairs=[(k,v) for k,v in parse_qsl(u.query) if k!=key]
        return u.path+"?"+urlencode(pairs+[(key,str(value))])
    pagers=[]
    for base in ("/us/events","/us/hospitals","/us/contents"):
        first=fingerprints.get(base,set())
        for key,v2,v3,step in []:  # No guessed selectors; only discovered pagination links above.
            a=read_list(with_query(base,key,v2));b=read_list(with_query(base,key,v3))
            second=a[2] if base.endswith("contents") else a[1]
            third=b[2] if base.endswith("contents") else b[1]
            working=bool(first and second and third and len(second-first)>0 and len(third-(first|second))>0)
            print("PAGING_PROBE",base,key,"first",len(first),"second",len(second),"third",len(third),"new2",len(second-first),"new3",len(third-(first|second)),"verified",working,flush=True)
            if not working:continue
            apply(a);apply(b);pagers.append({"base":base,"key":key,"step":step})
            accumulated=first|second|third
            for val in range(v3+step,v3+step*201,step):
                row=read_list(with_query(base,key,val));ids=row[2] if base.endswith("contents") else row[1]
                if not ids or not (ids-accumulated):break
                apply(row);accumulated|=ids
                if val%20==0:print("PAGING_PROGRESS",base,key,val,len(accumulated),flush=True)
                time.sleep(.25)
            break
    print("PAGING_VERIFIED",json.dumps(pagers),flush=True)
    save("pagination-probes.json",{"verified":pagers,"list_errors":list_errors,"metadata":{p:discovered_meta[p] for p in roots[:5] if p in discovered_meta}})
    save("discovered.json",{"ids":sorted(found),"articles":sorted(article),"links":sorted(links),"unvisited_pagination":list(q)})
    print("DISCOVERED",dict(Counter(k for k,i in found)),"articles",len(article),"list_pages",len(visited),flush=True)
    results=[]; attempted=set()
    def detail(item):
        kind,i=item; route="/us/"+kind+"/"+i; row={"kind":kind,"id":i}
        extra=set()
        try:
            before=call("/catalog/"+kind+"/"+i)
            if before.ok:
                v=before.json()
                if str(v.get({"events":"original_event_id","hospitals":"original_hospital_id","doctors":"original_doctor_id"}[kind]))==i and v.get("fetched_at") and (v.get("public_title") or v.get("name") or v.get("display_name")):
                    row.update(sql_verified=True,existing=True,fetched_at=v["fetched_at"])
                    record("sql-readback.jsonl",row)
                    return row,extra
            r=get_source(route);row["source_status"]=r.status_code
            row["cache"]=r.headers.get("x-cache")
            if r.ok and "text/html" in r.headers.get("content-type",""):
                extra,arts,ls,pg,meta=scan(r.text,route)
                row["related"]=len(extra)
                row["source_title"]=meta["title"]
            # Background ingestion runs after streaming completes. Read back actual PostgreSQL record.
            for delay in (.2,.6,1.2,2):
                time.sleep(delay)
                a=call("/catalog/"+kind+"/"+i)
                row["sql_http"]=a.status_code
                if a.ok:
                    v=a.json()
                    row["sql_id"]=v.get({"events":"original_event_id","hospitals":"original_hospital_id","doctors":"original_doctor_id"}[kind])
                    row["sql_title"]=v.get("public_title") or v.get("name") or v.get("display_name")
                    row["fetched_at"]=v.get("fetched_at")
                    row["options"]=len(v.get("options",[]))
                    row["sql_verified"]=str(row["sql_id"])==i and bool(row["sql_title"]) and bool(row["fetched_at"])
                    break
            row["sql_verified"]=row.get("sql_verified",False)
        except Exception as e:row.update(error=str(e)[:240],sql_verified=False)
        record("sql-readback.jsonl",row)
        return row,extra
    # Bounded batches; prioritize clinics so clinician rosters are discovered early.
    order={"hospitals":0,"events":1,"doctors":2}
    while len(attempted)<MAX_DETAIL:
        batch=sorted(found-attempted,key=lambda x:(order[x[0]],int(x[1])))[:min(80,MAX_DETAIL-len(attempted))]
        if not batch:break
        attempted.update(batch)
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            for row,extra in pool.map(detail,batch):
                results.append(row);found.update(extra)
                if len(results)%20==0:print("SQL_PROGRESS",len(results),"verified",sum(x.get("sql_verified",False) for x in results),flush=True)
        save("progress.json",{"attempted":len(attempted),"verified":sum(x.get("sql_verified",False) for x in results),"remaining":len(found-attempted)})
    article_results=[]
    def fetch_article(p):
        try:
            r=get_source(p)
            return {"path":p,"http":r.status_code,"reference_requested":r.ok}
        except Exception as e:return {"path":p,"error":str(e)[:240]}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(fetch_article,sorted(article)):
            article_results.append(row);record("article-references.jsonl",row)
    save("article-references.json",article_results)
    final=status()
    summary={"baseline":baseline["records"],"after":final["records"],"discovered":dict(Counter(k for k,i in found)),"attempted":dict(Counter(k for k,i in attempted)),"sql_verified":dict(Counter(x["kind"] for x in results if x.get("sql_verified"))),"remaining":sorted(found-attempted),"failed":[x for x in results if not x.get("sql_verified")],"article_paths":sorted(article),"verified_pagination":pagers,"list_errors":len(list_errors),"article_reference_requests":len(article_results),"complete":False,"limitations":["Second bounded acquisition batch; pagination only expands when consecutive public pages return new IDs","New SQL reference ingestion stores public factual references, not full copyrighted text; count verification is not proof of full field coverage","Private, authenticated, unlicensed expressive content and no-store HTML excluded"]}
    save("summary.json",summary);print("DB_AFTER",json.dumps(final),flush=True);print("DB_SUMMARY",json.dumps({k:v for k,v in summary.items() if k not in ("remaining","failed","article_paths")}),"remaining",len(summary["remaining"]),"failed",len(summary["failed"]),flush=True)
if __name__=="__main__":main()
