import csv, pathlib, re, subprocess as s
p=pathlib.Path('evidence');p.mkdir(exist_ok=True)
def call(*a):
 return s.check_output(a,text=True,stderr=s.STDOUT,timeout=180)
(p/'sha.txt').write_text(call('sha256sum','-c','apk.sha256'))
(p/'environment.txt').write_text(call('adb','shell','getprop','ro.build.version.sdk')+call('adb','shell','getprop','ro.product.model'))
try:
 (p/'install-app.txt').write_text(call('adb','install','-r','app/build/outputs/apk/debug/app-debug.apk'))
 (p/'install-test.txt').write_text(call('adb','install','-r','app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'))
 call('adb','logcat','-c')
 raw=call('adb','shell','am','instrument','-w','-r','kr.property.core.test/kr.property.core.CoreRunner')
 (p/'instrumentation.txt').write_text(raw)
 cases={}
 for line in raw.splitlines():
  if line.startswith('PROPERTY_CASE|'): row=line.split('|',5)
  elif 'PROPERTY_CASE|' in line:row=line[line.index('PROPERTY_CASE|'):].split('|',5)
  else:continue
  if len(row)==6:cases[row[1]]=row[1:]
 with (p/'case-results.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['test_id','requirement_ids','result','ms','detail']);w.writerows(cases.values())
 # Map every baseline requirement, without elevating a local domain test to complete feature coverage.
 with pathlib.Path('../property-acceptance/screen-acceptance.csv').open(encoding='utf-8-sig',newline='') as f:
  baseline=list(csv.DictReader(f))
 with (p/'requirement-results.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['ID','screen','local_case_pass','local_case_fail','case_ids','full_feature_status','reason'])
  for r in baseline:
   rid=r['ID'];matched=[x for x in cases.values() if rid in x[1].split(',')]
   passed=sum(x[2]=='PASS' for x in matched);failed=sum(x[2]=='FAIL' for x in matched)
   w.writerow([rid,r['부동산 화면·상태'],passed,failed,' '.join(x[0] for x in matched),'PARTIAL_LOCAL_ONLY' if passed and not failed else ('LOCAL_FAIL' if failed else 'NOT_TESTED'),'No full UI/server E2E evidence'])
 print((p/'case-results.csv').read_text())
 assert set(cases)=={f'T{i:03}' for i in range(1,52)},(len(cases),raw)
 assert all(x[2]=='PASS' for x in cases.values()),[x for x in cases.values() if x[2]!='PASS']
 assert 'PROPERTY_CORE_SUMMARY|51|0' in raw,raw
 print('PROPERTY_CORE_51_CASES_PASS')
finally:
 (p/'logcat.txt').write_text(call('adb','logcat','-d','-s','PROPERTY_TEST','AndroidRuntime'))
