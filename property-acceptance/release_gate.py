"""Candidate release gate. Internal instrumentation PASS is not release acceptance."""
import csv, pathlib, sys
p=pathlib.Path(__file__).parent
def records(path):
 with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
screen=records(p/'screen-acceptance.csv')
assert len(screen)==168 and len(set(r['ID'] for r in screen))==168
ui=[r['ID'] for r in screen if r['UI 점수']!='100']
# The required full functionality evidence is in the release candidate's own verification report.
# Local-only domain test results are intentionally not counted.
functional=[r['ID'] for r in screen if r['기능 단계']!='전체 기능 통과']
print(f'RELEASE_GATE ui_blocked={len(ui)} functional_blocked={len(functional)}')
if ui or functional:
 print('RELEASE_BLOCKED: no user delivery')
 sys.exit(1)
print('RELEASE_GATE_PASS: evidence and APK identity must still be matched by validate.py and CI')
