"""Use pagination fields observed in original public SSR to collect all available pages.
Never guess opaque APIs, enumerate IDs, bypass 403/429 or copy article bodies.
"""
import argparse,json,re,time
from pathlib import Path
from collections import Counter,deque
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode,urlsplit,parse_qsl
from bs4 import BeautifulSoup
from db_reconcile import request,status,get_detail,save,append,VALID,ARTICLE
ORIGIN="https://unni.app"
def readlines(p):return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
def page(route,kind):
    row={"route":route,"kind":kind};ids=set();articles=set();info={}
    r=request("/gateway/public-web"+route,True);row.update(http=r.status_code,bytes=len(r.content))
    if r.status_code!=200 or "text/html" not in r.headers.get("content-type",""):return row,ids,articles
    soup=BeautifulSoup(r.content,"html.parser")
    for a in soup.select('a[href]'):
        from urllib.parse import urljoin
        u=urlsplit(urljoin(ORIGIN,a["href"]))
        if u.scheme!="https" or u.hostname!="unni.app":continue
        m=VALID.fullmatch(u.path)
        if m and m[1]==kind:ids.add((m[1],m[2]))
        if ARTICLE.fullmatch(u.path):articles.add(u.path)
    tag=soup.select_one("script#__NEXT_DATA__")
    if tag:
        try:
            pp=json.loads(tag.string or tag.get_text()).get("props",{}).get("pageProps",{})
            if kind=="events":
                data=pp.get("data",{});pg=data.get("serviceOfferPagination",{})
                info={k:pg.get(k) for k in ("start","length","recordsTotal","recordsFiltered") if k in pg}
                for item in data.get("serviceOffers",[]):
                    x=item.get("serviceOffer",item) if isinstance(item,dict) else {}
                    i=x.get("id") or x.get("serviceOfferId") or x.get("originalEventId")
                    if i is not None:ids.add(("events",str(i)))
            elif kind=="contents":
                pg=pp.get("initialPagination",{})
                info={k:pg.get(k) for k in ("offset","limit","total","hasMore") if k in pg}
                for item in pp.get("initialPages",[]):
                    if isinstance(item,dict) and item.get("id"):
                        article_id=str(item["id"])
                        articles.add("/us/contents/"+article_id)
                        ids.add(("contents",article_id))
            elif kind=="hospitals":
                info["hospitalSearchParams"]=pp.get("hospitalSearchParams",{})
                queries=pp.get("dehydratedState",{}).get("queries",[])
                info["queries"]=[]
                for q in queries[:10]:
                    data=q.get("state",{}).get("data",{}) if isinstance(q,dict) else {}
                    pages=data.get("pages",[]) if isinstance(data,dict) else []
                    item={"queryKey":q.get("queryKey") if isinstance(q,dict) else None,"pageParams":data.get("pageParams",[]) if isinstance(data,dict) else [],"pageCount":len(pages) if isinstance(pages,list) else None}
                    if pages and isinstance(pages[0],dict):
                        first=pages[0];item["pageMeta"]={k:first.get(k) for k in ("start","length","size","recordsTotal","recordsFiltered","succeeded") if k in first}
                        arr=first.get("data")
                        if isinstance(arr,list):
                            item["firstPageCount"]=len(arr)
                            for x in arr:
                                if isinstance(x,dict):
                                    i=x.get("hospitalId") or x.get("id")
                                    if i is not None:ids.add(("hospitals",str(i)))
                    info["queries"].append(item)
        except Exception as e:row["parse_error"]=str(e)[:160]
    row["ids"]=len(ids);row["articles"]=len(articles);row["pagination"]=info
    return row,ids,articles
def pagination_confirmed(kind,key,value,meta,ids,base_ids,status_code=200):
    """Require a distinct returned ID set and the source's own offset to advance."""
    if status_code!=200 or not ids or not (ids-base_ids):
        return False
    if kind=="events":
        return key=="start" and meta.get("start")==value
    if kind=="contents":
        return key=="offset" and meta.get("offset")==value
    if kind=="hospitals":
        queries=meta.get("queries",[])
        if not queries:return False
        q=queries[0]
        return key=="start" and (value in q.get("pageParams",[]) or q.get("pageMeta",{}).get("start")==value)
    return False

def norm(s):
    u=urlsplit(s);return u.path+"?"+urlencode(sorted(parse_qsl(u.query)))
