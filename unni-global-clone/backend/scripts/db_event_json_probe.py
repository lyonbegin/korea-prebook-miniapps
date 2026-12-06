"""Inspect one verified anonymous service-offer JSON page before mapping it into the existing catalog tables.

This is a bounded API probe through the existing local gateway, not a browser collector.
It stores only a single public serviceOffer object as shape evidence.
"""
import argparse
import json
from pathlib import Path

import requests

API = "http://127.0.0.1:8000"
ROUTE = "/gateway/public-web/api/solar/display/search-view/web/service-offers"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    payload = {
        "keyword": "",
        "filters": {"hospital": {}},
        "pagination": {"pageIndex": 0, "pageSize": 20, "sort": "RECOMMENDATION"},
    }
    response = requests.post(
        API + ROUTE,
        headers={"Accept": "application/json", "Content-Type": "application/json",
                 "X-Accept-Language": "en-US"},
        json=payload, timeout=(8, 30), allow_redirects=False,
    )
    response.raise_for_status()
    body = response.json()
    contents = body.get("contents") or []
    if not contents or not isinstance(contents[0], dict):
        raise SystemExit("service_offer_contents_missing")
    offer = contents[0].get("serviceOffer")
    if not isinstance(offer, dict):
        raise SystemExit("service_offer_object_missing")

    sample = {
        "response_keys": sorted(body.keys()),
        "pagination": {k: body.get(k) for k in
                       ("currentPageIndex", "pageSize", "totalElementNumber", "totalPageNumber", "isLastPage")},
        "wrapper_keys": sorted(contents[0].keys()),
        "serviceOffer": offer,
    }
    (out / "service-offer-json-shape.json").write_text(
        json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "http": response.status_code,
        "returned": len(contents),
        "total": body.get("totalElementNumber"),
        "serviceOffer_keys": sorted(offer.keys()),
        "saved": str(out / "service-offer-json-shape.json"),
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
