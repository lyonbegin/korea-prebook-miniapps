"""Small, read-only DevTools-style diagnostic of discovered public navigation URLs.
No API replay, credential capture, WebSocket payload capture or raw body publication.
"""
import json, re, time
from pathlib import Path
from collections import Counter, defaultdict
from urllib.parse import urlsplit, parse_qsl
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright

out=Path("output"); out.mkdir(exist_ok=True)
categories=json.loads(Path("previous/categories.json").read_text())
menus=json.loads(Path("previous/menus.json").read_text())
links={}
def add(url, label, category=None):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in ("www.kyobobook.co.kr","store.kyobobook.co.kr","mobile.kyobobook.co.kr"):return
    if p.query or p.fragment:return
    if p.path!="/" and not (p.path.startswith("/category/") or p.path.startswith("/best")):return
    entry=links.setdefault(url,{"url":url,"labels":[],"categories":[]})
    if label and label not in entry["labels"]:entry["labels"].append(label)
    if category and category not in entry["categories"]:entry["categories"].append(category)
for row in categories:
    for url in row.get("routes",[]):
        for label in row.get("labels") or [""]:add(url,label,row.get("category_code"))
for row in menus:add(row.get("url",""),row.get("label",""))
(out/"page_targets.json").write_text(json.dumps(list(links.values()),ensure_ascii=False,indent=2))
preferred=["https://www.kyobobook.co.kr/","https://store.kyobobook.co.kr/category/domestic/01/all","https://store.kyobobook.co.kr/category/domestic/13/all"]
seeds=[u for u in preferred if u in links]
seeds+=( [u for u in links if u not in seeds][:max(0,3-len(seeds))] )
ua="CatalogStructureResearch/1.0"
policies={}
session=requests.Session();session.headers["User-Agent"]=ua
def permitted(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in ("www.kyobobook.co.kr","store.kyobobook.co.kr","mobile.kyobobook.co.kr"):return False
    origin=p.scheme+"://"+p.netloc
    if origin not in policies:
        try:
            r=session.get(origin+"/robots.txt",timeout=10,allow_redirects=False)
            rp=RobotFileParser()
            if r.status_code==200:rp.parse(r.text.splitlines());policies[origin]=rp
            else:policies[origin]=None
        except requests.RequestException:policies[origin]=None
    return bool(policies[origin] and policies[origin].can_fetch(ua,url))
def endpoint(url):
    p=urlsplit(url)
    if not p.hostname:return ""
    return p.scheme+"://"+p.hostname+p.path
def keys(url):return sorted({k for k,v in parse_qsl(urlsplit(url).query,keep_blank_values=True)})
def shape(v,depth=0):
    if depth>=3:return type(v).__name__
    if isinstance(v,dict):return {str(k)[:80]:shape(x,depth+1) for k,x in list(v.items())[:40] if not re.search("token|cookie|secret|password|email|phone|session|user|account",str(k),re.I)}
    if isinstance(v,list):return {"type":"array","item":shape(v[0],depth+1) if v else None}
    return type(v).__name__
def first_party(url):
    h=urlsplit(url).hostname or ""
    return h=="kyobobook.co.kr" or h.endswith(".kyobobook.co.kr")
events=[];reports=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds:
        if not permitted(seed):
            reports.append({"page":seed,"status":"not_permitted"});continue
        ctx=browser.new_context()
        page=ctx.new_page()
        cdp=ctx.new_cdp_session(page)
        cdp.send("Network.enable",{"maxTotalBufferSize":12000000,"maxResourceBufferSize":2000000})
        current={}; responses={}; finished=set(); errors=[]; phase="initial"
        def request(ev):
            req=ev["request"]; url=req["url"]
            if not url.startswith(("http://","https://","ws://","wss://")):return
            item={"page":seed,"phase":phase,"id":ev["requestId"],"event":"request","type":ev.get("type","Other"),"endpoint":endpoint(url),"method":req["method"],"query_keys":keys(url),"has_post_data":bool(req.get("hasPostData"))}
            current[ev["requestId"]]=item;events.append(item)
        def response(ev):
            resp=ev["response"]; item=current.get(ev["requestId"],{})
            record={"page":seed,"phase":item.get("phase",phase),"id":ev["requestId"],"event":"response","type":ev.get("type","Other"),"endpoint":endpoint(resp["url"]),"status":resp["status"],"mime":resp.get("mimeType","")}
            responses[ev["requestId"]]=(record,resp["url"])
            events.append(record)
        def failed(ev):
            item=current.get(ev["requestId"],{})
            events.append({"page":seed,"phase":item.get("phase",phase),"event":"failed","id":ev["requestId"],"type":ev.get("type"),"endpoint":item.get("endpoint"),"reason":ev.get("errorText")})
        def websocket(ev):
            events.append({"page":seed,"phase":phase,"event":"websocket","id":ev["requestId"],"endpoint":endpoint(ev["url"])})
        def frame(ev,direction):
            events.append({"page":seed,"phase":phase,"event":"websocket_frame","id":ev["requestId"],"direction":direction,"length":len(ev.get("response",{}).get("payloadData",""))})
        cdp.on("Network.requestWillBeSent",request)
        cdp.on("Network.responseReceived",response)
        cdp.on("Network.loadingFinished",lambda ev:finished.add(ev["requestId"]))
        cdp.on("Network.loadingFailed",failed)
        cdp.on("Network.webSocketCreated",websocket)
        cdp.on("Network.webSocketFrameReceived",lambda ev:frame(ev,"received"))
        cdp.on("Network.webSocketFrameSent",lambda ev:frame(ev,"sent"))
        page.on("pageerror",lambda e:errors.append(type(e).__name__))
        def wait():
            try:page.wait_for_load_state("networkidle",timeout=12000)
            except Exception:pass
            page.wait_for_timeout(2500)
        def blocked():
            return any(r["status"] in (403,429) and first_party(url) for r,url in responses.values())
        report={"page":seed,"actions":[]}
        try:
            res=page.goto(seed,wait_until="domcontentloaded",timeout=30000)
            wait()
            report.update({"http_status":res.status if res else None,"title":page.title()})
            if not blocked() and "/category/" in seed:
                for label in ("판매량순","판매량 순","인기순","인기 순"):
                    locator=page.get_by_text(label,exact=True)
                    if locator.count() and locator.first.is_visible():
                        phase="popularity_sort"
                        try:locator.first.click(timeout=3000);wait();report["actions"].append({"label":label,"status":"clicked"})
                        except Exception as e:report["actions"].append({"label":label,"status":type(e).__name__})
                        break
                if not report["actions"]:report["actions"].append({"status":"visible_sort_control_not_found"})
            for rid,(record,url) in responses.items():
                if rid not in finished or record["type"] not in ("XHR","Fetch") or "json" not in record["mime"].lower() or record["status"]!=200:continue
                if not first_party(url) or not permitted(url):continue
                try:
                    body=cdp.send("Network.getResponseBody",{"requestId":rid})
                    if not body.get("base64Encoded") and len(body.get("body",""))<1000000:
                        record["public_response_schema"]=shape(json.loads(body["body"]))
                except Exception:record["schema_status"]="unavailable"
        except Exception as e:report["error"]=type(e).__name__
        report["page_errors"]=errors
        report["network_types"]=dict(Counter(e.get("type","Other") for e in events if e["page"]==seed and e["event"]=="response"))
        reports.append(report)
        ctx.close()
        if blocked():break
        time.sleep(3)
    browser.close()
api=[e for e in events if e["event"]=="response" and e["type"] in ("XHR","Fetch")]
mapping=defaultdict(set)
for e in api:
    if first_party(e["endpoint"]):mapping[e["page"]].add(e["endpoint"])
summary={"target_urls":len(links),"pilot_pages":len(reports),"network_events":len(events),"xhr_fetch_responses":len(api),"first_party_xhr_fetch":sum(first_party(e["endpoint"]) for e in api),"json_schemas":sum("public_response_schema" in e for e in api),"websocket_connections":sum(e["event"]=="websocket" for e in events),"reports":reports,"coverage_complete":False}
for name,obj in [("network_metadata",events),("page_api_candidates",{k:sorted(v) for k,v in mapping.items()}),("cdp_summary",summary)]:
    (out/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
if not api:raise SystemExit("No XHR/Fetch responses observed")
