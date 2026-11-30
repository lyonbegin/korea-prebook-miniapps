"""Verify known catalog JSON fields and pagination via bounded public navigation.
No API replay, authentication, protected response capture or bulk collection.
"""
import json,re,time,sqlite3,base64
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,urlencode,urlunsplit
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright

out=Path("output");out.mkdir(exist_ok=True)
prior=json.loads(Path("verified/network_json_summary.json").read_text())
assert prior["popularity_samples"]>0
targets={x["url"]:x for x in json.loads(Path("diagnostics/page_targets.json").read_text())}
seeds=[u for u in ("https://store.kyobobook.co.kr/category/domestic/01/all","https://store.kyobobook.co.kr/category/domestic/13/all") if u in targets]
endpoint_path="/api/gw/pdt/v2/category/all"
origin="https://store.kyobobook.co.kr"
ua="CatalogStructureResearch/1.0"
r=requests.get(origin+"/robots.txt",headers={"User-Agent":ua},timeout=15,allow_redirects=False)
policy=RobotFileParser()
if r.status_code==200:policy.parse(r.text.splitlines())
def permitted(url):
    return r.status_code==200 and urlsplit(url).netloc=="store.kyobobook.co.kr" and urlsplit(url).scheme=="https" and policy.can_fetch(ua,url)
def text(v):
    return str(v).strip()[:250] if isinstance(v,(str,int)) and not isinstance(v,bool) else ""
def isbn(v):
    v=re.sub(r"[^0-9Xx]","",text(v))
    if len(v)==13 and v.isdigit() and sum(int(x)*(1 if i%2==0 else 3) for i,x in enumerate(v))%10==0:return v
    if len(v)==10 and v[:9].isdigit() and (v[-1].isdigit() or v[-1].upper()=="X") and sum((10-i)*(10 if x.upper()=="X" else int(x)) for i,x in enumerate(v))%11==0:return v.upper()
    return ""
def parse_rows(obj):
    rows=obj.get("data",{}).get("tabContents",[])
    if not isinstance(rows,list):return [],0
    result=[]
    for i,row in enumerate(rows,1):
        p=row.get("productInfo",{}) if isinstance(row,dict) else {}
        if not isinstance(p,dict):continue
        item={"response_position":i,"title":text(p.get("cmdtName")),"contributor_display":text(p.get("chrcName")),"publisher":text(p.get("pbcmName")),"isbn":isbn(p.get("isbn")),"product_code":text(p.get("cmdtcode")),"sale_product_id":text(p.get("saleCmdtid")),"release_date":text(p.get("rlseDate")),"product_category_code":text(p.get("saleCmdtClstCode"))}
        if item["title"] and (item["isbn"] or item["sale_product_id"] or item["product_code"]):result.append(item)
    return result,len(rows)
