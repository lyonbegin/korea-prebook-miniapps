"""Hub-first structural inventory from disassembled DEX; no method bodies exported."""
import argparse, collections, json, pathlib, re, sqlite3
from module_scan import idx, camel, words

CLASS=re.compile(r'^\.class\s+(?:(.*?)\s+)?(L[^;]+;)\s*(?:#.*)?$')
METHOD=re.compile(r'^\.method\s+(?:(.*?)\s+)?([^\s(]+)(\([^)]*\)\S+)\s*$')
CALL=re.compile(r'^\s*(invoke-[\w/-]+)\s+.*?,\s*(L[^;]+;)->([^\s(]+)(\([^)]*\)[^\s,]+)')
FIELD=re.compile(r'^\s*[is](?:get|put)[\w/-]*\s+.*?,\s*(L[^;]+;)->([^:\s]+):(\S+)')
TYPE=re.compile(r'L[^;]+;')
EXCLUDE=('Landroid/','Landroidx/','Ljava/','Ljavax/','Lkotlin/','Lkotlinx/','Lcom/google/','Lokhttp3/','Lretrofit2/','Lcom/facebook/')
def tags(s):
    w=words.findall(camel.sub(r'\1 \2',s).lower())
    out=set()
    for i,t in enumerate(w):
        out.update(idx.get(t,()))
        if i+1<len(w): out.update(idx.get(t+w[i+1],()))
    return out
