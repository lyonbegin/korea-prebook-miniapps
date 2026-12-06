#!/usr/bin/env python3
"""Preserve source UI resources for authorized local UI reconstruction, without executing source code."""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

def sha_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def original_hashes(report):
    hashes=[]
    for line in report.read_text(encoding="utf-8").splitlines():
        fields=line.split()
        if len(fields)>=2 and re.fullmatch(r"[0-9a-f]{64}",fields[0]):
            hashes.append(fields[0])
    if not hashes:
        raise ValueError("No baseline APK hashes")
    return sorted(hashes)

def safe_name(name):
    p=pathlib.PurePosixPath(name)
    return not p.is_absolute() and ".." not in p.parts and "\\" not in name

def source_resource(name):
    if not safe_name(name):
        raise ValueError("Unsafe APK entry")
    if name.startswith(("META-INF/","lib/")) or re.fullmatch(r"classes[0-9]*\.dex",name):
        return False
    return not name.endswith((".dex",".so",".jar",".apk",".exe"))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--app",required=True)
    p.add_argument("--work",type=pathlib.Path,required=True)
    p.add_argument("--baseline",type=pathlib.Path,required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    a=p.parse_args()
    apks=sorted(a.work.glob("*.apk"))
    hashes={apk.name:sha_file(apk) for apk in apks}
    if not hashes or sorted(hashes.values())!=original_hashes(a.baseline):
        raise SystemExit("Original APK SHA-256 mismatch: refuse to silently replace the existing UI baseline")
    a.output.parent.mkdir(parents=True,exist_ok=True)
    rows=[]; counts=collections.Counter(); seen=set()
    def add(dst,name,data,kind):
        if name in seen: raise ValueError("Duplicate resource: "+name)
        seen.add(name)
        dst.writestr(name,data)
        rows.append({"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"kind":kind})
        counts[kind]+=1
    with zipfile.ZipFile(a.output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as dst:
        for apk in apks:
            split=apk.stem
            with zipfile.ZipFile(apk) as src:
                for info in src.infolist():
                    if info.is_dir() or not source_resource(info.filename): continue
                    add(dst,f"{a.app}/{split}/compiled/{info.filename}",src.read(info),"compiled")
            decoded=a.work/("decoded-"+split)
            for root in ("res","assets"):
                for f in sorted((decoded/root).rglob("*")):
                    if f.is_file() and source_resource(f.relative_to(decoded).as_posix()):
                        add(dst,f"{a.app}/{split}/decoded/{f.relative_to(decoded).as_posix()}",f.read_bytes(),"decoded")
        if not counts["compiled"] or not counts["decoded"]:
            raise ValueError("Missing compiled or decoded resources")
        manifest={"app":a.app,"source_apk_sha256":hashes,"counts":dict(counts),"files":rows}
        dst.writestr("resource-manifest.json",json.dumps(manifest,ensure_ascii=False,separators=(",",":")))
    with zipfile.ZipFile(a.output) as check:
        if check.testzip() is not None: raise ValueError("ZIP integrity failure")
        for row in rows:
            if hashlib.sha256(check.read(row["path"])).hexdigest()!=row["sha256"]:
                raise ValueError("Resource checksum mismatch")
    print(json.dumps({"app":a.app,"counts":dict(counts),"resource_bytes":sum(x["bytes"] for x in rows),"zip_bytes":a.output.stat().st_size}))
if __name__=="__main__": main()
