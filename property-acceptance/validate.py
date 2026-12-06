"""Fail closed: check row counts, IDs and evidence-backed scoring for a submission."""
import csv,pathlib,sys
p=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).parent
def read(n):
 with (p/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
checks=[('세부 명세 (20)',20,'검토·승인 근거'),('XML UI (30)',30,'XML/구현 경로'),('메뉴 연결 (20)',20,'메뉴 경로'),('실행 화면 (20)',20,'캡처·UI XML 경로'),('사용자 검수 (10)',10,'검토·승인 근거')]
rows=read('screen-acceptance.csv')
assert len(rows)==168 and len({r['ID'] for r in rows})==168
scores=[]
for r in rows:
 score=0
 for col,w,ev in checks:
  if r[col]=='통과':
   assert r[ev].strip(),(r['ID'],col,'missing evidence')
   if col=='실행 화면 (20)':assert r['테스트 로그/결과 URL'].strip(),(r['ID'],'missing runtime evidence')
   score+=w
 assert int(r['UI 점수'])==score,(r['ID'],score)
 scores.append(score)
for name,n in [('xml-audit.csv',626),('navigation-audit.csv',541),('manifest-audit.csv',146)]:
 r=read(name);assert len(r)==n and len({x['ID'] for x in r})==n
 print(name,'indexed',len(r),'mapped',sum(bool(x['매핑 대상 화면 ID']) for x in r))
print('UI score',round(sum(scores)/len(scores),2),'% full',sum(s==100 for s in scores),'partial',sum(0<s<100 for s in scores),'unverified',sum(s==0 for s in scores))
