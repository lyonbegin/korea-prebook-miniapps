"""M11-M14: verify actual CDP export request/response pairs offline.
Preserve separate namespaces; report counts and schema only. No HTTP calls."""
import argparse,collections,hashlib,json,re
from pathlib import Path
def obj(x):return x if isinstance(x,dict) else {}
def arr(x):return x if isinstance(x,list) else []
def entries(x):return x if isinstance(x,list) else [x] if isinstance(x,dict) else []
def ident(x):return str(x) if type(x) in (str,int) and str(x) and not str(x).startswith("[") else None
TARGETS={"getPlaceListGases":("placeList","gas"),"getRestaurantsPcmap":("restaurants","restaurant"),"getBookingItems":("bookingItems","booking"),"fineDiningSkin":("placeDetail","fine_dining"),"menu":("menu","menu"),"menuDetails":("menuDetails","menu_detail"),"bizItems":("bizItems","booking_catalog"),"orderBizItemSchedule":("orderBizItemSchedule","schedule")}
def verify(paths):
    inventory=[];places=set();details=set();gas=set();hair=set();phones=set();menu_ids=set();menu_count=0;booking=set();batches=[]
    for p in paths:
        rows=[(i,json.loads(l)) for i,l in enumerate(p.open(encoding="utf-8-sig"),1) if l.strip()]
        def key(r):return (r.get("capture_session","legacy"),r.get("requestId"))
        bodies=collections.defaultdict(list)
        for i,r in rows:
            if r.get("event")=="AJAX_BODY" and r.get("status")==200:bodies[key(r)].append((i,r))
        for i,r in rows:
            if r.get("event")=="AJAX_REQUEST":
                payload=entries(r.get("postData"));hits=bodies.get(key(r),[])
                if len(hits)!=1 or not payload:continue
                j,b=hits[0];data=entries(b.get("body"))
                if len(payload)!=len(data):continue
                for n,(op,resp) in enumerate(zip(payload,data)):
                    op=obj(op);resp=obj(resp);name=op.get("operationName")
                    if name not in TARGETS:continue
                    root,group=TARGETS[name]
                    q=op.get("query");v=op.get("variables")
                    valid=isinstance(q,str) and bool(re.match(r"\s*query\b",q)) and isinstance(v,dict) and "[REDACTED]" not in json.dumps(v)
                    roots=obj(resp.get("data"));shape=obj(resp.get("other_root_shapes"))
                    batches.append({"file":p.name,"request_line":i,"response_line":j,"batch_index":n,"operation":name,"group":group,"expected_root":root,"request_complete":bool(valid),"root_value_present":root in roots and roots[root] is not None,"root_shape_only":root in shape,"batch_index_alignment":True,"live_replay_verified":False})
            if r.get("event")!="AJAX_BODY" or r.get("status")!=200:continue
            for b in entries(r.get("body")):
                for root,v in obj(obj(b).get("data")).items():
                    d=obj(v)
                    if root=="placeList":
                        for x in arr(obj(d.get("businesses")).get("items")):
                            x=obj(x);pid=ident(x.get("id"))
                            if not pid:continue
                            places.add(pid)
                            if "gasOilInfo" in x:gas.add(pid)
                            if "detailCid" in x:hair.add(pid)
                            if isinstance(x.get("phone"),str) and re.search(r"\d",x["phone"]):phones.add(pid)
                    elif root=="placeDetail":
                        if pid:=ident(d.get("id")):details.add(pid)
                    elif root=="menu":
                        for x in arr(d.get("menus")):
                            menu_count+=1
                            if mid:=ident(obj(x).get("id")):menu_ids.add(mid)
                    elif root=="bookingItems":
                        for x in arr(d.get("items")):
                            x=obj(x);bid=ident(x.get("businessId"));iid=ident(x.get("id"))
                            if bid and iid:booking.add((bid,iid))
        inventory.append({"name":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"lines":len(rows)})
    return {"sources":inventory,"counts":{"list_ids":len(places),"gas_ids":len(gas),"category_path_ids":len(hair),"phone_present":len(phones),"detail_ids":len(details),"matched_detail_ids":len(places&details),"pending_details":len(places-details),"menu_rows":menu_count,"distinct_menu_id_values":len(menu_ids),"booking_item_keys":len(booking)},"request_response_contracts":batches,"same_business_menu_mapping_verified":False,"live_replay_verified":False}
def fixture(p):
    rows=[
      {"event":"AJAX_REQUEST","requestId":"1","postData":[{"operationName":"getPlaceListGases","query":"query getPlaceListGases { placeList { total } }","variables":{"input":{"query":"fixture"}}}]},
      {"event":"AJAX_BODY","requestId":"1","status":200,"body":[{"data":{"placeList":{"businesses":{"items":[{"id":"p1","gasOilInfo":[],"phone":"000"},{"id":"p2","detailCid":{}}]}}}}]},
      {"event":"AJAX_BODY","requestId":"2","status":200,"body":{"data":{"placeDetail":{"id":"p3"}}}},
      {"event":"AJAX_BODY","requestId":"3","status":200,"body":{"data":{"menu":{"menus":[{"id":"m1"},{"id":"m1"}]}}}},
      {"event":"AJAX_REQUEST","requestId":"4","postData":{"operationName":"menu","capture_state":"not_public_read","request_shape":{"variables":{}}}},
      {"event":"AJAX_BODY","requestId":"4","status":200,"body":{"data":{"menu":{"menus":[{"id":"m1"}]}}}}]
    p.write_text("\n".join(json.dumps(r) for r in rows),encoding="utf-8")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("inputs",nargs="+",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--fixture",action="store_true");a=p.parse_args()
    if a.fixture:
        if len(a.inputs)!=1:raise SystemExit("fixture requires one file")
        a.inputs[0].parent.mkdir(parents=True,exist_ok=True);fixture(a.inputs[0])
    result=verify(a.inputs)
    if a.fixture:
        c=result["counts"];assert (c["list_ids"],c["gas_ids"],c["matched_detail_ids"],c["pending_details"],c["menu_rows"],c["distinct_menu_id_values"])==(2,1,0,2,3,1)
        assert [x["request_complete"] for x in result["request_response_contracts"]]==[True,False]
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False))
