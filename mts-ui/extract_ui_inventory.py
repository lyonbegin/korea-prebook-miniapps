#!/usr/bin/env python3
"""Build a metadata-only UI/resource inventory. Never exports APKs or source XML bodies."""
import argparse
import collections
import csv
import hashlib
import json
import pathlib
import re
import struct
import zipfile
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
TOOLS = "{http://schemas.android.com/tools}"
CANDIDATE_SUFFIX = re.compile(r"(Activity|Fragment|Screen|ViewModel|Destination|Router|Route|Controller|Dialog|Sheet|Page|Tab|Widget|View)$", re.I)
LIB_PREFIXES = (
    "android.", "androidx.", "java.", "javax.", "kotlin.", "kotlinx.",
    "com.google.", "com.facebook.", "com.squareup.", "okhttp3.", "retrofit2.",
    "org.apache.", "org.jetbrains.", "io.reactivex.", "io.flutter."
)
UI_TERMS = re.compile(
    r"stock|securit|trading|trade|order|watch.?list|portfolio|chart|indicator|"
    r"strategy|idea|agent|robot|copy.?trade|dividend|fundamental|valuation|"
    r"earning|news|calendar|quote|market|search|discover|position|alert|"
    r"증권|주식|매수|매도|배당|차트|전략|관심종목|포트폴리오|뉴스",
    re.I
)
ROUTE_HINT = re.compile(r"(^/|route|navigation|deeplink|deep_link|screen|destination|tab)", re.I)
RESOURCE_REF = re.compile(r"@(?:\+)?(id|layout|menu|navigation|string|drawable|xml)/[A-Za-z0-9_.]+")

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()

def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def read_uleb(data, pos):
    value = 0
    shift = 0
    while True:
        if pos >= len(data) or shift > 35:
            raise ValueError("invalid ULEB128")
        b = data[pos]
        pos += 1
        value |= (b & 0x7f) << shift
        if not (b & 0x80):
            return value, pos
        shift += 7

def dex_inventory(apk_path):
    strings_out = []
    class_out = []
    errors = []
    dex_count = 0
    with zipfile.ZipFile(apk_path) as z:
        dex_names = [n for n in z.namelist() if re.fullmatch(r"classes\d*\.dex", n)]
        for dex_name in dex_names:
            dex_count += 1
            try:
                data = z.read(dex_name)
                if len(data) < 112 or not data.startswith(b"dex\n"):
                    raise ValueError("invalid DEX header")
                u32 = lambda off: struct.unpack_from("<I", data, off)[0]
                string_size, string_off = u32(56), u32(60)
                type_size, type_off = u32(64), u32(68)
                class_size, class_off = u32(96), u32(100)
                if string_off + string_size * 4 > len(data):
                    raise ValueError("string_ids outside DEX")
                if type_off + type_size * 4 > len(data):
                    raise ValueError("type_ids outside DEX")
                if class_off + class_size * 32 > len(data):
                    raise ValueError("class_defs outside DEX")
                cache = {}
                def get_string(idx):
                    if idx in cache:
                        return cache[idx]
                    if idx < 0 or idx >= string_size:
                        return ""
                    pos = u32(string_off + idx * 4)
                    _, pos = read_uleb(data, pos)
                    end = data.find(b"\0", pos)
                    if end < 0:
                        raise ValueError("unterminated DEX string")
                    value = data[pos:end].decode("utf-8", "replace")
                    cache[idx] = value
                    return value
                def get_type(idx):
                    if idx < 0 or idx >= type_size:
                        return ""
                    return get_string(u32(type_off + idx * 4))
                for i in range(string_size):
                    value = get_string(i)
                    if 2 <= len(value) <= 180 and UI_TERMS.search(value):
                        kind = "route_string" if ROUTE_HINT.search(value) else "feature_string"
                        strings_out.append([dex_name, i, kind, value[:180], "STATIC_CANDIDATE"])
                for i in range(class_size):
                    class_idx = u32(class_off + i * 32)
                    desc = get_type(class_idx)
                    if not desc.startswith("L") or not desc.endswith(";"):
                        continue
                    name = desc[1:-1].replace("/", ".")
                    short = name.rsplit(".", 1)[-1]
                    if not CANDIDATE_SUFFIX.search(short):
                        continue
                    if name.startswith(LIB_PREFIXES):
                        continue
                    domain = bool(UI_TERMS.search(name))
                    class_out.append([
                        dex_name, desc, short,
                        "MEDIUM" if domain else "LOW",
                        "STATIC_CANDIDATE",
                        "Class-name pattern only; runtime screen/route is not established."
                    ])
            except Exception as exc:
                errors.append([dex_name, str(exc)])
    # Stable de-duplication across multidex strings/classes.
    strings_out = list(dict.fromkeys(tuple(x) for x in strings_out))
    class_out = list(dict.fromkeys(tuple(x) for x in class_out))
    return dex_count, strings_out, class_out, errors

