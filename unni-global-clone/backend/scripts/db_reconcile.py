"""Reconcile observed public UNNI IDs with existing PostgreSQL.
Source: second acquisition artifact. Only ordinary public gateway GETs.
Never retry denied or redirected responses; record them as unresolved.
Keep existing SQL rows, verify this visit's write timestamp independently.
"""
import argparse, concurrent.futures as cf, json, os, re, threading, time
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
import requests
from bs4 import BeautifulSoup

API=os.getenv("UNNI_API_URL","http://127.0.0.1:8000").rstrip("/")
ORIGIN="https://unni.app"
KEYS={"events":"original_event_id","hospitals":"original_hospital_id","doctors":"original_doctor_id"}
VALID=re.compile(r"^/us/(events|hospitals|doctors)/([0-9]+)$")
ARTICLE=re.compile(r"^/us/contents/[a-zA-Z0-9-]{8,80}$")
tls=threading.local()
lock=threading.Lock()
def request(path,html=False):
    if not hasattr(tls,"session"):tls.session=requests.Session()
    return tls.session.get(API+path,headers={"Accept":"text/html" if html else "application/json","Accept-Language":"en","X-Accept-Language":"en-US"},timeout=(8,25),allow_redirects=False)
def status():
    r=request("/catalog/status");r.raise_for_status();return r.json()
def dbread(kind,i):
    r=request("/catalog/"+kind+"/"+i)
    if r.status_code!=200:return r.status_code,None
    d=r.json()
    if str(d.get(KEYS[kind]))!=i:return 200,None
    return 200,d
def parse_time(v):
    try:return datetime.fromisoformat(v.replace("Z","+00:00"))
    except (ValueError,TypeError,AttributeError):return None
def discover(html):
    soup=BeautifulSoup(html,"html.parser")
    links=set()
    for a in soup.select("a[href]"):
        u=urlsplit(urljoin(ORIGIN,a["href"]))
        if u.scheme!="https" or u.hostname!="unni.app":continue
        m=VALID.fullmatch(u.path)
        if m:links.add((m[1],m[2]))
    # UNNI clinic SSR exposes public physicians in pageProps.data.doctors.
    # DOM anchors alone miss these records on current page versions.
    tag=soup.select_one("script#__NEXT_DATA__")
    if tag:
        try:
            payload=json.loads(tag.string or tag.get_text())
            doctors=payload.get("props",{}).get("pageProps",{}).get("data",{}).get("doctors",[])
            if isinstance(doctors,list):
                for doctor in doctors:
                    if not isinstance(doctor,dict):continue
                    identifier=str(doctor.get("doctorId") or doctor.get("id") or "")
                    if re.fullmatch(r"\d{1,12}",identifier):links.add(("doctors",identifier))
        except (ValueError,TypeError,AttributeError):
            pass
    return links
def get_detail(item):
    kind,i=item; route="/us/"+kind+"/"+i
    row={"kind":kind,"id":i,"fresh_write":False,"sql_exists":False}
    extra=set()
    try:
        before_code,before=dbread(kind,i)
        row.update(before_http=before_code,before_fetched_at=(before or {}).get("fetched_at"))
        if before:row["sql_exists"]=True
        start=datetime.now(timezone.utc)
        r=request("/gateway/public-web"+route,True)
        row.update(source_http=r.status_code,cache=r.headers.get("x-cache"),bytes=len(r.content))
        if r.status_code==200 and "text/html" in r.headers.get("content-type",""):
            extra=discover(r.text)
            row["related_count"]=len(extra)
            # Stream completion precedes metadata ingestion. Wait only for normal 200s.
            for delay in (.3,.6,1.2,2.4):
                time.sleep(delay)
                code,after=dbread(kind,i)
                row.update(sql_http=code,sql_exists=bool(after),
                           fetched_at=(after or {}).get("fetched_at"),
                           title=(after or {}).get("public_title") or (after or {}).get("name") or (after or {}).get("display_name"),
                           options=len((after or {}).get("options",[])))
                stamp=parse_time(row["fetched_at"])
                prev=parse_time(row["before_fetched_at"])
                row["fresh_write"]=bool(after and stamp and stamp>=start and (prev is None or stamp>prev))
                if row["fresh_write"]:break
        else:
            row["sql_http"]=before_code
            row["reason"]="source_not_public_success"
            # No alternate access method, no following a redirect, no immediate retry.
        if not row["fresh_write"] and not row.get("reason"):row["reason"]="no_new_sql_timestamp"
    except Exception as e:row["error"]=str(e)[:180]
    return row,extra
