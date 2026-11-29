"""M2–M5: browser observation of ordinary public navigation, no API replay.
Produces reproducible fixture evidence and separately labelled live results.
"""
import argparse, collections, hashlib, json, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urljoin, parse_qsl
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright

OUT=Path("output"); OUT.mkdir(exist_ok=True)
UA="HitelPlaceStructureResearch/1.0"
ALLOWED={"map.naver.com","m.map.naver.com","m.place.naver.com","place.naver.com","booking.map.naver.com"}
SENSITIVE=re.compile(r"token|cookie|secret|password|email|phone|session|user|account|authorization|credential", re.I)

def write(name,data):
    (OUT/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))

def shape(v,depth=0):
    if depth>=6:return type(v).__name__
    if isinstance(v,dict):return {str(k)[:100]:shape(x,depth+1) for k,x in list(v.items())[:100] if not SENSITIVE.search(str(k))}
    if isinstance(v,list):return {"type":"array","items":[shape(x,depth+1) for x in v[:2]]}
    return type(v).__name__

def endpoint(u):
    p=urlsplit(u)
    return p.scheme+"://"+p.netloc+p.path

def candidate_url(u,fixture):
    p=urlsplit(u)
    return (p.scheme=="http" and p.hostname=="127.0.0.1" and fixture) or (p.scheme=="https" and p.hostname in ALLOWED)

class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        p=urlsplit(self.path).path
        if p=="/robots.txt":
            b=b"User-agent: *\nAllow: /\n";mime="text/plain"
        elif p=="/api":
            b=json.dumps({"categories":[{"id":"restaurant","label":"Food","items":[{"title":"Example","price":1000}]}]}).encode();mime="application/json"
        elif p in ("/","/category"):
            b=b'<html><body><nav><a href="/category">Restaurants</a></nav><button onclick="fetch(\'/api?category=restaurant\')">Load</button><script>fetch("/api")</script></body></html>';mime="text/html"
        else:
            self.send_error(404);return
        self.send_response(200);self.send_header("Content-Type",mime);self.end_headers();self.wfile.write(b)
    def log_message(self,*args):pass

