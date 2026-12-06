"""Build evidence-only UI/XML/manifest/navigation inventories from APKTool decoded trees.
No proprietary XML source is copied into the output; only structural metadata is emitted.
"""
import argparse, csv, hashlib, json, pathlib, re, xml.etree.ElementTree as ET
from collections import Counter

ANDROID = "{http://schemas.android.com/apk/res/android}"
def local(tag): return tag.rsplit("}",1)[-1]
def attr(el, name):
    return el.attrib.get(ANDROID + name, el.attrib.get(name, ""))
def csv_write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w=csv.writer(f); w.writerow(header); w.writerows(rows)
def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()
def xml_kind(rel):
    if re.match(r"res/layout(?:-[^/]+)?/", rel): return "layout"
    if rel.startswith("res/menu/"): return "menu"
    if rel.startswith("res/navigation/"): return "navigation"
    if rel.startswith("res/values"): return "values"
    if rel.startswith("res/drawable"): return "drawable"
    if rel.startswith("res/color"): return "color"
    if rel.startswith("res/xml"): return "xml-config"
    if rel.startswith("assets/"): return "asset-xml"
    return "other-resource-xml"
def parse_xml(path):
    try:
        root=ET.parse(path).getroot()
        nodes=list(root.iter())
        ids=[]; includes=[]; click=[]; custom=[]; textrefs=[]; refs=[]; nav=[]
        for e in nodes:
            tag=local(e.tag)
            ident=attr(e,"id")
            if ident: ids.append(ident)
            if tag=="include" and attr(e,"layout"): includes.append(attr(e,"layout"))
            if attr(e,"onClick"): click.append(attr(e,"onClick"))
            if "." in tag and not tag.startswith("androidx."): custom.append(tag)
            if attr(e,"text"): textrefs.append(attr(e,"text"))
            for k,v in e.attrib.items():
                if isinstance(v,str) and v.startswith("@"):
                    refs.append(v)
            if tag in ("fragment","activity","dialog","action","deepLink","navigation"):
                nav.append(tag+":"+clean(attr(e,"id") or attr(e,"name") or attr(e,"destination")))
        return {"root":local(root.tag),"nodes":len(nodes),"ids":ids,"includes":includes,
                "click":click,"custom":custom,"textrefs":textrefs,"refs":refs,"nav":nav,"error":""}
    except Exception as e:
        return {"root":"","nodes":0,"ids":[],"includes":[],"click":[],"custom":[],
                "textrefs":[],"refs":[],"nav":[],"error":str(e)[:240]}
def parse_aapt_manifest(path, app, package, split):
    rows=[]; current=None; current_indent=0; context=""
    if not path.exists(): return rows
    for line in path.read_text(errors="replace").splitlines():
        m=re.match(r"^(\s*)E: (activity-alias|activity|service|receiver|provider)(?:\s|$)",line)
        if m:
            if current: rows.append(current)
            current_indent=len(m.group(1)); context=""
            current={"app":app,"package":package,"split":split,"component_type":m.group(2),
                     "class_name":"","exported":"","permission":"","launchable":"NO",
                     "intent_actions":"","intent_categories":"","source":"aapt_xmltree"}
            continue
        if not current: continue
        indent=len(line)-len(line.lstrip())
        node=re.match(r"^\s*E: (intent-filter|action|category|data)(?:\s|$)",line)
        if node:
            context=node.group(1)
            continue
        if indent<=current_indent:
            rows.append(current); current=None; context=""
            continue
        m=re.search(r'android:name[^=]*="([^"]+)"',line)
        if not context:
            if m: current["class_name"]=m.group(1)
            m2=re.search(r'android:exported[^=]*=([^ ]+)',line)
            if m2: current["exported"]=m2.group(1)
            m2=re.search(r'android:permission[^=]*="([^"]+)"',line)
            if m2: current["permission"]=m2.group(1)
        elif m and context=="action":
            current["intent_actions"] += (";" if current["intent_actions"] else "")+m.group(1)
        elif m and context=="category":
            current["intent_categories"] += (";" if current["intent_categories"] else "")+m.group(1)
        if "android.intent.action.MAIN" in current["intent_actions"] and "android.intent.category.LAUNCHER" in current["intent_categories"]:
            current["launchable"]="YES"
    if current: rows.append(current)
    return rows
