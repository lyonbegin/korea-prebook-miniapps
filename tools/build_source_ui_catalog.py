#!/usr/bin/env python3
"""Build one duplicate-preserving UI catalog from the seven original app artifacts."""
import csv, gzip, json, pathlib, sys, collections

APPS = ["toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich"]
FIELDS = ["id","app","type","kind","title","split","root","elements","ids","id_count","text","includes","custom","click","refs","resource_id","resource_name","callers","source_path","candidate","evidence_type","interpretation","parse_error","source_status","runtime","source"]

def clean(v):
    return str(v or "").replace("\r"," ").replace("\n"," ").strip()

def load_csv(path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def main():
    if len(sys.argv)!=3:
        raise SystemExit("usage: build_source_ui_catalog.py ARTIFACT_ROOT OUTPUT_GZIP_JSONL")
    root=pathlib.Path(sys.argv[1]); outpath=pathlib.Path(sys.argv[2]); outpath.parent.mkdir(parents=True,exist_ok=True)
    found={a:{} for a in APPS}
    for p in root.rglob("*.csv"):
        n=p.name.lower()
        for app in APPS:
            if app not in n: continue
            if n.endswith("-xml-audit.csv"): found[app]["xml"]=p
            elif n.endswith("-screen-candidates.csv"): found[app]["screen"]=p
            elif n.endswith("-navigation-audit.csv"): found[app]["nav"]=p
            elif n.endswith("-layout-class-mapping.csv"): found[app]["mapping"]=p
    missing=[f"{a}:{k}" for a in APPS for k in ("xml","screen","nav") if k not in found[a]]
    if missing: raise SystemExit("Missing source report CSVs: "+", ".join(missing))
    counts=collections.Counter(); per_app=collections.Counter()
    with gzip.open(outpath,"wt",encoding="utf-8",newline="") as out:
        for app in APPS:
            mapping=collections.defaultdict(list)
            if "mapping" in found[app]:
                for m in load_csv(found[app]["mapping"]):
                    key=(clean(m.get("split")),clean(m.get("xml_path")))
                    caller=clean(m.get("caller_class"))+" :: "+clean(m.get("caller_method"))
                    if caller.strip(" :"): mapping[key].append(caller)
            for i,r in enumerate(load_csv(found[app]["xml"]),1):
                row={k:"" for k in FIELDS}
                row.update({"id":f"{app.upper()}-XML-{i:05d}","app":app,"type":"XML","kind":clean(r.get("xml_kind")),"title":clean(r.get("xml_path")),"split":clean(r.get("split")),"root":clean(r.get("root_tag")),"elements":clean(r.get("element_count")),"ids":clean(r.get("id_refs_first_100")),"id_count":clean(r.get("id_count")),"text":clean(r.get("text_refs_first_80")),"includes":clean(r.get("include_refs")),"custom":clean(r.get("custom_view_tags_first_40")),"click":clean(r.get("onClick_handlers")),"refs":clean(r.get("resource_refs_first_120")),"resource_id":clean(r.get("resource_id")),"resource_name":clean(r.get("resource_name")),"callers":";".join(mapping[(clean(r.get("split")),clean(r.get("xml_path")))]),"parse_error":clean(r.get("parse_error")),"source_status":clean(r.get("mapping_status")),"runtime":"NOT_RUNTIME_VERIFIED","source":found[app]["xml"].name})
                out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
                counts["XML"]+=1;per_app[app]+=1
            for i,r in enumerate(load_csv(found[app]["screen"]),1):
                row={k:"" for k in FIELDS}
                row.update({"id":f"{app.upper()}-SCREEN-{i:05d}","app":app,"type":"화면·컨트롤러 후보","kind":clean(r.get("component_type")),"title":clean(r.get("class_name")),"split":clean(r.get("split")),"evidence_type":clean(r.get("evidence_type")),"interpretation":clean(r.get("interpretation")),"source_status":clean(r.get("status")),"runtime":"NOT_RUNTIME_VERIFIED","source":found[app]["screen"].name})
                out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
                counts["화면·컨트롤러 후보"]+=1;per_app[app]+=1
            for i,r in enumerate(load_csv(found[app]["nav"]),1):
                candidate=clean(r.get("candidate"));row={k:"" for k in FIELDS}
                row.update({"id":f"{app.upper()}-NAV-{i:05d}","app":app,"type":"내비게이션 후보","kind":clean(r.get("source_type")),"title":candidate or "(원본 값 없음)","split":clean(r.get("split")),"source_path":clean(r.get("source_path")),"candidate":candidate,"source_status":clean(r.get("static_status")),"runtime":clean(r.get("runtime_status")),"source":found[app]["nav"].name})
                out.write(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n")
                counts["내비게이션 후보"]+=1;per_app[app]+=1
    print(json.dumps({"records":sum(counts.values()),"types":counts,"apps":per_app,"asset_bytes":outpath.stat().st_size},ensure_ascii=False))

if __name__=="__main__": main()