def observe(seeds,fixture=False,max_pages=8):
    session=requests.Session();session.headers["User-Agent"]=UA
    policies={}; policy_status={}; paused=set(); reports=[]; menus=[]; events=[]; visited=set(); queue=list(dict.fromkeys(seeds))
    def permitted(u):
        if not candidate_url(u,fixture):return False
        p=urlsplit(u);origin=p.scheme+"://"+p.netloc
        if origin in paused:return False
        if origin not in policies:
            try:
                r=session.get(origin+"/robots.txt",timeout=7,allow_redirects=False)
                policy_status[origin]={"http_status":r.status_code}
                if r.status_code==200:
                    policy=RobotFileParser();policy.parse(r.text.splitlines());policies[origin]=policy
                else:policies[origin]=None
            except requests.RequestException as e:
                policies[origin]=None;policy_status[origin]={"error":type(e).__name__}
        return bool(policies[origin] and policies[origin].can_fetch(UA,u))
    def permitted_static(req):
        # Only explicitly observed public CDN assets, with independent robots checks.
        p=urlsplit(req.url)
        if fixture or p.scheme!="https" or p.hostname not in {"maps-service.pstatic.net","g-place.pstatic.net","maps-service-dthumb.pstatic.net"} or req.resource_type not in {"script","stylesheet","image","font"}:
            return False
        origin=p.scheme+"://"+p.netloc
        if origin in paused:return False
        if origin not in policies:
            try:
                r=session.get(origin+"/robots.txt",timeout=7,allow_redirects=False)
                policy_status[origin]={"http_status":r.status_code}
                if r.status_code==200:
                    policy=RobotFileParser();policy.parse(r.text.splitlines());policies[origin]=policy
                elif r.status_code==404:
                    # Missing robots file is not a disallow (RFC 9309 section 2.3.1.3).
                    policy=RobotFileParser();policy.parse(["User-agent: *","Allow: /"]);policies[origin]=policy
                else:policies[origin]=None
            except requests.RequestException as e:
                policies[origin]=None;policy_status[origin]={"error":type(e).__name__}
        return bool(policies[origin] and policies[origin].can_fetch(UA,req.url))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for u in queue:
            if len(visited)>=max_pages:break
            if u in visited:continue
            visited.add(u)
            if not permitted(u):
                reports.append({"page":u,"state":"not_permitted_or_robots_unavailable"});continue
            ctx=browser.new_context(user_agent=UA,locale="ko-KR",viewport={"width":390,"height":844},service_workers="block")
            page=ctx.new_page();cdp=ctx.new_cdp_session(page)
            cdp.send("Network.enable",{"maxTotalBufferSize":8000000,"maxResourceBufferSize":1000000})
            current={};responses={};finished=set();phase="initial"
            denied=collections.Counter(); page_errors=collections.Counter(); failures=collections.Counter()
            page.on("pageerror",lambda e:page_errors.update([type(e).__name__]))
            page.on("requestfailed",lambda req:failures.update([(req.resource_type,req.failure or "unknown")]))
            def route_handler(route):
                req=route.request
                # Normal public first-party GET navigation only; never replay or authenticate.
                if req.method=="GET" and (permitted(req.url) or permitted_static(req)):route.continue_()
                else:
                    host=urlsplit(req.url).hostname or ""
                    reason="non_GET" if req.method!="GET" else ("policy_or_unavailable" if candidate_url(req.url,fixture) or host in {"maps-service.pstatic.net","g-place.pstatic.net","maps-service-dthumb.pstatic.net"} else "outside_scope")
                    denied[(reason,req.resource_type,host)]+=1
                    route.abort()
            ctx.route("**/*",route_handler)
            def on_request(ev):
                req=ev["request"];url=req["url"]
                if not candidate_url(url,fixture):return
                current[ev["requestId"]]={"page":u,"phase":phase,"request_id":ev["requestId"],"endpoint":endpoint(url),"method":req["method"],"type":ev.get("type","Other"),"query_keys":sorted({k for k,v in parse_qsl(urlsplit(url).query) if not SENSITIVE.search(k)})}
            def on_response(ev):
                rid=ev["requestId"];resp=ev["response"];url=resp["url"]
                if not candidate_url(url,fixture):return
                rec={**current.get(rid,{"page":u,"phase":phase,"endpoint":endpoint(url),"request_id":rid}),"type":ev.get("type","Other"),"status":resp["status"],"mime":resp.get("mimeType","")}
                responses[rid]=(rec,url)
                if resp["status"] in (403,429):paused.add(urlsplit(url).scheme+"://"+urlsplit(url).netloc)
            cdp.on("Network.requestWillBeSent",on_request)
            cdp.on("Network.responseReceived",on_response)
            cdp.on("Network.loadingFinished",lambda ev:finished.add(ev["requestId"]))
            report={"page":u,"state":"attempted"}
            try:
                r=page.goto(u,wait_until="domcontentloaded",timeout=18000)
                page.wait_for_timeout(1800 if fixture else 4500)
                report.update(status=r.status if r else None,title=page.title(),final_url=endpoint(page.url))
                report["state"]="observed" if r and 200<=r.status<300 else "http_error"
                report["document_structure"]=page.evaluate("""()=>({scripts:document.scripts.length,externalScriptHosts:[...new Set([...document.scripts].filter(s=>s.src).map(s=>{try{return new URL(s.src).hostname}catch{return ""}}))],links:document.querySelectorAll("a[href]").length,buttons:document.querySelectorAll("button").length,forms:document.forms.length})""")
                if report["state"]=="observed":
                    rows=page.locator("a[href],nav button,[role=tab],header button").evaluate_all("""els=>els.slice(0,250).map(e=>({label:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,140),href:e.getAttribute('href'),role:e.getAttribute('role'),tag:e.tagName}))""")
                    for row in rows:
                        if not row["label"]:continue
                        target=urljoin(page.url,row["href"]) if row.get("href") else None
                        menus.append({"page":u,"label":row["label"],"target":endpoint(target) if target and candidate_url(target,fixture) else None,"tag":row["tag"],"role":row["role"]})
                        if target and candidate_url(target,fixture):
                            p=urlsplit(target)
                            if not p.query and not p.fragment and (fixture and p.path=="/category" or not fixture and p.path.startswith("/products/")) and target not in visited and target not in queue:queue.append(target)
                    if fixture:
                        phase="load_button"
                        page.get_by_role("button",name="Load").click(timeout=4000)
                        page.wait_for_timeout(700)
                if not fixture:time.sleep(1)
            except Exception as e:report.update(state="error",error_type=type(e).__name__)
            for rid,(rec,url) in responses.items():
                if rid in finished and rec["type"] in ("XHR","Fetch") and rec["status"]==200 and "json" in rec["mime"].lower() and permitted(url):
                    try:
                        body=cdp.send("Network.getResponseBody",{"requestId":rid})
                        if not body.get("base64Encoded") and len(body.get("body",""))<=1000000:rec["schema"]=shape(json.loads(body["body"]))
                    except Exception:rec["schema_status"]="unavailable"
                events.append(rec)
            report["denied_resources"]=[{"reason":k[0],"type":k[1],"host":k[2],"count":v} for k,v in denied.most_common(30)]
            report["request_failures"]=[{"type":k[0],"reason":k[1],"count":v} for k,v in failures.most_common(20)]
            report["page_errors"]=dict(page_errors)
            report["policy_status"]=dict(policy_status)
            reports.append(report);ctx.close()
        browser.close()
    dedup={json.dumps(x,sort_keys=True,ensure_ascii=False):x for x in menus}
    unique_navigation={(m["label"],m["target"]) for m in dedup.values() if m["target"]}
    apis=[e for e in events if e["type"] in ("XHR","Fetch")]
    return {"reports":reports,"menus":list(dedup.values()),"events":events,"api_candidates":apis,"pending":[u for u in queue if u not in visited],"paused_origins":sorted(paused),"counts":{"pages_attempted":len(visited),"pages_observed":sum(r["state"]=="observed" for r in reports),"menu_candidates":len(dedup),"unique_label_target_pairs":len(unique_navigation),"xhr_fetch":len(apis),"json_schemas":sum("schema" in e for e in apis)}}

