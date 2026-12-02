"""Offline LIST/DETAIL pipeline for user-supplied, authorized CDP exports.
No direct provider calls; no private data, reviewer text or auth payloads retained.
Public GitHub runs use synthetic fixture only. Source IDs remain namespace-separated.
"""
import argparse,collections,hashlib,json,re,sqlite3
from pathlib import Path
def obj(x):return x if isinstance(x,dict) else {}
def arr(x):return x if isinstance(x,list) else []
def sid(x):return str(x) if isinstance(x,(str,int)) and not isinstance(x,bool) and str(x) else None
def pick(x,keys):return {k:x[k] for k in keys if k in x and x[k] is not None}
def dump(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)
def source_rows(path):
    for line_no,line in enumerate(path.open(encoding="utf-8-sig"),1):
        if line.strip():
            r=json.loads(line)
            if r.get("event")=="AJAX_BODY" and r.get("status")==200:yield line_no,r
def roots(r):
    body=r.get("body")
    for e in body if isinstance(body,list) else [body]:
        if not obj(e).get("errors"):
            for k,v in obj(obj(e).get("data")).items():
                if v is not None:yield k,v
def fixture(path):
    data=[{"placeList":{"businesses":{"total":3,"items":[{"id":"fixture-p1","name":"Example A","detailCid":{"c0":"100/200/300","c1":"500/600"},"representativePrice":{"price":100},"hasBooking":True},{"id":"fixture-p2","name":"Example B","detailCid":{"c0":"100/200/301"}}]},"filtersInfo":{"filters":[{"key":"type","displayName":"Example filter","items":[{"name":"Example option","value":"x"}]}]}}},
      {"placeDetail":{"id":"fixture-p1","name":"Example A","category":{"category":"Example"},"businessHours":None}},
      {"placeDetail":{"id":"fixture-p3","name":"Example C"}},
      {"bookingItems":{"items":[{"id":"fixture-i1","businessId":"fixture-b1","name":"Example item","type":"stylist"}]},"bookableSchedules":[{"unitStartTime":"12:00","isBookable":True}]},
      {"styleImagesAndReviews":{"clousStyles":[{"id":"fixture-style1","title":"Example style"}]}},{"accommodationBookingDetails":{"roomTotal":0,"rooms":[]}}]
    path.write_text("\n".join(dump({"event":"AJAX_BODY","status":200,"url":"https://pcmap-api.place.naver.com/graphql","body":[{"data":x}]}) for x in data)+"\n",encoding="utf-8")
