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
 'collaborator_view':'G21 G28','tenancy_review':'N05 G28','tenancy_admin':'N05','tenancy_detail':'N05','server_account':'F02 F03 F09 F14','server_chat':'E02 E03 E07 E08','friends':'D07 G27','collaborators':'G27','email_draft':'E09','dispute':'I05','policy':'I08','restrictions':'I09','account':'F02 F03 F04 F06 F09 F14 F15 F16 I06',
 'map_explore':'A11','map_preview':'A12 C11','map_visits':'C11','area_guide':'B14 J01','rent_comparison':'G26','export_visit':'C12 G15','fee_record':'H04 H05 H06 H07 N14','fee_events':'H05 H08','services':'J02',
 'explore':'A01 A02 A03 A10 K02 N01 N02',
 'filters':'A04 A05 A08 A09','source_import':'N17 N22','condition_admin':'N21','claim_listing':'N18','claim_done':'N18','contract_document':'C19','experience_correction':'I07','correction_done':'I07','address_edit':'G04','translation_settings':'E13 F12','source_error':'K03','availability':'A06 A07','availability_edit':'G07','departure_edit':'N04 N08','accessibility':'B09','contract_check':'B15','publisher_profile':'F17','recommend':'D08','edit_profile':'F05 F08 F10','version':'K05','support':'I02','provider_guide':'J04','today_visits':'G24','notifications':'E15','fee_history':'H03','stats':'G25',
 'recent':'A14','compare':'A15','similar':'A13 B16',
 'detail':'B01 B02 B07 B08 N03','gallery_photo':'B03 B04','gallery_floorplan':'B06','gallery_video':'B05','media_detail':'B03 B04 B06','manage_media':'G06 K04','handover':'J03 N19','reports_view':'B10','facility_conditions':'B07 B08',
 'contact_info':'B11 B12','slots':'C01 C02 C03 C04','visits':'C06 C18 G22',
 'visit':'C05 C07 C08 C09 G23','calendar':'C10',
 'favorites':'D01 D02','folder':'D03 D04 D05','inbox':'E01 E06',
 'chat':'E02 E03 E04 E07 E08 E11 E12 E14','attachment':'E05','contract_chat':'E10','my':'F01 F07','settings':'F13 F11',
 'manage':'G01 G02','create':'G03 G05 G07 G10',
 'manage_detail':'G08 G09 G11 G12 G17 G18 G19 G20',
 'schedule':'G13 G14','preview':'G16',
 'contract':'C13 C14 C15 C16 C17 N13 N15','contracts':'N16',
 'cost':'H01 H02','help':'I01','safety':'I04','wanted':'N09',
 'wanted_detail':'N10 N11 N12','report':'I03 N20','report_done':'I03 N20',
 'management_reports':'N06 N07','management_detail':'N06 N07'
}
external={
 'A11':'지도 엔진·공인 위치 자료 미연동','A12':'지도 엔진·매물 좌표 미연동','B13':'주소·교통 위치 자료 미연동','B14':'생활권 데이터 미연동','C11':'지도 및 일정 좌표 미연동',
 'C19':'실제 계약 문서·공식 계약 연동 미검증','F02':'운영 인증 미연동','F03':'회원 가입 서버 미연동','F04':'이메일/전화 인증 서비스 미연동','F06':'역할 검증·본인 인증 미연동',
 'F09':'기기 내 비밀번호 해싱·세션 시험; 운영 인증·세션 보안 미연동','F14':'운영 세션 미연동','F15':'운영 계정 삭제 미연동','F16':'개인정보 요청 처리 미연동',
 'H04':'가상 당사자 확인 기록; 실제 정산 미연동','H05':'내부 가상 확인 이력; 실제 거래 내역 미연동','H06':'가상 증빙 식별자 및 확인 기록; 실제 지급·증빙 미연동','H07':'가상 조정 요청 상태만; 실제 환불 업무 미연동','H08':'실제 세무 증빙 미연동',
 'I05':'내부 분쟁 기록만; 실제 분쟁지원 업무 미연동','I06':'인증 서비스 미연동','J01':'실제 지역정보 미연동','J02':'선택 서비스 요청 초안만; 실제 서비스 업체 미연동',
 'G15':'외부 일정 API 미연동','G26':'주변 임대료 데이터 미연동','K03':'운영 네트워크 및 복구 시험 미실행','N14':'가상 당사자 확인 기록; 실제 직접 지급 확인 미연동','N17':'사용 권한 확보된 외부 매물 데이터 미연동','N22':'실제 출처 갱신/검증 시스템 미연동'
}
boundary={
 'B05':'영상 없음 화면 및 선택 경로만; 실제 동영상 재생 미검증',
 'B13':'등록자가 입력한 주소 조회; 주변 교통·공인 주소 검증 없음',
 'E09':'이메일 내용 초안 준비만; 검증된 수신처 및 실제 외부 앱 전송 없음',
 'E13':'메시지 번역 희망 설정 저장만; 실제 번역 미연동',
 'F12':'언어 희망 및 번역 설정 저장만; 전체 언어 전환·번역 미검증',
 'K07':'실제 파일 선택기 열기 및 취소; 선택 후 파일 업로드·복구 미검증',
 'N05':'내부 권한 또는 가상 자료 검토만; 실제 임차인 본인·서류 인증 없음',
 'N18':'소유권 변경 없는 등록 전환 요청 접수만; 승인·실제 전환 미검증',
 'A11':'지역 분류도만 시험; 실제 지도 탐색 미검증',
 'A12':'지역별 매물 미리보기; 지도 좌표·핀 검증 없음',
 'B14':'기기 DB의 지역별 매물만 집계; 실제 생활권 데이터 없음',
 'C11':'임장 예정 매물 지역 분류; 좌표 지도 미검증',
 'F04':'이메일 확인 요청 기록뿐; 이메일·전화 인증 실행하지 않음',
 'F06':'본인·역할 확인 요청 기록뿐; 실제 신원 인증 없음',
 'G15':'외부 달력 실행 또는 미설치 대체 경로만; 동기화 미검증',
 'H08':'공식 세무 증빙 미발급 표시만; 발급 검증 없음',
 'I06':'내부 확인 요청 상태만; 실제 인증 확인 없음',
 'I08':'시험용 안내만; 운영 약관 및 개인정보 처리방침 미확정',
 'J01':'지역별 자체 등록 자료만; 실제 생활권 탐방 미검증',
 'K01':'재실행과 데이터 유지 검증; 시작/로딩 연출 검증 없음',
 'K04':'실제 카메라 권한 거부 경로만; 촬영 성공과 사진 저장 미검증',
 'K06':'공식 앱 미설치 안내만; 실설치 외부 앱 실행 미검증',
}
if any(x['test_id']=='U056' and x['result']=='PASS' for x in ui):boundary.pop('B05',None)
rows=[]
for r in items:
 rid=r['ID']
 def match(c):return [x for x in c if rid in x['requirement_ids'].split(',') and not (rid=='N08' and x['test_id']=='T044')]
 c,u=match(core),match(ui)
 def cstatus(xs):return 'FAIL' if any(x['result']=='FAIL' for x in xs) else 'PARTIAL_PASS' if xs and all(x['result']=='PASS' for x in xs) else 'NOT_TESTED'
 cs,us=cstatus(c),cstatus(u)
 evidence=' '.join('screens/'+x['test_id']+('.png' if x['result']=='PASS' else '-failure.png') for x in u if (e/'screens'/(x['test_id']+('.png' if x['result']=='PASS' else '-failure.png'))).exists())
 route_evidence=' '.join('screens/route-screen_'+name+'.xml' for name,refs in routes.items() if rid in refs.split() and (e/'screens'/('route-screen_'+name+'.xml')).exists() and (e/'screens'/('route-screen_'+name+'.png')).exists())
 reason=boundary.get(rid,external.get(rid,'해당 화면 및 조작 시험 미완료' if cs==us=='NOT_TESTED' else '내부 부분 시험만 확인; 전체 화면 대응·운영 환경·사용자 검수 미완료'))
 level='FAIL' if 'FAIL' in (cs,us) else 'NOT_TESTED' if cs==us=='NOT_TESTED' else 'BOUNDARY_ONLY' if rid in boundary else 'LOCAL_WORKFLOW'
 rows.append([rid,r['부동산 화면·상태'],cs,us,' '.join(x['test_id'] for x in c),' '.join(x['test_id'] for x in u),evidence,route_evidence,'NOT_FULLY_VERIFIED',reason,level])
