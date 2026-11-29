"""Observe ordinary public page requests, without probing APIs or replaying restricted calls."""
import json, time
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl
from urllib.robotparser import RobotFileParser
from playwright.sync_api import sync_playwright
import requests

out=Path("output")
rows=json.loads((out/"categories.json").read_text())
ua="CatalogStructureResearch/1.0"
policies={}; session=requests.Session(); session.headers["User-Agent"]=ua
def allowed(url):
    p=urlsplit(url)
    if p.scheme!="https" or not (p.hostname=="kyobobook.co.kr" or (p.hostname or "").endswith(".kyobobook.co.kr")): return False
    origin=p.scheme+"://"+p.netloc
    if origin not in policies:
        try:
            r=session.get(origin+"/robots.txt",timeout=10,allow_redirects=False)
            if r.status_code!=200: policies[origin]=None
            else:
                rp=RobotFileParser(); rp.parse(r.text.splitlines()); policies[origin]=rp
        except requests.RequestException: policies[origin]=None
    rp=policies[origin]
    return bool(rp and rp.can_fetch(ua,url))
seeds=[]
seen=set()
for row in rows:
    for url in row["routes"]:
        p=urlsplit(url)
        if p.hostname=="store.kyobobook.co.kr" and p.path.endswith("/all") and len(row["category_code"])==2 and row["section"] not in seen:
            seeds.append(url); seen.add(row["section"])
            break
# Include representative domestic categories, keeping the pilot small.
for row in rows:
    for url in row["routes"]:
        p=urlsplit(url)
        if p.hostname=="store.kyobobook.co.kr" and p.path.endswith("/all") and len(row["category_code"])==2 and url not in seeds: seeds.append(url)
    if len(seeds)>=6: break
events=[]; reports=[]; suspended=set()
def describe(req):
    p=urlsplit(req.url)
    return {"endpoint":p.scheme+"://"+p.netloc+p.path,"method":req.method,"parameter_names":sorted({k for k,v in parse_qsl(p.query,keep_blank_values=True)}),"resource_type":req.resource_type}
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds[:6]:
        if suspended: break
        if not allowed(seed):
            reports.append({"page":seed,"status":"disallowed"}); continue
        ctx=browser.new_context(user_agent=ua,service_workers="block")
        page=ctx.new_page()
        def route_handler(route):
            req=route.request; p=urlsplit(req.url); origin=p.scheme+"://"+p.netloc
            is_api=req.resource_type in ("xhr","fetch")
            permitted=req.method=="GET" and origin not in suspended and req.resource_type not in ("image","font","media") and allowed(req.url)
            if is_api and not permitted and (p.hostname or "").endswith(".kyobobook.co.kr"):
                events.append({"page":seed,**describe(req),"status":"blocked_by_policy"})
            if permitted: route.continue_()
            else: route.abort()
        def on_response(response):
            req=response.request; p=urlsplit(req.url)
            if response.status in (403,429): suspended.add(p.scheme+"://"+p.netloc)
            if req.resource_type in ("xhr","fetch") and allowed(req.url):
                events.append({"page":seed,**describe(req),"status":response.status,"content_type":response.headers.get("content-type","").split(";")[0]})
        ctx.route("**/*",route_handler)
        page.on("response",on_response)
        try:
            response=page.goto(seed,wait_until="domcontentloaded",timeout=20000)
            page.wait_for_timeout(3000)
            reports.append({"page":seed,"status":response.status if response else None,"title":page.title()})
        except Exception as exc:
            reports.append({"page":seed,"status":"error","error_type":type(exc).__name__})
        finally:
            ctx.close()
        time.sleep(2)
    browser.close()
(out/"api_observations.json").write_text(json.dumps(events,ensure_ascii=False,indent=2))
summary={"status":"candidate_only","pages":len(reports),"observed_responses":sum(isinstance(e["status"],int) for e in events),"blocked_requests":sum(e["status"]=="blocked_by_policy" for e in events),"reports":reports,"sort_parameter_verified":False,"full_mapping_verified":False}
(out/"api_observation_status.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
