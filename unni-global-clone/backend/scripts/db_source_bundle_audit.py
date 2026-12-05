"""Inspect public Next.js bundles to derive exact list pagination and client fetch parameters.
Only public JavaScript chunks referenced by public pages; retain narrow code snippets, no page bodies.
"""
import argparse,json,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,urljoin
import requests
from bs4 import BeautifulSoup
from db_reconcile import request,save,append
BASE="https://unni.app"
NEEDLES=["infinite-search-hospitals","hospitalSearchParams","serviceOfferPagination","initialPagination","getNextPageParam","nextPageParam","recordsFiltered","serviceOffers","loadMore","fetchNextPage","start:"]
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    chunks={};page_shapes=[]
    for route in ("/us/events","/us/hospitals","/us/contents"):
        r=request("/gateway/public-web"+route,True)
        print("BUNDLE_PAGE",json.dumps({"route":route,"http":r.status_code,"bytes":len(r.content)}),flush=True)
        if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
        if r.status_code!=200:continue
        soup=BeautifulSoup(r.content,"html.parser")
        scripts=soup.select("script[src]")
        preloads=soup.select('link[rel*="preload"][as="script"],link[rel="modulepreload"]')
        inline=[]
        for tag in soup.select("script:not([src])"):
            body=tag.string or tag.get_text()
            inline.extend(re.findall(r'''(?:https?:)?//[^"'\\s<>]+\\.js(?:\\?[^"'\\s<>]*)?|/[^"'\\s<>]+\\.js(?:\\?[^"'\\s<>]*)?''',body)[:50])
        refs=[]
        for tag in scripts+preloads:
            value=tag.get("src") or tag.get("href")
            if value:refs.append(urljoin(BASE,value))
        refs.extend(urljoin(BASE,x) for x in inline)
        for value in refs:
            src=urlsplit(value)
            if src.scheme=="https" and src.path.endswith(".js") and not any(k in src.query.lower() for k in ("token","auth","signature","key")):
                chunks[src.geturl()]=route
        shape={"route":route,"script_count":len(scripts),"preload_count":len(preloads),"inline_count":len(inline),"refs":refs[:80]}
        page_shapes.append(shape);print("BUNDLE_ASSETS",json.dumps(shape,ensure_ascii=False),flush=True)
    print("BUNDLE_COUNT",len(chunks),flush=True)
    def fetch(item):
        value,route=item;src=urlsplit(value)
        try:
            if src.hostname=="unni.app":
                r=request("/gateway/public-web"+src.path+("?" + src.query if src.query else ""),False)
            else:
                r=requests.get(value,headers={"Accept":"application/javascript,*/*;q=0.8","User-Agent":"Mozilla/5.0"},timeout=(8,25),allow_redirects=False)
            if r.status_code in (401,403,429):return {"path":value,"route":route,"http":r.status_code,"blocked":True}
            if r.status_code!=200:return {"path":value,"route":route,"http":r.status_code}
            body=r.text;hits=[]
            for needle in NEEDLES:
                start=0;count=0
                while count<5:
                    pos=body.find(needle,start)
                    if pos<0:break
                    hits.append({"needle":needle,"snippet":body[max(0,pos-700):min(len(body),pos+1400)]})
                    start=pos+len(needle);count+=1
            return {"path":value,"route":route,"http":200,"bytes":len(r.content),"hits":hits}
        except Exception as e:return {"path":value,"route":route,"error":str(e)[:160]}
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(fetch,chunks.items()):
            rows.append(row);append(out,"bundle-audit.jsonl",row)
            if row.get("blocked"):raise SystemExit("source_denial_"+str(row.get("http")))
    matched=[x for x in rows if x.get("hits")]
    save(out,"summary.json",{"pages":page_shapes,"chunks":len(rows),"matched_chunks":len(matched),"hits":sum(len(x.get("hits",[])) for x in rows)})
    print("BUNDLE_AUDIT_SUMMARY",json.dumps({"chunks":len(rows),"matched":len(matched),"hits":sum(len(x.get("hits",[])) for x in rows)}),flush=True)
    for x in matched:print("BUNDLE_HIT",json.dumps(x,ensure_ascii=False)[:6000],flush=True)
if __name__=="__main__":main()
