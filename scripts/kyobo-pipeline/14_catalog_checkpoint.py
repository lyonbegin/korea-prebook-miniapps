"""Normalize captured, permitted diagnostic metadata without fetching the source again.
Preserve original rank; never infer an ISBN from a non-ISBN identifier without checksum."""
import json,re,sqlite3,unicodedata,os
from pathlib import Path
from collections import Counter,defaultdict
out=Path("output");out.mkdir(exist_ok=True)
old=json.loads(Path("prior/catalog_records.json").read_text())
def isbn(v):
    s=re.sub(r"[\s-]","",str(v or "")).upper()
    if re.fullmatch(r"97[89]\d{10}",s) and sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(s))%10==0:return s
    if re.fullmatch(r"\d{9}[\dX]",s) and sum((10-i)*(10 if c=="X" else int(c)) for i,c in enumerate(s))%11==0:
        n="978"+s[:9];return n+str((-sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(n)))%10)
    return ""
def norm(v):return "".join(c for c in unicodedata.normalize("NFKC",str(v or "")).casefold() if c.isalnum())
def recover(row):
    direct=isbn(row.get("isbn"))
    if direct:return direct,"isbn"
    # Product codes are not assumed to be ISBNs; checksum-valid candidates only.
    for k in ("product_code","sale_product_id"):
        value=isbn(row.get(k))
        if value:return value,k+"_candidate"
    return "","missing_or_invalid"
rows=[];books={};collisions=[];groups=defaultdict(list)
for x in old:
    y=dict(x);y["isbn_normalized"],y["isbn_provenance"]=recover(x)
    y["isbn_verified"]=y["isbn_provenance"]=="isbn"
    y["identity_key"]=("isbn:"+y["isbn_normalized"]) if y["isbn_verified"] else ("product:"+str(x.get("sale_product_id") or x.get("product_code") or ""))
    if y["identity_key"]=="product:":continue
    rows.append(y);groups[y["category_url"]].append(y)
    if y["identity_key"] in books and norm(books[y["identity_key"]]["title"])!=norm(y["title"]):
        collisions.append(y["identity_key"])
    else:books.setdefault(y["identity_key"],y)
# Do not publish or automatically match a candidate ISBN or unverified contributor.
raw=os.getenv("SCRIBD_AUTHORIZED_INDEX_JSON","")
index_status="not_configured";index=[]
if raw:
    try:
        src=json.loads(raw)
        if src.get("authorized") is True and src.get("authorization_reference") and src.get("artifact_export_authorized") is True:
            index=src["documents"];index_status="configured"
        else:index_status="authorization_not_verified"
    except (ValueError,KeyError,TypeError):index_status="invalid"
by_title=defaultdict(list)
for d in index:
    if isinstance(d,dict):by_title[norm(d.get("title"))].append(d)
matches=[]
for key,x in books.items():
    candidates=by_title.get(norm(x["title"]),[])
    # Contributor role is not yet verified. Keep candidate evidence, not exact matches.
    matches.append({"identity_key":key,"status":"review" if candidates else ("no_result" if index_status=="configured" else "not_searched"),"candidate_count":len(candidates),"candidate_ids":[str(d["document_id"]) for d in candidates if d.get("document_id")],"publishable":False})
db=sqlite3.connect(out/"catalog_checkpoint.sqlite3")
db.executescript("""
CREATE TABLE books(identity_key TEXT PRIMARY KEY,title TEXT,contributor_display TEXT,publisher TEXT,isbn TEXT,isbn_provenance TEXT,product_code TEXT,sale_product_id TEXT);
CREATE TABLE rankings(identity_key TEXT,category_url TEXT,rank INTEGER,rank_verified INTEGER,api_sort TEXT,api_page INTEGER,response_position INTEGER,PRIMARY KEY(category_url,rank));
CREATE TABLE match_queue(identity_key TEXT PRIMARY KEY,status TEXT,candidate_count INTEGER);
""")
db.executemany("INSERT INTO books VALUES (?,?,?,?,?,?,?,?)",[(k,x["title"],x.get("contributor_display"),x.get("publisher"),x["isbn_normalized"],x["isbn_provenance"],x.get("product_code"),x.get("sale_product_id")) for k,x in books.items()])
db.executemany("INSERT INTO rankings VALUES (?,?,?,?,?,?,?)",[(x["identity_key"],x["category_url"],x.get("rank"),int(x["rank_verified"]),x["api_sort"],x["api_page"],x["response_position"]) for x in rows if x["rank_verified"]])
db.executemany("INSERT INTO match_queue VALUES (?,?,?)",[(x["identity_key"],x["status"],x["candidate_count"]) for x in matches])
db.commit();db.close()
summary={"input_rows":len(old),"normalized_rows":len(rows),"unique_products":len(books),"verified_rank_rows":sum(x["rank_verified"] for x in rows),"isbn_provenance":dict(Counter(x["isbn_provenance"] for x in rows)),"identity_collisions":len(set(collisions)),"category_coverage":[{"url":k,"rows":len(v),"first_rank":min(x["rank"] for x in v),"last_rank":max(x["rank"] for x in v)} for k,v in groups.items()],"scribd_index_status":index_status,"match_status":dict(Counter(x["status"] for x in matches)),"production_records":0,"publishable_records":0}
for name,data in [("normalized_catalog",rows),("match_queue",matches),("checkpoint_summary",summary)]:
    (out/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
assert len(rows)==len(old) and not collisions,"Identity normalization incomplete"
