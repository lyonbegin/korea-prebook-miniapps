"""Extract baseline without implying implementation. Existing plans are input evidence."""
import csv, pathlib, re, sys
root=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
def write(name,header,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(header);w.writerows(rows)
p=root/'이음집_전체_페이지_기획안_V2_20261204.md'
rows=[]
for line in p.read_text().splitlines():
 a=[v.strip() for v in line.split('|')[1:-1]]
 if not a or not re.fullmatch('[A-KN][0-9]{2}',a[0]):continue
 if a[0][0]=='N':
  i,title,action,priority=a[:4];ref='부동산 추가 기능'
 else:i,ref,title,priority,action=a[:5]
 rows.append([i,'추가' if i[0]=='N' else '기존 대응',ref,title,priority,action,'등록됨','미검증','미구현','미검증','미검증','미승인',0,'미검증','','','','','',''])
assert len(rows)==168 and len({r[0] for r in rows})==168
write('screen-acceptance.csv',['ID','범위','참조 기능','부동산 화면·상태','우선순위','핵심 행동','기획 목록','세부 명세 (20)','XML UI (30)','메뉴 연결 (20)','실행 화면 (20)','사용자 검수 (10)','UI 점수','기능 단계','XML/구현 경로','메뉴 경로','캡처·UI XML 경로','테스트 로그/결과 URL','검토·승인 근거','결함/보완'],rows)
ref=root/'Airbnb_전체_화면_대응표_V2_20261204.md'
for letter,name,n,headers in [
 ('X','xml-audit.csv',626,['ID','원본 XML 경로','요소 수','대표 요소','기존 역할','매핑 대상 화면 ID','분류 상태','실행 검증','증거']),
 ('N','navigation-audit.csv',541,['ID','내비게이션 후보','대응 설명','업무군','기존 판단','매핑 대상 화면 ID','분류 상태','실행 검증','증거']),
 ('M','manifest-audit.csv',146,['ID','선언 종류','클래스','목적 분류','매핑 대상 화면 ID','분류 상태','실행 검증','증거'])]:
 result=[]
 for l in ref.read_text().splitlines():
  a=[v.strip() for v in l.split('|')[1:-1]]
  if a and re.fullmatch(letter+'[0-9]{3}',a[0]):result.append(a+['','정적 인덱스 확보·정확한 연결 미검증','미검증',''])
 assert len(result)==n,(letter,len(result))
 write(name,headers,result)
