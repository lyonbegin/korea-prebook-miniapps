"""Verify the visible public category sort behavior using normal browser navigation.
Do not replay private APIs or publish response bodies, credentials or session tokens.
"""
import json,re,time,hashlib
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright

out=Path("output");out.mkdir(exist_ok=True)
targets=json.loads(Path("diagnostics/page_targets.json").read_text())
known={t["url"] for t in targets}
seeds=[u for u in ["https://store.kyobobook.co.kr/category/domestic/01/all","https://store.kyobobook.co.kr/category/domestic/13/all"] if u in known]
ua="CatalogStructureResearch/1.0"
origin="https://store.kyobobook.co.kr"
r=requests.get(origin+"/robots.txt",headers={"User-Agent":ua},timeout=15,allow_redirects=False)
policy=RobotFileParser()
if r.status_code==200:policy.parse(r.text.splitlines())
def allowed(url):
    return r.status_code==200 and urlsplit(url).netloc=="store.kyobobook.co.kr" and policy.can_fetch(ua,url)
def public_sort(url):
    p=urlsplit(url)
    value=parse_qs(p.query).get("sort",[""])[0]
    return value if p.netloc=="store.kyobobook.co.kr" and p.path.startswith("/category/") and re.fullmatch("[A-Za-z0-9_-]{1,40}",value) else None
def snapshot(page):
    # Recognize actual product-detail links, including cover-image-only anchors.
    # Hash public item identifiers; don't publish book records.
    data=page.locator('a[href]').evaluate_all("""els=>els.filter(e=>e.getClientRects().length).map(e=>({href:e.getAttribute('href')||'',inMain:!!e.closest('main, [role=main], #contents, .container_wrapper'),hasText:!!(e.innerText||'').trim(),classes:typeof e.className==='string'?e.className:''}))""")
    seen=set(); rows=[]; types={}; detail_total=0
    for a in data:
        p=urlsplit(a["href"])
        if p.hostname and not (p.hostname=="kyobobook.co.kr" or p.hostname.endswith(".kyobobook.co.kr")):continue
        path=p.path
        parts=path.strip("/").split("/")
        prefix="/"+"/".join(parts[:1]) if parts and parts[0] else "/"
        types[prefix]=types.get(prefix,0)+1
        match=re.search(r"/(?:detail|product|goods)/([A-Za-z0-9_-]{5,40})(?:/|$)",path,re.I)
        if not match:continue
        detail_total+=1
        identifier=match.group(1)
        if identifier in seen:continue
        seen.add(identifier)
        rows.append(hashlib.sha256(identifier.encode()).hexdigest()[:16])
    return {"count":len(rows),"ordered_item_fingerprints":rows[:12],"public_page_sort":public_sort(page.url),"detail_link_count":detail_total,"visible_link_path_counts":dict(sorted(types.items(),key=lambda x:-x[1])[:15])}
def settled_snapshot(page,blocked):
    result=snapshot(page)
    samples=[result["count"]]
    for _ in range(5):
        if blocked[0] or result["count"]>=2:break
        page.wait_for_timeout(2000)
        result=snapshot(page);samples.append(result["count"])
    result["count_samples"]=samples
    return result
def settle(page):
    try:page.wait_for_load_state("networkidle",timeout=12000)
    except Exception:pass
    page.wait_for_timeout(1800)
reports=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds:
        rec={"page":seed,"status":"unverified","actions":[],"network":[]}
        reports.append(rec)
        if not allowed(seed):
            rec["reason"]="Public route not permitted";continue
        ctx=browser.new_context()
        page=ctx.new_page();cdp=ctx.new_cdp_session(page);cdp.send("Network.enable")
        phase=["initial"]; pending={}; blocked=[False]
        def req(ev):
            p=urlsplit(ev["request"]["url"])
            if p.hostname!="store.kyobobook.co.kr":return
            if ev.get("type") not in ("XHR","Fetch","Document"):return
            # Record public page sort state, not restricted endpoint query values.
            item={"phase":phase[0],"path":p.path,"method":ev["request"]["method"],"query_keys":sorted(parse_qs(p.query)),"public_page_sort":public_sort(ev["request"]["url"])}
            pending[ev["requestId"]]=item
            rec["network"].append(item)
        def response(ev):
            res=ev["response"];p=urlsplit(res["url"])
            if p.hostname=="store.kyobobook.co.kr" and res["status"] in (403,429):blocked[0]=True
            if ev["requestId"] in pending:pending[ev["requestId"]]["http_status"]=res["status"]
        cdp.on("Network.requestWillBeSent",req);cdp.on("Network.responseReceived",response)
        try:
            res=page.goto(seed,wait_until="domcontentloaded",timeout=30000);settle(page)
            rec["http_status"]=res.status if res else None
            if blocked[0]:rec["reason"]="HTTP 403/429";continue
            rec["initial"]=settled_snapshot(page,blocked)
            for phase_name,labels in [("recent",["신상품순","신간순","출간일순","최신순","신상품 순"]),("popularity",["판매량순","판매량 순"])]:
                phase[0]=phase_name
                clicked=False
                for label in labels:
                    loc=page.get_by_text(label,exact=True)
                    for i in range(min(loc.count(),10)):
                        node=loc.nth(i)
                        if not node.is_visible():continue
                        try:
                            node.click(timeout=4000);settle(page)
                            rec["actions"].append({"phase":phase_name,"label":label,"status":"clicked"})
                            rec[phase_name]=settled_snapshot(page,blocked);clicked=True
                        except Exception as exc:
                            rec["actions"].append({"phase":phase_name,"label":label,"status":type(exc).__name__})
                        if clicked:break
                    if clicked:break
                if not clicked:rec["actions"].append({"phase":phase_name,"status":"visible_control_not_found"})
                if blocked[0]:break
            rec["network_by_phase"]={p:{"requests":sum(e["phase"]==p for e in rec["network"]),"responses":sum(e["phase"]==p and "http_status" in e for e in rec["network"]),"http_status_counts":{str(code):sum(e["phase"]==p and e.get("http_status")==code for e in rec["network"]) for code in sorted({e["http_status"] for e in rec["network"] if "http_status" in e})}} for p in ("initial","recent","popularity")}
            before=rec.get("recent",rec["initial"]);after=rec.get("popularity",{})
            rec["order_changed"]=bool(before.get("count",0)>=2 and after.get("count",0)>=2 and before["ordered_item_fingerprints"]!=after["ordered_item_fingerprints"])
            rec["public_sort_changed"]=bool(after.get("public_page_sort") and after.get("public_page_sort")!=before.get("public_page_sort"))
            rec["status"]="public_ui_verified" if rec["order_changed"] and rec["public_sort_changed"] and not blocked[0] else "unverified"
        except Exception as exc:rec["reason"]=type(exc).__name__
        finally:ctx.close()
        if blocked[0]:break
        time.sleep(3)
    browser.close()
verified=[x for x in reports if x["status"]=="public_ui_verified"]
summary={"attempted_pages":len(reports),"public_ui_verified":len(verified),"observed_popularity_sort_values":sorted({x["popularity"]["public_page_sort"] for x in reports if x.get("popularity",{}).get("public_page_sort")}),"api_sort_verified":False,"book_records_collected":0,"status":"public_ui_verified" if len(verified)==len(seeds) and seeds else "partial_or_blocked","next_stage":"authorized source verification and ingestion"}
(out/"public_sort_evidence.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2))
(out/"sort_verification_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
for rec in reports:
    print("PAGE "+json.dumps({k:v for k,v in rec.items() if k!="network"},ensure_ascii=False))