def init(db):
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS places(id TEXT PRIMARY KEY, payload TEXT NOT NULL, source TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS categories(path TEXT PRIMARY KEY,parent TEXT,code TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS place_categories(place_id TEXT REFERENCES places(id),slot TEXT,path TEXT REFERENCES categories(path),PRIMARY KEY(place_id,slot,path));
    CREATE TABLE IF NOT EXISTS search_observations(source TEXT PRIMARY KEY,total INTEGER,item_count INTEGER);
    CREATE TABLE IF NOT EXISTS filters(source TEXT,filter_key TEXT,label TEXT,option_count INTEGER,PRIMARY KEY(source,filter_key));
    CREATE TABLE IF NOT EXISTS details(place_id TEXT PRIMARY KEY,payload TEXT NOT NULL,source TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS detail_jobs(place_id TEXT PRIMARY KEY REFERENCES places(id),state TEXT CHECK(state IN ('pending_source','observed')));
    CREATE TABLE IF NOT EXISTS booking_items(business_id TEXT,item_id TEXT,payload TEXT NOT NULL,source TEXT NOT NULL,PRIMARY KEY(business_id,item_id));
    CREATE TABLE IF NOT EXISTS supplemental(source TEXT,root TEXT,item_count INTEGER,metadata TEXT,PRIMARY KEY(source,root));
    CREATE TABLE IF NOT EXISTS regions(code TEXT PRIMARY KEY,name TEXT,source TEXT NOT NULL);
    """)
def run(path,dbpath,stage,mode):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    db=sqlite3.connect(dbpath);init(db)
    with db:
        for line,r in source_rows(path):
            src=digest+":"+str(line)
            if stage=="catalog" and r.get("url","").endswith("/p/api/location/geocode"):
                for g in arr(obj(r.get("body")).get("results")):
                    code=sid(obj(g).get("code"))
                    if code:db.execute("INSERT OR REPLACE INTO regions VALUES(?,?,?)",(code,obj(g).get("name") if isinstance(obj(g).get("name"),str) else None,src))
            for root,v in roots(r):
                d=obj(v)
                if stage=="list" and root=="placeList":
                    b=obj(d.get("businesses"));items=arr(b.get("items"))
                    db.execute("INSERT OR REPLACE INTO search_observations VALUES(?,?,?)",(src,b.get("total") if type(b.get("total")) is int else None,len(items)))
                    for i in items:
                        i=obj(i);pid=sid(i.get("id"))
                        if not pid:continue
                        data=pick(i,["id","name","roadAddress","address","commonAddress","x","y","hasBooking","visitorReviewCount","visitorReviewScore","blogCafeReviewCount","imageUrl","imageUrls"])
                        data["representativePrice"]=pick(obj(i.get("representativePrice")),["price","priceName","isFiltered"])
                        db.execute("INSERT OR REPLACE INTO places VALUES(?,?,?)",(pid,dump(data),src))
                        db.execute("INSERT OR IGNORE INTO detail_jobs VALUES(?,'pending_source')",(pid,))
                        for slot in ("c0","c1","c2","c3"):
                            pathval=obj(i.get("detailCid")).get(slot)
                            if not isinstance(pathval,str) or not re.fullmatch(r"\d+(?:/\d+)*",pathval):continue
                            codes=pathval.split("/")
                            for n,code in enumerate(codes,1):
                                pathkey="/".join(codes[:n]);parent="/".join(codes[:n-1]) or None
                                db.execute("INSERT OR IGNORE INTO categories VALUES(?,?,?)",(pathkey,parent,code))
                            db.execute("INSERT OR IGNORE INTO place_categories VALUES(?,?,?)",(pid,slot,pathval))
                    for f in arr(obj(d.get("filtersInfo")).get("filters")):
                        f=obj(f);key=sid(f.get("key"))
                        if key:db.execute("INSERT OR REPLACE INTO filters VALUES(?,?,?,?)",(src,key,f.get("displayName") if isinstance(f.get("displayName"),str) else None,len(arr(f.get("items")))))
                if stage=="detail" and root=="placeDetail":
                    pid=sid(d.get("id"))
                    if not pid:continue
                    data=pick(d,["id","name","businessType","category","address","coordinate","businessHours","reprPrice"])
                    db.execute("INSERT OR REPLACE INTO details VALUES(?,?,?)",(pid,dump(data),src))
                    db.execute("UPDATE detail_jobs SET state='observed' WHERE place_id=?",(pid,))
                if stage=="catalog":
                    if root=="bookingItems":
                        for i in arr(d.get("items")):
                            i=obj(i);bid=sid(i.get("businessId"));iid=sid(i.get("id"))
                            if bid and iid:db.execute("INSERT OR REPLACE INTO booking_items VALUES(?,?,?,?)",(bid,iid,dump(pick(i,["id","businessId","name","type","bookingTimeUnit","isNPayUsed","postPaid","beautyStyleNums"])),src))
                    if root in {"bookableSchedules","styleImagesAndReviews","accommodationBookingDetails","hotelPriceComparisonSummary","hotelRoomPackages","visitorReviewStats"}:
                        items=arr(v) if root=="bookableSchedules" else arr(d.get("clousStyles" if root=="styleImagesAndReviews" else "rooms")) if root in {"styleImagesAndReviews","accommodationBookingDetails"} else []
                        meta={"fields":sorted(d),"linked_place_id":None}
                        if root=="bookableSchedules":meta["bookable_count"]=sum(obj(i).get("isBookable") is True for i in items)
                        db.execute("INSERT OR REPLACE INTO supplemental VALUES(?,?,?,?)",(src,root,len(items),dump(meta)))
    counts={t:db.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in ("places","categories","place_categories","search_observations","filters","details","detail_jobs","booking_items","supplemental","regions")}
    counts["matched_details"]=db.execute("SELECT COUNT(*) FROM places JOIN details ON places.id=details.place_id").fetchone()[0]
    counts["pending_details"]=db.execute("SELECT COUNT(*) FROM detail_jobs WHERE state='pending_source'").fetchone()[0]
    counts["filter_options"]=db.execute("SELECT COALESCE(SUM(option_count),0) FROM filters").fetchone()[0]
    counts["unlinked_schedules"]=db.execute("SELECT COALESCE(SUM(item_count),0) FROM supplemental WHERE root='bookableSchedules'").fetchone()[0]
    counts["style_rows_observed"]=db.execute("SELECT COALESCE(SUM(item_count),0) FROM supplemental WHERE root='styleImagesAndReviews'").fetchone()[0]
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    db.close()
    report={"mode":mode,"stage":stage,"source_sha256":digest,"counts":counts,"live_runner_verified":False,"full_coverage_verified":False,"unlinked_catalog_not_joined":True}
    print(dump(report));return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--db",type=Path,required=True);p.add_argument("--stage",choices=["list","detail","catalog","verify"],required=True);p.add_argument("--mode",choices=["fixture","authorized_input"],required=True);p.add_argument("--make-fixture",action="store_true");a=p.parse_args()
    a.db.parent.mkdir(parents=True,exist_ok=True)
    if a.make_fixture:
        if a.mode!="fixture":raise ValueError("fixture only")
        fixture(a.input)
    result=run(a.input,a.db,a.stage,a.mode)
    if a.mode=="fixture" and a.stage=="verify":
        c=result["counts"];assert (c["places"],c["details"],c["matched_details"],c["pending_details"],c["booking_items"],c["unlinked_schedules"])==(2,2,1,1,1,1)
