"""Inspect public Next.js bundles to derive exact list pagination and client fetch parameters.
Only public JavaScript chunks served for public pages; retain narrow code snippets, no page bodies.
"""
import argparse,json,re,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
from db_reconcile import request,save,append
BASE="https://unni.app"
NEEDLES=["infinite-search-hospitals","hospitalSearchParams","serviceOfferPagination","initialPagination","getNextPageParam","nextPageParam","recordsFiltered","serviceOffers","loadMore","fetchNextPage","start:"]
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    chunks={}
    for route in ("/us/events","/us/hospitals","/us/contents"):
        r=request("/gateway/public-web"+route,True)
        print("BUNDLE_PAGE",json.dumps({"route":route,"http":r.status_code,"bytes":len(r.content)}),flush=True)
        if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
        if r.status_code!=200:continue
        soup=BeautifulSoup(r.content,"html.parser")
        for tag in soup.select("script[src]"):
            src=urlsplit(urljoin(BASE,tag.get("src","")))
            if src.scheme=="https" and src.hostname=="unni.app" and src.path.startswith("/_next/static/") and src.path.endswith(".js"):
                chunks[src.path]=route
    print("BUNDLE_COUNT",len(chunks),flush=True)
    def fetch(item):
        path,route=item
        try:
            r=request("/gateway/public-web"+path,False)
            if r.status_code in (401,403,429):return {"path":path,"route":route,"http":r.status_code,"blocked":True}
            if r.status_code!=200:return {"path":path,"route":route,"http":r.status_code}
            body=r.text;hits=[]
            for needle in NEEDLES:
                start=0;count=0
                while count<3:
                    pos=body.find(needle,start)
                    if pos<0:break
                    hits.append({"needle":needle,"snippet":body[max(0,pos-500):min(len(body),pos+1000)]})
                    start=pos+len(needle);count+=1
            return {"path":path,"route":route,"http":200,"bytes":len(r.content),"hits":hits}
        except Exception as e:return {"path":path,"route":route,"error":str(e)[:160]}
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(fetch,chunks.items()):
            rows.append(row);append(out,"bundle-audit.jsonl",row)
            if row.get("blocked"):raise SystemExit("source_denial_"+str(row.get("http")))
    matched=[x for x in rows if x.get("hits")]
    save(out,"summary.json",{"chunks":len(rows),"matched_chunks":len(matched),"hits":sum(len(x.get("hits",[])) for x in rows),"routes":{k:sum(x["route"]==k for x in rows) for k in ("/us/events","/us/hospitals","/us/contents")}})
    print("BUNDLE_AUDIT_SUMMARY",json.dumps({"chunks":len(rows),"matched":len(matched),"hits":sum(len(x.get("hits",[])) for x in rows)}),flush=True)
    for x in matched:print("BUNDLE_HIT",json.dumps(x,ensure_ascii=False)[:5000],flush=True)
if __name__=="__main__":main()
