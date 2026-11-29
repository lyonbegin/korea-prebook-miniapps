"""Observe ordinary public UI navigation and read-only controls; no API replay or authentication."""
import collections, hashlib, json, re, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright

OUT=Path("output"); OUT.mkdir(exist_ok=True)
UA="HitelPlaceStructureResearch/1.0"
HOSTS={"booking.map.naver.com","map.naver.com","m.map.naver.com","place.naver.com","m.place.naver.com"}
SENSITIVE=re.compile(r"token|cookie|secret|password|email|phone|session|user|account|authorization|credential",re.I)
CONTROLS=("추천순","인기순","거리순","최신순","가격 낮은순","가격 높은순","필터","정렬","카테고리","전체보기","전체 보기")
policies={}; policy_status={}
session=requests.Session(); session.headers["User-Agent"]=UA

def permitted(u):
    p=urlsplit(u)
    if p.scheme!="https" or p.hostname not in HOSTS:return False
    origin=p.scheme+"://"+p.netloc
    if origin not in policies:
        try:
            r=session.get(origin+"/robots.txt",timeout=10,allow_redirects=False)
            policy_status[origin]=r.status_code
            if r.status_code==200:
                rp=RobotFileParser();rp.parse(r.text.splitlines());policies[origin]=rp
            else:policies[origin]=None
        except requests.RequestException as e:
            policies[origin]=None;policy_status[origin]=type(e).__name__
    return bool(policies[origin] and policies[origin].can_fetch(UA,u))

def own(u):
    h=urlsplit(u).hostname or ""
    return h=="naver.com" or h.endswith(".naver.com")

def endpoint(u):
    p=urlsplit(u)
    return p.scheme+"://"+p.netloc+p.path

def shape(v,depth=0):
    if depth>=5:return type(v).__name__
    if isinstance(v,dict):return {str(k)[:100]:shape(x,depth+1) for k,x in list(v.items())[:80] if not SENSITIVE.search(str(k))}
    if isinstance(v,list):return {"type":"array","item":shape(v[0],depth+1) if v else None}
    return type(v).__name__

def snapshot(page):
    # Only UI structure, not names of individual businesses or data records.
    return page.evaluate("""()=>({links:document.querySelectorAll('a[href]').length,buttons:document.querySelectorAll('button,[role=button]').length,tabs:document.querySelectorAll('[role=tab]').length,forms:document.forms.length,headings:document.querySelectorAll('h1,h2,h3').length})""")

def settle(page):
    try:page.wait_for_load_state("networkidle",timeout=8000)
    except Exception:pass
    page.wait_for_timeout(1200)

def save(name,data):
    (OUT/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))

static=json.loads(Path("naver-place-analysis/inputs/static_evidence.json").read_text())
seeds=[r["route"] for r in static["routes"] if "/products/" in r["route"]]
# Only known, ordinary public UI pages; do not probe SDK URLs or infer missing routes.
reports=[]; events=[]; groups={}; stopped=False
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for u in seeds[:6]:
        if stopped:break
        report={"page":u,"actions":[],"state":"attempted"}; reports.append(report)
        if not permitted(u):
            report["state"]="not_permitted";continue
        ctx=browser.new_context(user_agent=UA,locale="ko-KR",viewport={"width":390,"height":844})
        page=ctx.new_page(); cdp=ctx.new_cdp_session(page)
        cdp.send("Network.enable",{"maxTotalBufferSize":12000000,"maxResourceBufferSize":2000000})
        phase=["initial"]; pending={}; responses={}; finished=set(); blocked=[False]
        # No synthetic SDK bridge, credential headers, endpoint replay, or bypass.
        # Browser loads ordinary public UI and its normal dependencies.
        def req(ev):
            raw=ev["request"];url=raw["url"];typ=ev.get("type","Other")
            if not own(url) or typ not in ("XHR","Fetch","Document"):return
            item={"page":u,"phase":phase[0],"id":ev["requestId"],"event":"request","type":typ,"endpoint":endpoint(url),"method":raw["method"],"query_keys":sorted({k for k,v in parse_qsl(urlsplit(url).query) if not SENSITIVE.search(k)}),"has_post_data":bool(raw.get("hasPostData"))}
            pending[ev["requestId"]]=item;events.append(item)
        def resp(ev):
            raw=ev["response"];url=raw["url"];rid=ev["requestId"]
            if own(url) and raw["status"] in (401,403,429):blocked[0]=True
            if rid not in pending:return
            rec={**pending[rid],"event":"response","status":raw["status"],"mime":raw.get("mimeType","")}
            responses[rid]=(rec,url);events.append(rec)
        def failed(ev):
            rid=ev["requestId"]
            if rid in pending:events.append({**pending[rid],"event":"failed","reason":ev.get("errorText","unknown")})
        cdp.on("Network.requestWillBeSent",req)
        cdp.on("Network.responseReceived",resp)
        cdp.on("Network.loadingFinished",lambda ev:finished.add(ev["requestId"]))
        cdp.on("Network.loadingFailed",failed)
        try:
            nav=page.goto(u,wait_until="domcontentloaded",timeout=25000);settle(page)
            report["http_status"]=nav.status if nav else None
            report["state"]="observed" if nav and 200<=nav.status<300 else "http_error"
            report["initial"]=snapshot(page)
            # Read-only exact-label controls only. No checkout, reservation, login, order or submit.
            if not blocked[0] and report["state"]=="observed":
                for label in CONTROLS:
                    if len(report["actions"])>=3 or blocked[0]:break
                    loc=page.get_by_role("button",name=label,exact=True).or_(page.get_by_role("tab",name=label,exact=True))
                    for i in range(min(loc.count(),5)):
                        node=loc.nth(i)
                        if not node.is_visible() or not node.is_enabled():continue
                        safe=node.evaluate("""e=>!e.closest('form')&&!e.hasAttribute('formaction')&&!(e.tagName==='BUTTON'&&e.getAttribute('type')==='submit')""")
                        if not safe:continue
                        phase[0]="ui:"+label
                        try:
                            before=snapshot(page);node.click(timeout=3000);settle(page)
                            after=snapshot(page)
                            report["actions"].append({"label":label,"state":"clicked","before":before,"after":after,"structure_changed":before!=after})
                        except Exception as e:report["actions"].append({"label":label,"state":type(e).__name__})
                        break
            for rid,(rec,url) in responses.items():
                if rid not in finished or rec["type"] not in ("XHR","Fetch") or rec["status"]!=200 or "json" not in rec["mime"].lower():continue
                # Inspect only permitted first-party public response schemas. No values or headers.
                if not permitted(url):continue
                try:
                    body=cdp.send("Network.getResponseBody",{"requestId":rid})
                    raw=body.get("body","")
                    if not body.get("base64Encoded") and len(raw)<=1000000:rec["schema"]=shape(json.loads(raw))
                except Exception:rec["schema_status"]="unavailable"
        except Exception as e:report["state"]="error";report["error_type"]=type(e).__name__
        finally:ctx.close()
        report["blocked"]=blocked[0]
        report["request_count"]=sum(e["event"]=="request" and e["page"]==u for e in events)
        report["response_count"]=sum(e["event"]=="response" and e["page"]==u for e in events)
        report["failure_count"]=sum(e["event"]=="failed" and e["page"]==u for e in events)
        if blocked[0]:stopped=True
        time.sleep(2)
    browser.close()

