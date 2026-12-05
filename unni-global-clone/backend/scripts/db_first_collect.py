"""DB-first public factual catalog acquisition via existing UNNI ingestion API.
No login, private records, raw no-store HTML retention, or deployment changes.
Every discovered numeric ID has a SQL readback result; HTTP success is not proof of storage.
"""
import concurrent.futures as cf
import json, os, re, time, threading
from collections import Counter, deque
from pathlib import Path
from urllib.parse import urlsplit, urljoin, parse_qs, urlencode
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
    return call("/gateway/public-web"+path,html=True)
def main():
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
    q=deque(["/us","/us/events","/us/hospitals","/us/contents","/us/district-filter?returnToHome=true"]+["/us/events?"+urlencode({"q":n,"categoryId":i}) for n,i in cat.items()])
    visited=set()
    while q and len(visited)<100:
        p=q.popleft()
        if p in visited:continue
        visited.add(p)
        try:
            r=get_source(p)
            row={"route":p,"status":r.status_code,"bytes":len(r.content)}
            if r.ok and "text/html" in r.headers.get("content-type",""):
                ids,arts,ls,pg,meta=scan(r.text,p);found.update(ids);article.update(arts);links.update(ls)
                row.update(meta,ids=len(ids),articles=len(arts))
                q.extend(x for x in sorted(pg) if x not in visited)
            record("list-discovery.jsonl",row)
            print("LIST",p,r.status_code,row.get("ids",0),flush=True)
        except Exception as e:record("list-discovery.jsonl",{"route":p,"error":str(e)[:240]})
        time.sleep(.35)
    save("discovered.json",{"ids":sorted(found),"articles":sorted(article),"links":sorted(links),"unvisited_pagination":list(q)})
    print("DISCOVERED",dict(Counter(k for k,i in found)),"articles",len(article),"list_pages",len(visited),flush=True)
    results=[]; attempted=set()
    def detail(item):
        kind,i=item; route="/us/"+kind+"/"+i; row={"kind":kind,"id":i}
        extra=set()
        try:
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
                    row["sql_verified"]=str(row["sql_id"])==i and bool(row["sql_title"])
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
    final=status()
    summary={"baseline":baseline["records"],"after":final["records"],"discovered":dict(Counter(k for k,i in found)),"attempted":dict(Counter(k for k,i in attempted)),"sql_verified":dict(Counter(x["kind"] for x in results if x.get("sql_verified"))),"remaining":sorted(found-attempted),"failed":[x for x in results if not x.get("sql_verified")],"article_paths":sorted(article),"complete":False,"limitations":["First bounded acquisition batch; list pagination only follows observed public links","Existing gateway writes factual event, hospital, doctor records only; article content, media URL linkage and complete category relationships still require additional SQL ingestion","Private, authenticated, unlicensed expressive content and no-store HTML excluded"]}
    save("summary.json",summary);print("DB_AFTER",json.dumps(final),flush=True);print("DB_SUMMARY",json.dumps({k:v for k,v in summary.items() if k not in ("remaining","failed","article_paths")}),"remaining",len(summary["remaining"]),"failed",len(summary["failed"]),flush=True)
if __name__=="__main__":main()
