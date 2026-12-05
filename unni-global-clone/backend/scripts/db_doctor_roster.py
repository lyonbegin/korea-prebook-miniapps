"""Enrich every known public hospital with its SSR physician roster, then fetch public doctor pages."""
import argparse,json,time
from pathlib import Path
from collections import Counter,deque
from concurrent.futures import ThreadPoolExecutor
from db_reconcile import get_detail,status,save,append
def lines(p):return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
def main():
    p=argparse.ArgumentParser()
    for k in ("prior","retry","fourth","continuation","out"):p.add_argument("--"+k,required=True)
    a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    sources=[Path(a.prior)/"sql-readback.jsonl",Path(a.retry)/"sql-retry.jsonl",Path(a.fourth)/"sql-new.jsonl",Path(a.continuation)/"sql-new.jsonl"]
    hospitals=set()
    for src in sources:
        for x in lines(src):
            if x.get("kind")=="hospitals":hospitals.add(str(x["id"]))
    for root in (Path(a.fourth),Path(a.continuation)):
        for name in ("discovered.json","discovered.jsonl"):
            f=root/name
            if f.exists():
                try:
                    data=json.loads(f.read_text())
                    for k,i in data.get("all",data.get("ids",[])):
                        if k=="hospitals":hospitals.add(str(i))
                except Exception:pass
    base=status();save(out,"baseline.json",base);print("DB_BASELINE",json.dumps(base),flush=True)
    print("HOSPITAL_ROSTER_TARGETS",len(hospitals),flush=True)
    doctor_ids=set();hospital_rows=[];blocked=None
    q=deque(sorted(hospitals,key=int))
    with ThreadPoolExecutor(max_workers=2) as pool:
        while q and not blocked:
            batch=[q.popleft() for _ in range(min(12,len(q)))]
            for row,extra in pool.map(get_detail,[("hospitals",i) for i in batch]):
                hospital_rows.append(row);append(out,"hospital-roster.jsonl",row)
                doctor_ids.update(i for k,i in extra if k=="doctors")
                if row.get("source_http") in (401,403,429):blocked="source_denial_"+str(row["source_http"])
            print("HOSPITAL_ROSTER_PROGRESS",json.dumps({"done":len(hospital_rows),"total":len(hospitals),"public_doctor_ids":len(doctor_ids),"fresh_hospital_writes":sum(x["fresh_write"] for x in hospital_rows),"blocked":blocked}),flush=True)
            if len(hospital_rows)%60==0:save(out,"doctors.json",{"ids":sorted(doctor_ids,key=int)})
            time.sleep(.25)
    save(out,"doctors.json",{"ids":sorted(doctor_ids,key=int)})
    doctor_rows=[]
    dq=deque(sorted(doctor_ids,key=int))
    with ThreadPoolExecutor(max_workers=2) as pool:
        while dq and not blocked:
            batch=[dq.popleft() for _ in range(min(12,len(dq)))]
            for row,extra in pool.map(get_detail,[("doctors",i) for i in batch]):
                doctor_rows.append(row);append(out,"doctor-profile.jsonl",row)
                if row.get("source_http") in (401,403,429):blocked="source_denial_"+str(row["source_http"])
            print("DOCTOR_PROFILE_PROGRESS",json.dumps({"done":len(doctor_rows),"total":len(doctor_ids),"fresh":sum(x["fresh_write"] for x in doctor_rows),"sql_exists":sum(x["sql_exists"] for x in doctor_rows),"blocked":blocked}),flush=True)
            time.sleep(.25)
    final=status()
    summary={"before":base["records"],"after":final["records"],"known_hospitals_rechecked":len(hospital_rows),"hospital_fresh_writes":sum(x["fresh_write"] for x in hospital_rows),"public_doctor_ids_discovered":len(doctor_ids),"doctor_pages_attempted":len(doctor_rows),"doctor_pages_fresh":sum(x["fresh_write"] for x in doctor_rows),"doctor_pages_saved":sum(x["sql_exists"] for x in doctor_rows),"doctor_http":dict(Counter(str(x.get("source_http","error")) for x in doctor_rows)),"blocked":blocked}
    save(out,"summary.json",summary);print("DB_AFTER",json.dumps(final),flush=True);print("DOCTOR_ROSTER_SUMMARY",json.dumps(summary),flush=True)
    if blocked:raise SystemExit(blocked)
if __name__=="__main__":main()
