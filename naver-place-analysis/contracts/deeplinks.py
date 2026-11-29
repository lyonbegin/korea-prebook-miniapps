"""Documented Naver Map app handoff, independent of private WebView APIs."""
from urllib.parse import urlencode, quote, urlsplit, parse_qs
import math
SOURCE="https://guide.ncloud-docs.com/docs/application-maps-url-scheme-vpc"
PACKAGE="com.nhn.android.nmap"
ACTIONS={
 "map":("map",set(),{"lat","lng","zoom"}),
 "search":("search",{"query"},set()),
 "bus":("search/bus",{"query"},set()),
 "place":("place",{"lat","lng","name"},set()),
}
for mode in ("public","car","walk","bicycle"):
    ACTIONS[mode]=("route/"+mode,{"dlat","dlng"},{"slat","slng","sname","dname"})
ACTIONS["navigation"]=("navigation",set(),{"dlat","dlng","dname","slat","slng","sname"})

def build(action,appname,**params):
    if action not in ACTIONS:raise ValueError("unknown action")
    if not isinstance(appname,str) or not appname.strip():raise ValueError("actual app id or web URL required")
    path,required,optional=ACTIONS[action]
    if not required<=params.keys() or params.keys()-(required|optional):raise ValueError("missing or unknown parameters")
    for a,b in (("lat","lng"),("slat","slng"),("dlat","dlng")):
        if (a in params)!=(b in params):raise ValueError("coordinate pair required")
        if a in params:
            for key,lo,hi in ((a,31.43,44.35),(b,122.37,132)):
                v=float(params[key])
                if not math.isfinite(v) or not lo<=v<=hi:raise ValueError("coordinates out of range")
    if "zoom" in params and not 4<=float(params["zoom"])<=20:raise ValueError("zoom out of range")
    for key in ("query","name","sname","dname"):
        if key in params and (not isinstance(params[key],str) or not params[key].strip()):raise ValueError("empty text")
    return "nmap://"+path+"?"+urlencode({**params,"appname":appname},quote_via=quote)

def contract():
    return [{"action":key,"path":"nmap://"+path,"required":sorted(req|{"appname"}),"optional":sorted(opt),"source":SOURCE,"evidence":"official_documentation","runtime_verified":False} for key,(path,req,opt) in ACTIONS.items()]

def test():
    app="https://example.invalid/hitel"
    cases=[("map",{}),("search",{"query":"서울역 & 카페"}),("bus",{"query":"222"}),("place",{"lat":37.55,"lng":126.97,"name":"서울역"})]
    cases += [(m,{"dlat":37.55,"dlng":126.97,"dname":"서울역"}) for m in ("public","car","walk","bicycle","navigation")]
    for action,p in cases:
        u=build(action,app,**p); parsed=urlsplit(u);q=parse_qs(parsed.query)
        assert parsed.scheme=="nmap" and parsed.netloc+parsed.path==ACTIONS[action][0]
        assert q["appname"]==[app]
        for key,value in p.items():assert q[key]==[str(value)]
    for action,p in [("public",{"dlat":37.55}),("map",{"lat":0,"lng":0}),("search",{"query":""})]:
        try:build(action,app,**p)
        except ValueError:pass
        else:raise AssertionError(action)
    return {"positive_cases":len(cases),"negative_cases":3,"runtime_verified":0}
if __name__=="__main__":
    import json
    from pathlib import Path
    out=Path("output");out.mkdir(exist_ok=True)
    (out/"deeplinks.json").write_text(json.dumps(contract(),ensure_ascii=False,indent=2))
    result=test();(out/"deeplink_tests.json").write_text(json.dumps(result,indent=2));print(json.dumps(result))
