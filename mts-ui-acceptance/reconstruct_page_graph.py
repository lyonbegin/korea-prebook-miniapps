#!/usr/bin/env python3
"""Evidence graph for page reconstruction; never equate resource files or controller names with verified pages."""
import argparse,csv,json,pathlib,re,sqlite3,collections,hashlib

APPS=("toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich")
def csv_read(p):
    with p.open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))
def one(root,name):
    paths=list(root.rglob(name))
    if len(paths)!=1: raise ValueError(f"{root}: {name}: {len(paths)} copies")
    return paths[0]
def write(path,keys,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def descriptor(s,pkg):
    if s.startswith("L") and s.endswith(";"):return s
    if s.startswith("."):s=pkg+s
    elif "." not in s:s=pkg+"."+s
    return "L"+s.replace(".","/")+";"
def main():
    p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    summaries=[]
    for app in APPS:
        root=a.source/app; out=a.out/app;out.mkdir(exist_ok=True)
        xml=csv_read(one(root,app+"-xml-audit.csv"))
        screens=csv_read(one(root,app+"-screen-candidates.csv"))
        manifest=csv_read(one(root,app+"-manifest-audit.csv"))
        nav=csv_read(one(root,app+"-navigation-audit.csv"))
        layout=csv_read(one(root,app+"-layout-class-mapping.csv"))
        pkg=xml[0]["package"]
        db=sqlite3.connect(one(root,"hub-graph.sqlite").resolve().as_uri()+"?mode=ro",uri=True)
        db.row_factory=sqlite3.Row
        classes=list(db.execute("SELECT id,part,owner,parent,library_hint FROM classes"))
        if not classes: raise ValueError(app+": empty DEX graph")
        owners={r["owner"]:r for r in classes}
        candidates=collections.defaultdict(set)
        for s in screens:
            candidates[descriptor(s["class_name"],pkg)].add(s["evidence_type"])
        for s in manifest:
            if s["component_type"] in ("activity","activity-alias"):
                candidates[descriptor(s["class_name"],pkg)].add("manifest:"+s["component_type"])
        for r in classes:
            if r["library_hint"]==0 and re.search(r"(Activity|Fragment|Screen|ViewModel|ComposeView|Dialog|BottomSheet|Controller|Route|Navigator|Page)(?:\$[^;]*)?;$",r["owner"]):
                candidates[r["owner"]].add("dex_name_or_nested_candidate")
        # Identify obfuscated Activity/Fragment subclasses through inheritance.
        memo={}
        def hierarchy(owner):
            if owner in memo:return memo[owner]
            path=[];seen=set();cur=owner;kind=""
            while cur and cur not in seen:
                if cur in memo:kind=memo[cur];break
                if cur.startswith(("Landroid/","Landroidx/")):
                    if cur.endswith("Activity;"):kind="activity"
                    elif cur.endswith("Fragment;"):kind="fragment"
                    elif cur.endswith("Dialog;"):kind="dialog"
                    if kind:break
                seen.add(cur);path.append(cur)
                cur=owners[cur]["parent"] if cur in owners else ""
            for item in path:memo[item]=kind
            return kind
        for r in classes:
            kind=hierarchy(r["owner"])
            if kind and not r["library_hint"]:candidates[r["owner"]].add("dex_inheritance:"+kind)
        layout_by_name=collections.defaultdict(list)
        for r in xml:
            if r["xml_kind"]=="layout":
                layout_by_name[r["resource_name"]].append(r)
                layout_by_name[r["xml_path"].rsplit("/",1)[-1].removesuffix(".xml")].append(r)
        page_rows=[];links=[];resource_edges=[];seen_edges=set()
        def rid(r):return r["split"]+"/"+r["xml_path"]
        def link(owner,method,r,evidence):
            key=(owner,method,rid(r),evidence)
            if key in seen_edges:return
            seen_edges.add(key);links.append(dict(controller=owner,method=method,layout=rid(r),resource_id=r["resource_id"],evidence=evidence,status="STATIC_NOT_RUNTIME_VERIFIED"))
        lookup={(r["split"],r["xml_path"]):r for r in xml}
        for r in layout:
            item=lookup.get((r["split"],r["xml_path"]))
            if item:link(r["caller_class"],r["caller_method"],item,"R_LAYOUT_FIELD")
        # No cap on observed DEX references. Keep callers even if not page classes.
        for r in db.execute("""SELECT c.owner,m.name,f.field_name FROM field_refs f JOIN methods m ON m.id=f.caller JOIN classes c ON c.id=m.class_id WHERE f.target_owner LIKE '%R$layout;'"""):
            for item in layout_by_name.get(r["field_name"],[]):link(r["owner"],r["name"],item,"DEX_R_LAYOUT_FIELD")
        for r in xml:
            for kind,key in (("include","include_refs"),("resource_reference","resource_refs_first_120"),("text_reference","text_refs_first_80")):
                for ref in filter(None,r[key].split(";")):
                    resource_edges.append(dict(source=rid(r),edge=kind,target=ref,evidence="STATIC_XML_AUDIT_EXCERPT",status="NOT_RUNTIME_VERIFIED"))
        # Export candidate methods and observed calls to other candidates, plus framework UI entry sites.
        db.execute("CREATE TEMP TABLE candidate_owner(owner TEXT PRIMARY KEY)")
        db.executemany("INSERT INTO candidate_owner VALUES(?)",((c,) for c in candidates))
        call_rows=[]
        for r in db.execute("""SELECT c.owner,m.name,m.signature,k.target_owner,k.target_name,k.target_signature FROM candidate_owner o JOIN classes c ON c.owner=o.owner JOIN methods m ON m.class_id=c.id JOIN calls k ON k.caller=m.id LEFT JOIN candidate_owner t ON t.owner=k.target_owner WHERE t.owner IS NOT NULL OR k.target_name IN ('setContent','setContentView','inflate','navigate','loadUrl','add','replace','show','startActivity') OR k.target_owner LIKE 'Landroidx/compose/%' OR k.target_owner LIKE '%WebView%'"""):
            call_rows.append(dict(zip(("controller","method","signature","target_controller","target_method","target_signature"),r)))
        # Preserve original navigation and manifest CSVs as independent evidence, not asserted edges.
        linked=collections.Counter(x["controller"] for x in links)
        calls=collections.Counter(x["controller"] for x in call_rows)
        for owner,evidence in sorted(candidates.items()):
            page_rows.append(dict(candidate_id=app+"-"+hashlib.sha256(owner.encode()).hexdigest()[:16],controller=owner,evidence=";".join(sorted(evidence)),layout_links=linked[owner],ui_call_sites=calls[owner],page_status="UNCONFIRMED",runtime_capture="NOT_CAPTURED"))
        write(out/"page-controller-candidates.csv",["candidate_id","controller","evidence","layout_links","ui_call_sites","page_status","runtime_capture"],page_rows)
        write(out/"controller-layout-edges.csv",["controller","method","layout","resource_id","evidence","status"],links)
        write(out/"resource-dependency-edges.csv",["source","edge","target","evidence","status"],resource_edges)
        write(out/"controller-ui-call-edges.csv",["controller","method","signature","target_controller","target_method","target_signature"],call_rows)
        layout_controllers=collections.defaultdict(set)
        for edge in links:layout_controllers[edge["layout"]].add(edge["controller"])
        write(out/"layout-disposition.csv",["layout","resource_id","linked_controller_count","parse_error","disposition"],[dict(layout=rid(r),resource_id=r["resource_id"],linked_controller_count=len(layout_controllers[rid(r)]),parse_error=r["parse_error"],disposition="STATIC_ONLY_NOT_A_PAGE") for r in xml if r["xml_kind"]=="layout"])
        import shutil
        for name in ("manifest-audit","navigation-audit"):
            shutil.copyfile(one(root,app+"-"+name+".csv"),out/(name+".csv"))
        summary=dict(app=app,dex_classes=len(classes),controller_candidates=len(candidates),controller_layout_edges=len(links),resource_edges=len(resource_edges),ui_call_edges=len(call_rows),layouts=sum(r["xml_kind"]=="layout" for r in xml),layout_parse_failures=sum(r["xml_kind"]=="layout" and bool(r["parse_error"]) for r in xml),verified_pages=0)
        summaries.append(summary);print(json.dumps(summary),flush=True);db.close()
    (a.out/"summary.json").write_text(json.dumps(summaries,indent=2),encoding="utf-8")
if __name__=="__main__":main()
