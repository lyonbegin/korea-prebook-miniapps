"""Single, bounded canary for the exact public service-offer search POST used by the site."""
import argparse,json,os
from pathlib import Path
import requests
API=os.getenv("UNNI_API_URL","http://127.0.0.1:8000").rstrip("/")
URL=API+"/gateway/public-web/api/solar/display/search-view/web/service-offers"
def extract(d):
 data=d.get("data",d)
 items=data.get("contents") or data.get("serviceOffers") or []
 ids=[]
 for x in items:
  if not isinstance(x,dict):continue
  obj=x.get("serviceOffer",x)
  i=obj.get("id") or obj.get("serviceOfferId") or obj.get("originalEventId")
  if i is not None:ids.append(str(i))
 return data,items,ids
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 headers={"Accept":"application/json","Content-Type":"application/json","X-Accept-Language":"en-US"}
 results=[]
 for page in (0,1):
  payload={"keyword":"","filters":{"hospital":{}},"pagination":{"pageIndex":page,"pageSize":20,"sort":"RECOMMENDATION"}}
  try:r=requests.post(URL,headers=headers,json=payload,timeout=(8,30),allow_redirects=False)
  except Exception as e:raise SystemExit("request_error_"+str(e)[:160])
  row={"pageIndex":page,"http":r.status_code,"content_type":r.headers.get("content-type"),"bytes":len(r.content)}
  if r.status_code in (401,403,429):results.append(row);break
  if r.status_code!=200:row["body_preview"]=r.text[:200];results.append(row);break
  try:
   d=r.json();data,items,ids=extract(d)
   row.update(top_keys=sorted(d.keys()),data_keys=sorted(data.keys()) if isinstance(data,dict) else [],currentPageIndex=data.get("currentPageIndex") if isinstance(data,dict) else None,totalElementNumber=data.get("totalElementNumber") if isinstance(data,dict) else None,returned=len(items),item_keys=sorted(items[0].keys()) if items and isinstance(items[0],dict) else [],ids=ids[:8],id_count=len(ids))
   row["ids_all"]=ids
  except Exception as e:row["json_error"]=str(e)[:180]
  results.append(row);print("EVENT_SEARCH_CANARY",json.dumps({k:v for k,v in row.items() if k!="ids_all"}),flush=True)
  if page==1 and results[0].get("ids_all") and row.get("ids_all"):
   row["distinct_from_page0"]=not bool(set(results[0]["ids_all"]) & set(row["ids_all"]))
  if row.get("id_count")!=20:break
 outrow={"results":[{k:v for k,v in x.items() if k!="ids_all"} for x in results],"page0_ids":results[0].get("ids_all",[]) if results else [],"page1_ids":results[1].get("ids_all",[]) if len(results)>1 else [],"distinct":bool(len(results)>1 and results[1].get("distinct_from_page0"))}
 (out/"probe.json").write_text(json.dumps(outrow,ensure_ascii=False,indent=2))
 print("EVENT_SEARCH_CANARY_RESULT",json.dumps({k:v for k,v in outrow.items() if "ids" not in k},ensure_ascii=False),flush=True)
 if results and results[0].get("http") in (401,403,429):raise SystemExit("source_denial_"+str(results[0]["http"]))
 if len(results)>1 and results[1].get("http") in (401,403,429):raise SystemExit("source_denial_"+str(results[1]["http"]))
if __name__=="__main__":main()
