"""Incremental title-first Kyobo catalog worker using verified public navigation.
Resume previous artifacts; keep all observed titles, category membership and rank.
Stop on access errors; no credential or protection bypass.
"""
import json,os,re,time,sqlite3
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,urlencode
from urllib.robotparser import RobotFileParser
from collections import defaultdict
from datetime import datetime,timezone
import requests
from playwright.sync_api import sync_playwright

out=Path("catalog-out");out.mkdir(exist_ok=True)
prior=Path("prior"); origin="https://store.kyobobook.co.kr"
route_file=Path("diagnostics/page_targets.json")
targets=json.loads(route_file.read_text())
records=json.loads((prior/"catalog_records.json").read_text()) if (prior/"catalog_records.json").exists() else json.loads((prior/"normalized_catalog.json").read_text())
state=json.loads((prior/"catalog_state.json").read_text()) if (prior/"catalog_state.json").exists() else {"pages":{},"exhausted":[],"errors":{}}
pages=state["pages"];exhausted=set(state["exhausted"]);errors=state["errors"]
for x in records:
    if x.get("rank_verified") and x.get("api_page"):
        pages.setdefault(x["category_url"],[])
        if x["api_page"] not in pages[x["category_url"]]:pages[x["category_url"]].append(x["api_page"])
routes=[]
for x in targets:
    u=x["url"];p=urlsplit(u)
    if p.scheme=="https" and p.netloc=="store.kyobobook.co.kr" and re.fullmatch(r"/category/(domestic|foreign|ebook)/[0-9A-Za-z]+/all",p.path):
        routes.append(u)
routes=sorted(set(routes),key=lambda u:(len(urlsplit(u).path.split("/")[-2]),u))
ua="CatalogStructureResearch/1.0"
policy=RobotFileParser(); rr=requests.get(origin+"/robots.txt",headers={"User-Agent":ua},timeout=15,allow_redirects=False)
if rr.status_code==200:policy.parse(rr.text.splitlines())
def allowed(u):
    p=urlsplit(u)
    return rr.status_code==200 and p.scheme=="https" and p.netloc=="store.kyobobook.co.kr" and policy.can_fetch(ua,u)
def val(v):
    return str(v).strip()[:500] if isinstance(v,(str,int)) and not isinstance(v,bool) else ""
def normisbn(v):
    s=re.sub(r"[\s-]","",val(v))
    return s if re.fullmatch(r"97[89]\d{10}",s) and sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(s))%10==0 else ""
def extract(data,seed,q):
    rows=data.get("data",{}).get("tabContents")
    if not isinstance(rows,list):raise ValueError("catalog_array_missing")
    page=int(q["page"][0]);per=int(q["per"][0]);result=[]
    for i,row in enumerate(rows,1):
        p=row.get("productInfo") or {}
        title=val(p.get("cmdtName"))
        if not title:continue
        product=val(p.get("saleCmdtid"));code=val(p.get("cmdtcode"));isbn=normisbn(p.get("isbn"))
        identity="product:"+product if product else "code:"+code if code else "isbn:"+isbn if isbn else "observation:"+seed+":"+str((page-1)*per+i)
        result.append({"identity_key":identity,"category_url":seed,"rank":(page-1)*per+i,"rank_verified":True,"api_page":page,"api_per":per,"api_sort":"sel","response_position":i,"title":title,"contributor_display":val(p.get("chrcName")),"publisher":val(p.get("pbcmName")),"isbn":isbn,"isbn_candidate":normisbn(code),"sale_product_id":product,"product_code":code,"release_date":val(p.get("rlseDate")),"category_code_observed":q.get("saleCmdtClstCode",[""])[0],"observed_at":datetime.now(timezone.utc).isoformat()})
    return result,len(rows)
