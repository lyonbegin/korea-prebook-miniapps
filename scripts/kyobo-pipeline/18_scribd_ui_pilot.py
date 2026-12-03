"""One user-directed public Scribd search UI smoke test.
No direct API replay, downloads, login, or access-control bypass.
Save only public search-result metadata and diagnostic status.
"""
import json,sqlite3,re,time
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from importlib.util import spec_from_file_location,module_from_spec
from playwright.sync_api import sync_playwright

out=Path("scribd-out");out.mkdir(exist_ok=True)
spec=spec_from_file_location("pool",Path(__file__).with_name("16_scribd_candidate_pool.py"))
pool=module_from_spec(spec);spec.loader.exec_module(pool)
db=sqlite3.connect(out/"scribd_pool.sqlite3")
report={"search_submissions":0,"responses_observed":[],"saved_candidates":0,"pdf_downloads":0,"status":"not_started"}
row=db.execute("SELECT query_key,query FROM jobs WHERE status='pending' AND attempts=0 ORDER BY rowid LIMIT 1").fetchone()
if row:
    q,title=row
    report["query"]=title
    responses=[];blocked=[];start=False
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            ctx=browser.new_context(accept_downloads=False,locale="ko-KR")
            page=ctx.new_page()
            def response(resp):
                p=urlsplit(resp.url)
                if p.hostname not in ("www.scribd.com","scribd.com"):return
                if resp.status in (401,403,429) and (resp.request.resource_type=="document" or "search" in p.path):
                    blocked.append(resp.status)
                if start and "search" in p.path.lower():
                    mime=resp.headers.get("content-type","").split(";")[0]
                    report["responses_observed"].append({"path":p.path,"http_status":resp.status,"mime":mime,"method":resp.request.method})
                    if resp.status==200 and "json" in mime:responses.append(resp)
            page.on("response",response)
            res=page.goto("https://www.scribd.com/",wait_until="domcontentloaded",timeout=30000)
            report["landing_http"]=res.status if res else None
            page.wait_for_timeout(1500)
            if blocked:raise RuntimeError("access_restricted")
            selectors=['input[type="search"]','input[placeholder*="Search" i]','input[aria-label*="Search" i]','input[placeholder*="검색"]','input[name="query"]']
            field=None
            def find_field():
                for selector in selectors:
                    loc=page.locator(selector)
                    for i in range(min(loc.count(),5)):
                        if loc.nth(i).is_visible() and loc.nth(i).is_editable():return loc.nth(i)
                return None
            field=find_field()
            if field is None:
                for selector in ['button[aria-label*="search" i]','a[aria-label*="search" i]','button[aria-label*="검색"]']:
                    loc=page.locator(selector)
                    if loc.count() and loc.first.is_visible():
                        loc.first.click(timeout=4000);page.wait_for_timeout(1000);field=find_field();break
            if field is None:
                report["landing_title"]=page.title()[:150]
                raise RuntimeError("public_search_input_not_found")
            start=True
            field.fill(title,timeout=5000)
            field.press("Enter",timeout=5000)
            report["search_submissions"]=1
            db.execute("UPDATE jobs SET attempts=attempts+1 WHERE query_key=?",(q,));db.commit()
            payload=None
            for _ in range(30):
                if blocked:break
                for resp in list(responses):
                    try:
                        obj=resp.json()
                        actual=pool.key(obj.get("originalQuery") or obj.get("query"))
                        if actual==q and isinstance(obj["results"]["documents"]["content"]["documents"],list):
                            payload=obj;break
                    except (KeyError,TypeError,ValueError):continue
                    except Exception:continue
                if payload is not None:break
                page.wait_for_timeout(500)
            try:
                page.screenshot(path=str(out/"scribd_search_screen.png"),full_page=True,timeout=10000)
                (out/"scribd_search_page.html").write_text(page.content(),encoding="utf-8")
                report["diagnostic_capture"]="saved"
            except Exception as capture_error:
                report["diagnostic_capture"]=type(capture_error).__name__
            if blocked:raise RuntimeError("access_restricted")
            if payload is None:
                report["final_path"]=urlsplit(page.url).path
                report["final_title"]=page.title()[:150]
                raise RuntimeError("matching_search_json_not_observed")
            rows=pool.top10(payload)
            report["returned_document_count"]=len(payload["results"]["documents"]["content"]["documents"])
            for x in rows:
                url=urljoin("https://www.scribd.com/",x.get("reader_url") or "")
                p=urlsplit(url)
                if p.scheme!="https" or p.hostname not in ("www.scribd.com","scribd.com") or not re.match(r"^/document/\d+(?:/|$)",p.path):continue
                clean_url="https://"+p.hostname+p.path
                db.execute("INSERT OR REPLACE INTO candidates VALUES(?,?,?,?,?,?,?,?,?)",(q,x["document_id"],x["result_rank"],x["title"],clean_url,x["page_count"],x["description"],x["image_url"],"not_reviewed"))
                report["saved_candidates"]+=1
            if rows and not report["saved_candidates"]:raise RuntimeError("document_links_not_validated")
            report["status"]="candidates_ready" if report["saved_candidates"] else "no_result"
            db.execute("UPDATE jobs SET status=?,last_error=NULL WHERE query_key=?",(report["status"],q));db.commit()
            ctx.close();browser.close()
    except Exception as exc:
        report["status"]=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        report["blocked_statuses"]=blocked
        db.execute("UPDATE jobs SET last_error=? WHERE query_key=?",(report["status"],q));db.commit()
else:report["status"]="no_unattempted_queries"
(out/"scribd_ui_pilot.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
db.close()
