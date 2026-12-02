"""M7 PC observer: attach to the user's existing Chrome tab and observe normal UI usage.
Only request schema, numeric pagination fields, operation names, and response counts.
No credentials, raw POST payload, business names, private user data, or request replay.
"""
import argparse,base64,collections,json,re
from pathlib import Path
from datetime import datetime
from urllib.request import urlopen
from urllib.parse import urlsplit,parse_qsl
import websocket
SAFE_NUMBER={"start","display","page","pageNo","pageSize","offset","limit","size","count","first","last"}
SAFE_KEY=re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,80}$")
def allowed(url):
    p=urlsplit(url);h=p.hostname or ""
    return p.scheme=="https" and (h in {"map.naver.com","place.naver.com","booking.naver.com","instantsearch.naver.com"} or h.endswith((".map.naver.com",".place.naver.com",".booking.naver.com")))
def shape(v,depth=0):
    if depth>7:return type(v).__name__
    if isinstance(v,dict):return {k:shape(x,depth+1) for k,x in v.items() if isinstance(k,str) and SAFE_KEY.fullmatch(k) and not re.search("token|cookie|secret|password|session|authorization|credential",k,re.I)}
    if isinstance(v,list):return {"count":len(v),"sample":shape(v[0],depth+1) if v else None}
    return type(v).__name__
def pagination(v,depth=0):
    if depth>7:return {}
    if isinstance(v,dict):
        result={}
        for k,x in v.items():
            if k in SAFE_NUMBER and (type(x) is int or isinstance(x,str) and re.fullmatch(r"\d{1,8}",x)):result[k]=int(x)
            elif isinstance(k,str) and SAFE_KEY.fullmatch(k) and isinstance(x,(dict,list)):
                sub=pagination(x,depth+1)
                if sub:result[k]=sub
        return result
    if isinstance(v,list):return {str(i):p for i,x in enumerate(v[:30]) if (p:=pagination(x,depth+1))}
    return {}
def request_meta(url,post=None):
    q=dict(parse_qsl(urlsplit(url).query,keep_blank_values=True))
    m={"query_keys":sorted(k for k in q if SAFE_KEY.fullmatch(k)),"query_pagination":pagination(q)}
    payload=None
    if post:
        try:payload=json.loads(post)
        except (ValueError,TypeError):m["post_format"]="non_json_or_unavailable"
    if payload is None and "variables" in q:
        try:payload={"operationName":q.get("operationName"),"variables":json.loads(q["variables"])}
        except (ValueError,TypeError):pass
    if payload is not None:
        m["request_shape"]=shape(payload);m["pagination"]=pagination(payload)
        entries=payload if isinstance(payload,list) else [payload]
        m["operation_names"]=[e["operationName"] for e in entries if isinstance(e,dict) and isinstance(e.get("operationName"),str) and SAFE_KEY.fullmatch(e["operationName"])]
    return m
def response_meta(body):
    entries=body if isinstance(body,list) else [body];roots=[];lists=[]
    for e in entries:
        d=e.get("data") if isinstance(e,dict) else None
        if not isinstance(d,dict):continue
        roots.extend(k for k in d if SAFE_KEY.fullmatch(k))
        p=d.get("placeList")
        b=p.get("businesses") if isinstance(p,dict) else None
        if isinstance(b,dict):
            items=b.get("items");q=dict(parse_qsl(b.get("queryString",""))) if isinstance(b.get("queryString"),str) else {}
            lists.append({"total":b.get("total") if type(b.get("total")) is int else None,"count":len(items) if isinstance(items,list) else 0,"response_pagination":pagination(q)})
    return {"roots":sorted(set(roots)),"lists":lists}
