import subprocess as sp, re, time, pathlib, xml.etree.ElementTree as ET
out=pathlib.Path('evidence');out.mkdir(exist_ok=True)
def adb(*a):return sp.check_output(['adb',*a],timeout=40)
def dump():
    adb('shell','uiautomator','dump','/sdcard/property.xml')
    return ET.fromstring(adb('shell','cat','/sdcard/property.xml'))
def capture(name):
    (out/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
    (out/(name+'.xml')).write_bytes(ET.tostring(dump(),encoding='utf-8'))
def find(t,exact=True):
    for n in dump().iter('node'):
        v=n.get('text','')
        if (v==t if exact else t in v):return n
    return None
def swipe():
    w,h=map(int,re.findall(r'(\d+)x(\d+)',adb('shell','wm','size').decode())[-1])
    adb('shell','input','swipe',str(w//2),str(int(h*.78)),str(w//2),str(int(h*.35)),'350')
def tap(t):
    for i in range(5):
        n=find(t)
        if n is not None:
            a,b,c,d=map(int,re.findall(r'\d+',n.get('bounds','')))
            adb('shell','input','tap',str((a+c)//2),str((b+d)//2));time.sleep(.6);return
        swipe()
    raise AssertionError('missing button '+t)
def check(t):
    for i in range(4):
        if find(t,False) is not None:return
        swipe()
    raise AssertionError('missing text '+t)
pkg='kr.property.prototype'
try:
    adb('install','-r','app/build/outputs/apk/debug/app-debug.apk')
    adb('shell','pm','clear',pkg)
    adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
    check('어떤 공간')
    capture('01-home')
    tap('LH·SH 가능');check('매물 모아보기 · 주거 / LH·SH 가능')
    tap('상세 보기 마곡나루 오피스텔');check('상세 조건');capture('02-detail')
    tap('찜 저장');tap('찜');check('마곡나루 오피스텔');capture('03-saved')
    tap('상세 보기 마곡나루 오피스텔');tap('임장 가능 날짜');tap('임장 요청 저장');check('요청 대기');capture('04-visit')
    tap('탐색');tap('상가');check('마곡역 1층 소형 점포');capture('05-commercial')
    tap('관리');tap('입주·퇴거 점검');tap('벽·천장 확인');tap('점검 기록 저장');check('벽·천장 확인');capture('06-inspection')
    adb('shell','am','force-stop',pkg);adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
    tap('찜');check('마곡나루 오피스텔');tap('임장');check('요청 대기');tap('관리');check('벽·천장 확인')
    capture('07-persistence')
    print('PROPERTY_NATIVE_SMOKE_PASS',flush=True)
finally:
    (out/'logcat.txt').write_bytes(adb('logcat','-d'))
