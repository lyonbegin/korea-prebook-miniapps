"""Reconcile APKTool's root and embedded DEX coverage without weakening the gate."""
import argparse,json,pathlib,sqlite3,struct,zipfile,re,collections
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',required=True);p.add_argument('--static',required=True)
    p.add_argument('--output',required=True);p.add_argument('apks',nargs='+')
    a=p.parse_args();db=sqlite3.connect(a.db)
    observed=dict(db.execute('select part,count(*) from classes group by part'))
    baseline=json.loads(pathlib.Path(a.static).read_text())
    root_baseline=sum(x['class_definitions'] for r in baseline for x in r['parts'].values())
    reports=[];errors=[];root_total=embedded_total=0
    for file in a.apks:
        f=pathlib.Path(file);root=embedded=0;files=[]
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                if not n.endswith('.dex'):continue
                with z.open(n) as stream: header=stream.read(112)
                if len(header)<112 or not header.startswith(b'dex\n'):
                    errors.append(f'{f.name}:{n}: invalid DEX header');continue
                count=struct.unpack_from('<I',header,96)[0]
                kind='root' if re.fullmatch(r'classes\d*\.dex',n) else 'embedded'
                if kind=='root':root+=count
                else:embedded+=count
                files.append({'path':n,'scope':kind,'classes':count})
        actual=observed.pop(f.stem,0);expected=root+embedded
        reports.append({'apk':f.name,'root_classes':root,'embedded_classes':embedded,'disassembled_classes':actual,'expected':expected,'match':actual==expected,'dex':files})
        if actual!=expected:errors.append(f'{f.name}: {actual}/{expected}')
        root_total+=root;embedded_total+=embedded
    if observed:errors.append('Unexpected disassembly parts: '+str(observed))
    if root_total!=root_baseline:errors.append(f'Root inventory mismatch: {root_total}/{root_baseline}')
    out={'root_classes':root_total,'embedded_classes':embedded_total,'parts':reports,'errors':errors,'passed':not errors,'scope':'Count reconciliation only; module isolation and runtime remain unverified.'}
    pathlib.Path(a.output).write_text(json.dumps(out,indent=2))
    print(json.dumps(out))
    if errors:raise SystemExit('DEX coverage mismatch')
if __name__=='__main__':main()
