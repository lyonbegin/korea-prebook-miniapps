#!/usr/bin/env python3
"""Prepare isolated, resource-only APK containers from verified source archives."""
import collections
import hashlib
import json
import pathlib
import sys
import zipfile

APPS=("toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich")
def main():
    source=pathlib.Path(sys.argv[1]); target=pathlib.Path(sys.argv[2])
    target.mkdir(parents=True,exist_ok=True)
    index={}
    for app in APPS:
        found=list(source.rglob(app+".zip"))
        if len(found)!=1: raise ValueError(f"{app}: expected exactly one source archive, got {len(found)}")
        groups=collections.defaultdict(list)
        with zipfile.ZipFile(found[0]) as z:
            manifest=json.loads(z.read("resource-manifest.json"))
            if manifest["app"]!=app: raise ValueError("Wrong app in manifest")
            seen=set()
            for row in manifest["files"]:
                path=row["path"]
                if path in seen: raise ValueError("Duplicate manifest entry")
                seen.add(path)
                data=z.read(path)
                if len(data)!=row["bytes"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:
                    raise ValueError("Source resource mismatch: "+path)
                parts=path.split("/",3)
                if len(parts)!=4 or parts[0]!=app or any(p==".." for p in path.split("/")):
                    raise ValueError("Invalid resource path")
                if parts[2]=="compiled": groups[parts[1]].append((path,parts[3]))
            if set(z.namelist())!=seen|{"resource-manifest.json"}: raise ValueError("Unmanifested archive members")
            if not groups: raise ValueError("No compiled resources")
            entries=[]
            for split,rows in sorted(groups.items()):
                names={name for _,name in rows}
                if "AndroidManifest.xml" not in names: raise ValueError("Missing split manifest")
                path=target/app/(split+".apk")
                path.parent.mkdir(parents=True,exist_ok=True)
                with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as apk:
                    for original,name in rows: apk.writestr(name,z.read(original))
                entries.append({"asset":f"{app}/{split}.apk","split":split,"resource_table":"resources.arsc" in names,"bytes":path.stat().st_size,"sha256":hashlib.file_digest(path.open("rb"),"sha256").hexdigest()})
            if not any(r["resource_table"] for r in entries): raise ValueError("Missing resources.arsc")
            index[app]={"containers":entries,"source_apk_sha256":manifest["source_apk_sha256"],"resource_counts":manifest["counts"]}
    (target/"index.json").write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({app:row["resource_counts"] for app,row in index.items()}))
if __name__=="__main__":main()
