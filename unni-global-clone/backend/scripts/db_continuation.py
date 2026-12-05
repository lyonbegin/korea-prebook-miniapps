"""Continue acquisition using proven public UI filters and inspect actual SSR schema.
Persist evidence; never fabricate IDs or bypass denied requests. No raw source bodies.
"""
import argparse,json,re,time
from pathlib import Path
from collections import Counter,deque
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,urlencode,parse_qsl
from bs4 import BeautifulSoup
from db_reconcile import request,status,get_detail,save,append,VALID,ARTICLE
from db_fourth_collect import inspect

def readlines(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
def audit(route):
    row={"route":route}
    try:
        r=request("/gateway/public-web"+route,True)
        row.update(http=r.status_code,bytes=len(r.content))
        if r.status_code!=200:return row
        soup=BeautifulSoup(r.content,"html.parser")
        row.update(title=soup.title.get_text(" ",strip=True)[:180] if soup.title else "",main=bool(soup.find("main")),h1=bool(soup.find("h1")),doctor_links=len(soup.select('a[href*="/us/doctors/"]')))
        tag=soup.select_one("script#__NEXT_DATA__")
        if not tag:return row
        obj=json.loads(tag.string or tag.get_text());pp=obj.get("props",{}).get("pageProps",{})
        row["pageprops_keys"]=sorted(pp)
        data=pp.get("data",{})
        if isinstance(data,dict):row["data_keys"]=sorted(data)
        structures=[]
        def walk(v,path="",depth=0):
            if depth>9 or len(structures)>=100:return
            if re.search(r"user|patient|review|auth|token|session|account|member|cookie|profile|login",path,re.I):return
            if isinstance(v,dict):
                for k,x in v.items():
                    p=path+"."+str(k)
                    if re.search(r"user|patient|review|auth|token|session|account|member|cookie|login",k,re.I):continue
                    if re.search(r"doctor|physician|pagination|pageparam|querykey|recordsTotal|nextCursor|initialPages|serviceOffers|hospitalDetail",k,re.I):
                        item={"path":p,"type":type(x).__name__}
                        if isinstance(x,list):
                            item["length"]=len(x)
                            if x and isinstance(x[0],dict):item["first_keys"]=sorted(x[0])
                        elif isinstance(x,dict):item["keys"]=sorted(x)
                        elif isinstance(x,(bool,int,type(None))):item["value"]=x
                        structures.append(item)
                    if isinstance(x,(list,dict)):walk(x,p,depth+1)
            elif isinstance(v,list) and v:walk(v[0],path+"[]",depth+1)
        walk(pp)
        row["structures"]=structures
        # Only the actual public list pagination keys and numeric values are retained.
        for k,v in (("event_pagination",data.get("serviceOfferPagination",{}) if isinstance(data,dict) else {}),("article_pagination",pp.get("initialPagination",{}))):
            if isinstance(v,dict):row[k]={str(x):y for x,y in v.items() if isinstance(y,(int,bool,type(None)))}
        queries=pp.get("dehydratedState",{}).get("queries",[])
        row["query_shapes"]=[]
        for q in queries[:12]:
            if not isinstance(q,dict):continue
            pages=q.get("state",{}).get("data",{})
            if not isinstance(pages,dict):continue
            pl=pages.get("pages",[])
            entry={"state_keys":sorted(pages),"page_count":len(pl) if isinstance(pl,list) else None}
            if isinstance(pl,list) and pl and isinstance(pl[0],dict):
                entry["first_page_keys"]=sorted(pl[0])
                entry["first_page_numeric"]={k:v for k,v in pl[0].items() if isinstance(v,(int,bool,type(None)))}
            row["query_shapes"].append(entry)
    except Exception as e:row["error"]=str(e)[:180]
    return row

def main():
    p=argparse.ArgumentParser()
    for k in ("prior","retry","last","out"):p.add_argument("--"+k,required=True)
    a=p.parse_args();prior=Path(a.prior);retry=Path(a.retry);last=Path(a.last);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    old=readlines(prior/"sql-readback.jsonl");rr=readlines(retry/"sql-retry.jsonl");lr=readlines(last/"sql-new.jsonl")
    known={(x["kind"],str(x["id"])) for x in old if x.get("sql_verified")}
    known.update((x["kind"],str(x["id"])) for x in rr+lr if x.get("sql_exists"))
    base=status();save(out,"baseline.json",base);print("DB_BASELINE",json.dumps(base),flush=True)
    lists=readlines(prior/"list-discovery.jsonl");last_lists=readlines(last/"source-inspection.jsonl")
    paths_seen={x["route"] for x in last_lists}
    # Actual roots and clinics already observed in source. Article references are rechecked
    # for structural failure, not copied or republished.
    observed=json.loads((last/"discovered.json").read_text())
    clinics=sorted([x[1] for x in observed["all"] if x[0]=="hospitals"],key=int)
    articles=sorted(set(observed["articles"])|set(json.loads((prior/"summary.json").read_text()).get("article_paths",[])))
    audit_routes=["/us/events","/us/hospitals","/us/contents"]+["/us/hospitals/"+i for i in clinics[:12]]+[x for x in articles if ARTICLE.fullmatch(x)][:35]
    audits=[];blocked=None
    for route in audit_routes:
        row=audit(route);audits.append(row);append(out,"public-schema.jsonl",row)
        print("SOURCE_SCHEMA",json.dumps(row,ensure_ascii=False),flush=True)
        if row.get("http") in (401,403,429):blocked="source_denial_"+str(row["http"]);break
        time.sleep(.4)
    # Only original UI sorts, and prior saturated category pages. Fourth pass already
    # checked primary categories; do not repeat exact URL query combinations.
    sorts=["LATEST_STARTS_AT","LOWEST_DISCOUNTED_COST","HIGHEST_DISCOUNT_RATE","HIGHEST_DISCOUNTED_COST","HIGHEST_RATING_COUNT","EARLIEST_ENDS_AT","HIGHEST_POPULARITY","HIGHEST_RATING_AMOUNT"]
    def normalized(path):
        u=urlsplit(path);return u.path+"?"+urlencode(sorted(parse_qsl(u.query)))
    seen={normalized(s) for s in paths_seen}
    routes=[]
    for row in lists:
        u=urlsplit(row["route"]);pairs=parse_qsl(u.query)
        if u.path!="/us/events" or not any(k=="categoryId" for k,v in pairs) or row.get("ids",0)<20:continue
        for s in sorts:
            route=u.path+"?"+urlencode([(k,v) for k,v in pairs if k!="s"]+[("s",s)])
            key=normalized(route)
            if key not in seen:seen.add(key);routes.append(route)
    q=deque(routes);found=set();results=[];attempted=set();todo=deque();queued=set();processed_routes=[]
    print("CONTINUATION_PLAN",json.dumps({"unvisited_public_filters":len(routes),"verified_known_ids":len(known),"audit_routes":len(audits)}),flush=True)
    # Interleave new discovery and SQL writes, rather than finish a list phase and wait.
    with ThreadPoolExecutor(max_workers=2) as pool:
        while (q or todo) and not blocked:
            batch=[q.popleft() for _ in range(min(12,len(q)))]
            for row,ids,arts,nxt in pool.map(inspect,batch):
                append(out,"discovery.jsonl",row);processed_routes.append(row)
                found.update(ids)
                for t in sorted(ids-known):
                    if t not in queued:queued.add(t);todo.append(t)
                for n in sorted(nxt):
                    key=normalized(n)
                    if key not in seen:seen.add(key);q.append(n)
                if row.get("http") in (401,403,429):blocked="source_denial_"+str(row["http"])
            if blocked:break
            work=[todo.popleft() for _ in range(min(18,len(todo)))]
            for row,extra in pool.map(get_detail,work):
                attempted.add((row["kind"],row["id"]));results.append(row);append(out,"sql-new.jsonl",row)
                if row.get("sql_exists"):known.add((row["kind"],row["id"]))
                for t in sorted(extra-known):
                    if t not in queued:queued.add(t);todo.append(t)
                if row.get("source_http") in (401,403,429):blocked="source_denial_"+str(row["source_http"])
            save(out,"checkpoint.json",{"remaining_routes":list(q),"remaining_ids":list(todo),"blocked":blocked,"attempted":len(results)})
            print("CONTINUATION_PROGRESS",json.dumps({"routes_done":len(processed_routes),"routes_left":len(q),"new_writes":sum(r["fresh_write"] for r in results),"ids_left":len(todo),"blocked":blocked}),flush=True)
            time.sleep(.5)
    final=status();summary={"before":base["records"],"after":final["records"],"audited":len(audits),"routes":len(processed_routes),"attempted":dict(Counter(r["kind"] for r in results)),"fresh_verified":dict(Counter(r["kind"] for r in results if r["fresh_write"])),"not_saved":[r for r in results if not r["sql_exists"]],"remaining_routes":list(q),"remaining_ids":list(todo),"blocked":blocked,"full_catalog_imported":False}
    save(out,"summary.json",summary)
    print("DB_AFTER",json.dumps(final),flush=True)
    print("CONTINUATION_SUMMARY",json.dumps({k:v for k,v in summary.items() if k not in ("not_saved","remaining_routes","remaining_ids")}),"not_saved",len(summary["not_saved"]),"remaining_routes",len(q),"remaining_ids",len(todo),flush=True)
    if blocked:raise SystemExit(blocked)
if __name__=="__main__":main()
