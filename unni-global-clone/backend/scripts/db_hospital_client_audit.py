"""Download only public JS assets referenced by the hospital listing and inspect its actual paging query."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from concurrent.futures import ThreadPoolExecutor
import requests
from bs4 import BeautifulSoup
from db_reconcile import request,save
BASE="https://unni.app"
PATTERNS=["infinite-search-hospitals","hospitalSearchParams","recordsTotal","getNextPageParam","pageParam","fetchNextPage","start","length","searchHospitals","hospital-search","hospitalSearch"]
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);chunks=out/"chunks";chunks.mkdir(parents=True,exist_ok=True)
 r=request("/gateway/public-web/us/hospitals",True);print("HOSPITAL_PAGE",r.status_code,len(r.content),flush=True)
 if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
 soup=BeautifulSoup(r.content,"html.parser");urls=[]
 for tag in soup.select("script[src]"):
  u=urlsplit(urljoin(BASE,tag.get("src","")))
  if u.scheme=="https" and u.hostname=="next-static.gangnamunni.com" and u.path.endswith(".js") and ("/pages/hospitals-" in u.path or "/pages/_app-" in u.path or "/chunks/lib-" in u.path or "/chunks/2741-" in u.path or "/chunks/4032-" in u.path or "/chunks/9578-" in u.path or "/chunks/3320-" in u.path):
   urls.append(u.geturl())
 urls=list(dict.fromkeys(urls));print("HOSPITAL_CHUNKS",len(urls),flush=True)
 rows=[]
 def fetch(url):
  try:
   x=requests.get(url,headers={"Accept":"application/javascript,*/*;q=0.8","User-Agent":"Mozilla/5.0"},timeout=(8,30),allow_redirects=False)
   if x.status_code in (401,403,429):return {"url":url,"http":x.status_code,"blocked":True}
   if x.status_code!=200:return {"url":url,"http":x.status_code}
   name=urlsplit(url).path.rsplit("/",1)[-1];(chunks/name).write_bytes(x.content)
   text=x.content.decode("utf-8","replace");hits=[]
   for pat in PATTERNS:
    for m in list(re.finditer(re.escape(pat),text,re.I))[:10]:
     hits.append({"pattern":pat,"snippet":text[max(0,m.start()-700):min(len(text),m.end()+1400)]})
   return {"url":url,"file":name,"http":200,"bytes":len(x.content),"hits":hits}
  except Exception as e:return {"url":url,"error":str(e)[:180]}
 with ThreadPoolExecutor(max_workers=3) as pool:
  for row in pool.map(fetch,urls):
   rows.append(row)
   print("HOSPITAL_CHUNK_RESULT",json.dumps(row,ensure_ascii=False)[:6500],flush=True)
   if row.get("blocked"):raise SystemExit("source_denial_"+str(row["http"]))
 save(out,"summary.json",{"chunks":len(rows),"success":sum(x.get("http")==200 for x in rows),"files":[x.get("file") for x in rows if x.get("file")]})
if __name__=="__main__":main()
