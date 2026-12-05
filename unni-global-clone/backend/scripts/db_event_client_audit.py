"""Inspect the verified public category events page bundle for its real client pagination query."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from concurrent.futures import ThreadPoolExecutor
import requests
from bs4 import BeautifulSoup
from db_reconcile import request,save
BASE="https://unni.app"
PATTERNS=["serviceOfferPagination","serviceOffers","getNextPageParam","pageParam","fetchNextPage","searchServiceOffer","searchServiceOffers","/search/","start","length","recordsTotal","infinite"]
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);chunks=out/"chunks";chunks.mkdir(parents=True,exist_ok=True)
 route="/us/events?categoryId=411"
 r=request("/gateway/public-web"+route,True)
 print("EVENT_PAGE",json.dumps({"route":route,"http":r.status_code,"bytes":len(r.content),"cache":r.headers.get("x-cache"),"content_type":r.headers.get("content-type")}),flush=True)
 if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
 if r.status_code!=200:raise SystemExit("event_category_page_not_200")
 soup=BeautifulSoup(r.content,"html.parser")
 tag=soup.select_one("script#__NEXT_DATA__")
 if tag:
  try:
   pp=json.loads(tag.string or tag.get_text()).get("props",{}).get("pageProps",{})
   data=pp.get("data",{});pg=data.get("serviceOfferPagination",{})
   print("EVENT_SSR",json.dumps({"pagePropsKeys":sorted(pp.keys()),"dataKeys":sorted(data.keys()),"pagination":{k:pg.get(k) for k in ("start","length","recordsTotal","recordsFiltered") if k in pg},"items":len(data.get("serviceOffers",[]))}),flush=True)
  except Exception as e:print("EVENT_SSR_ERROR",str(e)[:160],flush=True)
 urls=[]
 for tag in soup.select("script[src]"):
  u=urlsplit(urljoin(BASE,tag.get("src","")))
  if u.scheme=="https" and u.hostname=="next-static.gangnamunni.com" and u.path.endswith(".js"):
   urls.append(u.geturl())
 urls=list(dict.fromkeys(urls));print("EVENT_CHUNKS",len(urls),flush=True)
 def fetch(url):
  try:
   x=requests.get(url,headers={"Accept":"application/javascript,*/*;q=0.8","User-Agent":"Mozilla/5.0"},timeout=(8,30),allow_redirects=False)
   if x.status_code in (401,403,429):return {"url":url,"http":x.status_code,"blocked":True}
   if x.status_code!=200:return {"url":url,"http":x.status_code}
   name=urlsplit(url).path.rsplit("/",1)[-1];(chunks/name).write_bytes(x.content)
   body=x.content.decode("utf-8","replace");hits=[]
   for pat in PATTERNS:
    for m in list(re.finditer(re.escape(pat),body,re.I))[:8]:
     hits.append({"pattern":pat,"snippet":body[max(0,m.start()-600):min(len(body),m.end()+1300)]})
   return {"url":url,"file":name,"http":200,"bytes":len(x.content),"hits":hits}
  except Exception as e:return {"url":url,"error":str(e)[:160]}
 rows=[]
 with ThreadPoolExecutor(max_workers=3) as pool:
  for row in pool.map(fetch,urls):
   rows.append(row)
   print("EVENT_CHUNK_RESULT",json.dumps(row,ensure_ascii=False)[:6500],flush=True)
   if row.get("blocked"):raise SystemExit("source_denial_"+str(row["http"]))
 save(out,"summary.json",{"route":route,"chunks":len(rows),"success":sum(x.get("http")==200 for x in rows),"files":[x.get("file") for x in rows if x.get("file")]})
if __name__=="__main__":main()
