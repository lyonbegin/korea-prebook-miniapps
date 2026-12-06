"""HTTP protocol and account isolation checks against the already-started emulator fixture server."""
import json, urllib.request, urllib.error
def req(method,path,data=None,token=''):
 headers={'Content-Type':'application/json'}
 if token:headers['Authorization']='Bearer '+token
 try:
  with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8089'+path,data=None if data is None else json.dumps(data).encode(),headers=headers,method=method),timeout=5) as r:return r.status,json.loads(r.read())
 except urllib.error.HTTPError as e:return e.status,json.loads(e.read())
def main():
 a={'email':'host-a@example.invalid','password':'test12345'}
 b={'email':'host-b@example.invalid','password':'test12345'}
 assert req('POST','/api/register',a)[0]==201
 assert req('POST','/api/register',b)[0]==201
 assert req('POST','/api/register',a)[0]==409
 at=req('POST','/api/login',a)[1]['token'];bt=req('POST','/api/login',b)[1]['token']
 ot=req('POST','/api/login',{'email':'owner@example.invalid','password':'fixture-owner-123'})[1]['token']
 assert req('GET','/api/me',token='bad')[0]==401
 assert req('POST','/api/messages',{'peer':'owner@example.invalid','body':'hello'},at)[0]==201
 assert req('GET','/api/messages?peer=host-a%40example.invalid',token=ot)[1]['messages'][0]['body']=='hello'
 assert not req('GET','/api/messages?peer=owner%40example.invalid',token=bt)[1]['messages']
 assert req('GET','/api/messages?peer=host-a%40example.invalid',token=bt)[0]==403
 assert req('POST','/api/logout',{},at)[0]==200
 assert req('GET','/api/me',token=at)[0]==401
 print('HTTP_HOST_PASS: registration, duplicate 409, login, unauthorized 401, cross-account message, unrelated account isolation, logout/revocation')
if __name__=='__main__':main()