def main():
    a=argparse.ArgumentParser();a.add_argument("--mode",choices=["fixture","live"],required=True);args=a.parse_args()
    if args.mode=="fixture":
        srv=ThreadingHTTPServer(("127.0.0.1",0),Fixture);threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:result=observe(["http://127.0.0.1:"+str(srv.server_port)+"/"],True,3)
        finally:srv.shutdown()
        state="PASS" if result["counts"]["menu_candidates"] and result["counts"]["json_schemas"] and any(e.get("phase")=="load_button" and "schema" in e for e in result["events"]) else "FAILED"
    else:
        source=json.loads(Path("naver-place-analysis/inputs/static_evidence.json").read_text())
        seeds=["https://map.naver.com/","https://m.map.naver.com/"]+[r["route"] for r in source["routes"] if "/products/" in r["route"]]
        result=observe(seeds,False,8)
        state="PARTIAL" if result["counts"]["pages_observed"] else "BLOCKED"
    result.update(mode=args.mode,state=state,coverage_complete=False)
    write(args.mode+"_observation",result)
    print(json.dumps({"mode":args.mode,"state":state,"counts":result["counts"],"reports":result["reports"],"paused_origins":result["paused_origins"]},ensure_ascii=False))
    if args.mode=="fixture" and state!="PASS":raise SystemExit(1)
if __name__=="__main__":main()