def main():
    p=argparse.ArgumentParser()
    for k in ("prior","retry","fourth","continuation","out"):p.add_argument("--"+k,required=True)
    a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    prior=Path(a.prior);retry=Path(a.retry);fourth=Path(a.fourth);cont=Path(a.continuation)
    known=set()
    for file,key in [(prior/"sql-readback.jsonl","sql_verified"),(retry/"sql-retry.jsonl","sql_exists"),(fourth/"sql-new.jsonl","sql_exists"),(cont/"sql-new.jsonl","sql_exists")]:
        for x in readlines(file):
            if x.get(key):known.add((x["kind"],str(x["id"])))
    # Known hospital IDs are reused only to enrich their public roster.
    for f in [fourth/"discovered.json",cont/"discovered.json"]:
        if f.exists():
            for k,i in json.loads(f.read_text()).get("all",[]):known.add((k,str(i)))
    base=status();save(out,"baseline.json",base);print("DB_BASELINE",json.dumps(base),flush=True)
    routes={
      "events":["/us/events"],
      "hospitals":["/us/hospitals"],
      "contents":["/us/contents"]
    }
    page_size={"events":20,"hospitals":20,"contents":20}
    all_ids={k:set() for k in routes};article_paths=set();summary_pages={}
    blocked=None
    # Baseline pages and SSR pagination metadata.
    for kind,rs in routes.items():
        row,ids,arts=page(rs[0],kind);append(out,"pagination.jsonl",row);all_ids[kind] |= ids;article_paths|=arts
        print("PAGINATION_BASE",json.dumps(row,ensure_ascii=False),flush=True)
        if row.get("http") in (401,403,429):blocked=f"source_denial_{row['http']}";break
        summary_pages[kind]=row.get("pagination",{})
    # Verify actual URL parameters against changed SSR IDs and offset/page metadata.
    # List URL query parameters are not the client's infinite-query pageParam.
    # The hospital list uses GET /api/solar/search/hospitals; contents use the
    # public Notion pages API. Those are handled by dedicated, evidence-based
    # collectors. Only keep one SSR start probe for events, and require its
    # actual pageProps start value to change before continuing.
    probes={"events":[("start",20)],"hospitals":[],"contents":[]}
    working={}
    for kind in routes:
        basepath=routes[kind][0];base_ids=set(all_ids[kind])
        for key,value in probes[kind]:
            route=basepath+"?"+urlencode({key:value})
            row,ids,arts=page(route,kind);append(out,"pagination.jsonl",row);article_paths|=arts
            delta=ids-base_ids
            meta=row.get("pagination",{})
            confirmed=pagination_confirmed(kind,key,value,meta,ids,base_ids,row.get("http"))
            print("PAGINATION_PROBE",json.dumps({"kind":kind,"key":key,"value":value,"http":row.get("http"),"base_ids":len(base_ids),"new_ids":len(delta),"meta":meta,"confirmed":confirmed},ensure_ascii=False),flush=True)
            if confirmed:
                working[kind]=(key,value,route,ids)
                all_ids[kind] |= ids
                break
            if row.get("http") in (401,403,429):blocked=f"source_denial_{row['http']}";break
        if blocked:break
    # Continue only selectors that were proven by different returned IDs and SSR offset.
    for kind,(key,value,route,ids) in list(working.items()):
        if blocked:break
        total=summary_pages.get(kind,{}).get("recordsTotal") or summary_pages.get(kind,{}).get("total")
        limit=summary_pages.get(kind,{}).get("limit") or 20
        offset=value
        if key=="page":continue
        while total and offset<int(total) and offset<100000:
            offset+=int(limit)
            route=routes[kind][0]+"?"+urlencode({key:offset})
            row,newids,arts=page(route,kind);append(out,"pagination.jsonl",row);article_paths|=arts
            delta=newids-all_ids[kind]
            print("PAGINATION_PROGRESS",json.dumps({"kind":kind,"offset":offset,"total":total,"ids":len(newids),"new":len(delta),"http":row.get("http")}),flush=True)
            if row.get("http") in (401,403,429):blocked=f"source_denial_{row['http']}";break
            if row.get("http")!=200 or not delta:break
            all_ids[kind] |= newids
            if kind=="contents":
                pg=row.get("pagination",{})
                if pg.get("hasMore") is False:break
            time.sleep(.25)
    # All visible IDs from every verified page plus previously observed known IDs.
    discovered={(k,i) for k,vals in all_ids.items() for i in vals}
    new=sorted((x for x in discovered-known if x[0] in ("events","hospitals")),key=lambda x:(0 if x[0]=="hospitals" else 1,int(x[1])))
    save(out,"discovered.json",{"ids":sorted(discovered),"new":new,"articles":sorted(article_paths),"verified_pagination":{k:v[0] for k,v in working.items()},"totals":summary_pages})
    print("DISCOVERY_TOTAL",json.dumps({"ids":dict((k,len(v)) for k,v in all_ids.items()),"new":dict(Counter(k for k,i in new)),"articles":len(article_paths),"pagination":{k:v[0] for k,v in working.items()},"blocked":blocked}),flush=True)
    # Write new hospital/event details and then enrich every observed clinic roster.
    results=[];targets=deque(new);queued=set(new);processed=set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        while targets and not blocked:
            batch=[targets.popleft() for _ in range(min(12,len(targets)))]
            batch=[x for x in batch if x not in processed]
            processed.update(batch)
            for row,extra in pool.map(get_detail,batch):
                results.append(row);append(out,"sql-new.jsonl",row)
                if not row.get("sql_exists"):continue
                for t in sorted(extra):
                    if t not in queued and t not in known:queued.add(t);targets.append(t)
                if row.get("source_http") in (401,403,429):blocked=f"source_denial_{row['source_http']}"
            print("SQL_PROGRESS",json.dumps({"attempted":len(results),"fresh":sum(x["fresh_write"] for x in results),"pending":len(targets),"blocked":blocked}),flush=True)
            time.sleep(.3)
    # Save article metadata references only (title/canonical URL/image references); no article body.
    article_results=[]
    if not blocked:
        for route in sorted(article_paths):
            if not ARTICLE.fullmatch(route):continue
            try:
                r=request("/gateway/public-web"+route,True)
                article_results.append({"route":route,"http":r.status_code})
                if r.status_code in (401,403,429):blocked=f"source_denial_{r.status_code}";break
            except Exception as e:article_results.append({"route":route,"error":str(e)[:120]})
            time.sleep(.25)
    # Re-fetch all previously known hospital detail pages to populate the public SSR doctor roster.
    hospitals=sorted({i for k,i in known|discovered if k=="hospitals"},key=int)
    roster=[]
    if not blocked:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for start in range(0,len(hospitals),12):
                batch=hospitals[start:start+12]
                def fetch_hospital(i):
                    try:
                        r=request("/gateway/public-web/us/hospitals/"+i,True)
                        if r.status_code in (401,403,429):return {"id":i,"http":r.status_code}
                        if r.status_code!=200:return {"id":i,"http":r.status_code}
                        return {"id":i,"http":200,"bytes":len(r.content)}
                    except Exception as e:return {"id":i,"error":str(e)[:120]}
                roster.extend(pool.map(fetch_hospital,batch))
                if any(x.get("http") in (401,403,429) for x in roster[-len(batch):]):
                    blocked="source_denial";break
                print("ROSTER_PROGRESS",json.dumps({"hospitals_done":len(roster),"total":len(hospitals),"ok":sum(x.get("http")==200 for x in roster)}),flush=True)
                time.sleep(.3)
    final=status()
    result={"before":base["records"],"after":final["records"],"verified_pagination":{k:v[0] for k,v in working.items()},"discovered":dict((k,len(v)) for k,v in all_ids.items()),"new_ids":dict(Counter(k for k,i in new)),"fresh_verified":dict(Counter(x["kind"] for x in results if x.get("fresh_write"))),"failed_writes":[x for x in results if not x.get("sql_exists")],"article_references":len(article_results),"article_statuses":dict(Counter(str(x.get("http","error")) for x in article_results)),"hospital_rosters_requested":len(roster),"hospital_rosters_ok":sum(x.get("http")==200 for x in roster),"blocked":blocked,"full_catalog_imported":False}
    save(out,"summary.json",result);print("DB_AFTER",json.dumps(final),flush=True);print("FINAL_ACQUISITION_SUMMARY",json.dumps({k:v for k,v in result.items() if k!="failed_writes"}),flush=True)
    if blocked:raise SystemExit(blocked)
if __name__=="__main__":main()