def parse_manifest(root, app, package, split, aapt_path):
    p=root/"AndroidManifest.xml"
    rows=[]
    if p.exists():
        try:
            doc=ET.parse(p).getroot()
            for e in doc.iter():
                typ=local(e.tag)
                if typ not in ("activity","activity-alias","service","receiver","provider"): continue
                name=attr(e,"name")
                if not name: continue
                actions=[]; cats=[]
                for f in e.findall("intent-filter"):
                    actions += [attr(x,"name") for x in f.findall("action") if attr(x,"name")]
                    cats += [attr(x,"name") for x in f.findall("category") if attr(x,"name")]
                rows.append({"app":app,"package":package,"split":split,"component_type":typ,
                    "class_name":name,"exported":attr(e,"exported"),"permission":attr(e,"permission"),
                    "launchable":"YES" if "android.intent.action.MAIN" in actions and "android.intent.category.LAUNCHER" in cats else "NO",
                    "intent_actions":";".join(actions),"intent_categories":";".join(cats),"source":"apktool_manifest"})
            if rows: return rows
        except Exception:
            pass
    return parse_aapt_manifest(aapt_path,app,package,split)
def load_public_layout_names(roots):
    names={}
    for root in roots:
        for path in root.glob("res/values*/public.xml"):
            try:
                doc=ET.parse(path).getroot()
                for e in doc:
                    if e.attrib.get("type")=="layout":
                        names[e.attrib.get("id","").lower()]=e.attrib.get("name","")
            except Exception:
                continue
    return names

