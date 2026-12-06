"""Disposable test fixture service, not a production or Naver data connector."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import json
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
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
