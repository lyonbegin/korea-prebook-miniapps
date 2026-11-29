"""Offline analysis of the already captured, sanitized CDP evidence.
No network requests; distinguish observed facts from unverified mappings.
"""
import json, re
from pathlib import Path
from collections import defaultdict, Counter
from urllib.parse import urlsplit

src=Path("diagnostics"); out=Path("output"); out.mkdir(exist_ok=True)
def load(name):return json.loads((src/(name+".json")).read_text())
def save(name,value):(out/(name+".json")).write_text(json.dumps(value,ensure_ascii=False,indent=2))
events=load("network_metadata"); targets=load("page_targets"); pilot=load("cdp_summary")
def own(url):
    host=urlsplit(url or "").hostname or ""
    return host=="kyobobook.co.kr" or host.endswith(".kyobobook.co.kr")
def schema_keys(value,prefix=""):
    if isinstance(value,dict):
        for k,v in value.items():
            path=prefix+"."+k if prefix else k
            yield path
            yield from schema_keys(v,path)
    elif isinstance(value,list):
        for i,v in enumerate(value):yield from schema_keys(v,prefix+"[]")
requests={}; groups={}; by_page=defaultdict(lambda:defaultdict(set))
for ev in events:
    key=(ev.get("page"),ev.get("id"))
    if ev.get("event")=="request":requests[key]=ev
    if ev.get("event")!="response" or ev.get("type") not in ("XHR","Fetch") or not own(ev.get("endpoint")):continue
    req=requests.get(key,{})
    endpoint=ev["endpoint"]; method=req.get("method","unknown")
    phase=ev.get("phase","unknown"); page=ev["page"]
    group=groups.setdefault((endpoint,method),{"endpoint":endpoint,"method":method,"observations":[],"schema_fields":set(),"query_keys":set()})
    fields=list(schema_keys(ev.get("public_response_schema",{})))
    group["schema_fields"].update(fields); group["query_keys"].update(req.get("query_keys",[]))
    group["observations"].append({"page":page,"phase":phase,"status":ev.get("status"),"mime":ev.get("mime"),"request_id":ev.get("id"),"schema_present":"public_response_schema" in ev,"post_body_present":req.get("has_post_data",False)})
    by_page[page][phase].add((endpoint,method))
def classify(group):
    text=" ".join(group["schema_fields"]).lower()
    signals=[]
    if re.search(r"isbn|cmdtid|cmdtcode|productid|bookid|goodsno",text):signals.append("bibliographic_identifier")
    if re.search(r"title|bookname|cmdtname|cmdt_name|productname",text):signals.append("title_field")
    if re.search(r"author|publisher|chrc_name|pbcm_name|writer",text):signals.append("bibliographic_metadata")
    if re.search(r"totalcount|totalsize|pagecount|pageinfo|pagination",text):signals.append("pagination_field")
    if any(x["phase"]=="popularity_sort" for x in group["observations"]):signals.append("observed_after_sort_click")
    return signals
catalog=[]
for group in groups.values():
    group["signals"]=classify(group)
    group["schema_fields"]=sorted(group["schema_fields"]);group["query_keys"]=sorted(group["query_keys"])
    group["verified_catalog_endpoint"]=False
    group["verified_sort_parameter"]=False
    catalog.append(group)
catalog.sort(key=lambda g:(-sum(s in g["signals"] for s in ("bibliographic_identifier","title_field","bibliographic_metadata","pagination_field")),g["endpoint"],g["method"]))
diffs=[]
for page,phases in by_page.items():
    initial=phases.get("initial",set());after=phases.get("popularity_sort",set())
    diffs.append({"page":page,"initial":[list(x) for x in sorted(initial)],"after_sort":[list(x) for x in sorted(after)],"new_after_sort":[list(x) for x in sorted(after-initial)],"repeated_after_sort":[list(x) for x in sorted(after&initial)],"sort_parameter_verified":False})
seen=set(by_page)
coverage=[{"url":t["url"],"labels":t.get("labels",[]),"categories":t.get("categories",[]),"api_observed":t["url"] in seen,"mapping_verified":False} for t in targets]
candidate_count=sum("bibliographic_identifier" in g["signals"] and "title_field" in g["signals"] for g in catalog)
summary={"target_urls":len(targets),"pilot_pages":pilot["pilot_pages"],"unique_first_party_endpoint_methods":len(catalog),"bibliographic_schema_candidates":candidate_count,"sort_phase_endpoint_methods":sum("observed_after_sort_click" in g["signals"] for g in catalog),"pages_with_first_party_responses":len(seen),"verified_sort_parameters":0,"verified_catalog_endpoints":0,"book_records_collected":0,"status":"candidate_evidence_ready","limitations":["Source evidence contains parameter names and schema shapes, not parameter values or raw book records.","Temporal association after a click is not proof of sort semantics.","Further permitted source verification is required before ingestion."]}
save("api_candidate_inventory",catalog);save("sort_phase_comparison",diffs);save("route_coverage",coverage);save("evidence_summary",summary)
print(json.dumps(summary,ensure_ascii=False))
for g in catalog:
    print("CANDIDATE "+json.dumps({"endpoint":g["endpoint"],"method":g["method"],"signals":g["signals"],"query_keys":g["query_keys"],"response_count":len(g["observations"])},ensure_ascii=False))
