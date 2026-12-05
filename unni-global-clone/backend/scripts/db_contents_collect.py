"""Fetch every public content listing page through the observed public Notion pagination API.
Only persist article references, public titles and image URLs via the existing page gateway; never copy article bodies.
"""
import argparse,json,time
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from db_reconcile import request,status,save,append,ARTICLE
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 base=status();save(out,"baseline.json",base);print("DB_BASELINE",json.dumps(base),flush=True)
 dsid="23bd9338d3d480f38cab000bd9b7218d"
 ids=[];seen=set();offset=0;total=None;limit=20;blocked=None;pages=0
 while pages<30:
  q=urlencode({"limit":limit,"offset":offset,"visibility":"노출","locale":"en-US","sortBy":"createdAt"})
  path=f"/api/notion/database/{dsid}/pages?{q}"
  try:r=request("/gateway/public-web"+path,False)
  except Exception as e:print("CONTENTS_LIST_ERROR",str(e)[:200],flush=True);break
  print("CONTENTS_LIST_RESPONSE",json.dumps({"offset":offset,"http":r.status_code,"bytes":len(r.content),"content_type":r.headers.get("content-type")}),flush=True)
  if r.status_code in (401,403,429):blocked=f"source_denial_{r.status_code}";break
  if r.status_code!=200:break
  try:d=r.json()
  except Exception:print("CONTENTS_JSON_INVALID",r.text[:180],flush=True);break
  arr=d.get("pages") or [];pg=d.get("pagination") or {}
  total=pg.get("total",total);limit=int(pg.get("limit") or limit);has=pg.get("hasMore")
  new=[]
  for item in arr:
   if not isinstance(item,dict):continue
   i=str(item.get("id") or item.get("pageId") or item.get("notionPageId") or "")
   if i and ARTICLE.fullmatch("/us/contents/"+i) and i not in seen:
    seen.add(i);ids.append(i);new.append(i)
  row={"offset":offset,"http":r.status_code,"returned":len(arr),"new_ids":len(new),"total":total,"limit":limit,"hasMore":has,"page_keys":sorted(arr[0].keys())[:30] if arr else []}
  append(out,"contents-list.jsonl",row);print("CONTENTS_PAGE",json.dumps(row),flush=True);pages+=1
  if not arr or not new or has is False:break
  offset+=len(arr)
  time.sleep(.2)
 if not blocked and ids:
  results=[]
  def detail(i):
   try:
    r=request("/gateway/public-web/us/contents/"+i,True)
    return {"id":i,"http":r.status_code,"bytes":len(r.content)}
   except Exception as e:return {"id":i,"error":str(e)[:150]}
  with ThreadPoolExecutor(max_workers=2) as pool:
   for row in pool.map(detail,ids):
    results.append(row);append(out,"contents-detail.jsonl",row)
    if row.get("http") in (401,403,429):blocked="source_denial_"+str(row["http"])
  save(out,"content-ids.json",{"ids":ids,"total":total})
 else:results=[]
 final=status()
 summary={"before":base["records"],"after":final["records"],"list_pages":pages,"source_total":total,"unique_content_ids":len(ids),"detail_attempted":len(results),"detail_http":dict(Counter(str(x.get("http","error")) for x in results)),"article_refs_before":base["records"].get("article_refs"),"article_refs_after":final["records"].get("article_refs"),"blocked":blocked,"full_content_body_copied":False}
 save(out,"summary.json",summary);print("DB_AFTER",json.dumps(final),flush=True);print("CONTENTS_FINAL",json.dumps(summary),flush=True)
 if blocked:raise SystemExit(blocked)
if __name__=="__main__":main()