def main():
    a=argparse.ArgumentParser();a.add_argument("--port",type=int,default=9555);a.add_argument("--out",type=Path,default=Path.home()/"Downloads"/"naver_map_request_meta_9555.jsonl");args=a.parse_args()
    with urlopen(f"http://127.0.0.1:{args.port}/json/list",timeout=5) as res:pages=[x for x in json.load(res) if x.get("type")=="page" and x.get("webSocketDebuggerUrl")]
    if len(pages)!=1:raise SystemExit("Open exactly one Chrome tab")
    ws=websocket.create_connection(pages[0]["webSocketDebuggerUrl"],suppress_origin=True)
    records={};commands={};seq=1
    def send(method,params,tag,rid):
        nonlocal seq
        seq+=1;commands[seq]=(tag,rid);ws.send(json.dumps({"id":seq,"method":method,"params":params}))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("a",encoding="utf-8",buffering=1) as f:
        def save(event,**v):
            f.write(json.dumps({"time":datetime.now().isoformat(timespec="milliseconds"),"event":event,**v},ensure_ascii=False)+"\n")
        ws.send(json.dumps({"id":1,"method":"Network.enable","params":{"maxTotalBufferSize":32000000,"maxResourceBufferSize":4000000,"maxPostDataSize":100000}}))
        try:
            while True:
                raw=ws.recv()
                if not raw:break
                msg=json.loads(raw);cid=msg.get("id")
                if cid==1:
                    if "error" in msg:raise RuntimeError("Network.enable failed")
                    print("READY:",args.out,flush=True);continue
                if cid in commands:
                    tag,rid=commands.pop(cid);res=msg.get("result",{})
                    if tag=="post":
                        if "error" not in msg:save("REQUEST_PAYLOAD_META",requestId=rid,**request_meta("",res.get("postData")))
                        else:save("REQUEST_PAYLOAD_UNAVAILABLE",requestId=rid)
                    else:
                        if "error" in msg:save("BODY_UNAVAILABLE",requestId=rid);continue
                        try:
                            b=res.get("body","")
                            if res.get("base64Encoded"):b=base64.b64decode(b)
                            meta=response_meta(json.loads(b));save("RESPONSE_META",requestId=rid,**meta)
                            if meta["lists"]:print("PLACE LIST",meta["lists"],flush=True)
                        except (ValueError,TypeError):save("NON_JSON",requestId=rid)
                    continue
                method=msg.get("method");p=msg.get("params",{});rid=p.get("requestId")
                if method=="Network.requestWillBeSent":
                    records.pop(rid,None);r=p.get("request",{});u=r.get("url","")
                    if p.get("type") not in {"XHR","Fetch"} or not allowed(u):continue
                    parsed=urlsplit(u);path=parsed.path
                    if parsed.hostname=="webview-sdk-api.map.naver.com" and path.startswith("/v2/init/"):path="/v2/init/:id"
                    path="/".join(":id" if re.fullmatch(r"\d{5,}|[A-Za-z0-9_-]{32,}",s) else s for s in path.split("/"))
                    records[rid]={"status":None,"mime":""};save("AJAX_REQUEST",requestId=rid,method=r.get("method"),url=parsed.scheme+"://"+parsed.hostname+path,**request_meta(u,r.get("postData")))
                    if r.get("hasPostData") and not r.get("postData"):send("Network.getRequestPostData",{"requestId":rid},"post",rid)
                elif method=="Network.responseReceived" and rid in records:
                    res=p.get("response",{});status=res.get("status")
                    records[rid]={"status":status,"mime":res.get("mimeType","")}
                    save("AJAX_RESPONSE",requestId=rid,status=status)
                    if status in {401,403,429}:print("Access restriction: stopped",flush=True);break
                elif method=="Network.loadingFinished":
                    r=records.pop(rid,None)
                    if r and r["status"]==200 and "json" in r["mime"].lower() and p.get("encodedDataLength",0)<=4000000:send("Network.getResponseBody",{"requestId":rid},"body",rid)
                elif method=="Network.loadingFailed":
                    if records.pop(rid,None):save("AJAX_FAILED",requestId=rid)
                elif method=="Inspector.detached":break
        except KeyboardInterrupt:print("STOPPED")
        finally:ws.close()
if __name__=="__main__":main()
