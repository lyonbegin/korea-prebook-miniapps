import csv,pathlib,re,subprocess as s
p=pathlib.Path('evidence');p.mkdir(exist_ok=True)
def call(*args):return s.check_output(args,text=True,stderr=s.STDOUT,timeout=900)
# The disposable emulator launcher is unrelated to the target app. Close its ANR before test.
call('adb','shell','am','force-stop','com.google.android.apps.nexuslauncher')
raw=call('adb','shell','am','instrument','-w','-r','-e','suite','ui','kr.property.core.test/kr.property.core.CoreRunner')
(p/'ui-instrumentation.txt').write_text(raw)
cases={}
for line in raw.splitlines():
 if 'PROPERTY_UI|' not in line:continue
 row=line[line.index('PROPERTY_UI|'):].split('|',5)
 if len(row)==6:cases[row[1]]=row[1:]
with (p/'ui-cases.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['test_id','requirement_ids','result','ms','detail']);w.writerows(cases.values())
shots=p/'screens';shots.mkdir(exist_ok=True)
try:
 for name in call('adb','shell','run-as','kr.property.core','ls','files/ui-evidence').splitlines():
  if re.fullmatch(r'(?:U\d{3}(?:-failure)?\.png|route-screen_[a-z_]+\.(?:png|xml)|external-(?:documents|share|calendar)\.png)',name):
   (shots/name).write_bytes(s.check_output(['adb','exec-out','run-as','kr.property.core','cat','files/ui-evidence/'+name],timeout=30))
finally:
 (p/'ui-logcat.txt').write_text(call('adb','logcat','-d','-s','PROPERTY_TEST','AndroidRuntime'))
with pathlib.Path('../property-acceptance/screen-acceptance.csv').open(encoding='utf-8-sig',newline='') as f: baseline=list(csv.DictReader(f))
with (p/'ui-requirements.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['ID','screen','ui_case_pass','ui_case_fail','case_ids','status'])
 for r in baseline:
  matched=[x for x in cases.values() if r['ID'] in x[1].split(',')]
  passed=sum(x[2]=='PASS' for x in matched);failed=sum(x[2]=='FAIL' for x in matched)
  w.writerow([r['ID'],r['부동산 화면·상태'],passed,failed,' '.join(x[0] for x in matched),'LOCAL_UI_PARTIAL' if passed and not failed else 'UI_FAIL' if failed else 'NOT_UI_TESTED'])
print((p/'ui-cases.csv').read_text())
assert set(cases)=={f'U{i:03}' for i in range(1,56)},raw
assert all(x[2]=='PASS' for x in cases.values()),[x for x in cases.values() if x[2]!='PASS']
assert 'PROPERTY_UI_SUMMARY|55|0' in raw,raw
assert all((shots/f'U{i:03}.png').stat().st_size>1024 for i in range(1,56))
routes={x.stem for x in shots.glob('route-*.png')}
xml_routes={x.stem for x in shots.glob('route-*.xml')}
assert routes==xml_routes and len(routes)>=20,(routes,xml_routes)
(p/'route-captures.txt').write_text('\n'.join(sorted(routes))+'\n')
print('PROPERTY_UI_55_CASES_PASS',len(routes),'unique runtime route images and XML')
