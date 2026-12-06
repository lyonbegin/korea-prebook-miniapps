import subprocess,sys,time,urllib.request,pathlib
e=pathlib.Path('evidence');e.mkdir(exist_ok=True)
with (e/'fixture-http.log').open('w') as f:
 server=subprocess.Popen([sys.executable,'tests/fixture_server.py'],stdout=f,stderr=f)
 try:
  for _ in range(40):
   try:
    with urllib.request.urlopen('http://127.0.0.1:8089/health',timeout=1) as r:
     if r.read()==b'ok':break
   except Exception:time.sleep(.25)
  else:raise RuntimeError("fixture server failed")
  with (e/'backend-host.txt').open('w') as host:
   subprocess.run([sys.executable,'tests/host_http_checks.py'],check=True,stdout=host,stderr=subprocess.STDOUT)
  subprocess.run([sys.executable,'tests/emulator.py'],check=True)
  subprocess.run([sys.executable,'tests/ui.py'],check=True)
 finally:server.terminate();server.wait(timeout=5)
