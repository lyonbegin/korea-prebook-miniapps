"""M7: validate list search metadata and evidence-backed entity joins.
Local authorized export analysis, no provider calls, no request replay.
Only counts, structural keys and selected pagination/sort metadata in report."""
import argparse,collections,json,re
from pathlib import Path
from urllib.parse import parse_qsl,urlsplit
from import_capture import obj,arr,sid,roots,source_rows,dump

def number(v):
    return int(v) if isinstance(v,str) and re.fullmatch(r"[0-9]{1,9}",v) else None

def analyze(path):
    lists=[];list_ids=set();detail_ids=set();booking_business_ids=set();booking_pairs=set();explicit_links=set();body_count=0;requests_count=0;request_metadata=0
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():continue
            r=json.loads(line)
            if r.get("event")=="AJAX_REQUEST":
                requests_count+=1
                request_metadata+=bool(r.get("query_keys") or r.get("operation_names") or r.get("request_shape"))
    for line,r in source_rows(path):
        body_count+=1
        for root,val in roots(r):
            d=obj(val)
            if root=="placeList":
                b=obj(d.get("businesses"));items=arr(b.get("items"))
                ids={sid(obj(i).get("id")) for i in items}-{None};list_ids.update(ids)
                q=dict(parse_qsl(b.get("queryString",""),keep_blank_values=True)) if isinstance(b.get("queryString"),str) else {}
                nlu=obj(b.get("nlu"));qr=obj(nlu.get("queryResult"))
                lists.append({"source_line":line,"total":b.get("total") if type(b.get("total")) is int else None,"item_count":len(items),"unique_ids":len(ids),"response_query_keys":sorted(k for k in q if re.fullmatch(r"[a-zA-Z0-9_]{1,64}",k)),"echo_start":number(q.get("start")),"echo_display":number(q.get("display")),"sort_echo_present":bool(q.get("so")),"sort_echo_matches_site_sort":bool(q.get("so")) and q.get("so")==b.get("siteSort"),"nlu_query_result_keys":sorted(qr),"has_analyzed_region_code":obj(b.get("analyzedQuery")).get("rcode") is not None})
                for i in items:
                    i=obj(i);pid=sid(i.get("id"));bid=sid(i.get("bookingBusinessId"))
                    if pid and bid:explicit_links.add((pid,bid))
            elif root=="placeDetail":
                pid=sid(d.get("id"))
                if not pid:continue
                detail_ids.add(pid)
                for bid in [sid(d.get("bookingBusinessId")),sid(obj(d.get("naverBooking")).get("bookingBusinessId")),sid(obj(d.get("naverBookingMenu")).get("bookingBusinessId"))]:
                    if bid:explicit_links.add((pid,bid))
            elif root=="bookingItems":
                for i in arr(d.get("items")):
                    i=obj(i);bid=sid(i.get("businessId"));iid=sid(i.get("id"))
                    if bid:booking_business_ids.add(bid)
                    if bid and iid:booking_pairs.add((bid,iid))
    matched={p for p,b in explicit_links if b in booking_business_ids}
    offsets=sorted({x["echo_start"] for x in lists if x["echo_start"] is not None})
    return {"body_count":body_count,"request_count":requests_count,"request_metadata_count":request_metadata,"list_responses":lists,"distinct_response_offsets":offsets,"pagination_verified":False,"pagination_reason":"response echoes alone do not prove same-query UI next-page behavior","unique_places":len(list_ids),"distinct_details":len(detail_ids),"list_detail_matches":len(list_ids&detail_ids),"list_details_missing":len(list_ids-detail_ids),"booking_businesses":len(booking_business_ids),"booking_items":len(booking_pairs),"explicit_booking_links":len(explicit_links),"matched_booking_places":len(matched),"raw_request_values_retained":False,"live_runner_verified":False}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path);a=p.parse_args()
    report=analyze(a.input)
    if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(dump(report))
