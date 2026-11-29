"""Bounded public UI evidence, not an API replay or a bulk ingestion source."""
import json,re,time
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,urljoin
from urllib.robotparser import RobotFileParser
from datetime import datetime,timezone
import requests
from playwright.sync_api import sync_playwright

out=Path("output");out.mkdir(exist_ok=True)
targets=json.loads(Path("diagnostics/page_targets.json").read_text())
prior=json.loads(Path("sort-evidence/sort_verification_summary.json").read_text())
known={x["url"]:x for x in targets}
seeds=[u for u in ("https://store.kyobobook.co.kr/category/domestic/01/all","https://store.kyobobook.co.kr/category/domestic/13/all") if u in known]
assert prior["public_ui_verified"]==2 and "sel" in prior["observed_popularity_sort_values"],"Missing verified prior public sort"
ua="CatalogStructureResearch/1.0"
session=requests.Session();session.headers["User-Agent"]=ua
policies={}
def allowed(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in ("store.kyobobook.co.kr","product.kyobobook.co.kr"):return False
    origin=p.scheme+"://"+p.netloc
    if origin not in policies:
        try:
            r=session.get(origin+"/robots.txt",timeout=10,allow_redirects=False)
            rp=RobotFileParser()
            if r.status_code==200:rp.parse(r.text.splitlines());policies[origin]=rp
            else:policies[origin]=None
        except requests.RequestException:policies[origin]=None
    return bool(policies[origin] and policies[origin].can_fetch(ua,url))
def settle(page):
    try:page.wait_for_load_state("networkidle",timeout=10000)
    except Exception:pass
    page.wait_for_timeout(2000)
def snapshot(page):
    return page.evaluate("""() => {
      const visible=e=>!!e.getClientRects().length;
      const excluded=e=>!!e.closest('header,footer,nav,aside,[role=navigation],.swiper,.slick-slider,.carousel');
      const product=e=>{try { const u=new URL(e.href,location.href); return u.hostname.endsWith('.kyobobook.co.kr') && /^\\/detail\\/[A-Za-z0-9_-]+\\/?$/.test(u.pathname) ? u.origin+u.pathname : null; }catch{return null;}};
      const urls=e=>[...new Set([...e.querySelectorAll('a[href]')].filter(visible).map(product).filter(Boolean))];
      const candidates=[];
      for(const parent of document.querySelectorAll('ul,ol,[role=list],div[class*=prod_list],div[class*=product_list],div[class*=list_body],div[class*=list_wrap]')){
        if(!visible(parent)||excluded(parent))continue;
        const items=[...parent.children].filter(x=>visible(x)&&!excluded(x)).map(x=>({node:x,urls:urls(x)})).filter(x=>x.urls.length===1);
        const n=new Set(items.map(x=>x.urls[0])).size;
        if(n<5)continue;
        candidates.push({parent,items,n});
      }
      candidates.sort((a,b)=>b.n-a.n);
      const meta=candidates.slice(0,5).map(x=>({tag:x.parent.tagName,classes:String(x.parent.className).slice(0,160),unique_count:x.n,child_count:x.items.length}));
      if(!candidates.length)return {candidates:meta,records:[],reason:'repeated_product_list_not_found'};
      const best=candidates[0];
      const text=(e,s)=>[...e.querySelectorAll(s)].filter(visible).map(x=>(x.innerText||x.textContent||'').trim()).find(Boolean)||'';
      const records=[];const seen=new Set();
      for(const item of best.items){
        const url=item.urls[0]; if(seen.has(url))continue;seen.add(url);
        const e=item.node;
        const title=text(e,'.prod_name,.product_name,[itemprop=name],.prod_info a,.prod_info,.product_title,.book_title') ||
          [...e.querySelectorAll('a[href]')].filter(a=>product(a)===url&&visible(a)).map(a=>(a.innerText||'').trim()).find(s=>s.length>1&&s.length<200) || '';
        const author=text(e,'[itemprop=author],.author_name,.prod_author a,.prod_author');
        const publisher=text(e,'[itemprop=publisher],.publisher_name,.prod_publisher,.pub_name');
        records.push({display_position:seen.size,detail_url:url,title:title.slice(0,200),author_display:author.slice(0,150),publisher_display:publisher.slice(0,150)});
        if(records.length===3)break;
      }
      return {candidates:meta,selected_container:meta[0],records,reason:null};
    }""")
def valid_isbn(value):
    v=re.sub(r"[^0-9Xx]","",str(value or ""))
    if len(v)==13 and v.isdigit() and sum(int(x)*(1 if i%2==0 else 3) for i,x in enumerate(v))%10==0:return v
    if len(v)==10 and v[:9].isdigit() and (v[-1].isdigit() or v[-1].upper()=="X") and sum((10-i)*(10 if x.upper()=="X" else int(x)) for i,x in enumerate(v))%11==0:return v.upper()
    return ""
def detail(page,url):
    if not allowed(url):return {"status":"public_detail_not_permitted"}
    res=page.goto(url,wait_until="domcontentloaded",timeout=25000);settle(page)
    if not res or res.status!=200:return {"status":"http_error","http_status":res.status if res else None}
    values=page.evaluate("""() => {
      const meta=n=>document.querySelector('meta[property="'+n+'"],meta[name="'+n+'"]')?.content||'';
      const result={title:meta('og:title'),author:'',publisher:'',isbn:''};
      const walk=o=>{if(!o||typeof o!=='object')return;if(Array.isArray(o)){o.forEach(walk);return;}
        const types=Array.isArray(o['@type'])?o['@type']:[o['@type']];
        if(types.includes('Book')){
          const names=v=>[v].flat().map(x=>typeof x==='string'?x:x?.name).filter(Boolean).join(', ');
          result.title=o.name||result.title;result.author=names(o.author)||result.author;
          result.publisher=names(o.publisher)||result.publisher;result.isbn=o.isbn||result.isbn;
        }
        if(o['@graph'])walk(o['@graph']);if(o.mainEntity)walk(o.mainEntity);
      };
      for(const e of document.querySelectorAll('script[type="application/ld+json"]')){try{walk(JSON.parse(e.textContent));}catch{}}
      if(!result.isbn){
        for(const e of document.querySelectorAll('[itemprop=isbn], th, dt')){
          if(e.getAttribute('itemprop')==='isbn'){result.isbn=e.content||e.textContent;break;}
          if(/^ISBN(?:\\s*\\([^)]*\\))?$/i.test(e.textContent.trim())){result.isbn=e.nextElementSibling?.textContent||'';break;}
        }
      }
      return result;
    }""")
    values["isbn"]=valid_isbn(values.get("isbn"))
    for key in ("title","author","publisher"):values[key]=str(values.get(key) or "").strip()[:250]
    values["status"]="public_detail_observed"
    return values
reports=[];samples=[];stop=False
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for seed in seeds:
        rep={"page":seed,"status":"unverified","observed_at":datetime.now(timezone.utc).isoformat(),"samples":0}
        reports.append(rep)
        if not allowed(seed):rep["reason"]="route_not_permitted";continue
        ctx=browser.new_context();page=ctx.new_page()
        blocked=[False];network=[]
        cdp=ctx.new_cdp_session(page);cdp.send("Network.enable")
        def resp(ev):
            res=ev["response"];p=urlsplit(res["url"])
            if p.hostname and p.hostname.endswith(".kyobobook.co.kr"):
                if res["status"] in (403,429):blocked[0]=True
                if ev.get("type") in ("XHR","Fetch"):network.append({"path":p.path,"status":res["status"],"type":ev.get("type")})
        cdp.on("Network.responseReceived",resp)
        try:
            r=page.goto(seed,wait_until="domcontentloaded",timeout=30000);settle(page)
            rep["http_status"]=r.status if r else None
            if not blocked[0]:
                loc=page.get_by_text("판매량순",exact=True)
                visible=[loc.nth(i) for i in range(min(loc.count(),10)) if loc.nth(i).is_visible()]
                if visible:
                    visible[0].click(timeout=4000);settle(page)
                    rep["public_sort"]=parse_qs(urlsplit(page.url).query).get("sort",[None])[0]
                    if rep["public_sort"]=="sel" and not blocked[0]:
                        view=snapshot(page)
                        for _ in range(4):
                            if view["records"] or blocked[0]:break
                            page.wait_for_timeout(2000);view=snapshot(page)
                        rep["list_evidence"]={k:v for k,v in view.items() if k!="records"}
                        rep["samples"]=len(view["records"])
                        for row in view["records"]:
                            if row["title"]:
                                samples.append({**row,"source_page":seed,"sort_label":"판매량순","rank_verified":False,"observed_at":rep["observed_at"]})
                        rep["status"]="sample_observed" if view["records"] else "list_unverified"
        except Exception as exc:rep["reason"]=type(exc).__name__
        finally:
            rep["network_status_counts"]={str(s):sum(x["status"]==s for x in network) for s in sorted({x["status"] for x in network})}
            ctx.close()
        if blocked[0]:stop=True;rep["reason"]="403_or_429_stop";break
        time.sleep(3)
    # At most one publicly permitted product detail per sampled category.
    if not stop:
        for seed in seeds:
            row=next((s for s in samples if s["source_page"]==seed),None)
            if not row:continue
            if not allowed(row["detail_url"]):row["detail"]={"status":"public_detail_not_permitted"};continue
            ctx=browser.new_context();page=ctx.new_page()
            try:row["detail"]=detail(page,row["detail_url"])
            except Exception as exc:row["detail"]={"status":"error","reason":type(exc).__name__}
            finally:ctx.close()
            if row["detail"].get("http_status") in (403,429):break
            time.sleep(3)
    browser.close()
summary={"attempted_pages":len(reports),"list_samples":len(samples),"detail_samples":sum(x.get("detail",{}).get("status")=="public_detail_observed" for x in samples),"validated_isbn_samples":sum(bool(x.get("detail",{}).get("isbn")) for x in samples),"verified_rankings":0,"production_records":0,"api_sort_verified":False,"status":"public_samples_observed" if samples else "unverified"}
for n,obj in [("public_catalog_sample",samples),("public_catalog_diagnostics",reports),("public_catalog_summary",summary)]:
    (out/(n+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
for rep in reports:print("PAGE "+json.dumps(rep,ensure_ascii=False))
