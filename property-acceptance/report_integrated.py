"""Generate evidence-backed report; only exact runtime case results count."""
import csv,pathlib,collections,sys
base=pathlib.Path(__file__).parent
e=pathlib.Path(sys.argv[1]);run=sys.argv[2];sha=sys.argv[3]
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
items=read(base/'screen-acceptance.csv')
core=read(e/'case-results.csv') if (e/'case-results.csv').exists() else []
ui=read(e/'ui-cases.csv') if (e/'ui-cases.csv').exists() else []
routes={
 'explore':'A01 A02 A03 A10 K02 N01 N02',
 'filters':'A04 A05 A08 A09','availability':'A06 A07','availability_edit':'G07 N08','notifications':'E15','fee_history':'H03','stats':'G25',
 'recent':'A14','compare':'A15','similar':'A13 B16',
 'detail':'B01 B02 B07 B08 N03','gallery_photo':'B03 B04','gallery_floorplan':'B06','gallery_video':'B05','media_detail':'B03 B04 B06','manage_media':'G06','handover':'J03 N19','reports_view':'B10','facility_conditions':'B07 B08',
 'contact_info':'B11 B12','slots':'C01 C02 C03 C04','visits':'C06 C18 G22',
 'visit':'C05 C07 C08 C09 G23','calendar':'C10',
 'favorites':'D01 D02','folder':'D03 D04','inbox':'E01 E06',
 'chat':'E02 E03 E07 E08 E14','my':'F01 F07','settings':'F13',
 'manage':'G01 G02','create':'G03 G05 G07 G10',
 'manage_detail':'G08 G09 G11 G12 G17 G18 G19 G20',
 'schedule':'G13 G14','preview':'G16',
 'contract':'C13 C14 C15 C16 C17 N13 N15','contracts':'N16',
 'cost':'H01 H02','help':'I01','safety':'I04','wanted':'N09',
 'wanted_detail':'N10 N11 N12','report':'I03 N20','report_done':'I03 N20',
 'management_reports':'N06 N07','management_detail':'N06 N07'
}
rows=[]
for r in items:
 rid=r['ID']
 def match(c):return [x for x in c if rid in x['requirement_ids'].split(',')]
 c,u=match(core),match(ui)
 def cstatus(xs):return 'FAIL' if any(x['result']=='FAIL' for x in xs) else 'PARTIAL_PASS' if xs and all(x['result']=='PASS' for x in xs) else 'NOT_TESTED'
 cs,us=cstatus(c),cstatus(u)
 evidence=' '.join('screens/'+x['test_id']+('.png' if x['result']=='PASS' else '-failure.png') for x in u if (e/'screens'/(x['test_id']+('.png' if x['result']=='PASS' else '-failure.png'))).exists())
 route_evidence=' '.join('screens/route-screen_'+name+'.xml' for name,refs in routes.items() if rid in refs.split() and (e/'screens'/('route-screen_'+name+'.xml')).exists() and (e/'screens'/('route-screen_'+name+'.png')).exists())
 rows.append([rid,r['부동산 화면·상태'],cs,us,' '.join(x['test_id'] for x in c),' '.join(x['test_id'] for x in u),evidence,route_evidence,'NOT_FULLY_VERIFIED'])
with (base/'integrated-results.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ID','화면·상태','엔진 부분 시험','UI 부분 시험','엔진 시험 ID','UI 시험 ID','시험 캡처','실행 View XML(부분)','최종 판정']);w.writerows(rows)
def n(a):return sum(x['result']=='PASS' for x in a),sum(x['result']=='FAIL' for x in a)
def fmt(n):return f'{n}/168 ({n/168:.1%})'
cp,cf=n(core);up,uf=n(ui)
covered=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in rows)
uncovered=sum(r[2]==r[3]=='NOT_TESTED' for r in rows)
failed=sum('FAIL' in r[2:4] for r in rows)
lines=['# 부동산 내부 통합 시험 결과',f'- 검증 커밋: `{sha}`',f'- 실제 실행: [Android 34 CI](https://github.com/lyonbegin/korea-prebook-miniapps/actions/runs/{run})',f'- 엔진 시험: {cp} 통과 / {cf} 실패',f'- 화면 시험: {up} 통과 / {uf} 실패',f'- 부분 검증된 요구사항: {fmt(covered)}',f'- 실패 관련 요구사항: {fmt(failed)}',f'- 아직 미시험: {fmt(uncovered)}',f'- 실제 화면별 캡처/계층 XML 쌍: {len(list((e/"screens").glob("route-*.xml")))}개', '- 전 범위 최종 합격: 0/168. 배포 차단 유지.','', '부분 검증은 가상 SQLite 데이터, 내부 역할 전환 및 로컬 실행에 한정됩니다. 전체 화면별 XML·실행·사용자 승인 및 운영 서버를 검증하지 않았습니다.','', '|구분|요구사항|부분 합격|실패 관련|미시험|최종 합격|','|---|---:|---:|---:|---:|---:|']
for cat in sorted(set(r[0][0] for r in rows)):
 group=[r for r in rows if r[0].startswith(cat)];passed=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in group);failed=sum('FAIL' in r[2:4] for r in group);missing=sum(r[2]==r[3]=='NOT_TESTED' for r in group)
 lines.append(f'|{cat}|{len(group)}|{passed}|{failed}|{missing}|0|')
lines+=['','|시험|요구사항|결과|실행 ms|로그|','|---|---|---|---:|---|']
for x in core+ui:lines.append('|'+ '|'.join(x[k].replace('|','/') for k in ('test_id','requirement_ids','result','ms','detail'))+'|')
(base/'integrated-results.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[:12]))
