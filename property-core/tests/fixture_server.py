"""Disposable test fixture service, not a production or Naver data connector."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import json
from test_backend import Backend,ApiError
backend=Backend()
class Handler(BaseHTTPRequestHandler):
 def api(self,method):
  try:
   if method=="POST":
    length=int(self.headers.get("Content-Length","0"))
    if not 0<length<=16384:raise ApiError(400,"invalid body")
    body=json.loads(self.rfile.read(length))
    if not isinstance(body,dict):raise ApiError(400,"invalid body")
   else:body={}
   bearer=self.headers.get("Authorization","");token=bearer[7:] if bearer.startswith("Bearer ") else ""
   status,result=backend.route(method,self.path,body,token)
  except ApiError as e:status,result=e.status,{"error":e.message}
  except (ValueError,TypeError):status,result=400,{"error":"invalid request"}
  payload=json.dumps(result,ensure_ascii=False).encode()
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
 def do_POST(self):self.api("POST")
 def do_GET(self):
  if self.path.startswith("/api/"):self.api("GET");return
  if self.path=="/health":body=b"ok";status=200
  elif self.path=="/listings?error=1":body=b"controlled error";status=503
  elif self.path=="/listings":
   body=json.dumps([
    {"id":"demo-home-1","kind":"HOME","region":"서울 강남구","title":"강남 가상 임대 원문","deposit":4000,"rent":90,"raw":"LH 가능, 반려동물 협의, 에어비앤비 불가, 단기 가능"},
    {"id":"demo-shop-1","kind":"SHOP","region":"서울 강남구","title":"강남 가상 상가 원문","deposit":5000,"rent":200,"raw":"영업 가능, 에어비앤비 불가"}
   ],ensure_ascii=False).encode();status=200
  else:body=b"not found";status=404
  self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
if __name__=="__main__":ThreadingHTTPServer(("127.0.0.1",8089),Handler).serve_forever()
