"""Probe the exact public hospital search endpoint and verify start offsets return distinct IDs."""
import argparse,json
from pathlib import Path
from urllib.parse import urlencode
from db_reconcile import request,status,save
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 base=status();save(out,"baseline.json",base);seen={}
 for start in (0,20,40):
  q=urlencode({"q":"","sort":"rcmd","districtCodeList":"","length":20,"start":start})
  path="/gateway/public-web/api/solar/search/hospitals?"+q
  try:r=request(path,False)
  except Exception as e:print("HOSPITAL_API_ERROR",str(e)[:180],flush=True);continue
  row={"start":start,"http":r.status_code,"content_type":r.headers.get("content-type"),"bytes":len(r.content),"cache":r.headers.get("x-cache")}
  if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
  if r.status_code==200:
   try:
    d=r.json();data=d.get("data") or []
    row.update(top_keys=sorted(d.keys()),recordsTotal=d.get("recordsTotal"),recordsFiltered=d.get("recordsFiltered"),returned=len(data),first_keys=sorted(data[0].keys()) if data and isinstance(data[0],dict) else [],ids=[str(x.get("id") or x.get("hospitalId")) for x in data[:5] if isinstance(x,dict)],success=d.get("succeeded"))
    seen[start]=set(str(x.get("id") or x.get("hospitalId")) for x in data if isinstance(x,dict) and (x.get("id") or x.get("hospitalId")))
   except Exception:row["json_error"]=r.text[:160]
  print("HOSPITAL_API_PAGE",json.dumps(row,ensure_ascii=False),flush=True)
 result={"distinct_0_20":bool(seen.get(0) and seen.get(20) and seen[0].isdisjoint(seen[20])),"distinct_20_40":bool(seen.get(20) and seen.get(40) and seen[20].isdisjoint(seen[40])),"counts":{k:len(v) for k,v in seen.items()}}
 save(out,"probe.json",result);print("HOSPITAL_API_PAGINATION",json.dumps(result),flush=True)
if __name__=="__main__":main()
