import argparse,json
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl
from db_reconcile import request
def safe(v):
 if not v:return None
 u=urlsplit(v)
 return {"scheme":u.scheme,"host":u.hostname,"path":u.path,"query_keys":[k for k,v in parse_qsl(u.query)]}
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 for path in ["/us/hospitals/2","/us/hospitals/4","/us/events","/us/events/64164","/us/doctors/1502"]:
  try:
   r=request("/gateway/public-web"+path,True)
   row={"path":path,"http":r.status_code,"location":safe(r.headers.get("location")),"content_type":r.headers.get("content-type"),"cache":r.headers.get("x-cache"),"body_bytes":len(r.content),"body_preview":r.text[:100] if r.status_code!=200 else None}
  except Exception as e:row={"path":path,"error":str(e)[:180]}
  print("REDIRECT_DIAGNOSTIC",json.dumps(row),flush=True)
  (out/"redirects.jsonl").open("a").write(json.dumps(row)+"\n")
if __name__=="__main__":main()
