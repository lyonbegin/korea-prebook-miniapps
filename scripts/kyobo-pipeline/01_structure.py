import json, re, time, os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from pathlib import Path
import xml.etree.ElementTree as ET
Path('output').mkdir(exist_ok=True)
roots=['https://www.kyobobook.co.kr/','https://store.kyobobook.co.kr/','https://mobile.kyobobook.co.kr/','https://store.kyobobook.co.kr/category/domestic/01/all','https://store.kyobobook.co.kr/category/domestic/05/all','https://store.kyobobook.co.kr/category/domestic/13/all']
session=requests.Session()
ua='CatalogStructureResearch/1.0'
session.headers['User-Agent']=ua
def load(name,default):
    p=Path('previous/'+name+'.json')
    return json.loads(p.read_text()) if p.exists() else default
menus=load('menu_candidates',[])
categories=load('category_candidates',[])
sitemaps=load('site_map_sources',[])
reports=load('coverage',[])
visited={r['url'] for r in reports if 'url' in r}
previous_count=len(visited)
parent_evidence=load('parent_evidence',[])
suspended=set()
def allowed(url):
    p=urlsplit(url)
    if p.scheme!='https' or not (p.hostname=='kyobobook.co.kr' or (p.hostname or '').endswith('.kyobobook.co.kr')): return False
    origin=p.scheme+'://'+p.netloc
    if origin in suspended: return False
    if origin not in policies:
        try:
            r=session.get(origin+'/robots.txt',timeout=15)
            if r.status_code!=200: policies[origin]=None
            else:
                rp=RobotFileParser(); rp.parse(r.text.splitlines()); policies[origin]=rp
                sitemaps.extend(rp.site_maps() or [])
        except requests.RequestException: policies[origin]=None
    rp=policies[origin]
    return bool(rp and rp.can_fetch(ua,url))
policies={}
def get(url):
    if not allowed(url): raise ValueError('robots unavailable or disallowed')
    for _ in range(4):
        if not allowed(url): raise ValueError('redirect destination disallowed')
        r=session.get(url,timeout=20,allow_redirects=False)
        time.sleep(2)
        if not r.is_redirect:
            if r.status_code in (403,429): suspended.add(urlsplit(url).scheme+'://'+urlsplit(url).netloc)
            r.raise_for_status()
            return r
        url=urljoin(url,r.headers['Location'])
    raise ValueError('redirect limit reached')
queue=list(dict.fromkeys(load('coverage_summary',{}).get('pending_category_pages',[])))
if not queue: queue=list(roots)
sort_evidence=load('sort_evidence',[])
category_page_limit=previous_count+int(os.environ.get('KYOBO_PAGE_BUDGET','800'))
deadline=time.monotonic()+int(os.environ.get('KYOBO_TIME_BUDGET','2700'))
for root in queue:
    if root in visited: continue
    if len(visited)>=category_page_limit or time.monotonic()>=deadline or suspended: break
    visited.add(root)
    try:
        r=get(root); soup=BeautifulSoup(r.text,'html.parser')
        current=re.search(r'/category/([^/]+)/([^/]+)',urlsplit(r.url).path)
        if current:
            for crumb in soup.select('[aria-label="breadcrumb" i], [aria-label="breadcrumbs" i], .breadcrumb, .breadcrumb_wrap, .breadcrumb_list, .breadcrumb_inner'):
                chain=[]
                for a in crumb.select('a[href]'):
                    target=urljoin(r.url,a['href'])
                    m=re.search(r'/category/([^/]+)/([^/]+)',urlsplit(target).path)
                    if m and m.group(1)==current.group(1):
                        pair=(m.group(2),' '.join(a.get_text(' ',strip=True).split()))
                        if pair not in chain: chain.append(pair)
                if chain:
                    parent_evidence.append({'source':r.url,'section':current.group(1),'current_code':current.group(2),'breadcrumb_links':[{'code':code,'label':label} for code,label in chain]})
        for i,a in enumerate(soup.select('a[href]')):
            label=' '.join(a.get_text(' ',strip=True).split())
            url=urljoin(r.url,a['href']); p=urlsplit(url)
            if not label or p.scheme!='https' or not (p.hostname or '').endswith('.kyobobook.co.kr'): continue
            if re.search(r'/((product|detail)/|login|logout|order|cart|payment)',p.path,re.I): continue
            row={'label':label[:200],'url':p._replace(query='',fragment='').geturl(),'source':root,'position':i,'navigation_region':bool(a.find_parent(['nav','header','aside']))}
            if row['navigation_region'] or '/category/' in p.path or '/best' in p.path: menus.append(row)
            m=re.search(r'/category/([^/]+)/([^/]+)',p.path)
            if m:
                categories.append(dict(row,section=m.group(1),category_code=m.group(2),parent_code=None))
                if p.hostname=='store.kyobobook.co.kr' and re.fullmatch(r'[0-9]+',m.group(2)) and re.fullmatch(r'[A-Za-z0-9_-]+',m.group(1)):
                    candidate=p._replace(query='',fragment='').geturl()
                    if not candidate.endswith('/all'): continue
                    if candidate not in visited and candidate not in queue: queue.append(candidate)
        for el in soup.select('select option, button, [role="option"], a'):
            label=' '.join(el.get_text(' ',strip=True).split())
            if label in ('판매량순','판매량 순','인기순','인기 순','베스트셀러순','신상품순','최신순','출간일순'):
                sort_evidence.append({'source':r.url,'label':label,'tag':el.name,'value':el.get('value'),'id':el.get('id'),'href':el.get('href')})
        reports.append({'url':root,'status':r.status_code,'menu_candidates':sum(x['source']==root for x in menus)})
        if len(visited)%25==0: print(json.dumps({'progress_pages':len(visited),'category_occurrences':len(categories),'queue_size':len(queue)},ensure_ascii=False),flush=True)
    except Exception as e: reports.append({'url':root,'error':str(e)})