def scan(roots,dbpath,reportpath):
    db=sqlite3.connect(dbpath)
    db.executescript("""
    PRAGMA journal_mode=DELETE;
    PRAGMA synchronous=OFF;
    CREATE TABLE classes(id INTEGER PRIMARY KEY,part TEXT,owner TEXT,flags TEXT,parent TEXT,interfaces TEXT,library_hint INTEGER);
    CREATE TABLE methods(id INTEGER PRIMARY KEY,class_id INTEGER,name TEXT,signature TEXT,flags TEXT);
    CREATE TABLE calls(caller INTEGER,opcode TEXT,target_owner TEXT,target_name TEXT,target_signature TEXT);
    CREATE TABLE field_refs(caller INTEGER,target_owner TEXT,field_name TEXT,field_type TEXT);
    CREATE TABLE module_candidates(class_id INTEGER,module TEXT,evidence TEXT);
    """)
    counts=collections.Counter(); failures=[]
    for root in roots:
        root=pathlib.Path(root)
        print('Scanning',root,flush=True)
        for p in root.glob('smali*/**/*.smali'):
            try:
                owner=None; flags=''; parent=''; interfaces=[]; meth=[]; calls=[]; fields=[]; current=None
                for line in p.read_text(errors='strict').splitlines():
                    line=line.strip()
                    m=CLASS.match(line)
                    if m: flags,owner=m.groups();flags=flags or '';continue
                    if line.startswith('.super '):parent=line.split()[-1];continue
                    if line.startswith('.implements '):interfaces.append(line.split()[-1]);continue
                    m=METHOD.match(line)
                    if m:
                        f,n,s=m.groups();current=len(meth);meth.append((n,s,f or ''));continue
                    if line=='.end method':current=None;continue
                    if current is None:continue
                    m=CALL.match(line)
                    if m:calls.append((current,*m.groups()));continue
                    m=FIELD.match(line)
                    if m:fields.append((current,*m.groups()))
                if not owner:raise ValueError('missing class declaration')
                library=int(owner.startswith(EXCLUDE))
                cid=db.execute('INSERT INTO classes(part,owner,flags,parent,interfaces,library_hint) VALUES(?,?,?,?,?,?)',(root.name,owner,flags,parent,json.dumps(interfaces),library)).lastrowid
                mids=[]
                for n,s,f in meth:
                    mids.append(db.execute('INSERT INTO methods(class_id,name,signature,flags) VALUES(?,?,?,?)',(cid,n,s,f)).lastrowid)
                db.executemany('INSERT INTO calls VALUES(?,?,?,?,?)',[(mids[i],*v) for i,*v in calls])
                db.executemany('INSERT INTO field_refs VALUES(?,?,?,?)',[(mids[i],*v) for i,*v in fields])
                if not library:
                    hits=collections.defaultdict(set)
                    for t in tags(owner.rsplit('/',1)[-1]):hits[t].add('class_name')
                    for n,s,f in meth:
                        for t in tags(n):hits[t].add('method_name')
                    db.executemany('INSERT INTO module_candidates VALUES(?,?,?)',[(cid,t,','.join(sorted(v))) for t,v in hits.items()])
                counts.update({'classes':1,'methods':len(meth),'invoke_sites':len(calls),'field_sites':len(fields)})
                if counts['classes'] % 10000 == 0: print('Scan progress',dict(counts),flush=True)
            except Exception as e: failures.append({'part':root.name,'file':str(p.relative_to(root)),'error':str(e)})
        db.commit()
    print('Indexing graph',dict(counts),flush=True)
    db.executescript("""
    CREATE INDEX class_owner ON classes(owner);
    CREATE INDEX method_class ON methods(class_id);
    CREATE INDEX calls_caller ON calls(caller);
    CREATE INDEX calls_target ON calls(target_owner,target_name,target_signature);
    CREATE INDEX fields_caller ON field_refs(caller);
    CREATE INDEX candidate_module ON module_candidates(module,class_id);
    CREATE INDEX candidate_class ON module_candidates(class_id);
    CREATE TABLE module_owners AS SELECT DISTINCT x.module,c.owner FROM module_candidates x JOIN classes c ON c.id=x.class_id;
    CREATE UNIQUE INDEX module_owner_idx ON module_owners(module,owner);
    """)
    modules={}
    for (module,) in db.execute('SELECT DISTINCT module FROM module_candidates ORDER BY module'):
        print('Summarizing module',module,flush=True)
        n=db.execute('SELECT count(*) FROM module_candidates WHERE module=?',(module,)).fetchone()[0]
        entry=db.execute("""SELECT c.owner,m.name,m.signature,m.flags FROM module_candidates x JOIN classes c ON c.id=x.class_id JOIN methods m ON m.class_id=c.id WHERE x.module=? AND (m.flags LIKE '%public%' OR m.flags LIKE '%protected%') AND (m.name IN ('onCreate','onCreateView','onStart','onResume','onPause','onDestroy','onDestroyView','close','dispose','init','initialize') OR m.flags LIKE '%native%') ORDER BY c.owner,m.name LIMIT 80""",(module,)).fetchall()
        edges=db.execute("""SELECT c.owner,a.target_owner,a.target_name,a.target_signature,COUNT(*) FROM module_candidates x JOIN classes c ON c.id=x.class_id JOIN methods m ON m.class_id=c.id JOIN calls a ON a.caller=m.id WHERE x.module=? AND a.target_owner<>c.owner AND NOT EXISTS(SELECT 1 FROM module_owners y WHERE y.owner=a.target_owner AND y.module=x.module) GROUP BY c.owner,a.target_owner,a.target_name,a.target_signature ORDER BY COUNT(*) DESC LIMIT 80""",(module,)).fetchall()
        modules[module]={'candidate_classes':n,'entrypoint_examples':entry,'outbound_boundary_examples':edges,'status':'candidate_only'}
    out={'counts':dict(counts),'modules':modules,'errors':failures[:100],'error_types':dict(collections.Counter(e['error'] for e in failures)),'error_count':len(failures),'limitations':['Name-based tags are discovery hints only, not final module membership.','Direct invoke instructions recorded; reflection, dynamic dispatch targets, native code, Flutter AOT and JS call graphs require separate analysis.','Public/protected method visibility does not establish safe standalone reuse.','SQLite preserves full observed signatures and edges; report examples capped.']}
    pathlib.Path(reportpath).write_text(json.dumps(out,ensure_ascii=False,indent=2));db.close()
    print(json.dumps({'counts':out['counts'],'error_count':out['error_count']},ensure_ascii=False))
    if failures or not counts['classes'] or not counts['methods']:raise SystemExit('Incomplete smali inventory')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--report',required=True);p.add_argument('roots',nargs='+');a=p.parse_args();scan(a.roots,a.db,a.report)
)
METHOD=re.compile(r'^\.method\s+(?:(.*?)\s+)?([^\s(]+)(\([^)]*\)\S+)\s*$')
CALL=re.compile(r'^\s*(invoke-[\w/-]+)\s+.*?,\s*(L[^;]+;)->([^\s(]+)(\([^)]*\)[^\s,]+)')
FIELD=re.compile(r'^\s*[is](?:get|put)[\w/-]*\s+.*?,\s*(L[^;]+;)->([^:\s]+):(\S+)')
TYPE=re.compile(r'L[^;]+;')
EXCLUDE=('Landroid/','Landroidx/','Ljava/','Ljavax/','Lkotlin/','Lkotlinx/','Lcom/google/','Lokhttp3/','Lretrofit2/','Lcom/facebook/')
def tags(s):
    w=words.findall(camel.sub(r'\1 \2',s).lower())
    out=set()
    for i,t in enumerate(w):
        out.update(idx.get(t,()))
        if i+1<len(w): out.update(idx.get(t+w[i+1],()))
    return out
