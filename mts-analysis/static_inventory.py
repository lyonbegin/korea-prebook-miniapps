import argparse, collections, hashlib, io, json, pathlib, re, struct, zipfile

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def dex_scan(b):
    if len(b)<112 or not b.startswith(b'dex\n'): raise ValueError('invalid dex')
    u=lambda o:struct.unpack_from('<I',b,o)[0]
    ns,so,nt,to,nc,co=[u(x) for x in (56,60,64,68,96,100)]
    for n,o,w in [(ns,so,4),(nt,to,4),(nc,co,32)]:
        if o+n*w>len(b): raise ValueError('invalid DEX table')
    def string(i):
        pos=u(so+4*i)
        while b[pos]&128: pos+=1
        pos+=1
        return b[pos:b.index(0,pos)].decode('utf8','replace')
    return [string(u(to+4*u(co+32*k))) for k in range(nc)]

def scan(z,pkg):
    names=z.namelist(); cl=[]; errors=[]; counts={}
    for n in names:
        if not re.fullmatch(r'classes\d*\.dex',n): continue
        try:
            classes=dex_scan(z.read(n));counts[n]=len(classes);cl.extend(classes)
        except Exception as e: errors.append([n,str(e)])
    layouts=[n for n in names if re.match(r'res/layout(?:-[^/]+)?/[^/]+\.xml$',n)]
    libs=collections.Counter(n.split('/')[1] for n in names if n.startswith('lib/') and n.endswith('.so'))
    app=[c for c in cl if c.startswith('L'+pkg.replace('.','/')+'/')]
    framework={k:sum(c.startswith(v) for c in cl) for k,v in {'compose':'Landroidx/compose/','flutter':'Lio/flutter/','react_native':'Lcom/facebook/react/','cordova':'Lorg/apache/cordova/','capacitor':'Lcom/getcapacitor/','webkit':'Landroidx/webkit/','okhttp':'Lokhttp3/','retrofit':'Lretrofit2/','room':'Landroidx/room/','protobuf':'Lcom/google/protobuf/'}.items()}
    return {'dex_files':counts,'class_definitions':len(cl),'package_prefix_classes':len(app),'ui_class_candidates':sum(bool(re.search(r'(Activity|Fragment|Screen|ViewModel|Controller);$',c)) for c in app),'layout_paths':len(layouts),'xml_entries':sum(n.endswith('.xml') for n in names),'abis':dict(libs),'framework_class_counts':framework,'asset_counts':{'html':sum(n.startswith('assets/') and n.endswith('.html') for n in names),'js':sum(n.startswith('assets/') and n.endswith('.js') for n in names),'flutter':sum(n.startswith('assets/flutter_assets/') for n in names)},'errors':errors}

def main():
    p=argparse.ArgumentParser();p.add_argument('--package',required=True);p.add_argument('--output',required=True);p.add_argument('paths',nargs='+');a=p.parse_args();out=[]
    for raw in a.paths:
        f=pathlib.Path(raw);r={'name':f.name,'sha256':digest(f),'bytes':f.stat().st_size,'parts':{}}
        with zipfile.ZipFile(f) as z:
            if 'AndroidManifest.xml' in z.namelist(): r['parts']['base']=scan(z,a.package)
            else:
                for n in z.namelist():
                    if n.endswith('.apk'):
                        with zipfile.ZipFile(io.BytesIO(z.read(n))) as inner:r['parts'][n]=scan(inner,a.package)
        out.append(r)
    pathlib.Path(a.output).write_text(json.dumps(out,indent=2,ensure_ascii=False))
    if not any(p['class_definitions'] for r in out for p in r['parts'].values()): raise SystemExit('No DEX classes found')
    if any(p['errors'] for r in out for p in r['parts'].values()): raise SystemExit('DEX parse errors')
if __name__=='__main__':main()
