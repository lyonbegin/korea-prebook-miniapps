"""Fourth pass: inspect public SSR pagination and collect previously unseen public IDs.
No invented entity IDs, private APIs, redirects or access-denial bypass.
Use existing documented UI category, region and sort selectors; verify actual returned IDs.
"""
import argparse,json,re,time,sys
from pathlib import Path
from collections import Counter,deque
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,urljoin,urlencode,parse_qsl
from bs4 import BeautifulSoup
from db_reconcile import request,status,get_detail,save,append,VALID,ARTICLE,ORIGIN

def inspect(path):
    row={"route":path}; ids=set(); articles=set(); nxt=set(); doctor_cards=0
    try:
        r=request("/gateway/public-web"+path,True);row.update(http=r.status_code,bytes=len(r.content))
        if r.status_code!=200 or "text/html" not in r.headers.get("content-type",""):return row,ids,articles,nxt
        soup=BeautifulSoup(r.content,"html.parser")
        row["title"]=soup.title.get_text(" ",strip=True)[:180] if soup.title else ""
        for a in soup.select("a[href],link[rel=next][href]"):
            u=urlsplit(urljoin(ORIGIN,a["href"]))
            if u.scheme!="https" or u.hostname!="unni.app":continue
            m=VALID.fullmatch(u.path)
            if m:ids.add((m[1],m[2]))
            if ARTICLE.fullmatch(u.path):articles.add(u.path)
            if u.path==urlsplit(path).path and "next" in (a.get("rel") or []):
                nxt.add(u.path+("?" + u.query if u.query else ""))
        row["doctor_cards"]=len(soup.select('a[data-testid="doctor-profile"]'))
        row["doctor_links"]=sum(k=="doctors" for k,i in ids)
        row["pagination_controls"]=[{"tag":a.name,"label":(a.get("aria-label") or a.get_text(" ",strip=True))[:90]} for a in soup.select("button,a") if re.search(r"load more|show more|next page|pagination",a.get("aria-label") or a.get_text(" ",strip=True),re.I)][:12]
        # Only public structural pagination field names and numeric/boolean counts, never raw payloads.
        tag=soup.select_one("script#__NEXT_DATA__")
        fields=[]
        if tag:
            try:
                def walk(x,path="",depth=0):
                    if depth>11 or len(fields)>100:return
                    if isinstance(x,dict):
                        for k,v in x.items():
                            p=path+"."+str(k)
                            if re.search(r"cursor|page|offset|hasnext|totalcount|totalpages|pageinfo|pagination",k,re.I):
                                if isinstance(v,(int,bool,type(None))):fields.append({"field":p,"value":v})
                                elif isinstance(v,str):fields.append({"field":p,"type":"string"})
                            if isinstance(v,(dict,list)):walk(v,p,depth+1)
                    elif isinstance(x,list) and x:walk(x[0],path+"[]",depth+1)
                walk(json.loads(tag.string or tag.get_text()))
            except Exception:pass
        row.update(ids=dict(Counter(k for k,i in ids)),articles=len(articles),next_links=sorted(nxt),pagination_fields=fields[:100])
    except Exception as e:row["error"]=str(e)[:180]
    return row,ids,articles,nxt

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",required=True);p.add_argument("--retry",required=True);p.add_argument("--seed",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    prior=[json.loads(l) for l in (Path(a.prior)/"sql-readback.jsonl").read_text().splitlines() if l.strip()]
    retry=[json.loads(l) for l in (Path(a.retry)/"sql-retry.jsonl").read_text().splitlines() if l.strip()]
    known={(r["kind"],str(r["id"])) for r in prior if r.get("sql_verified")}
    known.update((r["kind"],str(r["id"])) for r in retry if r.get("sql_exists"))
    seed=json.loads(Path(a.seed).read_text())
    cities=seed.get("district",{}).get("districtGroups",{}).get("regions",[])
    categories={"Lifting":419,"Skin":411,"Botox":415,"Filler":416,"Rhinoplasty":412,"Eye":413,"Face Contour":414,"Breast":421,"Body":422,"Hair":418,"Hair Removal":537,"K-Med":417,"Dental":420,"Others":423}
    sorts=["LATEST_STARTS_AT","LOWEST_DISCOUNTED_COST","HIGHEST_DISCOUNT_RATE","HIGHEST_DISCOUNTED_COST","HIGHEST_RATING_COUNT","EARLIEST_ENDS_AT","HIGHEST_POPULARITY","HIGHEST_RATING_AMOUNT"]
    # First measure roots and actual public control variants. No arbitrary ID enumeration.
    roots=["/us/events","/us/hospitals","/us/contents","/us/district-filter?returnToHome=true","/us/hospitals/250"]
    roots += ["/us/events?"+urlencode({"s":s}) for s in sorts]
    roots += ["/us/events?"+urlencode({"q":name,"categoryId":i,"district":x["code"]}) for x in cities if x.get("code") for name,i in categories.items()]
    roots += ["/us/events?"+urlencode({"q":name,"categoryId":i,"s":s}) for name,i in categories.items() for s in sorts]
    # Use only existing observed source sort values; stop immediately on an explicit denial/rate limit.
    q=deque(dict.fromkeys(roots));visited=set();found=set();articles=set();rows=[];blocked=None
    baseline=status();save(out,"baseline.json",baseline);print("DB_BASELINE",json.dumps(baseline),flush=True)
    print("FILTER_PLAN",len(q),"known_sql_ids",len(known),flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        while q and len(visited)<500:
            batch=[]
            while q and len(batch)<8:
                path=q.popleft()
                if path not in visited:visited.add(path);batch.append(path)
            for row,ids,arts,nxt in pool.map(inspect,batch):
                rows.append(row);append(out,"source-inspection.jsonl",row)
                found.update(ids);articles.update(arts)
                for link in sorted(nxt):
                    if link not in visited:q.append(link)
                if row.get("http") in (401,403,429):blocked=f"source_denial_{row['http']}"
            print("DISCOVERY_PROGRESS",json.dumps({"routes":len(rows),"ids":dict(Counter(k for k,i in found)),"new":dict(Counter(k for k,i in found-known)),"doctor_links":sum(r.get("doctor_links",0) for r in rows)}),flush=True)
            if blocked:break
            time.sleep(.5)
    save(out,"discovered.json",{"all":sorted(found),"new":sorted(found-known),"articles":sorted(articles),"blocked":blocked})
    print("DISCOVERY_RESULT",json.dumps({"routes":len(rows),"new":dict(Counter(k for k,i in found-known)),"statuses":dict(Counter(str(r.get("http")) for r in rows)),"explicit_next":sum(len(r.get("next_links",[])) for r in rows),"blocked":blocked}),flush=True)
    # Store only new or previously missing IDs; verify new SQL write timestamps.
    remaining=deque(sorted(found-known,key=lambda x:(0 if x[0]=="doctors" else 1 if x[0]=="hospitals" else 2,int(x[1]))))
    queued=set(remaining);done=set();results=[]
    if not blocked:
        with ThreadPoolExecutor(max_workers=2) as pool:
            while remaining and len(done)<1300:
                batch=[]
                while remaining and len(batch)<8 and len(done)+len(batch)<1300:
                    t=remaining.popleft()
                    if t not in done:batch.append(t);done.add(t)
                for row,extra in pool.map(get_detail,batch):
                    results.append(row);append(out,"sql-new.jsonl",row)
                    for t in sorted(extra):
                        if t not in known and t not in queued:queued.add(t);remaining.append(t)
                    if row.get("source_http") in (401,403,429):blocked=f"source_denial_{row['source_http']}"
                print("SQL_PROGRESS",json.dumps({"attempted":len(results),"fresh":sum(r["fresh_write"] for r in results),"remaining":len(remaining)}),flush=True)
                if blocked:break
                time.sleep(.5)
    final=status()
    summary={"before":baseline["records"],"after":final["records"],"routes":len(rows),"discovered":dict(Counter(k for k,i in found)),"new_discovered":dict(Counter(k for k,i in found-known)),"attempted":dict(Counter(r["kind"] for r in results)),"fresh_verified":dict(Counter(r["kind"] for r in results if r["fresh_write"])),"not_saved":[r for r in results if not r["sql_exists"]],"remaining":list(remaining),"blocked":blocked,"full_catalog_imported":False,"limitations":["Source total and complete pagination not yet verified; only observed public IDs collected","No private patient information or restricted individual reviews"]}
    save(out,"summary.json",summary)
    print("DB_AFTER",json.dumps(final),flush=True);print("FOURTH_SUMMARY",json.dumps({k:v for k,v in summary.items() if k not in ("not_saved","remaining")}),"not_saved",len(summary["not_saved"]),"remaining",len(remaining),flush=True)
    if blocked:raise SystemExit(blocked)
if __name__=="__main__":main()
