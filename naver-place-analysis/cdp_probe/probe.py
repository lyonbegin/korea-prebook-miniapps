"""M0 only: one Chrome tab, passive CDP XHR/Fetch observation.
No direct provider API calls, request replay, authentication, or bulk data collection.
Public navigation and body inspection are subject to robots policy; only structural metadata is persisted.
"""
import argparse, base64, collections, json, re, subprocess, tempfile, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qsl
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright
from response_contract import inspect_body,operation_names

SENSITIVE=re.compile(r"token|cookie|secret|password|email|phone|session|user|account|authorization|credential|address|name",re.I)
OP=re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,100}$")
OUT=Path("output/cdp-probe")
QUERIES=["마곡동 음식점","마곡동 미용실","등촌동 음식점"]
KNOWN={"searchPlace","searchNearByPlace","placeList","GetPlace","PlaceDetail","MenuSheetPlaceDetail","BookingTabShortCutGroup","BookingTabShortCutLayout","BookingTabComponentLayout","BookingTabComponent","BookingTabHomeBanner","BookingTabSearchPageShortCut","BookingTabSearchFilterShortCut"}
def endpoint(url):
    p=urlsplit(url)
    # Suppress path segments likely to be identifiers or tokens.
    path="/".join(":id" if re.fullmatch(r"\d{5,}|[a-fA-F0-9-]{20,}",s) or len(s)>100 else s for s in p.path.split("/"))
    if p.hostname=="webview-sdk-api.map.naver.com" and path.startswith("/v2/init/"):path="/v2/init/:id"
    return p.scheme+"://"+p.netloc+path
def shape(v,depth=0):
    if depth>=9:return type(v).__name__
    if isinstance(v,dict):
        return {k:shape(x,depth+1) for k,x in list(v.items())[:100] if isinstance(k,str) and not SENSITIVE.search(k) and len(k)<=100 and not re.fullmatch(r"\d+|[a-fA-F0-9-]{20,}",k)}
    if isinstance(v,list):return {"type":"array","count":len(v),"sample_shapes":[shape(x,depth+1) for x in v[:2]]}
    return type(v).__name__
def operation(v):
    if isinstance(v,dict):
        n=v.get("operationName")
        if isinstance(n,str) and OP.fullmatch(n):return n
    return None
def first_party(u,fixture):
    p=urlsplit(u);h=p.hostname or ""
    return (fixture and h=="127.0.0.1" and p.scheme=="http") or (not fixture and p.scheme=="https" and (h in {"map.naver.com","place.naver.com","booking.naver.com","instantsearch.naver.com"} or h.endswith((".map.naver.com",".place.naver.com",".booking.naver.com"))))
class Fixture(BaseHTTPRequestHandler):
    def send(self,body,mime):
        self.send_response(200);self.send_header("Content-Type",mime);self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.path=="/robots.txt":self.send(b"User-agent: *\nAllow: /\n","text/plain")
        elif self.path.startswith("/api"):self.send(b'{"data":{"placeList":{"businesses":{"items":[{"id":"fixture","category":"fixture"}]}}}}',"application/json")
        else:self.send("""<html><meta charset="utf-8"><input type="search" aria-label="장소 검색" id="q"><script>const q=document.querySelector('#q');q.addEventListener('input',()=>fetch('/api?query='+encodeURIComponent(q.value)));q.addEventListener('keydown',e=>{if(e.key==='Enter')fetch('/graphql',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({operationName:'placeList',variables:{query:q.value}})})});fetch('/api?category=food');fetch('/graphql',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({operationName:'placeList',variables:{category:'food'}})})</script></html>""".encode(),"text/html; charset=utf-8")
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length",0)))
        self.send(b'{"data":{"placeList":{"businesses":{"items":[{"id":"fixture","price":100}]}}}}',"application/json")
    def log_message(self,*a):pass
