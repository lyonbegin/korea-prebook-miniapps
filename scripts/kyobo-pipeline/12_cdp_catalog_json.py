"""Read permitted JSON returned during normal public page navigation; no DOM scraping,
direct API replay, credentials, private payloads or raw response publication."""
import json,re,time,base64
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from urllib.robotparser import RobotFileParser
from collections import Counter
import requests
from playwright.sync_api import sync_playwright

out=Path("output");out.mkdir(exist_ok=True)
targets=json.loads(Path("diagnostics/page_targets.json").read_text())
known={x["url"]:x for x in targets}
seeds=[u for u in ("https://store.kyobobook.co.kr/category/domestic/01/all","https://store.kyobobook.co.kr/category/domestic/13/all") if u in known]
ua="CatalogStructureResearch/1.0"
session=requests.Session();session.headers["User-Agent"]=ua
policies={}
def allowed(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in ("store.kyobobook.co.kr","www.kyobobook.co.kr","contents.kyobobook.co.kr"):return False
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
    p=urlsplit(url);return p.scheme+"://"+p.hostname+p.path
def field(k):
    return re.sub(r"[^a-z0-9]","",str(k).lower())
names={"title","booktitle","bookname","productname","prodname","cmdtname","cmdtnm","salecmdtname","salecmdtnm","goodsname","producttitle","cmdttitle","salecmdttitle","korcmdtname","cmdtfullnm","cmdtfullname"}
authors={"author","authors","authorname","authornames","authornm","writer","writername","writernm","chrcname","chrcnm","athrname","athrnm","authorinfo"}
publishers={"publisher","publishername","publishernm","pubname","pubnm","pbcmname","pbcmnm","publishingcompanyname"}
identifiers={"isbn","isbn13","isbn10","isbncode","barcode","cmdtid","salecmdtid","productid","bookid","cmdtcode","salecmdtcode","cmdtbarcode","productcode","prodid","prodcode"}
def small(v):
    if isinstance(v,(str,int)) and not isinstance(v,bool):return str(v).strip()[:250]
    return ""
def leaves(obj,path="",depth=0):
    if depth>8:return
    if isinstance(obj,dict):
        for k,v in obj.items():
            if re.search("token|cookie|secret|password|email|phone|session|account|member",str(k),re.I):continue
            p=path+"."+str(k) if path else str(k)
            if isinstance(v,(dict,list)):yield from leaves(v,p,depth+1)
            else:yield p,small(v)
    elif isinstance(obj,list):
        for v in obj[:3]:yield from leaves(v,path+"[]",depth+1)
def extract_product(row,idx):
    # The actual response is data.tabContents[].productInfo, not a flat array.
    product=row.get("productInfo")
    source=product if isinstance(product,dict) else row
    pairs=list(leaves(source))
    def pick(keys):
        for p,v in pairs:
            if v and field(p.split(".")[-1]) in keys:return v,p
        return "",None
    title,t=pick(names);identifier,i=pick(identifiers);author,a=pick(authors);publisher,p=pick(publishers)
    return {"response_position":idx,"title":title,"identifier":identifier,"author":author,"publisher":publisher,"field_paths":{k:v for k,v in {"title":t,"identifier":i,"author":a,"publisher":p}.items() if v}}
def array_evidence(obj,path="$",depth=0):
    if depth>18:return
    if isinstance(obj,dict):
        for k,v in obj.items():
            if re.search("token|cookie|secret|password|email|phone|session|account|member",str(k),re.I):continue
            yield from array_evidence(v,path+"."+str(k)[:80],depth+1)
    elif isinstance(obj,list):
        if obj and isinstance(obj[0],dict):
            fields=sorted({str(k)[:80] for row in obj[:5] if isinstance(row,dict) for k in row if not re.search("token|cookie|secret|password|email|phone|session|account|member",str(k),re.I)})
            nested_fields=sorted({p for row in obj[:3] if isinstance(row,dict) for p,v in leaves(row.get("productInfo",row))})[:180]
            products=[extract_product(row,idx) for idx,row in enumerate(obj[:3],1) if isinstance(row,dict)]
            sample=[p for p in products if p["title"] and p["identifier"]]
            yield {"json_path":path,"array_count":len(obj),"field_names":fields,"nested_product_fields":nested_fields,"bibliographic_candidate":bool(sample),"samples":sample}
        if obj:yield from array_evidence(obj[0],path+"[]",depth+1)

# Regression check for the exact observed nesting (synthetic data).
fixture={"data":{"tabContents":[{"productInfo":{"saleCmdtName":"fixture title","saleCmdtId":"fixture-id","authorName":"fixture author"}}]}}
check=next(a for a in array_evidence(fixture) if a["json_path"]=="$.data.tabContents")
assert check["samples"][0]["title"]=="fixture title" and check["samples"][0]["identifier"]=="fixture-id"
print("Nested productInfo regression check passed")
def flight_records(raw):
    """Decode plain JSON records embedded in React Flight without executing JS."""
    if isinstance(raw,bytes):raw=raw.decode("utf-8",errors="replace")
    records=[]; errors=0
    for line in raw.splitlines():
        m=re.match(r"^([0-9a-fA-F]+):(.*)$",line)
        if not m:continue
        value=m.group(2)
        # Only ordinary JSON object/array records; ignore modules, errors and text chunks.
        if not value.startswith(("{","[")):continue
        try:records.append((m.group(1),json.loads(value)))
        except (ValueError,RecursionError):errors+=1
    return records,errors

reports=[];observations=[];stop=False
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds:
        rep={"page":seed,"status":"unverified","public_sort":None};reports.append(rep)
        if not allowed(seed):rep["reason"]="page_policy_denied";continue
        ctx=browser.new_context();page=ctx.new_page();cdp=ctx.new_cdp_session(page)
        cdp.send("Network.enable",{"maxTotalBufferSize":24000000,"maxResourceBufferSize":4000000})
        pending={};finished=set();phase=["initial"];blocked=[False]
        def on_request(ev):
            req=ev["request"];u=req["url"];p=urlsplit(u)
            if p.hostname not in ("store.kyobobook.co.kr","www.kyobobook.co.kr","contents.kyobobook.co.kr"):return
            if ev.get("type") not in ("XHR","Fetch"):return
            pending[ev["requestId"]]={"page":seed,"phase":phase[0],"url":u,"endpoint":endpoint(u),"method":req["method"],"query_keys":sorted(parse_qs(p.query))}
        def on_response(ev):
            res=ev["response"];p=urlsplit(res["url"])
            if p.hostname in ("store.kyobobook.co.kr","www.kyobobook.co.kr","contents.kyobobook.co.kr") and res["status"] in (403,429):blocked[0]=True
            if ev["requestId"] in pending:
                pending[ev["requestId"]].update({"http_status":res["status"],"mime":res.get("mimeType","")})
        cdp.on("Network.requestWillBeSent",on_request)
        cdp.on("Network.responseReceived",on_response)
        cdp.on("Network.loadingFinished",lambda ev:finished.add(ev["requestId"]))
        def settle():
            try:page.wait_for_load_state("networkidle",timeout=10000)
            except Exception:pass
            page.wait_for_timeout(2000)
        def harvest():
            for rid,r in list(pending.items()):
                if rid not in finished or r.get("harvested") or "http_status" not in r:continue
                r["harvested"]=True
                record={k:v for k,v in r.items() if k not in ("url","harvested")}
                observations.append(record)
                if blocked[0]:record["body_status"]="stop_after_access_error";continue
                mime=r.get("mime","").lower()
                is_json="json" in mime
                is_public_flight=("text/x-component" in mime and endpoint(r["url"])==seed)
                if r["method"]!="GET" or r["http_status"]!=200 or not (is_json or is_public_flight):
                    record["body_status"]="unsupported_response_type";continue
                if not allowed(r["url"]):
                    record["body_status"]="source_policy_denied";continue
                try:
                    body=cdp.send("Network.getResponseBody",{"requestId":rid})
                    raw=base64.b64decode(body["body"]) if body.get("base64Encoded") else body["body"]
                    if len(raw)>4000000:record["body_status"]="size_limit";continue
                    if is_public_flight:
                        chunks,errors=flight_records(raw)
                        record["flight_json_records"]=len(chunks)
                        record["flight_decode_errors"]=errors
                        record["arrays"]=[a for key,obj in chunks for a in array_evidence(obj,"$flight."+key)][:80]
                        record["body_status"]="parsed_flight" if chunks else "flight_no_plain_json_records"
                    else:
                        obj=json.loads(raw)
                        record["arrays"]=list(array_evidence(obj))[:50]
                        record["body_status"]="parsed"
                except Exception as exc:record["body_status"]="parse_or_capture_error:"+type(exc).__name__
        try:
            res=page.goto(seed,wait_until="domcontentloaded",timeout=30000);settle();harvest()
            rep["http_status"]=res.status if res else None
            if not blocked[0]:
                phase[0]="popularity"
                loc=page.get_by_text("판매량순",exact=True)
                visible=[loc.nth(i) for i in range(min(loc.count(),10)) if loc.nth(i).is_visible()]
                if visible:
                    visible[0].click(timeout=4000);settle();harvest()
                    rep["public_sort"]=parse_qs(urlsplit(page.url).query).get("sort",[None])[0]
                    rep["status"]="network_observed"
                else:rep["reason"]="sort_control_not_found"
        except Exception as exc:rep["reason"]=type(exc).__name__
        finally:ctx.close()
        if blocked[0]:rep["reason"]="403_or_429_stop";stop=True;break
        time.sleep(3)
    browser.close()
samples=[{"page":r["page"],"phase":r["phase"],"endpoint":r["endpoint"],"json_path":a["json_path"],**s} for r in observations if r["phase"]=="popularity" for a in r.get("arrays",[]) for s in a["samples"]]
summary={"pages":len(reports),"observed_responses":len(observations),"body_status_counts":dict(Counter(r.get("body_status") for r in observations)),"parsed_json":sum(r.get("body_status")=="parsed" for r in observations),"parsed_flight":sum(r.get("body_status")=="parsed_flight" for r in observations),"flight_json_records":sum(r.get("flight_json_records",0) for r in observations),"catalog_array_candidates":sum(a["bibliographic_candidate"] for r in observations for a in r.get("arrays",[])),"popularity_samples":len(samples),"production_records":0,"api_sort_verified":False,"reports":reports}
for n,v in [("network_json_evidence",observations),("bibliographic_samples",samples),("network_json_summary",summary)]:
    (out/(n+".json")).write_text(json.dumps(v,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
for r in observations:
    if r["phase"]=="popularity":
        print("RESPONSE "+json.dumps({k:v for k,v in r.items() if k!="arrays"},ensure_ascii=False))
        print("ARRAY_SCHEMA "+json.dumps([{"json_path":a["json_path"],"array_count":a["array_count"],"field_names":a["field_names"],"nested_product_fields":a.get("nested_product_fields",[]),"bibliographic_candidate":a["bibliographic_candidate"]} for a in r.get("arrays",[])],ensure_ascii=False))
if not samples:raise SystemExit("No permitted bibliographic JSON sample; see response-specific reasons")