for u in []: # sitemap evidence retained from previous run
    try:
        r=get(u); tree=ET.fromstring(r.content)
        locs=[n.text for n in tree.iter() if n.tag.rsplit('}',1)[-1]=='loc' and n.text]
        reports.append({'sitemap':u,'entries':len(locs)})
        for url in locs:
            m=re.search(r'/category/([^/]+)/([^/?]+)',urlsplit(url).path)
            if m: categories.append({'url':url,'source':u,'section':m.group(1),'category_code':m.group(2),'parent_code':None})
    except Exception as e: reports.append({'sitemap':u,'error':str(e)})
menu_index={}
for m in menus:
    key=(m['label'],m['url'])
    item=menu_index.setdefault(key,{'label':m['label'],'url':m['url'],'occurrences':[]})
    item['occurrences'].append({'source':m['source'],'position':m['position'],'navigation_region':m['navigation_region']})
cat_index={}
for m in categories:
    key=(m['section'],m['category_code'])
    item=cat_index.setdefault(key,{'section':key[0],'category_code':key[1],'labels':[],'routes':[],'sources':[],'parent_code':None,'parent_candidate':None,'parent_status':'unverified'})
    for field,value in [('labels',m.get('label')),('routes',m.get('url')),('sources',m.get('source'))]:
        if value and value not in item[field]: item[field].append(value)
for (section,code),item in cat_index.items():
    parents=[other for (s,other) in cat_index if s==section and other!=code and code.isdigit() and other.isdigit() and code.startswith(other)]
    if parents: item['parent_candidate']=max(parents,key=len)
pending=[u for u in queue if u not in visited]
for e in parent_evidence:
    key=(e['section'],e['current_code'])
    codes=[x['code'] for x in e['breadcrumb_links']]
    if key not in cat_index or key[1] not in codes: continue
    idx=codes.index(key[1])
    if idx>0 and (key[0],codes[idx-1]) in cat_index:
        item=cat_index[key]
        if item['parent_status']=='conflicting_breadcrumbs': continue
        if item['parent_code'] and item['parent_code']!=codes[idx-1]:
            item['parent_status']='conflicting_breadcrumbs'; item['parent_code']=None
        else:
            item['parent_code']=codes[idx-1]; item['parent_status']='observed_breadcrumb'
confirmed=sum(x['parent_status']=='observed_breadcrumb' for x in cat_index.values())
coverage_summary={'attempted_public_pages':len(visited),'previous_pages':previous_count,'new_pages':len(visited)-previous_count,'page_budget':category_page_limit,'breadcrumb_evidence_records':len(parent_evidence),'breadcrumb_verified_parents':confirmed,'sort_evidence_records':len(sort_evidence),'suspended_origins':sorted(suspended),'pending_category_pages':pending,'unique_menu_pairs':len(menu_index),'unique_category_keys':len(cat_index),'hierarchy_status':'observed breadcrumb parents distinguished from unverified prefix candidates','api_mapping_status':'not verified','sort_status':'public UI labels only; API parameter not verified'}
print(json.dumps({**coverage_summary,'pending_category_pages':len(pending)},ensure_ascii=False))
for name,data in [('menu_candidates',menus),('category_candidates',categories),('menus',list(menu_index.values())),('categories',list(cat_index.values())),('sort_evidence',sort_evidence),('parent_evidence',parent_evidence),('coverage_summary',coverage_summary),('site_map_sources',list(dict.fromkeys(sitemaps))),('coverage',reports)]:
    Path('output/'+name+'.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(json.dumps({'menus':len(menus),'category_candidates':len(categories),'http_success_pages':sum(r.get('status')==200 for r in reports),'failed_pages':[r for r in reports if 'error' in r]},ensure_ascii=False))
if not menus and not categories: raise SystemExit('No navigation evidence collected')
