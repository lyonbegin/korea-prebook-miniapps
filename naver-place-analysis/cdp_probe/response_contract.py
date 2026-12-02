"""Inspect observed NAVER web response structure, including batched GraphQL.
No request replay. No raw response values, user identifiers, reviews or credentials saved.
"""
import re
from urllib.parse import urlsplit
ROOT=re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,100}$")
PUBLIC_ROOTS={"placeList","placeDetail","nmapSummaryBusiness","bookingItems","bookableSchedules","visitorReviewStats","visitorReviewStatsByBookingBusinessId","hotelPriceComparisonSummary","hotelRoomPackages","accommodationBookingDetails","styleImagesAndReviews","reverseGeocodingAddr","holidays"}
def obj(v):return v if isinstance(v,dict) else {}
def arr(v):return v if isinstance(v,list) else []
def entries(v):return v if isinstance(v,list) else [v] if isinstance(v,dict) else []
def operation_names(v):
    return sorted({e["operationName"] for e in entries(v) if isinstance(e,dict) and isinstance(e.get("operationName"),str) and ROOT.fullmatch(e["operationName"])})
def root_names(v):
    return sorted({k for e in entries(v) for k in obj(obj(e).get("data")) if ROOT.fullmatch(k)})
def fields(items):
    return sorted({k for item in arr(items) if isinstance(item,dict) for k in item if ROOT.fullmatch(k)})
def inspect_body(url,body):
    p=urlsplit(url);result={"batch":isinstance(body,list),"roots":root_names(body),"graphql_error_count":sum(len(arr(obj(e).get("errors"))) for e in entries(body)),"public_contracts":[]}
    def add(kind,**meta):result["public_contracts"].append({"kind":kind,**meta})
    for e in entries(body):
        if arr(obj(e).get("errors")):continue
        for root,value in obj(obj(e).get("data")).items():
            if root not in PUBLIC_ROOTS or value is None:continue
            d=obj(value)
            if root=="placeList":
                b=obj(d.get("businesses"));items=arr(b.get("items"));filters=arr(obj(d.get("filtersInfo")).get("filters"))
                add(root,total=b.get("total") if type(b.get("total")) is int else None,item_count=len(items),unique_id_count=len({str(i["id"]) for i in items if isinstance(i,dict) and i.get("id") is not None}),item_fields=fields(items),filter_count=len(filters),filter_option_count=sum(len(arr(obj(f).get("items"))) for f in filters),category_fields=fields([obj(i).get("detailCid") for i in items]),price_fields=fields([obj(i).get("representativePrice") for i in items]))
            elif root=="bookingItems":
                items=arr(d.get("items"));add(root,item_count=len(items),item_fields=fields(items))
            elif root=="bookableSchedules":
                items=arr(value);add(root,item_count=len(items),bookable_count=sum(obj(i).get("isBookable") is True for i in items),item_fields=fields(items))
            elif root=="styleImagesAndReviews":
                items=arr(d.get("clousStyles"));add(root,item_count=len(items),item_fields=fields(items))
            else:add(root,field_names=fields([d]))
    if p.hostname=="map.naver.com":
        d=obj(body);path=p.path
        if path=="/p/api/search/query-analyze":add("queryAnalysis",field_names=fields([d]),result_count=len(arr(d.get("results"))))
        elif path.startswith("/p/api/place/summary/"):
            detail=obj(obj(d.get("data")).get("placeDetail"));add("placeSummary",field_names=fields([detail]),nonempty=bool(detail))
        elif path=="/p/api/location/geocode":add("geocode",result_count=len(arr(d.get("results"))),item_fields=fields(d.get("results")))
    return result