def load_layout_callers(dbpath):
    result={}
    if not dbpath or not pathlib.Path(dbpath).exists(): return result
    import sqlite3
    db=sqlite3.connect("file:"+str(pathlib.Path(dbpath).resolve())+"?mode=ro",uri=True)
    q="""SELECT c.owner,m.name,f.field_name
         FROM field_refs f JOIN methods m ON m.id=f.caller
         JOIN classes c ON c.id=m.class_id
         WHERE f.target_owner LIKE '%R$layout;'
         ORDER BY f.field_name,c.owner,m.name"""
    for owner,method,name in db.execute(q):
        result.setdefault(name,[]).append((owner,method))
    db.close()
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--app",required=True); p.add_argument("--package",required=True)
    p.add_argument("--version",default=""); p.add_argument("--decoded",required=True)
    p.add_argument("--report",required=True); p.add_argument("--static",default="")
    p.add_argument("--components",default=""); p.add_argument("--hub",default="")
    p.add_argument("--module-candidates",default=""); p.add_argument("--db",default="")
    a=p.parse_args(); app=a.app; package=a.package; report=pathlib.Path(a.report); report.mkdir(parents=True,exist_ok=True)
    roots=sorted(pathlib.Path(a.decoded).glob("decoded-*"))
    if not roots: roots=[pathlib.Path(a.decoded)]
    xml_rows=[]; nav_rows=[]; manifest_rows=[]; string_rows=[]; layout_map_rows=[]; screen_candidate_rows=[]; layout_count=0; xml_count=0
    public_names=load_public_layout_names(roots); layout_callers=load_layout_callers(a.db)
    for root in roots:
        split=root.name.replace("decoded-","")
        for path in sorted(root.rglob("*.xml")):
            rel=path.relative_to(root).as_posix()
            if not (rel.startswith("res/") or rel.startswith("assets/")): continue
            xml_count+=1; kind=xml_kind(rel); parsed=parse_xml(path)
            resource_id=""; resource_name=path.stem
            if kind=="layout" and path.stem.isdigit():
                resource_id="0x%08x" % int(path.stem)
                resource_name=public_names.get(resource_id,"")
            callers=layout_callers.get(resource_name,[]) if kind=="layout" else []
            if kind=="layout":
                layout_count+=1
                for owner,method in callers:
                    layout_map_rows.append([app,package,split,rel,resource_id,resource_name,owner,method,
                        "DEX_R_LAYOUT_FIELD_REFERENCE_CANDIDATE_NOT_RUNTIME_CONFIRMED"])
            xml_rows.append([app,package,a.version,split,rel,kind,resource_id,resource_name,parsed["root"],parsed["nodes"],
                len(parsed["ids"]),";".join(parsed["ids"][:100]),";".join(parsed["includes"]),
                ";".join(parsed["custom"][:40]),";".join(parsed["click"]),
                ";".join(parsed["textrefs"][:80]),";".join(parsed["refs"][:120]),
                parsed["error"],"PATH_AND_STRUCTURE_INDEXED_NOT_SCREEN_MAPPED"])
            if kind in ("navigation","menu"):
                for e in parsed["nav"]:
                    nav_rows.append([app,package,split,rel,kind,e,"STATIC_XML_CANDIDATE","NOT_RUNTIME_VERIFIED"])
                # Menu item nodes do not necessarily use navigation element tags.
                try:
                    doc=ET.parse(path).getroot()
                    for e in doc.iter():
                        if local(e.tag)=="item":
                            nav_rows.append([app,package,split,rel,kind,
                                "item:"+clean(attr(e,"id") or attr(e,"title")),
                                "STATIC_XML_CANDIDATE","NOT_RUNTIME_VERIFIED"])
                except Exception: pass
            if rel.startswith("res/values") and path.name=="strings.xml":
                try:
                    doc=ET.parse(path).getroot()
                    locale=rel.split("/")[1] if "/" in rel else "default"
                    for e in doc:
                        if local(e.tag)=="string":
                            val=clean("".join(e.itertext()))
                            if val: string_rows.append([app,package,split,locale,e.attrib.get("name",""),val[:240],hashlib.sha256(val.encode()).hexdigest()[:16]])
                except Exception: pass
        manifest_rows.extend(parse_manifest(root,app,package,split,report/(split+"-manifest-tree.txt")))
    for row in manifest_rows:
        nav_rows.append([app,package,row["split"],"AndroidManifest.xml","manifest-activity",
            row["class_name"],"MANIFEST_ENTRY_CANDIDATE","NOT_RUNTIME_VERIFIED"])
        if row["component_type"] in ("activity","activity-alias"):
            screen_candidate_rows.append([app,"manifest_component",row["class_name"],row["component_type"],
                row["split"],"Manifest declaration only; may be SDK/internal and is not a confirmed user screen",
                "CANDIDATE_NOT_RUNTIME_CONFIRMED"])
    if a.db and pathlib.Path(a.db).exists():
        import sqlite3
        db=sqlite3.connect("file:"+str(pathlib.Path(a.db).resolve())+"?mode=ro",uri=True)
        if app=="toss":
            q="""SELECT owner,parent,flags FROM classes
                 WHERE library_hint=0 AND
                 (owner LIKE 'Lim/toss/tosssecurities/%' OR owner LIKE 'Lviva/republica/toss/%')
                 AND (owner LIKE '%Activity;' OR owner LIKE '%Fragment;' OR owner LIKE '%ViewModel;'
                      OR owner LIKE '%ComposeView;' OR owner LIKE '%Screen;')
                 ORDER BY owner"""
        else:
            q="""SELECT DISTINCT c.owner,c.parent,c.flags FROM classes c
                 JOIN module_candidates x ON x.class_id=c.id
                 WHERE c.library_hint=0 AND
                 (c.owner LIKE '%Activity;' OR c.owner LIKE '%Fragment;' OR c.owner LIKE '%ViewModel;'
                  OR c.owner LIKE '%ComposeView;' OR c.owner LIKE '%Screen;')
                 ORDER BY c.owner LIMIT 500"""
        for owner,parent,flags in db.execute(q):
            screen_candidate_rows.append([app,"dex_class_name",owner,"","",
                "DEX class name/parent evidence only; verify actual route and visible screen",
                "CANDIDATE_NOT_RUNTIME_CONFIRMED"])
        db.close()
    csv_write(report/(app+"-screen-candidates.csv"),
        ["app","evidence_type","class_name","component_type","split","interpretation","status"],screen_candidate_rows)
    # Source APK package metadata and static DEX summaries
    badging=sorted(report.glob("*-badging.txt"))
    parts=[]; versions=[]
    for b in badging:
        s=b.read_text(errors="replace")
        m=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']*)'",s)
        if m and m.group(1)==package: versions.append(m.group(3) or a.version); parts.append(b.name.replace("-badging.txt",""))
    static={}
    if a.static and pathlib.Path(a.static).exists():
        try:
            for item in json.loads(pathlib.Path(a.static).read_text()):
                for part,v in item.get("parts",{}).items():
                    static[part]=v
        except Exception: pass
    versions=[v for v in versions if v]\n    component_counts=Counter(r["component_type"] for r in manifest_rows)
    source_rows=[[app,package,a.version or (versions[0] if versions else ""),len(parts),len(roots),
        xml_count,layout_count,sum(v.get("class_definitions",0) for v in static.values()),
        sum(v.get("ui_class_candidates",0) for v in static.values()),
        component_counts.get("activity",0),component_counts.get("activity-alias",0),
        component_counts.get("service",0),component_counts.get("receiver",0),component_counts.get("provider",0),
        "DECODED_XML_AND_MANIFEST_NAMES" if manifest_rows else "MANIFEST_NAMES_NOT_RETAINED",
        "STATIC_INVENTORY_AVAILABLE" if static else "DEX_STATIC_INVENTORY_MISSING"]]
    csv_write(report/(app+"-xml-audit.csv"),
        ["app","package","version","split","xml_path","xml_kind","resource_id","resource_name","root_tag","element_count","id_count","id_refs_first_100","include_refs","custom_view_tags_first_40","onClick_handlers","text_refs_first_80","resource_refs_first_120","parse_error","mapping_status"],xml_rows)
    csv_write(report/(app+"-layout-class-mapping.csv"),
        ["app","package","split","xml_path","resource_id","resource_name","caller_class","caller_method","status"],layout_map_rows)
    csv_write(report/(app+"-manifest-audit.csv"),
        ["app","package","split","component_type","class_name","exported","permission","launchable","intent_actions","intent_categories","source"],[
        [r[k] for k in ["app","package","split","component_type","class_name","exported","permission","launchable","intent_actions","intent_categories","source"]] for r in manifest_rows])
    csv_write(report/(app+"-navigation-audit.csv"),
        ["app","package","split","source_path","source_type","candidate","static_status","runtime_status"],nav_rows)
    csv_write(report/(app+"-strings-audit.csv"),
        ["app","package","split","locale","resource_name","text_excerpt","text_hash"],string_rows)
    csv_write(report/"source-apps.csv",
        ["app","package","version","apk_parts","decoded_parts","xml_resource_count","layout_xml_count","dex_class_definitions","ui_class_name_candidates","activity_count","activity_alias_count","service_count","receiver_count","provider_count","manifest_status","dex_status"],source_rows)
    # Feature-bucket candidates from the observed DEX graph, explicitly candidate-only.
    hub={}
    if a.hub and pathlib.Path(a.hub).exists():
        try: hub=json.loads(pathlib.Path(a.hub).read_text()).get("modules",{})
        except Exception: pass
    mod={}
    if a.module_candidates and pathlib.Path(a.module_candidates).exists():
        try: mod=json.loads(pathlib.Path(a.module_candidates).read_text()).get("modules",{})
        except Exception: pass
    for entry in hub.get("navigation",{}).get("entrypoint_examples",[]):
        if isinstance(entry,dict):
            nav_rows.append([app,package,"","DEX class graph","navigation-class",
                entry.get("owner","")+"#"+entry.get("name",""),
                "DEX_CANDIDATE_ONLY","NOT_RUNTIME_VERIFIED"])
    csv_write(report/(app+"-navigation-audit.csv"),
        ["app","package","split","source_path","source_type","candidate","static_status","runtime_status"],nav_rows)
    keys=sorted(set(hub)|set(mod)); dex_rows=[]
    for key in keys:
        h=hub.get(key,{}); m=mod.get(key,{})
        dex_rows.append([app,key,h.get("candidate_classes",0),len(h.get("entrypoint_examples",[])),
            len(h.get("outbound_boundary_examples",[])),m.get("matches",{}).get("class",0),
            m.get("matches",{}).get("string",0),m.get("matches",{}).get("resource_path",0),
            "CANDIDATE_ONLY_NOT_MODULE_OR_SCREEN_PROOF"])
    csv_write(report/(app+"-dex-feature-candidates.csv"),
        ["app","feature_bucket","candidate_classes_in_graph","entrypoint_examples","outbound_boundary_examples","lexical_class_matches","lexical_string_matches","resource_path_matches","status"],dex_rows)
    summary={"app":app,"package":package,"version":a.version,"apk_parts":parts,"decoded_parts":[r.name for r in roots],
        "xml_resource_count":xml_count,"layout_xml_count":layout_count,"manifest_components":dict(component_counts),
        "manifest_rows":len(manifest_rows),"navigation_rows":len(nav_rows),"layout_class_mapping_rows":len(layout_map_rows),"screen_candidate_rows":len(screen_candidate_rows),"strings_rows":len(string_rows),
        "dex_class_definitions":sum(v.get("class_definitions",0) for v in static.values()),
        "dex_status":"static inventory available" if static else "not retained in source artifact"}
    (report/(app+"-summary.json")).write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__": main()
