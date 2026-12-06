"""Disposable authenticated SQLite service for Android integration tests, not production."""
import hashlib, hmac, json, re, secrets, sqlite3, tempfile, urllib.parse
from pathlib import Path

class ApiError(Exception):
 def __init__(self, status, message): self.status, self.message = status, message

class Backend:
 def __init__(self):
  self.directory=tempfile.TemporaryDirectory(prefix="property-test-api-")
  self.path=Path(self.directory.name)/"server.db"
  with self.db() as d:
   d.executescript("""
    CREATE TABLE accounts(id INTEGER PRIMARY KEY,email TEXT NOT NULL UNIQUE,salt BLOB NOT NULL,verifier BLOB NOT NULL,role TEXT NOT NULL);
    CREATE TABLE sessions(token_hash TEXT PRIMARY KEY,account INTEGER NOT NULL REFERENCES accounts(id),expires INTEGER NOT NULL);
    CREATE TABLE messages(id INTEGER PRIMARY KEY,sender INTEGER NOT NULL REFERENCES accounts(id),recipient INTEGER NOT NULL REFERENCES accounts(id),body TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
   """)
  self.register("owner@example.invalid","fixture-owner-123","owner")
 def db(self):
  d=sqlite3.connect(self.path,timeout=10)
  d.row_factory=sqlite3.Row
  d.execute("PRAGMA foreign_keys=ON")
  return d
 @staticmethod
 def verifier(password,salt): return hashlib.pbkdf2_hmac("sha256",password.encode(),salt,120000)
 @staticmethod
 def tokenhash(token):return hashlib.sha256(token.encode()).hexdigest()
 def register(self,email,password,role="visitor"):
  if not isinstance(email,str) or not isinstance(password,str):raise ApiError(400,"invalid input")
  email=email.lower().strip()
  if not re.fullmatch(r"[a-z0-9._+\-]+@example\.invalid",email) or not 8<=len(password)<=128:raise ApiError(400,"test-only credentials required")
  salt=secrets.token_bytes(32)
  try:
   with self.db() as d:d.execute("INSERT INTO accounts(email,salt,verifier,role) VALUES(?,?,?,?)",(email,salt,self.verifier(password,salt),role))
  except sqlite3.IntegrityError:raise ApiError(409,"account already exists")
  return {"email":email,"role":role}
 def login(self,email,password):
  import time
  if not isinstance(email,str) or not isinstance(password,str) or len(password)>128:raise ApiError(401,"invalid credentials")
  with self.db() as d:
   a=d.execute("SELECT * FROM accounts WHERE email=?",(email.lower().strip(),)).fetchone()
   if not a or not hmac.compare_digest(self.verifier(password,a["salt"]),a["verifier"]):raise ApiError(401,"invalid credentials")
   token=secrets.token_urlsafe(32)
   d.execute("INSERT INTO sessions VALUES(?,?,?)",(self.tokenhash(token),a["id"],int(time.time())+3600))
  return {"token":token,"email":a["email"],"role":a["role"]}
 def auth(self,d,token):
  import time
  a=d.execute("SELECT a.id,a.email,a.role FROM sessions s JOIN accounts a ON a.id=s.account WHERE s.token_hash=? AND s.expires>?",(self.tokenhash(token),int(time.time()))).fetchone()
  if not a:raise ApiError(401,"unauthorized")
  return a
 def route(self,method,path,body,token):
  url=urllib.parse.urlsplit(path)
  if method=="POST" and url.path=="/api/register":return 201,self.register(body.get("email"),body.get("password"))
  if method=="POST" and url.path=="/api/login":return 200,self.login(body.get("email"),body.get("password"))
  with self.db() as d:
   actor=self.auth(d,token)
   if method=="POST" and url.path=="/api/logout":
    d.execute("DELETE FROM sessions WHERE token_hash=?",(self.tokenhash(token),));return 200,{"state":"LOGGED_OUT"}
   if method=="GET" and url.path=="/api/me":return 200,{"email":actor["email"],"role":actor["role"]}
   if url.path=="/api/messages":
    peer=(body.get("peer") if method=="POST" else urllib.parse.parse_qs(url.query).get("peer",[""])[0])
    other=d.execute("SELECT id,role FROM accounts WHERE email=?",(peer,)).fetchone() if isinstance(peer,str) else None
    if not other or other["id"]==actor["id"] or actor["role"]==other["role"]:raise ApiError(403,"participant denied")
    if method=="POST":
     content=body.get("body")
     if not isinstance(content,str) or not content.strip() or len(content)>1000:raise ApiError(400,"invalid message")
     if actor["role"]=="owner" and not d.execute("SELECT 1 FROM messages WHERE sender=? AND recipient=?",(other["id"],actor["id"])).fetchone():raise ApiError(403,"thread not initiated")
     d.execute("INSERT INTO messages(sender,recipient,body) VALUES(?,?,?)",(actor["id"],other["id"],content.strip()))
     return 201,{"state":"STORED"}
    if method=="GET":
     rows=d.execute("SELECT a.email AS sender,m.body FROM messages m JOIN accounts a ON a.id=m.sender WHERE (m.sender=? AND m.recipient=?) OR (m.sender=? AND m.recipient=?) ORDER BY m.id",(actor["id"],other["id"],other["id"],actor["id"])).fetchall()
     return 200,{"messages":[dict(row) for row in rows]}
  raise ApiError(404,"not found")