def scan(roots,dbpath,reportpath):
    db=sqlite3.connect(dbpath)
    db.executescript("""
    PRAGMA journal_mode=DELETE;
    PRAGMA synchronous=OFF;
    CREATE TABLE classes(id INTEGER PRIMARY KEY,part TEXT,owner TEXT,flags TEXT,parent TEXT,interfaces TEXT,library_hint INTEGER);
    CREATE TABLE methods(id INTEGER PRIMARY KEY,class_id INTEGER,name TEXT,signature TEXT,flags TEXT);
    CREATE TABLE calls(caller INTEGER,opcode TEXT,target_owner TEXT,target_name TEXT,target_signature TEXT);
    CREATE TABLE field_refs(caller INTEGER,target_owner TEXT,field_name TEXT,field_type TEXT);
    CREATE TABLE module_candidates(class_id INTEGER,module TEXT,evidence TEXT);
    """)
    counts=collections.Counter(); failures=[]
    for root in roots:
        root=pathlib.Path(root)
        for p in root.glob('smali*/**/*.smali'):
            try:
                owner=None; flags=''; parent=''; interfaces=[]; meth=[]; calls=[]; fields=[]; current=None
                for line in p.read_text(errors='strict').splitlines():
                    line=line.strip()
                    m=CLASS.match(line)
                    if m: flags,owner=m.groups();continue
                    if line.startswith('.super '):parent=line.split()[-1];continue
                    if line.startswith('.implements '):interfaces.append(line.split()[-1]);continue
                    m=METHOD.match(line)
                    if m:
                        f,n,s=m.groups();current=len(meth);meth.append((n,s,f or ''));continue
                    if line=='.end method':current=None;continue
                    if current is None:continue
                    m=CALL.match(line)
                    if m:calls.append((current,*m.groups()));continue
                    m=FIELD.match(line)
                    if m:fields.append((current,*m.groups()))
                if not owner:raise ValueError('missing class declaration')
                library=int(owner.startswith(EXCLUDE))
                cid=db.execute('INSERT INTO classes(part,owner,flags,parent,interfaces,library_hint) VALUES(?,?,?,?,?,?)',(root.name,owner,flags,parent,json.dumps(interfaces),library)).lastrowid
                mids=[]
                for n,s,f in meth:
                    mids.append(db.execute('INSERT INTO methods(class_id,name,signature,flags) VALUES(?,?,?,?)',(cid,n,s,f)).lastrowid)
                db.executemany('INSERT INTO calls VALUES(?,?,?,?,?)',[(mids[i],*v) for i,*v in calls])
                db.executemany('INSERT INTO field_refs VALUES(?,?,?,?)',[(mids[i],*v) for i,*v in fields])
                if not library:
                    hits=collections.defaultdict(set)
                    for t in tags(owner.rsplit('/',1)[-1]):hits[t].add('class_name')
                    for n,s,f in meth:
                        for t in tags(n):hits[t].add('method_name')
                    db.executemany('INSERT INTO module_candidates VALUES(?,?,?)',[(cid,t,','.join(sorted(v))) for t,v in hits.items()])
                counts.update({'classes':1,'methods':len(meth),'invoke_sites':len(calls),'field_sites':len(fields)})
            except Exception as e: failures.append({'part':root.name,'error':str(e)})
        db.commit()
    db.executescript("""
    CREATE INDEX class_owner ON classes(owner);
    CREATE INDEX method_class ON methods(class_id);
    CREATE INDEX calls_caller ON calls(caller);
    CREATE INDEX calls_target ON calls(target_owner,target_name,target_signature);
    CREATE INDEX fields_caller ON field_refs(caller);
    CREATE INDEX candidate_module ON module_candidates(module,class_id);
    CREATE INDEX candidate_class ON module_candidates(class_id);
    """)
    modules={}
    for (module,) in db.execute('SELECT DISTINCT module FROM module_candidates ORDER BY module'):
        n=db.execute('SELECT count(*) FROM module_candidates WHERE module=?',(module,)).fetchone()[0]
        entry=db.execute("""SELECT c.owner,m.name,m.signature,m.flags FROM module_candidates x JOIN classes c ON c.id=x.class_id JOIN methods m ON m.class_id=c.id WHERE x.module=? AND (m.flags LIKE '%public%' OR m.flags LIKE '%protected%') AND (m.name IN ('onCreate','onCreateView','onStart','onResume','onPause','onDestroy','onDestroyView','close','dispose','init','initialize') OR m.flags LIKE '%native%') ORDER BY c.owner,m.name LIMIT 80""",(module,)).fetchall()
        edges=db.execute("""SELECT c.owner,a.target_owner,a.target_name,a.target_signature,COUNT(*) FROM module_candidates x JOIN classes c ON c.id=x.class_id JOIN methods m ON m.class_id=c.id JOIN calls a ON a.caller=m.id WHERE x.module=? AND a.target_owner<>c.owner AND NOT EXISTS(SELECT 1 FROM classes d JOIN module_candidates y ON y.class_id=d.id WHERE d.owner=a.target_owner AND y.module=x.module) GROUP BY c.owner,a.target_owner,a.target_name,a.target_signature ORDER BY COUNT(*) DESC LIMIT 80""",(module,)).fetchall()
        modules[module]={'candidate_classes':n,'entrypoint_examples':entry,'outbound_boundary_examples':edges,'status':'candidate_only'}
    out={'counts':dict(counts),'modules':modules,'errors':failures[:100],'error_count':len(failures),'limitations':['Name-based tags are discovery hints only, not final module membership.','Direct invoke instructions recorded; reflection, dynamic dispatch targets, native code, Flutter AOT and JS call graphs require separate analysis.','Public/protected method visibility does not establish safe standalone reuse.','SQLite preserves full observed signatures and edges; report examples capped.']}
    pathlib.Path(reportpath).write_text(json.dumps(out,ensure_ascii=False,indent=2));db.close()
    print(json.dumps({'counts':out['counts'],'error_count':out['error_count']},ensure_ascii=False))
    if failures or not counts['classes'] or not counts['methods']:raise SystemExit('Incomplete smali inventory')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--report',required=True);p.add_argument('roots',nargs='+');a=p.parse_args();scan(a.roots,a.db,a.report)
