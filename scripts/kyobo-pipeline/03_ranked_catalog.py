"""Read authorized catalog JSON feeds and preserve their category-specific order."""
import json, os, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import requests

out=Path("output"); out.mkdir(exist_ok=True)
contract=json.loads((out/"source_contract.json").read_text())
status={"status":"blocked","books":0,"memberships":0,"routes":[]}
books={}; memberships=[]
def path_get(obj,path):
    for key in path.split(".") if path else []:
        obj=obj[int(key)] if isinstance(obj,list) else obj[key]
    return obj
if contract["status"]=="ready":
    manifest=json.loads(os.environ["KYOBO_SOURCE_MANIFEST"])
    max_pages=min(int(os.getenv("KYOBO_MAX_CATALOG_PAGES","1")),20)
    max_routes=min(int(os.getenv("KYOBO_MAX_CATALOG_ROUTES","5")),50)
    deadline=time.monotonic()+900
    ua="CatalogStructureResearch/1.0"
    session=requests.Session(); session.headers["User-Agent"]=ua
    policies={}; suspended=set()
    def allowed(url):
        p=urlsplit(url); origin=p.scheme+"://"+p.netloc
        if origin in suspended: return False
        if origin not in policies:
            response=session.get(origin+"/robots.txt",timeout=15,allow_redirects=False)
            if response.status_code!=200: policies[origin]=None
            else:
                rule=RobotFileParser(); rule.parse(response.text.splitlines()); policies[origin]=rule
        return policies[origin] is not None and policies[origin].can_fetch(ua,url)
    state=[]
    for route in manifest["routes"][:max_routes]:
        state.append({"route":route,"page":1,"rank":0,"done":False,"verified":False})
    for _ in range(max_pages):
        for s in state:
            if s["done"] or time.monotonic()>=deadline: continue
            route=s["route"]; section,category=route["section"],route["category_code"]
            result={"section":section,"category_code":category,"page":s["page"],"status":"failed"}
            try:
                params=dict(route.get("fixed_parameters",{}))
                params[route["sort_parameter"]]=route["sort_value"]
                params[route["page_parameter"]]=s["page"]
                prepared=requests.Request("GET",route["url"],params=params).prepare()
                if not allowed(prepared.url): raise ValueError("Source policy not permitted")
                headers={}
                if os.getenv("KYOBO_FEED_TOKEN") and urlsplit(route["url"]).hostname==manifest.get("token_host"): headers["Authorization"]="Bearer "+os.environ["KYOBO_FEED_TOKEN"]
                response=session.get(route["url"],params=params,headers=headers,timeout=20,allow_redirects=False)
                time.sleep(2)
                if response.status_code in (403,429):
                    p=urlsplit(route["url"]); suspended.add(p.scheme+"://"+p.netloc)
                if response.status_code!=200: raise ValueError("HTTP "+str(response.status_code))
                rows=path_get(response.json(),route["records_path"])
                if not isinstance(rows,list): raise ValueError("Expected record list")
                fields=route["fields"]
                if s["page"]==1:
                    sample=[str(path_get(x,fields["isbn"])) for x in rows[:len(route["expected_first_isbns"])]]
                    if sample!=[str(x) for x in route["expected_first_isbns"]]: raise ValueError("Popularity order sample mismatch")
                    s["verified"]=True
                if not s["verified"]: raise ValueError("Ordering not verified")
                for row in rows:
                    s["rank"]+=1
                    record={k:str(path_get(row,fields[k]) or "").strip() for k in ("title","isbn","author","publisher")}
                    if not record["isbn"] or not record["title"]: continue
                    isbn=record["isbn"]
                    books.setdefault(isbn,record)
                    memberships.append({"isbn":isbn,"section":section,"category_code":category,"rank":s["rank"],"sort_label":route["sort_label"],"source":route["url"]})
                result.update({"status":"verified","records":len(rows)})
                s["done"]=not rows; s["page"]+=1
            except Exception as exc:
                s["done"]=True; result["reason"]=type(exc).__name__
            status["routes"].append(result)
    status["status"]="completed" if state and len(state)==len(manifest["routes"]) and all(s["done"] and s["verified"] for s in state) and all(r["status"]=="verified" for r in status["routes"]) else "partial" if memberships else "blocked"
    status["books"]=len(books); status["memberships"]=len(memberships)
    status["route_budget"]=max_routes; status["page_budget_per_route"]=max_pages
else:
    status["reason"]="Source contract blocked"
for name,obj in [("books",list(books.values())),("rankings",memberships),("catalog_status",status)]:
    (out/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in status.items() if k!="routes"},ensure_ascii=False))