test={"data":{"tabContents":[{"productInfo":{"cmdtName":"fixture","isbn":"9780306406157","saleCmdtid":"test"}}]}}
assert parse_rows(test)[0][0]["isbn"]=="9780306406157"
observations=[];reports=[];records=[];stop=False
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds:
        rep={"category_url":seed,"status":"unverified","pages":[]};reports.append(rep)
        if not permitted(seed):rep["reason"]="public_page_policy_denied";continue
        ctx=browser.new_context();page=ctx.new_page();cdp=ctx.new_cdp_session(page)
        cdp.send("Network.enable",{"maxTotalBufferSize":24000000,"maxResourceBufferSize":4000000})
        pending={};done=set();blocked=[False];phase=["initial"]
        def req(ev):
            u=ev["request"]["url"];p=urlsplit(u)
            if p.netloc=="store.kyobobook.co.kr" and p.path==endpoint_path and ev["request"]["method"]=="GET":
                pending[ev["requestId"]]={"url":u,"phase":phase[0]}
        def resp(ev):
            res=ev["response"];p=urlsplit(res["url"])
            if p.hostname and p.hostname.endswith(".kyobobook.co.kr") and res["status"] in (403,429):blocked[0]=True
            if ev["requestId"] in pending:pending[ev["requestId"]].update({"status":res["status"],"mime":res.get("mimeType","")})
        cdp.on("Network.requestWillBeSent",req);cdp.on("Network.responseReceived",resp)
        cdp.on("Network.loadingFinished",lambda ev:done.add(ev["requestId"]))
        def settle():
            try:page.wait_for_load_state("networkidle",timeout=10000)
            except Exception:pass
            page.wait_for_timeout(2500)
        def harvest():
            found=[]
            for rid,x in list(pending.items()):
                if x.get("processed") or rid not in done or "status" not in x:continue
                x["processed"]=True
                p=urlsplit(x["url"]);q=parse_qs(p.query)
                event={"category_url":seed,"phase":x["phase"],"endpoint":origin+endpoint_path,"status":x["status"],"body_status":"not_read"}
                observations.append(event)
                if blocked[0] or x["status"]!=200 or "json" not in x["mime"].lower():continue
                if not permitted(x["url"]):event["body_status"]="source_policy_denied";continue
                event["observed_query"]={k:q[k][0] for k in ("page","per","saleCmdtClstCode","saleCmdtDvsnCode","soldOutExcludeYn","sort") if k in q and re.fullmatch(r"[A-Za-z0-9_-]{1,40}",q[k][0])}
                try:
                    b=cdp.send("Network.getResponseBody",{"requestId":rid})
                    raw=base64.b64decode(b["body"]) if b.get("base64Encoded") else b["body"]
                    if len(raw)>4000000:event["body_status"]="size_limit";continue
                    result,n=parse_rows(json.loads(raw))
                    event.update({"body_status":"parsed","array_count":n,"valid_rows":len(result),"valid_isbns":sum(bool(i["isbn"]) for i in result)})
                    if x["phase"]!="initial" and result:found.append((event,result))
                except Exception as e:event["body_status"]="parse_error:"+type(e).__name__
            return found
        try:
            page.goto(seed,wait_until="domcontentloaded",timeout=30000);settle();harvest()
            if blocked[0]:raise RuntimeError("access_stop")
            phase[0]="popularity_page_1"
            loc=page.get_by_text("판매량순",exact=True)
            visible=[loc.nth(i) for i in range(min(loc.count(),10)) if loc.nth(i).is_visible()]
            if not visible:raise RuntimeError("sort_control_missing")
            visible[0].click(timeout=4000);settle()
            first=harvest()
            for _ in range(3):
                if first or blocked[0]:break
                page.wait_for_timeout(2000);first+=harvest()
            public_url=page.url;u=urlsplit(public_url);pq=parse_qs(u.query)
            rep["public_sort"]=pq.get("sort",[None])[0]
            if blocked[0] or rep["public_sort"]!="sel" or not first:raise RuntimeError("first_page_unverified")
            first_event,first_rows=first[-1]
            rep["pages"].append(first_event)
            def record(event,rows):
                q=event.get("observed_query",{})
                try:page_no=int(q["page"]);per=int(q["per"])
                except (KeyError,ValueError):page_no=per=None
                for x in rows:
                    # No inferred global rank until pagination and sort are confirmed.
                    records.append({**x,"category_url":seed,"category_code_observed":q.get("saleCmdtClstCode"),"api_page":page_no,"api_per":per,"api_sort":q.get("sort"),"observed_at":datetime.now(timezone.utc).isoformat(),"rank_verified":False})
            record(first_event,first_rows)
            if u.scheme!="https" or u.netloc!="store.kyobobook.co.kr" or u.path!=urlsplit(seed).path:raise RuntimeError("unexpected_public_route")
            # Ordinary public page navigation, not direct API request.
            phase[0]="popularity_page_2"
            page2=urlunsplit((u.scheme,u.netloc,u.path,urlencode({"page":2,"sort":"sel"}),""))
            if not permitted(page2):raise RuntimeError("second_page_policy_denied")
            page.goto(page2,wait_until="domcontentloaded",timeout=30000);settle()
            second=harvest()
            for _ in range(3):
                if second or blocked[0]:break
                page.wait_for_timeout(2000);second+=harvest()
            if not second or blocked[0]:raise RuntimeError("second_page_unverified")
            second_event,second_rows=second[-1];rep["pages"].append(second_event);record(second_event,second_rows)
            a,b=first_event.get("observed_query",{}),second_event.get("observed_query",{})
            def ids(rows):return {x["sale_product_id"] or x["product_code"] or x["isbn"] for x in rows}
            same_category=bool(a.get("saleCmdtClstCode") and a.get("saleCmdtClstCode")==b.get("saleCmdtClstCode"))
            verified=bool(a.get("page")=="1" and b.get("page")=="2" and a.get("sort")==b.get("sort")=="sel" and a.get("per")==b.get("per") and same_category and ids(first_rows).isdisjoint(ids(second_rows)))
            rep["pagination_verified"]=verified
            rep["status"]="verified" if verified else "partial"
            if verified:
                for x in records:
                    if x["category_url"]==seed and x["api_page"] in (1,2):
                        x["rank"]=(x["api_page"]-1)*x["api_per"]+x["response_position"];x["rank_verified"]=True
        except Exception as e:rep["reason"]=str(e) if isinstance(e,RuntimeError) else type(e).__name__
        finally:ctx.close()
        if blocked[0]:stop=True;break
        time.sleep(3)
    browser.close()
# Diagnostic database only; contributor display is not independently verified authorship.
db=sqlite3.connect(out/"catalog_validation.sqlite3")
db.execute("CREATE TABLE IF NOT EXISTS observed_books(category_url TEXT,api_page INTEGER,response_position INTEGER,isbn TEXT,title TEXT,contributor_display TEXT,publisher TEXT,sale_product_id TEXT,rank INTEGER,rank_verified INTEGER)")
db.executemany("INSERT INTO observed_books VALUES (?,?,?,?,?,?,?,?,?,?)",[(x["category_url"],x["api_page"],x["response_position"],x["isbn"],x["title"],x["contributor_display"],x["publisher"],x["sale_product_id"],x.get("rank"),int(x["rank_verified"])) for x in records])
db.commit();db.close()
summary={"categories_attempted":len(reports),"pagination_verified":sum(bool(x.get("pagination_verified")) for x in reports),"observed_records":len(records),"valid_isbn_records":sum(bool(x["isbn"]) for x in records),"verified_rank_records":sum(x["rank_verified"] for x in records),"production_records":0,"status":"verified" if len(reports)==len(seeds) and all(x.get("pagination_verified") for x in reports) else "partial_or_blocked"}
for n,v in [("catalog_validation_summary",summary),("category_reports",reports),("catalog_records",records),("network_observations",observations)]:
    (out/(n+".json")).write_text(json.dumps(v,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
for rep in reports:print("CATEGORY "+json.dumps(rep,ensure_ascii=False))
if summary["status"]!="verified":raise SystemExit("Pagination and rank verification incomplete; evidence retained")
