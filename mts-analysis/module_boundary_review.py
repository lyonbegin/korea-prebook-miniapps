"""Derive reviewable module boundaries from a verified static graph.
These are candidates, not independently runnable components.
"""
import argparse,json,pathlib,sqlite3
TARGETS={
 'tradingview':['chart','strategy','alerts'],
 'tickeron':['agents','strategy','portfolio'],
 'zulutrade':['copy','portfolio','orders'],
 'investing':['market','news','alerts'],
 'toss':['navigation','search','market','portfolio','orders'],
 'therich':['dividend','portfolio'],
 'moomoo':['screening','market','chart','fundamentals','dividend'],
 'etoro':['copy','portfolio','orders'],
 'simplywallst':['fundamentals','portfolio'],
}
def rows(db,sql,args=()):
    return [dict(r) for r in db.execute(sql,args)]
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--app',choices=TARGETS,required=True);p.add_argument('--db',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    db=sqlite3.connect('file:'+str(pathlib.Path(a.db).resolve())+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    counts={t:db.execute('select count(*) from '+t).fetchone()[0] for t in ('classes','methods','calls','field_refs')}
    out={'app':a.app,'graph_counts':counts,'modules':{},'status':'boundary_review_only'}
    for module in TARGETS[a.app]:
        print('Review',a.app,module,flush=True)
        args=(module,)
        seeds=rows(db,"""SELECT c.id,c.owner,c.parent,c.interfaces,x.evidence,
        (SELECT count(*) FROM methods m WHERE m.class_id=c.id) method_count
        FROM module_candidates x JOIN classes c ON c.id=x.class_id
        WHERE x.module=? AND c.library_hint=0 ORDER BY c.owner""",args)
        owners={s['owner'] for s in seeds}
        # Keep all observed structural dependencies; do not infer runtime dispatch.
        dependencies=rows(db,"""SELECT a.target_owner AS owner,count(*) AS sites
        FROM module_candidates x JOIN classes c ON c.id=x.class_id
        JOIN methods m ON m.class_id=c.id JOIN calls a ON a.caller=m.id
        WHERE x.module=? AND c.library_hint=0 GROUP BY a.target_owner
        ORDER BY sites DESC,owner""",args)
        external=[d for d in dependencies if d['owner'] not in owners]
        for d in external:
            d['defined_in_graph']=bool(db.execute('select 1 from classes where owner=? limit 1',(d['owner'],)).fetchone())
        entries=rows(db,"""SELECT c.owner,m.name,m.signature,m.flags,x.evidence
        FROM module_candidates x JOIN classes c ON c.id=x.class_id JOIN methods m ON m.class_id=c.id
        WHERE x.module=? AND c.library_hint=0 AND
        (m.flags LIKE '%public%' OR m.flags LIKE '%protected%')
        AND (m.name IN ('onCreate','onCreateView','onStart','onResume','onDestroy','onDestroyView','init','initialize','close','dispose') OR m.flags LIKE '%native%')
        ORDER BY c.owner,m.name,m.signature""",args)
        fields=rows(db,"""SELECT f.target_owner AS owner,f.field_name,f.field_type,count(*) AS sites
        FROM module_candidates x JOIN classes c ON c.id=x.class_id
        JOIN methods m ON m.class_id=c.id JOIN field_refs f ON f.caller=m.id
        WHERE x.module=? AND c.library_hint=0 GROUP BY f.target_owner,f.field_name,f.field_type
        ORDER BY sites DESC,owner,f.field_name LIMIT 200""",args)
        out['modules'][module]={'seed_count':len(seeds),'seeds':seeds,'entry_candidates':entries,
        'external_call_owner_count':len(external),'external_call_sites':sum(d['sites'] for d in external),
        'external_dependencies':external,'field_dependency_examples':fields,
        'status':'candidate_only' if seeds else 'no_lexical_seed',
        'remaining':['Confirm business-specific roots against UI/runtime','Trace transitive dependencies and dynamic dispatch','Check component license and isolation','Define adapter lifecycle, typed input/output and callbacks','Run standalone and hub integration tests']}
    pathlib.Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(json.dumps({k:{'seeds':v['seed_count'],'external_owners':v['external_call_owner_count'],'entries':len(v['entry_candidates'])} for k,v in out['modules'].items()}))
    if not all(counts.values()):raise SystemExit('Empty graph')
if __name__=='__main__':main()