def fields(x,prefix=""):
    if isinstance(x,dict):
        for k,v in x.items():
            p=prefix+"."+k if prefix else k
            yield p
            yield from fields(v,p)

for ev in events:
    if ev["type"] not in ("XHR","Fetch") or ev["event"]!="response":continue
    key=(ev["endpoint"],ev["method"])
    g=groups.setdefault(key,{"endpoint":key[0],"method":key[1],"phases":set(),"query_keys":set(),"schema_fields":set(),"statuses":set(),"response_count":0,"schema_count":0})
    g["phases"].add(ev["phase"]);g["query_keys"].update(ev["query_keys"]);g["statuses"].add(ev["status"]);g["response_count"]+=1
    if "schema" in ev:g["schema_count"]+=1;g["schema_fields"].update(fields(ev["schema"]))
inventory=[]
for g in groups.values():
    for key in ("phases","query_keys","schema_fields","statuses"):g[key]=sorted(g[key])
    g["observed_after_ui_action"]=any(p.startswith("ui:") for p in g["phases"])
    g["functional_mapping_verified"]=False
    inventory.append(g)
diff=[]
for report in reports:
    u=report["page"]
    e=[x for x in events if x["page"]==u and x["event"]=="response" and x["type"] in ("XHR","Fetch")]
    initial={(x["endpoint"],x["method"]) for x in e if x["phase"]=="initial"}
    for a in report["actions"]:
        phase="ui:"+a["label"]
        after={(x["endpoint"],x["method"]) for x in e if x["phase"]==phase}
        diff.append({"page":u,"phase":phase,"new_after_action":[list(x) for x in sorted(after-initial)],"repeated_after_action":[list(x) for x in sorted(after&initial)],"functional_mapping_verified":False})
summary={"state":"PARTIAL","pages_attempted":len(reports),"pages_observed":sum(r["state"]=="observed" for r in reports),"actual_ui_clicks":sum(a["state"]=="clicked" for r in reports for a in r["actions"]),"xhr_fetch_requests":sum(e["type"] in ("XHR","Fetch") and e["event"]=="request" for e in events),"xhr_fetch_responses":sum(g["response_count"] for g in inventory),"api_candidates":len(inventory),"json_schemas":sum(g["schema_count"] for g in inventory),"blocked":stopped,"coverage_complete":False,"policy_status":policy_status}
for name,data in (("ui_observation",reports),("network_metadata",events),("api_candidate_inventory",inventory),("ui_phase_comparison",diff),("ui_summary",summary)):save(name,data)
print(json.dumps(summary,ensure_ascii=False))
for r in reports:print("PAGE "+json.dumps(r,ensure_ascii=False))
