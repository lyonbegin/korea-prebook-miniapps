"""Post a minimal milestone event to an explicitly configured receiver; otherwise use GitHub summary."""
import os,json,sys,hmac,hashlib
from pathlib import Path
from urllib.parse import urlsplit
import requests
phase=sys.argv[1]; state=sys.argv[2]
event={"event":"kyobo.milestone","phase":phase,"state":state,"repository":os.getenv("GITHUB_REPOSITORY"),"run_id":os.getenv("GITHUB_RUN_ID"),"commit":os.getenv("GITHUB_SHA")}
status_files={"structure":"coverage_summary","api_observation":"api_observation_status","source_contract":"source_contract","ranked_catalog":"catalog_status","scribd_match":"match_status","export":"final_report"}
keys={"structure":["unique_menu_pairs","unique_category_keys","breadcrumb_verified_parents","attempted_public_pages"],"api_observation":["status","observed_responses","blocked_requests"],"source_contract":["status","mapped","coverage_complete"],"ranked_catalog":["status","books","memberships"],"scribd_match":["status","exact","review","no_result"],"export":["overall_status","publishable_books"]}
p=Path("output")/(status_files.get(phase,"none")+".json")
if p.exists():
    d=json.loads(p.read_text())
    event["metrics"]={k:d[k] for k in keys.get(phase,[]) if k in d}
    if phase=="structure": event["metrics"]["pending_pages"]=len(d.get("pending_category_pages",[]))
print(json.dumps(event))
if os.getenv("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f: f.write(f"\n- {phase}: {state}\n")
url=os.getenv("KYOBO_MILESTONE_WEBHOOK_URL","")
key=os.getenv("KYOBO_MILESTONE_WEBHOOK_KEY","")
if url and key:
    try:
        p=urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password: raise ValueError()
        payload=json.dumps(event,separators=(",",":")).encode()
        signature=hmac.new(key.encode(),payload,hashlib.sha256).hexdigest()
        r=requests.post(url,data=payload,headers={"Content-Type":"application/json","X-Kyobo-Signature":"sha256="+signature},timeout=10,allow_redirects=False)
        print("Milestone receiver HTTP",r.status_code)
        if not 200<=r.status_code<300: print("::warning::Webhook delivery not confirmed")
    except Exception: print("::warning::Webhook delivery failed")
else: print("No receiver configured; GitHub job summary recorded")
