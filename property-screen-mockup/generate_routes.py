import csv,json,pathlib,re,collections
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'property-screen-mockup/app/src/main/assets/routes.json'
def read(name):
 with (root/'property-acceptance'/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
atlas=(root/'property-fpo/atlas.html').read_text()
data=json.loads(atlas.split('const D=',1)[1].split(';\nconst $=',1)[0])
pages=[]
groups={'A':'탐색·검색','B':'매물 상세','C':'임장·계약','D':'찜·공유','E':'연락·문의','F':'계정·설정','G':'등록자 관리','H':'비용·정산','I':'지원·안전','J':'부가 기능','K':'공통 상태','N':'부동산 신규','P':'임차인·임대인 관리','Q':'상업용 부동산'}
for p in data['pages']:
 pages.append(dict(id=p['id'],title=p['title'],group=groups[p['id'][0]],kind='product',description=p['action'],reference=p['feature'],links=p['links'],sources=['REF-'+i for i in p['xml']]+['REF-'+i['id'] for i in p['other']]))
extra={
'P': [('입주 신청','입주 신청 진행'),('신청 서류 제출','증빙 파일 선택'),('임대인 심사 관리','신청 심사 상태 확인'),('입주 승인 및 계약 준비','승인·계약 서류 준비'),('임차인 관리 홈','임대차 계약과 관리 서비스 선택'),('임대료 납부 일정','납부 내역 확인'),('관리비 내역','관리비 확인'),('시설 고장 신고','고장 시설 선택'),('수리 요청 작성','사진·설명 첨부'),('수리 처리 상태','접수·진행·완료 확인'),('입주 점검 목록','공간별 점검'),('시설별 하자 기록','하자 사진 및 설명'),('입주 점검 보고서','점검 내용 확인'),('계약 갱신 신청','갱신 의사 등록'),('계약 해지 신청','해지 요청'),('퇴거 예정일','퇴거 일정 선택'),('퇴거 점검','공간별 점검'),('입주·퇴거 기록 비교','사진과 기록 비교'),('원상복구 협의','수리비 협의'),('퇴거 확인 보고서','확인 사항 정리'),('임대인 관리 홈','임대 현황 및 업무 확인'),('임대 수입·지출','수입·지출 내역 확인'),('수리 견적 승인','견적 검토'),('임대 문서함','계약 관련 자료 확인'),('건물 공지','임대 관련 공지 확인'),('전자계약 사전 준비','공식 외부 서비스용 정보 정리'),('국토부 전자계약 연결 안내','외부 서비스 실행 전 안내')],
'Q': [('상가 탐색','업종·상권별 상가 탐색'),('상권 분석 홈','지역별 지표 탐색'),('상권 지도','상권 구역 선택'),('유동인구 분석','시간대·요일별 확인'),('매출·업종 분석','업종별 지표 확인'),('경쟁 점포 분석','동종 업종 분포 확인'),('상권 비교','후보 상권 비교'),('프랜차이즈 탐색','업종 및 브랜드 확인'),('프랜차이즈 상세','창업 비용 및 조건 확인'),('프랜차이즈 비교','가맹 조건 비교'),('상가 중도 퇴거','중도 퇴거 일정 등록'),('상가 양도·양수','시설·집기·권리 조건 확인'),('시설·집기 리스트','인수 항목 선택'),('상가 임대 조건 협의','업종·용도·시설 협의'),('상권 분석 출처','공식 자료 연결 안내')]
}
for g,items in extra.items():
 for j,(title,desc) in enumerate(items,1):
  i=f'{g}{j:02d}'
  pages.append(dict(id=i,title=title,group=groups[g],kind='product',description=desc,reference='기존 대화의 추가 요구사항',links=[f'{g}{j+1:02d}'] if j<len(items) else [],sources=[]))
for i,links in {'A01':['P05','P21','Q01'],'B02':['Q02','Q12'],'C13':['P01','P26'],'F01':['P05','P21'],'G01':['P21','Q11'],'P05':['P06','P07','P08','P11','P14','P15','P16'],'P21':['P03','P22','P23','P24','P25'],'Q01':['Q02','Q08','Q11','Q12'],'Q02':['Q03','Q04','Q05','Q06','Q07','Q15']}.items():
 p=next(p for p in pages if p['id']==i);p['links']=list(dict.fromkeys(p['links']+links))
refs=read('reference-crosswalk-candidates.csv')
for r in refs:
 i=r['원본 인덱스'];kind=r['종류'];name=r['원본 식별자'].strip('`')
 x=data['xml'].get(i,{})
 pages.append(dict(id='REF-'+i,title=name,group={'XML':'XML 후보','NAV':'NAV 후보','ACTIVITY':'Activity 후보'}[kind],kind=kind,description='정적 발견 항목 — 실제 실행 화면 여부 및 중복 관계 미확정',reference=r['정적 근거'],links=r['부동산 요구사항 후보'].split(),sources=[],roles=x.get('roles',{}),nodes=x.get('n',0)))
ids={p['id'] for p in pages}
assert len(ids)==len(pages)
assert all(set(p['links']+p['sources'])<=ids for p in pages)
assert len(refs)==1313
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(pages,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print(collections.Counter(p['kind'] for p in pages),len(pages))
