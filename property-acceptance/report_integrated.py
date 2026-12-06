"""Generate evidence-backed report; only exact runtime case results count."""
import csv,pathlib,collections,sys
base=pathlib.Path(__file__).parent
e=pathlib.Path(sys.argv[1]);run=sys.argv[2];sha=sys.argv[3]
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
items=read(base/'screen-acceptance.csv')
core=read(e/'case-results.csv') if (e/'case-results.csv').exists() else []
ui=read(e/'ui-cases.csv') if (e/'ui-cases.csv').exists() else []
rows=[]
for r in items:
 rid=r['ID']
 def match(c):return [x for x in c if rid in x['requirement_ids'].split(',')]
 c,u=match(core),match(ui)
 def cstatus(xs):return 'FAIL' if any(x['result']=='FAIL' for x in xs) else 'PARTIAL_PASS' if xs and all(x['result']=='PASS' for x in xs) else 'NOT_TESTED'
 cs,us=cstatus(c),cstatus(u)
 evidence=' '.join('screens/'+x['test_id']+('.png' if x['result']=='PASS' else '-failure.png') for x in u if (e/'screens'/(x['test_id']+('.png' if x['result']=='PASS' else '-failure.png'))).exists())
 rows.append([rid,r['부동산 화면·상태'],cs,us,' '.join(x['test_id'] for x in c),' '.join(x['test_id'] for x in u),evidence,'NOT_FULLY_VERIFIED'])
with (base/'integrated-results.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ID','화면·상태','엔진 부분 시험','UI 부분 시험','엔진 시험 ID','UI 시험 ID','캡처','최종 판정']);w.writerows(rows)
def n(a):return sum(x['result']=='PASS' for x in a),sum(x['result']=='FAIL' for x in a)
def fmt(n):return f'{n}/168 ({n/168:.1%})'
cp,cf=n(core);up,uf=n(ui)
covered=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in rows)
uncovered=sum(r[2]==r[3]=='NOT_TESTED' for r in rows)
failed=sum('FAIL' in r[2:4] for r in rows)
lines=['# 부동산 내부 통합 시험 결과',f'- 검증 커밋: `{sha}`',f'- 실제 실행: [Android 34 CI](https://github.com/lyonbegin/korea-prebook-miniapps/actions/runs/{run})',f'- 엔진 시험: {cp} 통과 / {cf} 실패',f'- 화면 시험: {up} 통과 / {uf} 실패',f'- 부분 검증된 요구사항: {fmt(covered)}',f'- 실패 관련 요구사항: {fmt(failed)}',f'- 아직 미시험: {fmt(uncovered)}','- 전 범위 최종 합격: 0/168. 배포 차단 유지.','', '부분 검증은 가상 SQLite 데이터, 내부 역할 전환 및 로컬 실행에 한정됩니다. 전체 화면별 XML·실행·사용자 승인 및 운영 서버를 검증하지 않았습니다.','', '|구분|요구사항|부분 합격|실패 관련|미시험|최종 합격|','|---|---:|---:|---:|---:|---:|']
for cat in sorted(set(r[0][0] for r in rows)):
 group=[r for r in rows if r[0].startswith(cat)];passed=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in group);failed=sum('FAIL' in r[2:4] for r in group);missing=sum(r[2]==r[3]=='NOT_TESTED' for r in group)
 lines.append(f'|{cat}|{len(group)}|{passed}|{failed}|{missing}|0|')
lines+=['','|시험|요구사항|결과|실행 ms|로그|','|---|---|---|---:|---|']
for x in core+ui:lines.append('|'+ '|'.join(x[k].replace('|','/') for k in ('test_id','requirement_ids','result','ms','detail'))+'|')
(base/'integrated-results.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[:12]))