with (base/'integrated-results.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ID','화면·상태','엔진 부분 시험','UI 부분 시험','엔진 시험 ID','UI 시험 ID','시험 캡처','실행 View XML(부분)','최종 판정','미완료 근거','시험 유형']);w.writerows(rows)
def n(a):return sum(x['result']=='PASS' for x in a),sum(x['result']=='FAIL' for x in a)
def fmt(n):return f'{n}/168 ({n/168:.1%})'
cp,cf=n(core);up,uf=n(ui)
covered=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in rows)
uncovered=sum(r[2]==r[3]=='NOT_TESTED' for r in rows)
failed=sum('FAIL' in r[2:4] for r in rows)
local=sum(r[-1]=='LOCAL_WORKFLOW' for r in rows); boundaries=sum(r[-1]=='BOUNDARY_ONLY' for r in rows)
ui_covered=sum(r[3]=='PARTIAL_PASS' for r in rows);core_only=sum(r[2]=='PARTIAL_PASS' and r[3]=='NOT_TESTED' for r in rows)
lines=['# 부동산 내부 통합 시험 결과',f'- 검증 커밋: `{sha}`',f'- 실제 실행: [Android 34 CI](https://github.com/lyonbegin/korea-prebook-miniapps/actions/runs/{run})',f'- 엔진 시험: {cp} 통과 / {cf} 실패',f'- 화면 시험: {up} 통과 / {uf} 실패',f'- 관련 내부 시험이 통과한 요구사항: {fmt(covered)}',f'- UI 조작 시험 연결: {fmt(ui_covered)}',f'- 엔진 시험만 연결: {fmt(core_only)}',f'- 내부 업무 흐름 부분 검증: {fmt(local)}',f'- 제한·대체·요청 경로만 검증: {fmt(boundaries)}',f'- 실패 관련 요구사항: {fmt(failed)}',f'- 아직 미시험: {fmt(uncovered)}',f'- 실제 화면별 캡처/계층 XML 쌍: {len(list((e/"screens").glob("route-*.xml")))}개', '- 전 범위 최종 합격: 0/168. 배포 차단 유지.','', 'T044는 입주 가능일을 시험한 것이므로 실제 퇴거 예정 등록 N08은 집계에서 제외하였습니다. 부분 검증은 가상 SQLite 데이터, 내부 역할 전환, 로컬 실행 및 내부 HTTP 시험 서버에 한정됩니다. 전체 화면별 XML·실행·사용자 승인 및 운영 서버를 검증하지 않았습니다.','', '|구분|요구사항|업무 흐름 부분 검증|제한 경로만|실패 관련|미시험|최종 합격|','|---|---:|---:|---:|---:|---:|---:|']
for cat in sorted(set(r[0][0] for r in rows)):
 group=[r for r in rows if r[0].startswith(cat)];passed=sum('PARTIAL_PASS' in r[2:4] and 'FAIL' not in r[2:4] for r in group);failed=sum('FAIL' in r[2:4] for r in group);missing=sum(r[2]==r[3]=='NOT_TESTED' for r in group)
 local_n=sum(r[-1]=='LOCAL_WORKFLOW' for r in group);boundary_n=sum(r[-1]=='BOUNDARY_ONLY' for r in group)
 lines.append(f'|{cat}|{len(group)}|{local_n}|{boundary_n}|{failed}|{missing}|0|')
lines+=['','|시험|요구사항|결과|실행 ms|로그|','|---|---|---|---:|---|']
for x in core+ui:lines.append('|'+ '|'.join(x[k].replace('|','/') for k in ('test_id','requirement_ids','result','ms','detail'))+'|')
(base/'integrated-results.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[:12]))
