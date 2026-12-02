"""M8: checkpoint existing DB acquisition backlog without replaying private endpoints."""
import argparse,sqlite3,json
from pathlib import Path
def summarize(dbpath):
    db=sqlite3.connect(dbpath)
    try:
        counts=dict(db.execute("SELECT state, COUNT(*) FROM detail_jobs GROUP BY state"))
        pending=db.execute("SELECT COUNT(*) FROM detail_jobs WHERE state='pending_source'").fetchone()[0]
        matched=db.execute("SELECT COUNT(*) FROM places JOIN details ON places.id=details.place_id").fetchone()[0]
        invalid=db.execute("SELECT COUNT(*) FROM detail_jobs j LEFT JOIN details d ON d.place_id=j.place_id WHERE j.state='observed' AND d.place_id IS NULL").fetchone()[0]
        assert invalid==0
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        return {"detail_queue":counts,"pending":pending,"matched":matched,"automated_acquisition_enabled":False,"state":"AWAITING_AUTHORIZED_CAPTURE" if pending else "NO_PENDING_DETAIL_ROWS","full_coverage_verified":False}
    finally:db.close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",type=Path,required=True);p.add_argument("--output",type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB missing")
    result=summarize(a.db)
    s=json.dumps(result,ensure_ascii=False,indent=2)
    if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(s,encoding="utf-8")
    print(s)
