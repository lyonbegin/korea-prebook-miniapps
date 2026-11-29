"""Optionally import approved records into a dedicated PostgreSQL schema."""
import json, os
from pathlib import Path
out=Path("output")
def load(name): return json.loads((out/(name+".json")).read_text())
report={"status":"blocked","reason":"Database connection or publishable records unavailable","inserted":0}
dsn=os.getenv("KYOBO_POSTGRES_DSN","")
if dsn:
    import psycopg
    matches={r["isbn"]:r for r in load("book_matches") if r["match_status"]=="exact" and r["rights_verified"]}
    books=[r for r in load("books") if r["isbn"] in matches]
    ranks=[r for r in load("rankings") if r["isbn"] in matches]
    if books:
        try:
            with psycopg.connect(dsn,connect_timeout=10) as conn, conn.cursor() as cur:
                cur.execute("CREATE SCHEMA IF NOT EXISTS kyobo_catalog")
                cur.execute("""CREATE TABLE IF NOT EXISTS kyobo_catalog.books
                    (isbn TEXT PRIMARY KEY,title TEXT NOT NULL,author TEXT,publisher TEXT,document_id TEXT NOT NULL)""")
                cur.execute("""CREATE TABLE IF NOT EXISTS kyobo_catalog.rankings
                    (isbn TEXT REFERENCES kyobo_catalog.books(isbn),section TEXT,category_code TEXT,rank INTEGER,sort_label TEXT,source TEXT,
                    observed_at TIMESTAMPTZ DEFAULT NOW(),PRIMARY KEY(isbn,section,category_code))""")
                cur.executemany("""INSERT INTO kyobo_catalog.books(isbn,title,author,publisher,document_id)
                    VALUES (%s,%s,%s,%s,%s) ON CONFLICT(isbn) DO UPDATE SET title=EXCLUDED.title,author=EXCLUDED.author,publisher=EXCLUDED.publisher,document_id=EXCLUDED.document_id""",
                    [(b["isbn"],b["title"],b["author"],b["publisher"],matches[b["isbn"]]["document_id"]) for b in books])
                cur.executemany("""INSERT INTO kyobo_catalog.rankings(isbn,section,category_code,rank,sort_label,source)
                    VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(isbn,section,category_code)
                    DO UPDATE SET rank=EXCLUDED.rank,sort_label=EXCLUDED.sort_label,source=EXCLUDED.source,observed_at=NOW()""",
                    [(r["isbn"],r["section"],r["category_code"],r["rank"],r["sort_label"],r["source"]) for r in ranks])
            report={"status":"completed","inserted":len(books),"memberships":len(ranks)}
        except Exception as exc:
            report={"status":"failed","reason":type(exc).__name__,"inserted":0}
(out/"postgres_status.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
