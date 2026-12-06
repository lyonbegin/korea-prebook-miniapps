"""Join real instrumentation output to test specifications; no synthetic PASS rows."""
import csv, pathlib, sys, collections
p=pathlib.Path(__file__).parent
ev=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2])
def records(path):
 with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
spec=records(p/'functional-cases-v2.csv');actual=records(ev/'case-results.csv');req=records(ev/'requirement-results.csv')
by={x['test_id']:x for x in actual}
assert len(req)==168 and len({r['ID'] for r in req})==168
assert len(by)==len(actual)
assert {x['시험 ID'] for x in spec}==set(by)
lines=['# 부동산 기능 엔진 Android 실행 결과','',f'- 시험: {len(actual)}개 / 통과 {sum(x["result"]=="PASS" for x in actual)}개 / 실패 {sum(x["result"]=="FAIL" for x in actual)}개','- 합성 데이터 기반 로컬 기능 엔진. 출시용 UI, 서버, 외부 서비스 연동에 대한 전체 기능 통과 증거가 아님.','', '| 시험 ID | 구체적 시험 | 기대 결과 | 실제 결과 | 소요(ms) |','|---|---|---|---|---:|']
for x in spec:
 r=by[x['시험 ID']]
 lines.append(f"| {x['시험 ID']} | {x['시험 시나리오']} | {x['기대 결과']} | {r['result']} | {r['ms']} |")
counts=collections.Counter(r['full_feature_status'] for r in req)
lines+=['','## 168개 기준 충족 상태','',f'- 전체 기능/실사용 UI 통과: 0/168 (0%).',f'- 로컬 기능 시험 일부 연결·통과: {counts["PARTIAL_LOCAL_ONLY"]}/168.',f'- 로컬 실패 연결: {counts["LOCAL_FAIL"]}/168.',f'- 시험 미연결: {counts["NOT_TESTED"]}/168.','- UI 승인 대상 APK 없음. 출시 게이트 차단.']
out.write_text('\n'.join(lines)+'\n')
print(dict(counts))
