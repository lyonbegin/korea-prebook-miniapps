"""Produce normalized local database and final coverage report."""
import json, sqlite3
from pathlib import Path
out=Path("output")
def load(n):
    return json.loads((out/(n+".json")).read_text())
books=load("books"); ranks=load("rankings"); matches=load("book_matches")
db=sqlite3.connect(out/"catalog.sqlite3")
db.executescript("""
CREATE TABLE IF NOT EXISTS books(isbn TEXT PRIMARY KEY,title TEXT,author TEXT,publisher TEXT);
CREATE TABLE IF NOT EXISTS rankings(isbn TEXT,section TEXT,category_code TEXT,rank INTEGER,sort_label TEXT,source TEXT,PRIMARY KEY(isbn,section,category_code));
CREATE TABLE IF NOT EXISTS matches(isbn TEXT PRIMARY KEY,match_status TEXT,document_id TEXT,rights_verified INTEGER);
CREATE VIEW IF NOT EXISTS publishable_books AS SELECT b.*,m.document_id FROM books b JOIN matches m USING(isbn) WHERE m.match_status='exact' AND m.rights_verified=1;
""")
db.executemany("INSERT OR IGNORE INTO books VALUES (:isbn,:title,:author,:publisher)",books)
db.executemany("INSERT OR IGNORE INTO rankings VALUES (:isbn,:section,:category_code,:rank,:sort_label,:source)",ranks)
db.executemany("INSERT OR REPLACE INTO matches VALUES (:isbn,:match_status,:document_id,:rights_verified)",matches)
db.commit()
count=db.execute("SELECT count(*) FROM publishable_books").fetchone()[0]
db.close()
summary={"structure":load("coverage_summary"),"source_contract":load("source_contract"),"catalog":load("catalog_status"),"matching":load("match_status"),"publishable_books":count}
summary["overall_status"]="partial_or_blocked" if (summary["structure"].get("pending_category_pages") or not summary["source_contract"].get("coverage_complete") or summary["catalog"]["status"]!="completed" or summary["matching"]["status"]!="completed") else "completed"
(out/"final_report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps({"overall_status":summary["overall_status"],"publishable_books":count},ensure_ascii=False))