attempted=[];budget=min(60,max(1,int(os.getenv("CATALOG_PAGE_BUDGET","30"))));stop=False
# First page of every known eligible category before deeper ranks.
def next_page(u):
    known=set(pages.get(u,[]));n=1
    while n in known:n+=1
    return n
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    ctx=browser.new_context()
    for seed in sorted(routes,key=lambda u:(u in errors,next_page(u),len(urlsplit(u).path.split("/")[-2]),u)):
        if len(attempted)>=budget or stop:break
        if seed in exhausted:continue
        n=next_page(seed);url=seed+"?"+urlencode({"page":n,"sort":"sel"})
        item={"url":seed,"page":n,"status":"pending"};attempted.append(item)
        if not allowed(url):item["status"]="policy_denied";errors[seed]=item["status"];continue
        page=ctx.new_page();matches=[];blocked=[False]
        def response(resp):
            p=urlsplit(resp.url)
            if p.netloc=="store.kyobobook.co.kr" and resp.status in (401,403,429):blocked[0]=True
            if p.netloc=="store.kyobobook.co.kr" and p.path=="/api/gw/pdt/v2/category/all" and resp.request.method=="GET":
                q=parse_qs(p.query)
                if q.get("sort")==["sel"] and q.get("page")==[str(n)]:
                    matches.append((resp,q))
        page.on("response",response)
        try:
            res=page.goto(url,wait_until="domcontentloaded",timeout=25000)
            if res and res.status in (401,403,429):blocked[0]=True
            for _ in range(10):
                if matches or blocked[0]:break
                page.wait_for_timeout(500)
            if blocked[0]:stop=True;raise RuntimeError("access_or_rate_limit")
            if not matches and n==1 and allowed(seed):
                page.goto(seed,wait_until="domcontentloaded",timeout=25000)
                loc=page.get_by_text("판매량순",exact=True)
                if not blocked[0] and loc.count() and loc.first.is_visible():
                    loc.first.click(timeout=4000)
                    for _ in range(12):
                        if matches or blocked[0]:break
                        page.wait_for_timeout(500)
            if blocked[0]:stop=True;raise RuntimeError("access_or_rate_limit")
            if not matches:raise RuntimeError("verified_catalog_response_missing")
            resp,q=matches[-1]
            if resp.status!=200 or not allowed(resp.url):raise RuntimeError("catalog_response_not_permitted")
            # Require category identifier to match observed route before preserving rank.
            segments=urlsplit(seed).path.split("/")
            expected=segments[-2] if segments[-1]=="all" else segments[-1]
            if q.get("saleCmdtClstCode",[""])[0]!=expected:raise RuntimeError("category_code_unverified")
            result,count=extract(resp.json(),seed,q)
            if count and not result:raise RuntimeError("no_title_fields")
            records=[x for x in records if not (x.get("category_url")==seed and x.get("api_page")==n)]+result
            pages.setdefault(seed,[]).append(n);errors.pop(seed,None)
            if count<int(q["per"][0]):exhausted.add(seed)
            item.update(status="saved",rows=len(result),response_count=count)
        except Exception as exc:
            item["status"]=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__;errors[seed]=item["status"]
        finally:page.close()
        time.sleep(3)
    ctx.close();browser.close()
state["exhausted"]=sorted(exhausted)
for n,v in [("catalog_records",records),("catalog_state",state),("catalog_attempts",attempted),("catalog_routes",routes)]:
    (out/(n+".json")).write_text(json.dumps(v,ensure_ascii=False,indent=2))
db=sqlite3.connect(out/"catalog.sqlite3")
db.executescript("CREATE TABLE IF NOT EXISTS books(identity_key TEXT PRIMARY KEY,title TEXT,metadata_json TEXT);CREATE TABLE IF NOT EXISTS rankings(category_url TEXT,rank INTEGER,identity_key TEXT,PRIMARY KEY(category_url,rank));")
for x in records:
    ident=x.get("identity_key") or "product:"+str(x.get("sale_product_id") or x.get("product_code") or (x["category_url"]+":"+str(x.get("rank"))))
    db.execute("INSERT OR REPLACE INTO books VALUES (?,?,?)",(ident,x["title"],json.dumps(x,ensure_ascii=False)))
    if x.get("rank_verified"):db.execute("INSERT OR REPLACE INTO rankings VALUES (?,?,?)",(x["category_url"],x["rank"],ident))
db.commit()
summary={"eligible_routes":len(routes),"all_discovered_urls":len(targets),"pages_saved_this_run":sum(a["status"]=="saved" for a in attempted),"new_rows":sum(a.get("rows",0) for a in attempted),"catalog_rows":len(records),"unique_books":db.execute("SELECT COUNT(*) FROM books").fetchone()[0],"categories_with_pages":len(pages),"categories_exhausted":len(exhausted),"remaining_routes":len(set(routes)-exhausted),"access_stopped":stop,"attempted":len(attempted),"errors":sum(a["status"]!="saved" for a in attempted),"excluded_non_catalog_tabs":len(targets)-len(routes)}
db.close()
(out/"catalog_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False))
