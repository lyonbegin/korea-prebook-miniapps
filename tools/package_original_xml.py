#!/usr/bin/env python3
"""Package decoded original XML resources from all seven source-app reports."""
import pathlib, sys, zipfile, collections

APPS=["toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich"]

def main():
    if len(sys.argv)!=3:
        raise SystemExit("usage: package_original_xml.py ARTIFACT_ROOT OUTPUT_ZIP")
    root=pathlib.Path(sys.argv[1]); output=pathlib.Path(sys.argv[2]); output.parent.mkdir(parents=True,exist_ok=True)
    counts=collections.Counter(); seen=set()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for app in APPS:
            app_root=root/app
            for p in app_root.rglob("*.xml"):
                parts=p.parts
                split_index=next((i for i,x in enumerate(parts) if x.startswith("decoded-")),None)
                if split_index is None or split_index+1>=len(parts): continue
                subtree=parts[split_index+1]
                if subtree not in ("res","assets","original"): continue
                split=parts[split_index].replace("decoded-","",1)
                rel="/".join(parts[split_index+1:])
                entry=f"{app}/{split}/{rel}"
                if entry in seen: continue
                seen.add(entry)
                z.write(p,entry)
                counts[app]+=1
    total=sum(counts.values())
    if total < 10000:
        raise SystemExit(f"Expected at least 10000 decoded original XML files, found {total}; refusing incomplete package")
    print({"xml_files":total,"per_app":dict(counts),"zip_bytes":output.stat().st_size})

if __name__=="__main__": main()