def run(mode):
    fixture=mode=="fixture";OUT.mkdir(parents=True,exist_ok=True)
    server=None
    if fixture:
        server=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        seeds=["http://127.0.0.1:"+str(server.server_port)+"/"]
    else:
        source=json.loads(Path("naver-place-analysis/inputs/static_evidence.json").read_text())
        seeds=["https://map.naver.com/p/","https://m.map.naver.com/"]+[x["route"] for x in source["routes"] if "/products/" in x["route"]]
    pages=[];rows=[];policy={};policies={};blocked=False;pending={};finished=[];current="";phase="initial";actions=[];search_done=False
    def permit(url):
        p=urlsplit(url);origin=p.scheme+"://"+p.netloc
        if not first_party(url,fixture):return False
        if origin not in policies:
            try:
                r=requests.get(origin+"/robots.txt",headers={"User-Agent":"HitelPlaceStructureResearch/1.0"},timeout=6,allow_redirects=False)
                policy[origin]=r.status_code;rp=RobotFileParser()
                if r.status_code==200:rp.parse(r.text.splitlines());policies[origin]=rp
                elif r.status_code in (404,410):rp.parse(["User-agent: *","Allow: /"]);policies[origin]=rp
                else:policies[origin]=None
            except requests.RequestException as e:policy[origin]=type(e).__name__;policies[origin]=None
        return bool(policies[origin] and policies[origin].can_fetch("HitelPlaceStructureResearch/1.0",url))
    with sync_playwright() as pw,tempfile.TemporaryDirectory() as profile:
        proc=subprocess.Popen([pw.chromium.executable_path,"--headless=new","--no-sandbox","--disable-dev-shm-usage","--remote-debugging-address=127.0.0.1","--remote-debugging-port=9555","--user-data-dir="+profile,"about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            browser=None
            for _ in range(40):
                try:
                    browser=pw.chromium.connect_over_cdp("http://127.0.0.1:9555",timeout=1000);break
                except Exception:time.sleep(.25)
            if browser is None:raise RuntimeError("CDP port 9555 unavailable")
            ctx=browser.contexts[0];page=ctx.pages[0];cdp=ctx.new_cdp_session(page)
            version=cdp.send("Browser.getVersion")
            cdp.send("Network.enable",{"maxTotalBufferSize":32000000,"maxResourceBufferSize":4000000,"maxPostDataSize":100000})
            def request(ev):
                raw=ev["request"];u=raw["url"];typ=ev.get("type")
                if typ not in ("XHR","Fetch") or not first_party(u,fixture):return
                rid=ev["requestId"]
                if rid in pending:
                    pending[rid]["body_state"]="redirected";pending.pop(rid,None)
                rec={"request_id":rid,"page":current,"phase":phase,"endpoint":endpoint(u),"method":raw["method"],"type":typ,"query_keys":sorted({k for k,v in parse_qsl(urlsplit(u).query) if not SENSITIVE.search(k)}),"request_seen":True,"response_seen":False,"loading_finished":False,"body_state":"not_received"}
                try:
                    v=json.loads(raw.get("postData",""));rec["request_shape"]=shape(v)
                    names=operation_names(v)
                    rec["operation_names"]=names
                    if len(names)==1:rec["operation_name"]=names[0]
                    rec["apk_operation_matches"]=[n for n in names if n in KNOWN]
                except (ValueError,TypeError):pass
                pending[rid]=rec;rows.append(rec)
            def response(ev):
                nonlocal blocked
                raw=ev["response"];rid=ev["requestId"];u=raw["url"]
                if first_party(u,fixture) and raw["status"] in (401,403,429):blocked=True
                if rid not in pending:return
                rec=pending[rid];rec.update(response_seen=True,status=raw["status"],mime=raw.get("mimeType",""),body_state="waiting_for_loading_finished")
                rec["_url"]=u
            def complete(ev):
                rid=ev["requestId"]
                if rid in pending:
                    pending[rid]["loading_finished"]=True;pending[rid]["encoded_bytes"]=ev.get("encodedDataLength",0);finished.append((rid,pending[rid]))
            def failed(ev):
                rid=ev["requestId"]
                if rid in pending:pending[rid].update(body_state="loading_failed",failure=ev.get("errorText",""))
            cdp.on("Network.requestWillBeSent",request);cdp.on("Network.responseReceived",response);cdp.on("Network.loadingFinished",complete);cdp.on("Network.loadingFailed",failed)
            # No blanket method interception: observe normal page-generated requests only.
            # Keep top-level navigation within permitted public pages, including redirects.
            def guard(route):
                req=route.request
                if req.is_navigation_request() and req.frame==page.main_frame and not permit(req.url):route.abort()
                else:route.continue_()
            page.route("**/*",guard)
            def drain():
                while finished:
                    rid,rec=finished.pop(0)
                    if not rec["response_seen"]:rec["body_state"]="missing_response";continue
                    if not 200<=rec["status"]<300:rec["body_state"]="non_success_status";continue
                    if blocked:rec["body_state"]="stopped_access_restriction";continue
                    if not permit(rec.get("_url","")):rec["body_state"]="body_policy_unavailable_or_disallowed";continue
                    if rec.get("encoded_bytes",0)>2000000:rec["body_state"]="size_limit";continue
                    try:
                        result=cdp.send("Network.getResponseBody",{"requestId":rid})
                        body=result.get("body","");body=base64.b64decode(body) if result.get("base64Encoded") else body
                        if len(body)>2000000:rec["body_state"]="size_limit";continue
                        try:v=json.loads(body)
                        except (ValueError,UnicodeError):rec["body_state"]="non_json";continue
                        rec["body_state"]="json_schema_saved"
                        contract=inspect_body(rec.get("_url",""),v)
                        rec["graphql_data_keys"]=contract["roots"]
                        rec["contract"]=contract
                        if not contract["roots"] and not contract["public_contracts"]:rec["response_shape"]=shape(v)
                    except Exception as e:rec["body_state"]="get_response_body_failed";rec["error_type"]=type(e).__name__
            def settle(seconds):
                end=time.monotonic()+seconds
                while time.monotonic()<end and not blocked:
                    page.wait_for_timeout(250);drain()
                drain()
            def find_search():
                selectors=['input[type="search"]','[role="searchbox"]','input[aria-label*="검색"]','input[placeholder*="검색"]','input[title*="검색"]']
                for frame in page.frames:
                    if not permit(frame.url):continue
                    for selector in selectors:
                        loc=frame.locator(selector)
                        for i in range(min(loc.count(),5)):
                            node=loc.nth(i)
                            if node.is_visible() and node.is_enabled() and node.is_editable():return node
                return None
            def open_search():
                for frame in page.frames:
                    if not permit(frame.url):continue
                    for label in ("검색","장소 검색","장소검색","검색하기"):
                        loc=frame.get_by_role("button",name=label,exact=True)
                        for i in range(min(loc.count(),3)):
                            node=loc.nth(i)
                            if node.is_visible() and node.is_enabled():
                                node.click(timeout=3000);settle(2);return True
                return False
            def search_ui(report):
                nonlocal phase,search_done
                node=find_search()
                if node is None and not blocked:
                    phase="open_search"
                    try:
                        if open_search():node=find_search()
                    except Exception as e:report["search_open_error"]=type(e).__name__
                if node is None:
                    report["search_state"]="no_visible_search_control";return
                report["search_state"]="search_control_found"
                for idx,q in enumerate(QUERIES):
                    if blocked:break
                    entry={"page":current,"query":q,"query_index":idx,"state":"attempted"};actions.append(entry)
                    try:
                        node=find_search()
                        if node is None:entry["state"]="search_control_not_available";break
                        phase="input:"+str(idx)
                        node.fill(q,timeout=3000);settle(2)
                        if blocked:entry["state"]="access_restriction";break
                        phase="search:"+str(idx)
                        node.press("Enter",timeout=4000);entry["state"]="search_submitted";settle(6 if not fixture else 1)
                        entry["query_requests"]=sum(x["page"]==current and x["phase"] in ("input:"+str(idx),"search:"+str(idx)) for x in rows)
                        entry["query_json_schemas"]=sum(x["page"]==current and x["phase"] in ("input:"+str(idx),"search:"+str(idx)) and x["body_state"]=="json_schema_saved" for x in rows)
                        search_done=True
                    except Exception as e:entry.update(state="search_action_error",error_type=type(e).__name__);break
                report["search_state"]="submitted" if search_done else report["search_state"]
            for u in seeds:
                if blocked:break
                current=endpoint(u);phase="initial";report={"page":current};pages.append(report)
                if not permit(u):report["state"]="navigation_policy_unavailable_or_disallowed";report["search_state"]="not_attempted_policy";continue
                try:
                    nav=page.goto(u,wait_until="domcontentloaded",timeout=18000);report["status"]=nav.status if nav else None
                    # bounded observation, drain completed bodies while the same tab is alive
                    end=time.monotonic()+ (3 if fixture else 7)
                    while time.monotonic()<end and not blocked:
                        page.wait_for_timeout(250);drain()
                    drain();report["state"]="observed" if nav and 200<=nav.status<300 else "http_error"
                    if report["state"]=="observed" and not blocked and not search_done:search_ui(report)
                except Exception as e:report.update(state="navigation_error",error_type=type(e).__name__)
                report["xhr_fetch_requests"]=sum(x["page"]==current for x in rows)
            for r in rows:r.pop("_url",None)
            inventory={}
            for r in rows:
                key=(r["method"],r["endpoint"],r.get("operation_name",""))
                g=inventory.setdefault(key,{"method":key[0],"endpoint":key[1],"operation_name":key[2],"request_count":0,"json_count":0,"status_counts":{},"body_states":{}})
                g["request_count"]+=1;g["json_count"]+=r["body_state"]=="json_schema_saved"
                for dest,k in [(g["status_counts"],str(r.get("status","none"))),(g["body_states"],r["body_state"])]:dest[k]=dest.get(k,0)+1
            summary={"mode":mode,"cdp_port":9555,"browser":version.get("product"),"protocol":version.get("protocolVersion"),"tabs_used":1,"pages_attempted":len(pages),"pages_observed":sum(x["state"]=="observed" for x in pages),"xhr_fetch_requests":len(rows),"xhr_fetch_responses":sum(x["response_seen"] for x in rows),"loading_finished":sum(x["loading_finished"] for x in rows),"json_schemas":sum(x["body_state"]=="json_schema_saved" for x in rows),"unique_endpoints":len(inventory),"body_states":dict(collections.Counter(x["body_state"] for x in rows)),"access_restriction":blocked,"policy_status":policy}
            summary["searches_submitted"]=sum(a["state"]=="search_submitted" for a in actions)
            summary["search_phase_requests"]=sum(r["phase"].startswith(("input:","search:")) for r in rows)
            summary["search_phase_json_schemas"]=sum(r["phase"].startswith(("input:","search:")) and r["body_state"]=="json_schema_saved" for r in rows)
            summary["search_phase_operations"]=sorted({r["operation_name"] for r in rows if r["phase"].startswith(("input:","search:")) and r.get("operation_name")})
            summary["observed_graphql_roots"]=sorted({k for r in rows for k in r.get("graphql_data_keys",[])})
            summary["public_contract_counts"]=dict(collections.Counter(c["kind"] for r in rows for c in r.get("contract",{}).get("public_contracts",[])))
            summary["place_list_records"]=sum(c["item_count"] for r in rows for c in r.get("contract",{}).get("public_contracts",[]) if c["kind"]=="placeList")
            summary["state"]="PLACE_LIST_OBSERVED" if summary["place_list_records"] else "NO_PLACE_LIST_OBSERVED"
            for name,data in [("summary",summary),("pages",pages),("xhr-events",rows),("endpoint-inventory",list(inventory.values())),("search-actions",actions)]:
                (OUT/(mode+"-"+name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
            print("SUMMARY "+json.dumps(summary,ensure_ascii=False))
            for g in inventory.values():print("ENDPOINT "+json.dumps(g,ensure_ascii=False))
            for p in pages:print("PAGE "+json.dumps(p,ensure_ascii=False))
            for a in actions:print("SEARCH "+json.dumps(a,ensure_ascii=False))
            if fixture and not (summary["searches_submitted"]==3 and summary["search_phase_json_schemas"]>=6 and summary["json_schemas"]>=2 and {r["method"] for r in rows if r["body_state"]=="json_schema_saved"}=={"GET","POST"}):raise RuntimeError("fixture GET/POST capture incomplete")
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
            if server:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--mode",required=True,choices=["fixture","live"]);run(p.parse_args().mode)
