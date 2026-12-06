import csv, pathlib, zipfile, struct, collections, json, hashlib, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parent.parent
OUT=ROOT/'property-fpo'
def rows(n):
    return list(csv.DictReader((ROOT/'property-acceptance'/n).open(encoding='utf-8-sig')))
def unaxml(data):
    u16=lambda p:struct.unpack_from('<H',data,p)[0]
    u32=lambda p:struct.unpack_from('<I',data,p)[0]
    p=u16(2); strings=[]; roots=[]; stack=[]
    while p+8<=len(data):
        typ,h,size=struct.unpack_from('<HHI',data,p)
        if size<8 or p+size>len(data): raise ValueError(('chunk',p,size))
        if typ==1:
            count,styles,flags,off,_=struct.unpack_from('<IIIII',data,p+8)
            def len8(q):
                a=data[q];return (((a&127)<<8)|data[q+1],q+2) if a&128 else (a,q+1)
            def len16(q):
                a=u16(q);return (((a&32767)<<16)|u16(q+2),q+4) if a&32768 else (a,q+2)
            for i in range(count):
                q=p+off+u32(p+h+i*4)
                if flags&256:
                    _,q=len8(q);n,q=len8(q);s=data[q:q+n].decode('utf-8','replace')
                else:
                    n,q=len16(q);s=data[q:q+n*2].decode('utf-16le','replace')
                strings.append(s)
        elif typ==0x102:
            name=strings[u32(p+20)]; node=[name.rsplit('.',1)[-1],[]]
            (stack[-1][1] if stack else roots).append(node);stack.append(node)
        elif typ==0x103:
            if not stack: raise ValueError('unbalanced')
            stack.pop()
        p+=size
    if stack or not roots: raise ValueError('unbalanced/empty')
    return roots
def role(name):
    s=name.lower()
    for r, hints in [('연결 요소',['include','merge','viewstub']),('목록',['recycler','listview','gridview','viewpager']),('입력',['edittext','textinput','searchview','autocomplete']),('선택·동작',['button','checkbox','radiogroup','switch','chip','toggle','seekbar']),('미디어',['image','photo','video','surfaceview']),('스크롤',['scroll']),('텍스트',['text','label']),('컨테이너',['layout','container','frame','group']),('페이지 연결',['fragment','navhost']),('웹 연결',['webview'])]:
        if any(v in s for v in hints): return r
    return '기타 요소'
def flatten(tree):
    for name, children in tree:
        yield name
        yield from flatten(children)
def abstract(tree):
    return [[role(n),abstract(c)] for n,c in tree]
pages=rows('screen-acceptance.csv')
cross=rows('reference-crosswalk-candidates.csv')
audit=rows('xml-audit.csv')
pids={r['ID'] for r in pages}
apk=ROOT/'upload'/'에어비앤비.apk'
sha=hashlib.sha256(apk.read_bytes()).hexdigest()
byid={r['원본 인덱스']:r for r in cross}
models={};errors=[];mismatches=[]
with zipfile.ZipFile(apk) as zip:
    for a in audit:
        i=a['ID']; path=a['원본 XML 경로'].strip('`')
        try:
            tr=unaxml(zip.read(path)); names=list(flatten(tr))
            if len(names)!=int(a['요소 수']): mismatches.append([i,len(names),a['요소 수']])
            models[i]={'path':path,'n':len(names),'tree':abstract(tr),'roles':dict(collections.Counter(map(role,names))),'targets':byid[i]['부동산 요구사항 후보'].split()}
        except Exception as e: errors.append([i,str(e)])
assert len(audit)==626 and len(models)==626, errors
assert not mismatches,mismatches[:8]
assert all(set(r['부동산 요구사항 후보'].split())<=pids for r in cross)
# Product-level navigation hypotheses, not original routes.
flows={
'A01':['A02','A03','A04','A10','A11','D01','E01','F01'], 'A03':['N01','A10'], 'A04':['A05','A06','A07','A08','A09','A10'], 'A10':['A11','B01','B02','A15'], 'A11':['A12','A10'], 'A12':['B01','B02'],
'B01':['B03','B06','B07','B08','B10','B11','B12','B13','C01','E07','E08','D01'], 'B02':['B03','B06','B08','B10','C01','N19','E08'], 'C01':['C02','C03','C04'],'C04':['C05'],'C05':['C06','C07'],'C07':['C08','C09','C13'],'C13':['C14','C15','N15'],'N15':['N16','K06'],'F01':['F07','F05','F09','F13','I01'],'F07':['G01','G02'],'G02':['G03','G18'],'G03':['G04','G05','G06','G07','G08','G09','G10','G11','G16','G17'],'G17':['G02','G22'],'E01':['E02','E06'],'E02':['E03','E04','E07','E08','E09'],'N09':['N10','N11','N12'],'N04':['N05','N06','N07','N08'],'N01':['N02','N03','A08'],'D01':['D02','D03','D05'],'C19':['K06']
}
assert all({k,*v}<=pids for k,v in flows.items())
items=[]
specroot=ET.Element('research-atlas',{'project':'부동산','purpose':'FPO 구조 비교','source-sha256':sha})
for p in pages:
    i=p['ID']; refs=[r for r in cross if i in r['부동산 요구사항 후보'].split()]
    xml=[r['원본 인덱스'] for r in refs if r['종류']=='XML']
    others=[{'id':r['원본 인덱스'],'type':r['종류'],'name':r['원본 식별자'].strip('`')} for r in refs if r['종류']!='XML']
    counts=collections.Counter()
    for x in xml: counts.update(models[x]['roles'])
    # No original positions, dimensions, assets, text or styles.
    item={'id':i,'title':p['부동산 화면·상태'],'feature':p['참조 기능'],'scope':p['범위'],'priority':p['우선순위'],'action':p['핵심 행동'],'xml':xml,'other':others,'roles':dict(counts),'links':flows.get(i,[])}
    items.append(item)
    el=ET.SubElement(specroot,'page',id=i,title=item['title'],scope=item['scope'],status='static-candidate' if xml else 'unconfirmed')
    ET.SubElement(el,'intent').text=item['action']
    for x in xml: ET.SubElement(el,'source-candidate',ref=x,path=models[x]['path'])
    for r,n in counts.items(): ET.SubElement(el,'role-observation',kind=r,count=str(n))
    for x in item['links']: ET.SubElement(el,'proposed-navigation',target=x)
ET.indent(specroot); ET.ElementTree(specroot).write(OUT/'page-research.xml',encoding='utf-8',xml_declaration=True)
data={'pages':items,'xml':models,'sha':sha}
encoded=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
(OUT/'atlas.html').write_text((OUT/'template.html').read_text().replace('/*DATA*/',encoded),encoding='utf-8')
stats={'source_xml':len(models),'xml_parse_failures':len(errors),'node_count_mismatches':len(mismatches),'source_nodes':sum(x['n'] for x in models.values()),'target_pages':len(items),'pages_with_xml_candidates':sum(bool(x['xml']) for x in items),'pages_with_any_candidates':sum(bool(x['xml'] or x['other']) for x in items),'candidate_xml_count':sum(bool(x['targets']) for x in models.values()),'proposed_links':sum(map(len,flows.values())),'original_runtime_matches_verified':0}
(OUT/'build-results.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
print(stats)
