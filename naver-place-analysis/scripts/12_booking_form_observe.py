"""Read-only public navigation from APK-confirmed booking routes; inventory visible UI only.
No login, reservation submission, private API replay, synthetic headers or credentials."""
import json,re,time
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin
from urllib.robotparser import RobotFileParser
import requests
from playwright.sync_api import sync_playwright
OUT=Path("output");OUT.mkdir(exist_ok=True)
HOSTS={"booking.map.naver.com","booking.naver.com","m.booking.naver.com","m.place.naver.com","place.naver.com"}
SEEDS=["https://booking.map.naver.com/products/"+s for s in ("program","leisure","travel","fine-dining","restaurant","magazines")]
UA="HitelPlaceStructureResearch/1.0"
policies={};policy_status={};paused=set()
def public_url(u):
    p=urlsplit(u)
    if p.scheme!="https" or p.hostname not in HOSTS or p.username or p.password:return None
    return urlunsplit((p.scheme,p.netloc,p.path,"",""))
def permit(u):
    if not public_url(u):return False
    p=urlsplit(u);origin=p.scheme+"://"+p.netloc
    if origin in paused:return False
    if origin not in policies:
        try:
            r=requests.get(origin+"/robots.txt",headers={"User-Agent":UA},timeout=8,allow_redirects=False)
            policy_status[origin]=r.status_code
            rp=RobotFileParser()
            if r.status_code==200:rp.parse(r.text.splitlines());policies[origin]=rp
            else:policies[origin]=None
        except requests.RequestException as e:
            policy_status[origin]=type(e).__name__;policies[origin]=None
    return bool(policies[origin] and policies[origin].can_fetch(UA,u))
def save(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
# Record the control structure only; never record user-entered values, hidden fields, or raw business payloads.
JS="""()=>{const vis=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden';
const tidy=s=>(s||'').replace(/\\s+/g,' ').trim().slice(0,100);
const names=e=>tidy(e.getAttribute('aria-label')||Array.from(e.labels||[]).map(l=>l.innerText).join(' ')||e.getAttribute('placeholder')||'');
return {headings:[...document.querySelectorAll('h1,h2,h3,[role=heading]')].filter(vis).map(e=>({tag:e.tagName,text:tidy(e.innerText)})).slice(0,60),
controls:[...document.querySelectorAll('input:not([type=hidden]),select,textarea,[role=combobox],[role=spinbutton],[role=radio],[role=checkbox]')].filter(vis).map(e=>({tag:e.tagName,type:e.getAttribute('type')||e.getAttribute('role')||e.tagName.toLowerCase(),label:names(e),required:e.required===true||e.getAttribute('aria-required')==='true',disabled:e.disabled===true||e.getAttribute('aria-disabled')==='true',min:e.getAttribute('min'),max:e.getAttribute('max'),optionCount:e.tagName==='SELECT'?e.options.length:null})).slice(0,100),
buttons:[...document.querySelectorAll('button,[role=button],[role=tab]')].filter(vis).map(e=>({label:tidy(e.innerText||e.getAttribute('aria-label')),role:e.getAttribute('role')||'button',disabled:e.disabled===true||e.getAttribute('aria-disabled')==='true'})).slice(0,100),
links:[...document.querySelectorAll('a[href]')].filter(vis).map(e=>({url:e.href,label:tidy(e.innerText||e.getAttribute('aria-label'))})).slice(0,150),
structure:{forms:document.forms.length,sections:document.querySelectorAll('main,section,article,[role=region]').length}}}"""
# Only visible link navigation; strip URL query parameters from reports, do not guess URL paths.
def candidate(link):
    u=link.get("url","");p=urlsplit(u)
    if not public_url(u) or p.query or p.fragment:return False
    if re.search(r"(login|logout|confirm|payment|checkout|cancel|delete|order|account|mybooking|receipt)",p.path,re.I):return False
    if p.hostname in {"booking.naver.com","m.booking.naver.com"}:
        return bool(re.match(r"^/booking/[0-9]+/(bizes|bizitem)/[0-9]+(?:/items/[0-9]+)?/?$",p.path))
    if p.hostname in {"m.place.naver.com","place.naver.com"}:
        return bool(re.match(r"^/(restaurant|place|hairshop|hospital|accommodation|attraction)/[0-9]+(?:/(home|booking|room))?/?$",p.path))
    return p.hostname=="booking.map.naver.com" and p.path.startswith("/products/") and p.path not in [urlsplit(s).path for s in SEEDS]
reports=[]; edges=[]; seen=set()
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in SEEDS:
        queue=[(seed,0,None)]
        for _ in range(3):
            if not queue:break
            u,depth,parent=queue.pop(0)
            if u in seen:continue
            seen.add(u);r={"category_route":seed,"url":public_url(u),"depth":depth,"parent":parent}
            reports.append(r)
            if not permit(u):r["state"]="policy_unavailable_or_disallowed";continue
            ctx=browser.new_context(user_agent=UA,locale="ko-KR",viewport={"width":390,"height":844})
            page=ctx.new_page();blocked=[False]
            def response(x):
                p=urlsplit(x.url)
                if p.hostname in HOSTS and x.status in (401,403,429):
                    blocked[0]=True;paused.add(p.scheme+"://"+p.netloc)
            page.on("response",response)
            # Guard main-frame navigations, while normal page resources load normally.
            def guard(route):
                req=route.request
                if req.is_navigation_request() and req.frame==page.main_frame and not permit(req.url):
                    route.abort()
                else:route.continue_()
            page.route("**/*",guard)
            try:
                nav=page.goto(u,wait_until="domcontentloaded",timeout=25000)
                page.wait_for_timeout(2500)
                r["http_status"]=nav.status if nav else None
                if blocked[0]:r["state"]="access_denied";continue
                if not nav or not 200<=nav.status<300:r["state"]="http_error";continue
                data=page.evaluate(JS)
                r["state"]="observed";r["final_url"]=public_url(page.url)
                r["headings"]=data["headings"];r["controls"]=data["controls"];r["buttons"]=data["buttons"];r["structure"]=data["structure"]
                found=[]
                for link in data["links"]:
                    if candidate(link):
                        target=public_url(link["url"])
                        if target not in found:
                            found.append(target);edges.append({"category_route":seed,"from":public_url(u),"to":target,"evidence":"visible_anchor","depth":depth+1})
                r["public_candidate_links"]=len(found)
                if depth==0:queue.extend((x,1,public_url(u)) for x in found[:2] if x not in seen)
            except Exception as e:r["state"]="error";r["error_type"]=type(e).__name__
            finally:ctx.close()
            time.sleep(1)
    browser.close()
summary={"pages_attempted":len(reports),"pages_observed":sum(r["state"]=="observed" for r in reports),"visible_route_edges":len(edges),"detail_pages_observed":sum(r["state"]=="observed" and r["depth"]>0 for r in reports),"visible_input_controls":sum(len(r.get("controls",[])) for r in reports),"actual_complete_forms_verified":0,"policy_status":policy_status,"coverage_complete":False}
save("booking_ui_observations",reports);save("booking_route_edges",edges);save("booking_observation_summary",summary)
print(json.dumps(summary,ensure_ascii=False))
