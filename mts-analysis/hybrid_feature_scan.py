"""Identify native/hybrid feature evidence; never execute third-party bundles."""
import argparse,collections,json,pathlib,re,zipfile,io,hashlib
PATTERNS={
 'therich':r'dividend|payout|yield|distribution|배당|配当',
 'zulutrade':r'copy.?trad|copy.?portfolio|follow.?trad|follower|copy.?strateg|social.?trad|카피',
 'etoro':r'copy.?trad|copy.?portfolio|social.?trad|follow.?trad',
 'moomoo':r'screener|screening|valuation|dividend|market.?flow',
 'toss':r'securities|brokerage|stock|investing|증권|주식'
}
PRINTABLE=re.compile(rb'[\x20-\x7e]{5,}')
HERMES_MAGIC=bytes.fromhex('c61fbc03c103191f')
def apkparts(path):
    with zipfile.ZipFile(path) as z:
        if 'AndroidManifest.xml' in z.namelist():yield path.name,z
        else:
            for n in z.namelist():
                if n.endswith('.apk'):
                    with zipfile.ZipFile(io.BytesIO(z.read(n))) as inner:yield n,inner
def main():
    p=argparse.ArgumentParser();p.add_argument('--app',choices=PATTERNS,required=True)
    p.add_argument('--output',required=True);p.add_argument('apks',nargs='+');a=p.parse_args()
    rx=re.compile(PATTERNS[a.app],re.I);out={'app':a.app,'parts':[],'status':'static_evidence_only','limitations':['Byte/string matches do not establish an active route or callable module.','Hermes bytecode requires compatible disassembly and runtime route confirmation.','No proprietary bundle code or complete string table exported.']}
    for raw in a.apks:
        path=pathlib.Path(raw)
        for name,z in apkparts(path):
            names=z.namelist();bundles=[];paths=[]
            for n in names:
                if n.startswith(('assets/','lib/')) and rx.search(n):paths.append(n)
                if not (n.startswith('assets/') and (n.endswith(('.bundle','.hbc','.js','.html')) or n.endswith('index.android.bundle'))):continue
                info=z.getinfo(n)
                if info.file_size>160*1024*1024:
                    bundles.append({'path':n,'status':'skipped_size','bytes':info.file_size});continue
                b=z.read(n);hermes=b.startswith(HERMES_MAGIC)
                version=int.from_bytes(b[8:12],'little') if hermes and len(b)>=12 else None
                matches=collections.Counter()
                if hermes:
                    for m in PRINTABLE.finditer(b):
                        for h in rx.finditer(m.group().decode('ascii')):matches[h.group().lower()]+=1
                else:
                    for h in rx.finditer(b.decode('utf-8','replace')):matches[h.group().lower()]+=1
                if matches or n.endswith(('index.android.bundle','.hbc')):
                    bundles.append({'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'format':'hermes' if hermes else 'text_or_other','hermes_version':version,'term_matches':dict(matches),'legacy_path_hint':'depricated' in n.lower() or 'deprecated' in n.lower()})
            out['parts'].append({'apk':name,'bundle_evidence':bundles,'matching_paths':paths,'framework_hints':{'react_native_bundle':any(n.endswith('index.android.bundle') for n in names),'flutter_aot':any(n.endswith('/libapp.so') for n in names),'hermes_library':any('libhermes' in n for n in names),'web_assets':sum(n.startswith('assets/') and n.endswith(('.js','.html')) for n in names)}})
    pathlib.Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(json.dumps({'app':a.app,'parts':[{ 'apk':x['apk'],'framework':x['framework_hints'],'bundle_candidates':len(x['bundle_evidence']),'matching_paths':len(x['matching_paths'])} for x in out['parts']]},ensure_ascii=False))
    if not out['parts']:raise SystemExit('No APK parts')
if __name__=='__main__':main()
