"""Validate authorized source manifest; no guessed endpoints or sort parameters."""
import os, json, sys
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone

out=Path("output"); out.mkdir(exist_ok=True)
structure=json.loads((out/"coverage_summary.json").read_text())
categories=json.loads((out/"categories.json").read_text())
result={"status":"blocked","category_count":len(categories),"mapped":0,"unmapped":[],"reason":None}
manifest_raw=os.getenv("KYOBO_SOURCE_MANIFEST","")
if not manifest_raw:
    result["reason"]="No approved Kyobo API/feed contract supplied"
else:
    try:
        manifest=json.loads(manifest_raw)
        if manifest.get("authorized") is not True or not manifest.get("authorization_reference") or manifest.get("artifact_export_authorized") is not True:
            raise ValueError("Authorization reference missing")
        routes=manifest["routes"]
        for route in routes:
            url=urlsplit(route["url"])
            if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment:
                raise ValueError("Invalid source URL")
            if route.get("method","GET")!="GET":
                raise ValueError("Only read-only GET supported")
            for k in ("section","category_code","sort_label","sort_parameter","sort_value","page_parameter","records_path","fields","expected_first_isbns","evidence_reference"):
                if not route.get(k): raise ValueError("Incomplete route contract: "+k)
            if route["sort_label"] not in ("판매량순","인기순","판매량 순","인기 순","베스트셀러순"):
                raise ValueError("Popularity ordering not established")
            if not all(k in route["fields"] for k in ("title","isbn","author","publisher")):
                raise ValueError("Bibliographic field mapping incomplete")
            if not isinstance(route["expected_first_isbns"],list) or len(route["expected_first_isbns"])<2:
                raise ValueError("Need ordered first-page ISBN evidence")
        by_key={(r["section"],r["category_code"]):r for r in routes}
        result["mapped"]=sum((x["section"],x["category_code"]) in by_key for x in categories)
        result["unmapped"]=[{"section":x["section"],"category_code":x["category_code"]} for x in categories if (x["section"],x["category_code"]) not in by_key]
        result["status"]="ready" if routes else "blocked"
        result["reason"]=None if routes else "No authorized routes"
    except (ValueError,KeyError,TypeError) as exc:
        result["reason"]="Manifest validation failed: "+type(exc).__name__
result["coverage_complete"]=not structure.get("pending_category_pages") and not result["unmapped"] and result["status"]=="ready"
(out/"source_contract.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!="unmapped"},ensure_ascii=False))