def category_for(path):
    p = path.as_posix()
    if re.match(r"res/layout(?:-[^/]+)?/", p):
        return "layout"
    if re.match(r"res/menu(?:-[^/]+)?/", p):
        return "menu"
    if re.match(r"res/navigation(?:-[^/]+)?/", p):
        return "navigation"
    if re.match(r"res/xml(?:-[^/]+)?/", p):
        return "xml_config"
    if re.match(r"res/values(?:-[^/]+)?/", p):
        return "values"
    if re.match(r"res/drawable(?:-[^/]+)?/", p):
        return "drawable"
    if p.startswith("assets/"):
        return "asset_xml"
    if p == "AndroidManifest.xml":
        return "manifest"
    return "other_xml"

def inspect_xml(decoded_roots):
    rows = []
    errors = []
    for root in decoded_roots:
        root = pathlib.Path(root)
        if not root.exists():
            errors.append([str(root), "decoded root missing"])
            continue
        for path in sorted(root.rglob("*.xml")):
            rel = path.relative_to(root).as_posix()
            category = category_for(pathlib.Path(rel))
            try:
                raw = path.read_bytes()
                if len(raw) > 8 * 1024 * 1024:
                    rows.append([root.name, rel, category, "SKIPPED_LARGE", 0, "", "", "", "", "", "", "", sha256_bytes(raw), "SKIPPED_LARGE"])
                    continue
                tree = ET.fromstring(raw)
                nodes = list(tree.iter())
                tags = collections.Counter(x.tag.split("}")[-1] for x in nodes)
                classes = set()
                ids, refs, includes, handlers, labels = set(), set(), set(), set(), set()
                for node in nodes:
                    tag = node.tag.split("}")[-1]
                    if tag not in ("resources", "string", "style", "attr", "declare-styleable", "item", "public", "eat-comment"):
                        classes.add(tag)
                    for key, value in node.attrib.items():
                        key_name = key.split("}")[-1]
                        if key.endswith("}id") or key_name == "id":
                            ids.add(value)
                        refs.update(m.group(0) for m in RESOURCE_REF.finditer(value))
                        for m in RESOURCE_REF.finditer(value):
                            if m.group(1) == "layout":
                                includes.add(m.group(0))
                        if key_name == "onClick":
                            handlers.add(value)
                        if key_name in ("name", "class") and tag in ("fragment", "view", "FragmentContainerView"):
                            classes.add(value)
                        if key_name in ("text", "hint", "contentDescription", "title", "label", "summary", "prompt", "onClick"):
                            if value and not value.startswith(("@", "?", "http")) and len(value) <= 80:
                                labels.add(value)
                tag_summary = ";".join(f"{k}:{v}" for k, v in tags.most_common(10))
                row = [
                    root.name, rel, category, tree.tag.split("}")[-1], len(nodes),
                    tag_summary, ";".join(sorted(classes)[:30]), ";".join(sorted(ids)[:80]),
                    ";".join(sorted(refs)[:80]), ";".join(sorted(includes)[:40]),
                    ";".join(sorted(handlers)[:20]), ";".join(sorted(labels)[:8]),
                    sha256_bytes(raw), "PARSED"
                ]
                rows.append(row)
            except Exception as exc:
                errors.append([f"{root.name}/{rel}", str(exc)])
                rows.append([root.name, rel, category, "PARSE_ERROR", 0, "", "", "", "", "", "", "", "", "PARSE_ERROR"])
    return rows, errors

def manifest_inventory(decoded_roots):
    rows = []
    permissions = []
    ns = "{http://schemas.android.com/apk/res/android}"
    for root in decoded_roots:
        manifest = pathlib.Path(root) / "AndroidManifest.xml"
        if not manifest.exists():
            continue
        try:
            doc = ET.parse(manifest).getroot()
        except Exception:
            continue
        for node in doc.findall("uses-permission") + doc.findall("uses-permission-sdk-23"):
            permissions.append([pathlib.Path(root).name, node.get(ns + "name", "")])
        app = doc.find("application")
        if app is None:
            continue
        for kind in ("activity", "activity-alias", "service", "receiver", "provider"):
            for node in app.findall(kind):
                name = node.get(ns + "name", "")
                actions, categories, data_specs = set(), set(), set()
                for intent in node.findall("intent-filter"):
                    actions.update(x.get(ns + "name", "") for x in intent.findall("action"))
                    categories.update(x.get(ns + "name", "") for x in intent.findall("category"))
                    for d in intent.findall("data"):
                        data_specs.add("|".join(f"{k}={v}" for k, v in sorted(d.attrib.items())))
                rows.append([
                    pathlib.Path(root).name, kind, name,
                    node.get(ns + "exported", ""), node.get(ns + "label", ""),
                    node.get(ns + "launchMode", ""), node.get(ns + "permission", ""),
                    node.get(ns + "process", ""), node.get(ns + "parentActivityName", ""),
                    ";".join(sorted(actions)), ";".join(sorted(categories)),
                    ";".join(sorted(data_specs)), "STATIC_CANDIDATE"
                ])
    return rows, permissions

