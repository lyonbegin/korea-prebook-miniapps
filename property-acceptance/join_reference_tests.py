"""Join the static original identifier candidates with independently executed app test IDs.
This does not attest an original screen was executed, copied, or visually matched.
"""
import csv,pathlib,sys,collections
p=pathlib.Path(__file__).parent
def read(name):
 with (p/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
refs=read('reference-crosswalk-candidates.csv')
results={r['ID']:r for r in read('integrated-results.csv')}
out=[]
for r in refs:
 ids=r['부동산 요구사항 후보'].split()
 mapped=[results[i] for i in ids if i in results]
 e=sorted({x for row in mapped for x in row['엔진 시험 ID'].split()})
 u=sorted({x for row in mapped for x in row['UI 시험 ID'].split()})
 screenshots=sorted({x for row in mapped for x in row['시험 캡처'].split()})
 xml=sorted({x for row in mapped for x in row['실행 View XML(부분)'].split()})
 levels='; '.join(row['ID']+':'+row['시험 유형'] for row in mapped)
 out.append({**r,'부동산 시험 후보 유형':levels,'부동산 엔진 시험 ID':' '.join(e),'부동산 UI 시험 ID':' '.join(u),'부동산 시험 캡처':' '.join(screenshots),'부동산 실행 XML 후보':' '.join(xml),'원본 실행 대조':'미검증 / 독립 시험 증거는 원본 대응 확정이 아님'})
assert len(out)==1313
with (p/'reference-crosswalk-test-evidence.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
print('indexed',len(out),'candidates',sum(bool(r['부동산 요구사항 후보']) for r in out),'candidate UI tests linked',sum(bool(r['부동산 UI 시험 ID']) for r in out))
