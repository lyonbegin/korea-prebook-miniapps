"""Build one-search-per-title queue and parse supplied/authorized search responses.
No network calls. Raw responses must be obtained through a permitted source.
"""
import argparse, json, re, sqlite3, unicodedata
from pathlib import Path

def key(s):
    return " ".join(unicodedata.normalize("NFKC",str(s or "")).split()).casefold()
def search_title(title):
    title=" ".join(str(title or "").split())
    # Preserve short titles and volume/edition identifiers. Only shorten clear long subtitles.
    if len(title)>50:
        parts=re.split(r"\s+[:：–—]\s+|[:：]",title,maxsplit=1)
        if len(parts)>1 and len(parts[0].strip())>=4:title=parts[0].strip()
    return title

def top10(payload):
    block=payload["results"]["documents"]
    docs=block["content"]["documents"]
    positions=block.get("tracking_data",{}).get("results_positions",{})
    # Prefer the server's observed position, otherwise preserve response order.
    ranked=sorted(enumerate(docs),key=lambda p:(positions.get(str(p[1].get("id")),p[0]),p[0]))
    seen=set(); rows=[]
    for i,d in ranked:
        docid=str(d.get("id") or "")
        if not docid or docid in seen:continue
        seen.add(docid)
        author=d.get("author") or {}
        rows.append({"result_rank":positions.get(docid,i)+1,"document_id":docid,"title":d.get("title"),"description":d.get("description"),"uploader_display":author.get("name") if isinstance(author,dict) else None,"page_count":d.get("pageCount"),"reader_url":d.get("reader_url"),"image_url":d.get("image_url"),"retina_image_url":d.get("retina_image_url"),"released_at":d.get("releasedAt"),"views":d.get("views"),"match_status":"not_reviewed"})
        if len(rows)==10:break
    return rows

def run(books,responses,out):
    out.mkdir(exist_ok=True,parents=True)
    jobs={}; links=[]
    for row in books:
        title=search_title(row.get("title"))
        if not title:continue
        q=key(title)
        jobs.setdefault(q,{"query_key":q,"query":title,"status":"pending","candidate_count":0})
        links.append({"identity_key":row.get("identity_key") or row.get("sale_product_id") or row.get("product_code"),"query_key":q,"original_title":row["title"],"category_url":row.get("category_url"),"rank":row.get("rank")})
    candidates=[];ignored=0;parsed=0
    for payload in responses:
        q=key(payload.get("originalQuery") or payload.get("query"))
        if q not in jobs:ignored+=1;continue
        if jobs[q]["status"]!="pending":continue
        try:rows=top10(payload)
        except (KeyError,TypeError,ValueError):jobs[q]["status"]="parse_error";continue
        parsed+=1
        jobs[q]["status"]="candidates_ready" if rows else "no_result"
        jobs[q]["candidate_count"]=len(rows)
        candidates.extend({"query_key":q,**r} for r in rows)
    db=sqlite3.connect(out/"scribd_candidate_pool.sqlite3")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS search_jobs(query_key TEXT PRIMARY KEY,query TEXT,status TEXT,candidate_count INTEGER);
    CREATE TABLE IF NOT EXISTS book_query_links(identity_key TEXT,query_key TEXT,original_title TEXT,category_url TEXT,rank INTEGER);
    CREATE TABLE IF NOT EXISTS candidates(query_key TEXT,document_id TEXT,result_rank INTEGER,title TEXT,metadata_json TEXT,match_status TEXT,PRIMARY KEY(query_key,document_id));
    """)
    db.executemany("INSERT OR REPLACE INTO search_jobs VALUES (:query_key,:query,:status,:candidate_count)",jobs.values())
    db.executemany("INSERT INTO book_query_links VALUES (:identity_key,:query_key,:original_title,:category_url,:rank)",links)
    db.executemany("INSERT OR REPLACE INTO candidates VALUES (?,?,?,?,?,?)",[(x["query_key"],x["document_id"],x["result_rank"],x["title"],json.dumps(x,ensure_ascii=False),x["match_status"]) for x in candidates])
    db.commit();db.close()
    summary={"input_books":len(books),"unique_searches":len(jobs),"book_links":len(links),"parsed_search_responses":parsed,"candidate_count":len(candidates),"pending_searches":sum(x["status"]=="pending" for x in jobs.values()),"unmatched_response_queries":ignored,"live_requests":0,"ai_verified":0}
    for n,v in [("search_jobs",list(jobs.values())),("book_query_links",links),("candidate_pool",candidates),("candidate_summary",summary)]:
        (out/(n+".json")).write_text(json.dumps(v,ensure_ascii=False,indent=2))
    return summary

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--books",required=True);p.add_argument("--responses",nargs="*",default=[]);p.add_argument("--out",default="output");args=p.parse_args()
    books=json.loads(Path(args.books).read_text())
    responses=[json.loads(Path(f).read_text()) for f in args.responses]
    fixture={"results":{"documents":{"content":{"documents":[{"id":i,"title":"sample "+str(i)} for i in range(1,41)]},"tracking_data":{"results_positions":{str(i):40-i for i in range(1,41)}}}}}
    assert [x["document_id"] for x in top10(fixture)]==[str(i) for i in range(40,30,-1)]
    print(json.dumps(run(books,responses,Path(args.out)),ensure_ascii=False))