def asset_inventory(apk_path):
    rows = []
    keyword = re.compile(
        rb"stock|securit|trading|trade|order|watch.?list|portfolio|chart|indicator|"
        rb"strategy|idea|agent|copy.?trade|dividend|fundamental|valuation|earning|"
        rb"news|calendar|quote|market|search|discover|position|alert",
        re.I
    )
    with zipfile.ZipFile(apk_path) as z:
        for info in z.infolist():
            name = info.filename
            if not name.startswith("assets/"):
                continue
            ext = pathlib.Path(name).suffix.lower()
            if ext not in (".js", ".html", ".hbc", ".bundle", ".json", ".xml"):
                continue
            if info.file_size > 32 * 1024 * 1024:
                rows.append([name, ext, info.file_size, "", "SKIPPED_SIZE", ""])
                continue
            raw = z.read(name)
            hits = collections.Counter(m.group(0).decode("ascii", "ignore").lower() for m in keyword.finditer(raw))
            sample = ";".join(k for k, _ in hits.most_common(15))
            rows.append([name, ext, info.file_size, sha256_bytes(raw), "INDEXED_METADATA_ONLY", sample])
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--version", default="unknown")
    ap.add_argument("--base-apk", required=True)
    ap.add_argument("--decoded-root", action="append", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    out = pathlib.Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    apk = pathlib.Path(args.base_apk)
    dex_count, strings, classes, dex_errors = dex_inventory(apk)
    xml_rows, xml_errors = inspect_xml(args.decoded_root)
    manifest_rows, permissions = manifest_inventory(args.decoded_root)
    assets = asset_inventory(apk)
    write_csv(out / "xml-inventory.csv",
        ["app_id","xml_path","category","root_tag","node_count","tag_counts","view_classes","ids","resource_refs","included_layout_refs","on_click_handlers","short_label_candidates","decoded_xml_sha256","parse_status"],
        [[args.app] + r for r in xml_rows])
    write_csv(out / "manifest-inventory.csv",
        ["app_id","decoded_part","component_type","class_name","exported","label","launch_mode","permission","process","parent_activity","intent_actions","intent_categories","intent_data","evidence_status"],
        [[args.app] + r for r in manifest_rows])
    write_csv(out / "permission-inventory.csv",
        ["app_id","decoded_part","permission"], [[args.app] + r for r in permissions])
    write_csv(out / "component-candidates.csv",
        ["app_id","source_dex","class_descriptor","short_name","confidence","evidence_status","interpretation"],
        [[args.app] + list(r) for r in classes])
    write_csv(out / "navigation-candidates.csv",
        ["app_id","source_dex","string_id","candidate_kind","string_value","evidence_status"],
        [[args.app] + list(r) for r in strings])
    write_csv(out / "asset-hints.csv",
        ["app_id","asset_path","extension","bytes","sha256","status","ui_keyword_hints"],
        [[args.app] + r for r in assets])
    write_csv(out / "parse-errors.csv",
        ["app_id","source","error"],
        [[args.app] + r for r in (xml_errors + dex_errors)])
    counts = collections.Counter(r[2] for r in xml_rows)
    summary = {
        "app_id": args.app, "expected_package": args.package, "version": args.version,
        "base_apk_sha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
        "dex_file_count": dex_count, "dex_component_candidates": len(classes),
        "dex_navigation_string_candidates": len(strings),
        "xml_file_count": len(xml_rows), "xml_categories": dict(counts),
        "layout_xml_count": counts.get("layout", 0),
        "menu_xml_count": counts.get("menu", 0),
        "navigation_xml_count": counts.get("navigation", 0),
        "manifest_component_count": len(manifest_rows),
        "asset_file_count": len(assets),
        "xml_parse_errors": len(xml_errors), "dex_parse_errors": len(dex_errors),
        "status": "STATIC_INVENTORY_WITH_PARSE_ERRORS" if (xml_errors or dex_errors) else "STATIC_INVENTORY_ONLY",
        "limitations": [
            "XML/resource rows are not screen counts.",
            "DEX class and route strings are candidates, not runtime-confirmed screens.",
            "Compose, React Native, Flutter, Hermes, and WebView surfaces require runtime UI hierarchy/screenshots and, where permitted, DOM or framework-specific inspection.",
            "This report stores metadata and hashes only; it does not export APKs or source XML bodies."
        ]
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False))
    if dex_errors or xml_errors:
        print("WARNING: parse errors recorded; inventory is incomplete and must not pass the UI gate.")

if __name__ == "__main__":
    main()