def save(out,name,value):
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")
def append(out,name,value):
    with lock:
        with (out/name).open("a",encoding="utf-8") as f:f.write(json.dumps(value,ensure_ascii=False)+"\n")
def main():
    p=argparse.ArgumentParser();p.add_argument("--previous",required=True);p.add_argument("--out",required=True);p.add_argument("--canary",action="store_true");p.add_argument("--max",type=int,default=1800)
    a=p.parse_args();src=Path(a.previous);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    old=json.loads((src/"summary.json").read_text())
    prior=[json.loads(l) for l in (src/"sql-readback.jsonl").read_text().splitlines() if l.strip()]
    failed=[(x["kind"],str(x["id"])) for x in old["failed"]]
    # Existing-but-stale records also need normal source verification.
    stale=[(x["kind"],str(x["id"])) for x in prior if x.get("sql_verified") and x.get("source_status")!=200]
    known=set((x["kind"],str(x["id"])) for x in prior)
    failed.sort(key=lambda x:(0 if x[0]=="events" else 1,int(x[1])))
    stale.sort(key=lambda x:(0 if x[0]=="events" else 1,int(x[1])))
    targets=list(dict.fromkeys(failed+stale))
    if a.canary:
        targets=[x for x in failed if x[0]=="events"][:8]+[x for x in failed if x[0]=="hospitals"][:2]
    q=deque(targets);queued=set(targets);done=set();rows=[];baseline=status()
    save(out,"baseline.json",baseline);print("DB_BASELINE",json.dumps(baseline),flush=True)
    print("RETRY_TARGETS",json.dumps({"failed":dict(Counter(k for k,i in failed)),"stale":dict(Counter(k for k,i in stale)),"selected":dict(Counter(k for k,i in targets))}),flush=True)
    stopped=None;denied_run=0
    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        while q and len(done)<a.max:
            batch=[]
            while q and len(batch)<10 and len(done)+len(batch)<a.max:
                t=q.popleft()
                if t not in done:batch.append(t);done.add(t)
            for row,extra in pool.map(get_detail,batch):
                rows.append(row);append(out,"sql-retry.jsonl",row)
                if row.get("source_http") in (401,403,429):denied_run+=1
                else:denied_run=0
                if not a.canary:
                    for t in sorted(extra):
                        if t not in known and t not in queued:
                            queued.add(t);q.append(t)
            print("RETRY_PROGRESS",json.dumps({"attempted":len(rows),"fresh":sum(r["fresh_write"] for r in rows),"sql_exists":sum(r["sql_exists"] for r in rows),"pending":len(q),"source_statuses":dict(Counter(str(r.get("source_http","error")) for r in rows))}),flush=True)
            save(out,"progress.json",{"attempted":len(rows),"fresh":sum(r["fresh_write"] for r in rows),"pending":len(q)})
            if denied_run>=4 or any(r.get("source_http")==429 for r in rows[-len(batch):]):
                stopped="source_denial_or_rate_limit";break
            time.sleep(.6)
    # Public article references, not original long text. No reattempt of denied responses.
    article_rows=[]
    if not a.canary and not stopped:
        for route in old.get("article_paths",[]):
            if not ARTICLE.fullmatch(route):continue
            try:
                r=request("/gateway/public-web"+route,True)
                article_rows.append({"path":route,"http":r.status_code})
                if r.status_code in (401,403,429):break
            except Exception as e:article_rows.append({"path":route,"error":str(e)[:180]})
            time.sleep(.3)
    final=status()
    result={"before":baseline["records"],"after":final["records"],"attempted":dict(Counter(r["kind"] for r in rows)),"fresh_verified":dict(Counter(r["kind"] for r in rows if r["fresh_write"])),"sql_exists":dict(Counter(r["kind"] for r in rows if r["sql_exists"])),"source_statuses":dict(Counter(str(r.get("source_http","error")) for r in rows)),"not_saved":[r for r in rows if not r["sql_exists"]],"not_refreshed":[r for r in rows if not r["fresh_write"]],"remaining":list(q),"article_reference_requests":article_rows,"stopped":stopped,"full_catalog_imported":False}
    save(out,"summary.json",result)
    print("DB_AFTER",json.dumps(final),flush=True)
    print("RETRY_SUMMARY",json.dumps({k:v for k,v in result.items() if k not in ("not_saved","not_refreshed","remaining","article_reference_requests")}),"not_saved",len(result["not_saved"]),"not_refreshed",len(result["not_refreshed"]),"remaining",len(q),flush=True)
    if a.canary and not any(r["fresh_write"] for r in rows):raise SystemExit("No verified new writes in canary; bulk blocked")
    if stopped:raise SystemExit(stopped)
if __name__=="__main__":main()
