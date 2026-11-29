"""Convert captured navigation metadata into evidence-linked inventory. No new network requests."""
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
out=Path("output");out.mkdir(exist_ok=True)
src=json.loads(Path("previous/live_observation.json").read_text())
assert src["mode"]=="live"
pages={r["page"]:r for r in src["reports"]}
index=defaultdict(list);unresolved=[]
for row in src["menus"]:
    target=row.get("target")
    if target:
        index[(row["label"],target)].append({"page":row["page"],"tag":row["tag"],"role":row.get("role")})
    else:
        unresolved.append({"source_page":row["page"],"tag":row["tag"],"role":row.get("role")})
# Only configured category routes are confirmed as category route candidates;
# arbitrary observed business links and labels are not a taxonomy.
static=json.loads(Path("naver-place-analysis/inputs/static_evidence.json").read_text())
known={x["route"] for x in static["routes"] if "/products/" in x["route"]}
catalog=[{"label":label,"target":target,"observations":evidence,"kind":"configured_category_route" if target in known else "unclassified_link","target_observed":target in pages and pages[target]["state"]=="observed","query_parameters_preserved":False,"hierarchy_verified":False} for (label,target),evidence in index.items()]
categories=[{"route":route,"page_observed":pages.get(route,{}).get("state")=="observed","document_structure":pages.get(route,{}).get("document_structure"),"hierarchy_verified":False,"status":"configured_category_route"} for route in sorted(known)]
# Avoid reproducing arbitrary business listing content in derived inventory.
for entry in catalog:
    if entry["kind"]=="unclassified_link":
        entry.pop("label")
        # paths of arbitrary listings not needed for aggregate analysis
        p=urlsplit(entry.pop("target"));entry["target_host"]=p.hostname
summary={"source_run_id":46300481626,"menu_observations":len(src["menus"]),"label_target_pairs":len(index),"configured_category_routes":len(categories),"observed_category_routes":sum(c["page_observed"] for c in categories),"unresolved_controls":len(unresolved),"confirmed_category_hierarchy":0,"actual_json_schemas":src["counts"]["json_schemas"],"coverage_complete":False,"state":"PARTIAL"}
assert len(index)==src["counts"]["unique_label_target_pairs"]
for name,data in (("menu_route_inventory",catalog),("category_route_inventory",categories),("unresolved_controls",unresolved),("catalog_status",summary)):
    (out/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
