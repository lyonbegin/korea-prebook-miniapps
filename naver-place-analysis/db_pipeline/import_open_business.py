"""Separate public-data catalog, not NAVER data. Stream CSV into source-namespaced SQLite.
Public business attributes only; no identity matching or fabricated NAVER IDs."""
import argparse,csv,hashlib,json,sqlite3,collections
from pathlib import Path
REQUIRED=["상가업소번호","상호명","상권업종대분류코드","상권업종대분류명","상권업종중분류코드","상권업종중분류명","상권업종소분류코드","상권업종소분류명","시도명","시군구명","행정동명","법정동명","도로명주소","경도","위도"]
def number(s,low,high):
    try:
        n=float(s);return n if low<=n<=high else None
    except (ValueError,TypeError):return None
def load(source,dbpath,reportpath,source_url,reference_date,expected_sha):
    h=hashlib.sha256()
    with source.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    sha=h.hexdigest()
    if sha!=expected_sha:raise SystemExit("source checksum mismatch")
    dbpath.parent.mkdir(parents=True,exist_ok=True)
    if dbpath.exists():dbpath.unlink()
    db=sqlite3.connect(dbpath)
    db.executescript("""
    PRAGMA journal_mode=OFF;
    PRAGMA synchronous=OFF;
    CREATE TABLE source_manifest(source TEXT PRIMARY KEY,url TEXT,reference_date TEXT,sha256 TEXT,license_note TEXT);
    CREATE TABLE businesses(id TEXT PRIMARY KEY,name TEXT NOT NULL,city TEXT,district TEXT,admin_dong TEXT,legal_dong TEXT,address TEXT,longitude REAL,latitude REAL,category_code TEXT,source TEXT NOT NULL REFERENCES source_manifest(source));
    CREATE TABLE categories(code TEXT PRIMARY KEY,name TEXT NOT NULL,parent_code TEXT,level INTEGER);
    """)
    db.execute("INSERT INTO source_manifest VALUES(?,?,?,?,?)",("semas_public",source_url,reference_date,sha,"Original dataset: data.go.kr/15083033, public portal states unrestricted use. Mirror snapshot; provenance not independently certified."))
    seen=0;skipped=0;source_rows=0;cat={};batch=[]
    with source.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        missing=set(REQUIRED)-set(reader.fieldnames or [])
        if missing:raise SystemExit("missing required columns: "+str(sorted(missing)))
        for r in reader:
            source_rows+=1
            if r["시도명"]!="서울특별시":continue
            i=r["상가업소번호"].strip();n=r["상호명"].strip()
            if not i or not n:skipped+=1;continue
            parent=None
            for level,k in enumerate(("대","중","소"),1):
                code=r["상권업종"+k+"분류코드"].strip();label=r["상권업종"+k+"분류명"].strip()
                if code and label:
                    cat.setdefault(code,(code,label,parent,level));parent=code
            batch.append(("semas:"+i,n,r["시도명"],r["시군구명"],r["행정동명"],r["법정동명"],r["도로명주소"],number(r["경도"],124,132),number(r["위도"],33,39),parent,"semas_public"))
            seen+=1
            if len(batch)>=10000:
                db.executemany("INSERT OR REPLACE INTO businesses VALUES(?,?,?,?,?,?,?,?,?,?,?)",batch);batch.clear()
        if batch:db.executemany("INSERT OR REPLACE INTO businesses VALUES(?,?,?,?,?,?,?,?,?,?,?)",batch)
    db.executemany("INSERT INTO categories VALUES(?,?,?,?)",cat.values())
    db.executescript("CREATE INDEX region_idx ON businesses(district,legal_dong,category_code);CREATE INDEX category_idx ON businesses(category_code);CREATE INDEX name_idx ON businesses(name);")
    db.commit()
    total=db.execute("SELECT COUNT(*) FROM businesses").fetchone()[0]
    if not total:raise SystemExit("zero actual business records")
    assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    report={"source":"semas_public","reference_date":reference_date,"source_url":source_url,"sha256":sha,"source_rows":source_rows,"seoul_valid_rows":seen,"unique_businesses":total,"duplicates":seen-total,"skipped":skipped,"category_levels":dict(db.execute("SELECT level,COUNT(*) FROM categories GROUP BY level")),"district_counts":dict(db.execute("SELECT district,COUNT(*) FROM businesses GROUP BY district ORDER BY district")),"gangseo_dong_counts":dict(db.execute("SELECT legal_dong,COUNT(*) FROM businesses WHERE district='강서구' GROUP BY legal_dong")),"valid_coordinates":db.execute("SELECT COUNT(*) FROM businesses WHERE longitude IS NOT NULL AND latitude IS NOT NULL").fetchone()[0],"naver_records_added":0,"naver_mapping_verified":False,"booking_data_present":False,"integrity_check":"ok"}
    db.close()
    reportpath.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--db",type=Path,required=True);p.add_argument("--report",type=Path,required=True);p.add_argument("--source-url",required=True);p.add_argument("--reference-date",required=True);p.add_argument("--sha256",required=True);a=p.parse_args()
    load(a.input,a.db,a.report,a.source_url,a.reference_date,a.sha256)
