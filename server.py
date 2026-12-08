import io, qrcode, urllib.request
import os, sqlite3, json, secrets, hashlib, hmac, time, re, decimal, threading, socket, ssl, http.client, ipaddress, urllib.parse, pathlib, base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP, ROUND_CEILING
ROOT=pathlib.Path(__file__).resolve().parent
DB=os.environ.get('NOTIVA_DB',str(ROOT/'data'/'notiva.sqlite3'))
D=Decimal
class Problem(Exception):
 def __init__(self,msg,status=400): self.status=status; super().__init__(msg)
def now(): return int(time.time())
def tokenhash(s): return hashlib.sha256(s.encode()).hexdigest()
def password(p,s=None):
 s=s or secrets.token_hex(16); return s+':'+hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
def check_password(p,h): return hmac.compare_digest(password(p,h.split(':')[0]),h)
@contextmanager
def db(write=False):
 c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
 try:
  if write:c.execute('BEGIN IMMEDIATE')
  yield c
  c.commit()
 except: c.rollback(); raise
 finally:c.close()
DEFAULT={'upi_id':'','upi_name':'NOTIVA','phone':'','email':'','qr':'','provider_url':'','provider_key':'','fx':'1','markup_percent':'20','markup_fixed':'0','banner':'Order right now 🍃','brand':'NOTIVA','subtitle':'VIP Growth Infrastructure','notices':[],'telegram_token':'','telegram_chat_id':'','google_client_id':'','google_client_secret':'','google_redirect_uri':'','contact_alerts':False}
def settings(c,keys=None):
 if keys is None:return {**DEFAULT,**{r['key']:json.loads(r['value']) for r in c.execute('SELECT * FROM settings')}}
 keys=tuple(keys);return {**{k:DEFAULT[k] for k in keys},**{r['key']:json.loads(r['value']) for r in c.execute('SELECT * FROM settings WHERE key IN ('+','.join('?' for _ in keys)+')',keys)}}
def put(c,k,v):c.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,json.dumps(v)))
def init():
 pathlib.Path(DB).parent.mkdir(parents=True,exist_ok=True)
 with db() as c:
  c.execute('PRAGMA journal_mode=WAL');c.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT DEFAULT 'user',balance INTEGER DEFAULT 0 CHECK(balance>=0),created INTEGER);CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid INTEGER REFERENCES users(id),expires INTEGER);CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY,name TEXT,category TEXT,platform TEXT,rate TEXT,min INTEGER,max INTEGER,type TEXT,active INTEGER DEFAULT 1,override TEXT,alias TEXT,available INTEGER DEFAULT 1);CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),service TEXT,name TEXT,link TEXT,qty INTEGER,total INTEGER,status TEXT,remote TEXT,created INTEGER,request_id TEXT, UNIQUE(uid,request_id));CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),amount INTEGER,utr TEXT UNIQUE,status TEXT,created INTEGER);CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),amount INTEGER,reason TEXT,created INTEGER);''')
  if 'phone' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
  c.execute("CREATE TABLE IF NOT EXISTS notice_reads(uid INTEGER REFERENCES users(id), notice_id TEXT, PRIMARY KEY(uid,notice_id))")
  cols={r['name'] for r in c.execute('PRAGMA table_info(deposits)')}
  if 'proof' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN proof TEXT')
  if 'proof_hash' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN proof_hash TEXT')
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS deposit_proof_hash ON deposits(proof_hash)')
  if 'celebrated' not in cols:
   c.execute('ALTER TABLE deposits ADD COLUMN celebrated INTEGER NOT NULL DEFAULT 0')
   c.execute("UPDATE deposits SET celebrated=1 WHERE status='Approved'")
  c.execute('CREATE TABLE IF NOT EXISTS catalog_revision(id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER NOT NULL)')
  c.execute('INSERT OR IGNORE INTO catalog_revision VALUES(1,1)')
  for table in ('services','settings'):
   for operation in ('INSERT','UPDATE','DELETE'):
    c.execute(f'CREATE TRIGGER IF NOT EXISTS rev_{table}_{operation.lower()} AFTER {operation} ON {table} BEGIN UPDATE catalog_revision SET rev=rev+1 WHERE id=1; END')

  c.execute("CREATE TABLE IF NOT EXISTS telegram_outbox(id INTEGER PRIMARY KEY, message TEXT NOT NULL, deposit_id INTEGER, attempts INTEGER DEFAULT 0, next_try INTEGER NOT NULL, sent INTEGER, error TEXT)")
  cols={r['name'] for r in c.execute('PRAGMA table_info(users)')}
  if 'google_sub' not in cols:c.execute('ALTER TABLE users ADD COLUMN google_sub TEXT')
  if 'contact_consent' not in cols:c.execute('ALTER TABLE users ADD COLUMN contact_consent INTEGER DEFAULT 0')
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub ON users(google_sub)')
  c.execute('CREATE TABLE IF NOT EXISTS oauth_states(state TEXT PRIMARY KEY, verifier TEXT, expires INTEGER, link_session TEXT)')
  c.execute('CREATE TABLE IF NOT EXISTS admin_audit(id INTEGER PRIMARY KEY, actor INTEGER, action TEXT, detail TEXT, created INTEGER)')
  email=os.environ.get('NOTIVA_ADMIN_EMAIL','').lower().strip(); pw=os.environ.get('NOTIVA_ADMIN_PASSWORD','')
  if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
   if not email or len(pw)<12:raise RuntimeError('Set NOTIVA_ADMIN_EMAIL and NOTIVA_ADMIN_PASSWORD (12+ characters) before first start.')
   c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,'admin',?)",('Administrator',email,password(pw),now()))
def decimalval(x,lo=0,hi=1000000):
 try:v=D(str(x)); assert v.is_finite() and D(str(lo))<=v<=D(str(hi)); return v
 except:raise Problem('Invalid numeric value')
def cents(x):return int((decimalval(x,0,10000000)*100).quantize(D(1),rounding=ROUND_HALF_UP))
def sale(s,conf):
 return D(s['override']) if s['override'] is not None else (D(s['rate'])*D(conf['fx'])*(1+D(conf['markup_percent'])/100)+D(conf['markup_fixed'])).quantize(D('.01'),rounding=ROUND_CEILING)
def catalog(c,admin=False):
 conf=settings(c,('fx','markup_percent','markup_fixed')); out=[]
 for s in c.execute('SELECT * FROM services'):
  if not admin and (not s['active'] or not s['available'] or s['type'].lower()!='default'):continue
  price=sale(s,conf); item=dict(id=s['id'],name=s['alias'] or s['name'],platform=s['platform'],detail=s['category'],rate=float(price),min=s['min'],max=s['max'])
  if admin:item.update(dict(s));item['selling_rate']=float(price)
  out.append(item)
 return sorted(out,key=lambda x:(x.get('selling_rate',x['rate']),x['name']))
def platform(s):
 s=s.lower()
 for term,p in [('instagram','Instagram'),('telegram','Telegram'),('facebook','Facebook'),('twitter','Twitter / X'),('youtube','YouTube'),('whatsapp','WhatsApp'),('tiktok','TikTok'),('threads','Threads')]:
  if term in s:return p
 if re.search(r'\bx\b',s):return 'Twitter / X'
 return 'Other'
def provider(conf,action,**args):
 url=urllib.parse.urlsplit(conf['provider_url']); key=conf['provider_key']
 if url.scheme!='https' or not url.hostname or url.username or url.password or url.fragment or not key:raise Problem('Configure a public HTTPS provider URL and API key',503)
 if url.port not in (None,443):raise Problem('Provider must use HTTPS port 443')
 addresses=socket.getaddrinfo(url.hostname,443,type=socket.SOCK_STREAM); ips=[x[4][0] for x in addresses]
 if not ips or any(not ipaddress.ip_address(i).is_global for i in ips):raise Problem('Private provider addresses are not allowed')
 # Pin validated IP; verify TLS against the original hostname. No redirects.
 class Pinned(http.client.HTTPSConnection):
  def connect(self):self.sock=ssl.create_default_context().wrap_socket(socket.create_connection((ips[0],443),timeout=15),server_hostname=url.hostname)
 conn=Pinned(url.hostname,443,timeout=15)
 try:
  data=urllib.parse.urlencode({'key':key,'action':action,**args});conn.request('POST',(url.path or '/')+('?' + url.query if url.query else ''),data,{'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'});resp=conn.getresponse();raw=resp.read(8_000_001)
  if resp.status!=200 or len(raw)>8_000_000:raise RuntimeError('Provider HTTP error')
  return json.loads(raw)
 finally:conn.close()
def credit(c,uid,amount,reason):
 r=c.execute('UPDATE users SET balance=balance+? WHERE id=? AND balance+?>=0',(amount,uid,amount))
 if r.rowcount!=1:raise Problem('Insufficient wallet balance',409)
 c.execute('INSERT INTO ledger(uid,amount,reason,created) VALUES(?,?,?,?)',(uid,amount,reason,now()))
def payment_proof(value):
 if not value:return None,None
 m=re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)',str(value))
 if not m or len(m[2])>1900000:raise Problem('Screenshot must be PNG, JPEG or WebP, under 1.4 MB')
 try:raw=base64.b64decode(m[2],validate=True)
 except Exception:raise Problem('Invalid screenshot')
 kind=m[1];valid=(kind=='png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or (kind=='jpeg' and raw.startswith(b'\xff\xd8\xff')) or (kind=='webp' and raw[:4]==b'RIFF' and raw[8:12]==b'WEBP')
 if not valid or len(raw)>1400000:raise Problem('Invalid screenshot or file too large')
 return 'data:image/'+kind+';base64,'+base64.b64encode(raw).decode(),hashlib.sha256(raw).hexdigest()
def enqueue(c,message,deposit_id=None):
 conf=settings(c)
 if conf['telegram_token'] and conf['telegram_chat_id']:
  c.execute('INSERT INTO telegram_outbox(message,deposit_id,next_try) VALUES(?,?,?)',(message[:1000],deposit_id,now()))
def telegram_send(conf,message,proof=None):
 token=conf['telegram_token'];chat=conf['telegram_chat_id']
 if not token or not chat:raise Problem('Configure bot token and chat ID first')
 conn=http.client.HTTPSConnection('api.telegram.org',timeout=12)
 try:
  if proof:
   kind,data=proof.split(';base64,');ext=kind.split('/')[1];boundary='notiva'+secrets.token_hex(16)
   parts=[]
   for k,v in [('chat_id',chat),('caption',message)]:parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
   parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="payment.{ext}"\r\nContent-Type: image/{ext}\r\n\r\n'.encode()+base64.b64decode(data)+f'\r\n--{boundary}--\r\n'.encode())
   body=b''.join(parts);method='sendDocument';ctype='multipart/form-data; boundary='+boundary
  else:
   body=urllib.parse.urlencode({'chat_id':chat,'text':message,'disable_web_page_preview':'true'}).encode();method='sendMessage';ctype='application/x-www-form-urlencoded'
  conn.request('POST','/bot'+token+'/'+method,body,{'Content-Type':ctype});r=conn.getresponse();result=json.loads(r.read(65536))
  if r.status!=200 or not result.get('ok'):raise RuntimeError('Telegram rejected request (HTTP '+str(r.status)+')')
 finally:conn.close()
def deliver_one():
 with db() as c:
  conf=settings(c)
  if not conf['telegram_token'] or not conf['telegram_chat_id']:return False
  row=c.execute('SELECT * FROM telegram_outbox WHERE sent IS NULL AND next_try<=? AND attempts<12 ORDER BY id LIMIT 1',(now(),)).fetchone()
  if not row:return False
  proof=None
  if row['deposit_id']:
   d=c.execute('SELECT proof FROM deposits WHERE id=?',(row['deposit_id'],)).fetchone();proof=d['proof'] if d else None
 try:telegram_send(conf,row['message'],proof)
 except Exception:
  with db(True) as c:c.execute('UPDATE telegram_outbox SET attempts=attempts+1,next_try=?,error=? WHERE id=?',(now()+min(3600,15*2**row['attempts']),'Delivery failed; check bot settings',row['id']))
 else:
  with db(True) as c:c.execute('UPDATE telegram_outbox SET sent=?,error=NULL WHERE id=?',(now(),row['id']))
 return True
def telegram_worker():
 while True:
  try:time.sleep(1 if deliver_one() else 3)
  except Exception:time.sleep(5)
def google_config(conf):
 return all(conf.get(k) for k in ('google_client_id','google_client_secret','google_redirect_uri'))
def google_identity(conf,code,verifier):
 # Fixed Google endpoints; never accept tokens or identities from the browser.
 body=urllib.parse.urlencode({'code':code,'client_id':conf['google_client_id'],'client_secret':conf['google_client_secret'],'redirect_uri':conf['google_redirect_uri'],'grant_type':'authorization_code','code_verifier':verifier}).encode()
 with urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token',data=body,headers={'Content-Type':'application/x-www-form-urlencoded'}),timeout=15) as r: tokens=json.loads(r.read(65536))
 with urllib.request.urlopen(urllib.request.Request('https://openidconnect.googleapis.com/v1/userinfo',headers={'Authorization':'Bearer '+tokens['access_token']}),timeout=15) as r: user=json.loads(r.read(65536))
 if user.get('email_verified') is not True or not user.get('sub') or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',str(user.get('email',''))):raise Problem('Google account email is not verified',403)
 return user
def login_alert(c,u,kind):
 conf=settings(c);msg=f'🔐 NOTIVA • {kind}\nUser #{u["id"]}'
 if conf['contact_alerts'] and u['contact_consent']:
  msg+=f'\nEmail: {u["email"]}\nPhone: {u["phone"] or "Not provided"}'
 enqueue(c,msg)
def google_account(c,identity,link_session):
 sub=str(identity['sub']);email=str(identity['email']).strip().lower();name=str(identity.get('name') or email.split('@')[0])[:80]
 if len(sub)>255 or len(email)>254:raise Problem('Invalid Google identity')
 linked=c.execute('SELECT * FROM users WHERE google_sub=?',(sub,)).fetchone()
 if link_session:
  u=c.execute('SELECT u.* FROM users u JOIN sessions s ON s.uid=u.id WHERE s.hash=? AND s.expires>?',(link_session,now())).fetchone()
  if not u or u['role']!='user' or u['email']!=email or (linked and linked['id']!=u['id']) or (u['google_sub'] and u['google_sub']!=sub):raise Problem('Use the matching email and sign in again before linking Google',403)
  c.execute('UPDATE users SET google_sub=? WHERE id=?',(sub,u['id']));uid=u['id'];kind='Google linked'
 elif linked:
  if linked['role']!='user':raise Problem('Admin must use password login',403)
  uid=linked['id'];kind='Google sign-in'
 else:
  if c.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():raise Problem('Existing email: sign in with password and link Google in Profile',409)
  uid=c.execute('INSERT INTO users(name,email,password,created,google_sub) VALUES(?,?,?,?,?)',(name,email,password(secrets.token_urlsafe(48)),now(),sub)).lastrowid;kind='New Google account'
 u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();login_alert(c,u,kind);return u

LIMITS={};LOCK=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args):
  if '/auth/google/callback' not in self.path:super().log_message(fmt,*args)
 def redirect(self,url,cookies=()):
  self.send_response(303);self.send_header('Location',url);self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer')
  for cookie in cookies:self.send_header('Set-Cookie',cookie)
  self.send_header('Content-Length','0');self.end_headers()
 def oauth_cookie(self,value,age):return f'notiva_oauth={value}; Path=/auth/google/callback; HttpOnly; SameSite=Lax; Max-Age={age}'+('; Secure' if os.environ.get('NOTIVA_SECURE_COOKIE','1')=='1' else '')
 def google_callback(self):
  try:
   q=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query);state=q.get('state',[''])[0];code=q.get('code',[''])[0]
   match=re.search(r'(?:^|;\s*)notiva_oauth=([a-f0-9]{64})(?:;|$)',self.headers.get('Cookie',''))
   if not match or not hmac.compare_digest(match[1],state) or not code:raise Problem('Google sign-in cancelled or expired')
   with db(True) as c:
    flow=c.execute('SELECT * FROM oauth_states WHERE state=? AND expires>?',(tokenhash(state),now())).fetchone();c.execute('DELETE FROM oauth_states WHERE state=?',(tokenhash(state),));conf=settings(c)
   if not flow or not google_config(conf):raise Problem('Google sign-in expired')
   identity=google_identity(conf,code,flow['verifier'])
   with db(True) as c:
    u=google_account(c,identity,flow['link_session']);t=secrets.token_hex(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now()+604800))
   self.redirect('/?auth=google-ok',(self.cookie(t,604800),self.oauth_cookie('',0)))
  except Problem as e:self.redirect('/?auth='+urllib.parse.quote(str(e)),(self.oauth_cookie('',0),))
  except Exception:self.redirect('/?auth=Google%20sign-in%20failed',(self.oauth_cookie('',0),))
 def reply(self,data,status=200,cookie=None):
  raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(raw)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(raw)
 def session(self,c,required=True,admin=False):
  m=re.search(r'(?:^|;\s*)notiva_session=([a-f0-9]{64})(?:;|$)',self.headers.get('Cookie',''));u=c.execute('SELECT u.* FROM sessions s JOIN users u ON u.id=s.uid WHERE s.hash=? AND expires>?',(tokenhash(m[1]),now())).fetchone() if m else None
  if required and not u:raise Problem('Sign in first',401)
  if admin and (not u or u['role']!='admin'):raise Problem('Admin access required',403)
  return u
 def publicuser(self,u):return {k:u[k] for k in ('id','name','email','phone','role','balance','contact_consent')} | {'google_linked':bool(u['google_sub'])} if u else None
 def cookie(self,t,age):return f'notiva_session={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}'+('; Secure' if os.environ.get('NOTIVA_SECURE_COOKIE','1')=='1' else '')
 def body(self):
  if self.headers.get('X-Notiva-Request')!='1' or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise Problem('Invalid request',403)
  n=int(self.headers.get('Content-Length','0'))
  if n<0 or n>3_000_000:raise Problem('Request too large',413)
  a=json.loads(self.rfile.read(n) or b'{}');
  if not isinstance(a,dict):raise Problem('Invalid JSON')
  return a
 def run(self,method):
  path=urllib.parse.urlsplit(self.path).path
  try:
   if method=='GET' and path=='/auth/google/callback':self.google_callback();return
   if method=='GET' and path in ('/','/index.html','/admin','/admin.html'):
    f=ROOT/'public'/('admin.html' if 'admin' in path else 'index.html');raw=f.read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-cache');self.send_header('X-Frame-Options','DENY');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw);return
   if not path.startswith('/api/'):raise Problem('Not found',404)
   a=self.body() if method=='POST' else {}; result=self.route(method,path[5:],a)
   if result is not None:self.reply(result)
  except Problem as e:self.reply({'error':str(e)},e.status)
  except (ValueError,KeyError,TypeError,decimal.InvalidOperation):self.reply({'error':'Invalid input'},400)
  except Exception as e:print('Internal error:',type(e).__name__,flush=True);self.reply({'error':'Request failed. Check server logs or contact support.'},500)
 def do_GET(self):self.run('GET')
 def do_POST(self):self.run('POST')
 def route(self,m,p,a):
  if m=='POST' and p=='google-start':
   with LOCK:
    k='google:'+self.client_address[0];recent=[t for t in LIMITS.get(k,[]) if t>now()-60];LIMITS[k]=recent+[now()]
    if len(recent)>=20:raise Problem('Too many Google sign-in attempts; try later',429)
   with db(True) as c:
    conf=settings(c)
    if not google_config(conf):raise Problem('Google sign-in has not been configured',503)
    link=None
    if a.get('link') is True:
     u=self.session(c)
     if u['role']!='user':raise Problem('Admin uses password login',403)
     match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''));link=tokenhash(match[1])
    state=secrets.token_hex(32);verifier=secrets.token_urlsafe(48);challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    c.execute('DELETE FROM oauth_states WHERE expires<=?',(now(),));c.execute('INSERT INTO oauth_states VALUES(?,?,?,?)',(tokenhash(state),verifier,now()+600,link))
   url='https://accounts.google.com/o/oauth2/v2/auth?'+urllib.parse.urlencode({'client_id':conf['google_client_id'],'redirect_uri':conf['google_redirect_uri'],'response_type':'code','scope':'openid email profile','state':state,'code_challenge':challenge,'code_challenge_method':'S256','prompt':'select_account'})
   self.reply({'url':url},cookie=self.oauth_cookie(state,600));return
  if m=='POST' and p in ('register','login'):
   with LOCK:
    k=self.client_address[0]; recent=[t for t in LIMITS.get(k,[]) if t>now()-60];LIMITS[k]=recent+[now()]
    if len(recent)>=12:raise Problem('Too many attempts; try again later',429)
   email=str(a.get('email','')).strip().lower();pw=str(a.get('password',''));name=str(a.get('name','')).strip()[:80]
   if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254 or not 1<=len(pw)<=256:raise Problem('Invalid email or password')
   with db(True) as c:
    u=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if p=='register':
     if len(pw)<10 or not name:raise Problem('Name and password of at least 10 characters required')
     phone=str(a.get('phone','')).strip()
     if phone and not re.fullmatch(r'\+?[0-9]{10,15}',phone):raise Problem('Enter a valid phone number with country code if needed')
     if u:raise Problem('Email already registered',409)
     uid=c.execute('INSERT INTO users(name,email,password,created,phone,contact_consent) VALUES(?,?,?,?,?,?)',(name,email,password(pw),now(),phone,int(a.get("contact_consent") is True))).lastrowid;u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
     login_alert(c,u,'New registration')
    elif not u or not check_password(pw,u['password']):raise Problem('Incorrect email or password',401)
    if p=='login' and u['role']=='user':login_alert(c,u,'Password sign-in')
    t=secrets.token_hex(32);c.execute('DELETE FROM sessions WHERE expires<=?',(now(),));c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now()+604800));user=self.publicuser(u)
   self.reply({'user':user},cookie=self.cookie(t,604800));return
  if m=='GET' and p=='public':
   with db() as c:
    c.execute('BEGIN');conf=settings(c,('phone','email','notices','banner','brand','subtitle','upi_id','google_client_id','google_client_secret','google_redirect_uri','contact_alerts'));u=self.session(c,False);rev=c.execute('SELECT rev FROM catalog_revision WHERE id=1').fetchone()[0]
    requested=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('rev',[''])[0]
    result={'config':{**{k:conf[k] for k in ('phone','email','notices','banner','brand','subtitle')},'upi_ready':bool(conf['upi_id']),'google_ready':google_config(conf),'contact_alerts':bool(conf['contact_alerts'])},'catalog_revision':rev,'user':self.publicuser(u),'read':[r[0] for r in c.execute('SELECT notice_id FROM notice_reads WHERE uid=?',(u['id'],))] if u else [],'server_time':now(),'payment_events':[]}
    if requested!=str(rev):result['services']=catalog(c)
    if u:result['payment_events']=[dict(r) for r in c.execute("SELECT id,amount,status,created FROM deposits WHERE uid=? AND (status='Pending' OR (status='Approved' AND celebrated=0)) ORDER BY id DESC LIMIT 30",(u['id'],))]
    return result
  if m=='POST' and p=='logout':
   with db(True) as c:
    match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''))
    if match:c.execute('DELETE FROM sessions WHERE hash=?',(tokenhash(match[1]),))
   self.reply({'ok':True},cookie=self.cookie('',0));return
  if p.startswith('admin/'):
   with db() as c:self.session(c,admin=True)
   return self.admin(m,p[6:],a)
  with db(m=='POST') as c:
   u=self.session(c);uid=u['id']
   if m=='GET' and p=='account':return {'user':self.publicuser(u),'orders':[dict(r) for r in c.execute('SELECT * FROM orders WHERE uid=? ORDER BY id DESC LIMIT 200',(uid,))],'deposits':[dict(r) for r in c.execute('SELECT id,uid,amount,utr,status,created FROM deposits WHERE uid=? ORDER BY id DESC LIMIT 200',(uid,))]}
   if m=='POST' and p=='payment-seen':
    c.execute("UPDATE deposits SET celebrated=1 WHERE uid=? AND id=? AND status='Approved'",(uid,int(a['id'])))
    return {'ok':True}
   if m=='POST' and p=='notice-read':
    ids=a.get('ids',[]); valid={n['id'] for n in settings(c)['notices']}
    if not isinstance(ids,list) or len(ids)>100:raise Problem('Invalid notices')
    c.executemany('INSERT OR IGNORE INTO notice_reads VALUES(?,?)',[(uid,i) for i in ids if isinstance(i,str) and i in valid]);return {'ok':True}
   if m=='POST' and p=='payment-qr':
    amount=cents(a['amount']);conf=settings(c)
    if not 1000<=amount<=10000000:raise Problem('Enter ₹10 to ₹100,000')
    if not conf['upi_id']:raise Problem('UPI payment is not configured',503)
    uri='upi://pay?'+urllib.parse.urlencode({'pa':conf['upi_id'],'pn':conf['upi_name'],'am':f'{D(amount)/100:.2f}','cu':'INR','tn':'NOTIVA wallet top-up'},quote_via=urllib.parse.quote)
    img=qrcode.make(uri);buf=io.BytesIO();img.save(buf,format='PNG');return {'qr':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),'uri':uri,'amount':amount,'payee':conf['upi_id']}
   if m=='POST' and p=='profile':
    name=str(a['name']).strip()[:80]
    if not name:raise Problem('Name required')
    phone=str(a.get('phone',u['phone'] or '')).strip()
    if phone and not re.fullmatch(r'\+?[0-9]{10,15}',phone):raise Problem('Invalid phone number')
    consent=int(a.get('contact_consent') is True) if 'contact_consent' in a else u['contact_consent']
    c.execute('UPDATE users SET name=?,phone=?,contact_consent=? WHERE id=?',(name,phone,consent,uid))
    if consent and (phone!=u['phone'] or not u['contact_consent']):login_alert(c,c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone(),'Contact preferences updated')
    return {'ok':True}
   if m=='POST' and p=='deposit':
    amount=cents(a['amount']);utr=str(a.get('utr') or '').strip().upper() or None;proof,proof_hash=payment_proof(a.get('proof'))
    if not 1000<=amount<=10000000 or (utr and not re.fullmatch(r'[A-Z0-9-]{6,50}',utr)) or not (utr or proof):raise Problem('Enter amount (₹10 to ₹100,000) and a valid UTR or screenshot')
    if not settings(c)['upi_id']:raise Problem('UPI payment is not configured')
    if c.execute("SELECT COUNT(*) FROM deposits WHERE uid=? AND status='Pending'",(uid,)).fetchone()[0]>=10:raise Problem('Too many pending deposits',429)
    created=now()
    try:did=c.execute("INSERT INTO deposits(uid,amount,utr,status,created,proof,proof_hash) VALUES(?,?,?,'Pending',?,?,?)",(uid,amount,utr,created,proof,proof_hash)).lastrowid
    except sqlite3.IntegrityError:raise Problem('Transaction reference or identical screenshot already submitted',409)
    enqueue(c,f'💳 NOTIVA • Payment request #{did}\nUser #{uid}\nAmount: ₹{amount/100:.2f}\nUTR: {utr or "Not provided"}\nStatus: Pending — verify bank credit before approving.',did)
    return {'ok':True,'id':did,'created':created,'review_by':created+600,'server_time':now()}
   if m=='POST' and p=='order':
    req=str(a['request_id']);
    if not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',req):raise Problem('Invalid request ID')
    existing=c.execute('SELECT id,status FROM orders WHERE uid=? AND request_id=?',(uid,req)).fetchone()
    if existing:return dict(existing)
    s=c.execute('SELECT * FROM services WHERE id=? AND active=1 AND available=1',(str(a['service']),)).fetchone();conf=settings(c)
    if not s or s['type'].lower()!='default':raise Problem('Service unavailable')
    qty=a['qty'];link=str(a['link']).strip();parsed=urllib.parse.urlsplit(link)
    if type(qty)!=int or not s['min']<=qty<=s['max'] or len(link)>1000 or parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username:raise Problem('Invalid link or quantity')
    total=int((sale(s,conf)*qty/10).quantize(D(1),rounding=ROUND_CEILING));
    if total<=0:raise Problem('Invalid service price')
    if total!=a.get('quoted_cents'):raise Problem('Price changed; refresh services and retry',409)
    if not conf['provider_url'] or not conf['provider_key']:raise Problem('Provider not configured',503)
    oid=c.execute("INSERT INTO orders(uid,service,name,link,qty,total,status,created,request_id) VALUES(?,?,?,?,?,?,'Submitting',?,?)",(uid,s['id'],s['alias'] or s['name'],link,qty,total,now(),req)).lastrowid;credit(c,uid,-total,f'Order #{oid}')
    enqueue(c,f'🛒 NOTIVA • New order #{oid}\nUser #{uid}\nService: {s["alias"] or s["name"]}\nQuantity: {qty}\nTotal: ₹{total/100:.2f}\nStatus: Submitting — check admin dashboard')
   elif m=='POST' and p=='status':
    order=c.execute('SELECT * FROM orders WHERE id=? AND uid=?',(a['id'],uid)).fetchone()
    if not order or not order['remote']:raise Problem('No provider order to refresh')
    conf=settings(c)
   else:raise Problem('Not found',404)
  if p=='order':
   try:
    resp=provider(conf,'add',service=s['id'],link=link,quantity=qty)
    if not isinstance(resp,dict):raise RuntimeError()
    with db(True) as c:
     if c.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()['status']!='Submitting':raise RuntimeError('Order already resolved')
     if resp.get('order'):c.execute("UPDATE orders SET status='Submitted',remote=? WHERE id=?",(str(resp['order']),oid));status='Submitted'
     elif resp.get('error'):c.execute("UPDATE orders SET status='Rejected' WHERE id=?",(oid,));credit(c,uid,total,f'Rejected order #{oid}');status='Rejected'
     else:raise RuntimeError()
   except Exception:
    with db(True) as c:c.execute("UPDATE orders SET status='Needs review' WHERE id=? AND status='Submitting'",(oid,))
    status='Needs review'
   return {'id':oid,'status':status}
  if p=='status':
   resp=provider(conf,'status',order=order['remote']);status=str(resp.get('status',''))[:80] if isinstance(resp,dict) else ''
   if not status:raise Problem('Provider status unavailable',502)
   with db(True) as c:c.execute('UPDATE orders SET status=? WHERE id=?',(status,order['id']))
   return {'status':status}
 def admin(self,m,p,a):
  if m=='GET' and p=='dashboard':
   with db() as c:
    conf=settings(c);conf['provider_key']='' ;conf['key_configured']=bool(settings(c)['provider_key']);conf['telegram_configured']=bool(conf['telegram_token'] and conf['telegram_chat_id']);conf['telegram_token']='';conf['google_configured']=google_config(conf);conf['google_client_secret']='';return {'config':conf,'services':catalog(c,True),'users':[dict(r) for r in c.execute('SELECT id,name,email,phone,role,balance,created FROM users ORDER BY id DESC')],'orders':[dict(r) for r in c.execute('SELECT o.*,u.email FROM orders o JOIN users u ON u.id=o.uid ORDER BY o.id DESC LIMIT 500')],'deposits':[dict(r) for r in c.execute('SELECT d.id,d.uid,d.amount,d.utr,d.status,d.created,(d.proof IS NOT NULL) AS has_proof,u.email FROM deposits d JOIN users u ON u.id=d.uid ORDER BY d.id DESC LIMIT 500')]}
  if m=='GET' and p.startswith('proof/'):
   with db() as c:
    d=c.execute('SELECT proof FROM deposits WHERE id=?',(int(p.split('/')[1]),)).fetchone()
    if not d or not d['proof']:raise Problem('Screenshot not found',404)
    return {'proof':d['proof']}
  if m=='GET' and p=='telegram-status':
   with db() as c:return {'pending':c.execute('SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NULL AND attempts<12').fetchone()[0],'failed':c.execute('SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NULL AND attempts>=12').fetchone()[0],'sent':c.execute('SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NOT NULL').fetchone()[0]}
  if m=='POST' and p=='provider-balance':
   with db() as c:conf=settings(c)
   r=provider(conf,'balance')
   if not isinstance(r,dict) or 'balance' not in r:raise Problem('Provider balance unavailable',502)
   return {'balance':str(r['balance'])[:80],'currency':str(r.get('currency',''))[:20]}
  if m=='GET' and p=='audit':
   with db() as c:return {'rows':[dict(r) for r in c.execute('SELECT * FROM admin_audit ORDER BY id DESC LIMIT 200')]}
  if m=='POST' and p=='telegram-test':
   with db() as c:conf=settings(c)
   try:telegram_send(conf,'✅ NOTIVA • Telegram alerts connected.')
   except Exception:raise Problem('Telegram test failed. Check token, chat ID and bot permissions.',502)
   return {'ok':True}
  if m=='POST' and p=='telegram-retry':
   with db(True) as c:c.execute('UPDATE telegram_outbox SET attempts=0,next_try=?,error=NULL WHERE sent IS NULL',(now(),))
   return {'ok':True}
  if m=='POST' and p=='sync':
   with db() as c:conf=settings(c)
   items=provider(conf,'services')
   if not isinstance(items,list) or not items:raise Problem('Provider returned no service list',502)
   parsed=[]
   for s in items:
    try:
     sid=str(s['service']);name=str(s['name'])[:300];cat=str(s.get('category',''))[:200];rate=str(decimalval(s['rate'],'.000001',10000000));mi=int(s['min']);ma=int(s['max']);typ=str(s.get('type','Default'))[:100]
     if not sid or len(sid)>100 or not 1<=mi<=ma<=100000000:continue
     parsed.append((sid,name,cat,platform(cat+' '+name),rate,mi,ma,typ))
    except (Problem,ValueError,KeyError,TypeError):continue
   if not parsed:raise Problem('No compatible services found',502)
   with db(True) as c:
    c.execute('UPDATE services SET available=0')
    c.executemany('INSERT INTO services(id,name,category,platform,rate,min,max,type) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,category=excluded.category,platform=excluded.platform,rate=excluded.rate,min=excluded.min,max=excluded.max,type=excluded.type,available=1',parsed)
   return {'count':len(parsed)}
  if m!='POST':raise Problem('Not found',404)
  with db(True) as c:
   if p=='settings':
    old=settings(c)
    if 'contact_alerts' in a:put(c,'contact_alerts',a['contact_alerts'] is True)
    for k in ('google_client_id','google_client_secret','google_redirect_uri'):
     if k not in a:continue
     val=str(a[k]).strip()
     if len(val)>1000:raise Problem('Google setting too long')
     if k=='google_client_secret' and not val:continue
     if k=='google_redirect_uri' and val:
      u=urllib.parse.urlsplit(val)
      if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path!='/auth/google/callback':raise Problem('Use your HTTPS site URL followed by /auth/google/callback')
     put(c,k,val)
    if a.get('telegram_clear') is True:put(c,'telegram_token','');put(c,'telegram_chat_id','')
    else:
     token=str(a.get('telegram_token','')).strip();chat=str(a.get('telegram_chat_id',old['telegram_chat_id'])).strip()
     if token and not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',token):raise Problem('Invalid Telegram bot token format')
     if chat and not re.fullmatch(r'-?[0-9]{1,20}',chat):raise Problem('Use a numeric Telegram chat ID')
     if token:put(c,'telegram_token',token)
     put(c,'telegram_chat_id',chat)
    if 'upi_id' in a:
     val=str(a['upi_id']).strip()
     if val and not re.fullmatch(r'[A-Za-z0-9._-]{2,100}@[A-Za-z0-9.-]{2,64}',val):raise Problem('Enter a valid UPI ID, e.g. name@bank')
     put(c,'upi_id',val)
    if 'upi_name' in a:
     val=str(a['upi_name']).strip()
     if not 1<=len(val)<=80:raise Problem('Enter a UPI payee name')
     put(c,'upi_name',val)
    for k in ('phone','email','banner','brand','subtitle','provider_url','provider_key'):
     if k not in a:continue
     val=str(a[k]).strip()
     if k=='provider_key' and not val:continue
     if len(val)>1000:raise Problem('Setting too long')
     if k=='provider_url' and val:
      u=urllib.parse.urlsplit(val)
      if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443):raise Problem('Use a public HTTPS API URL')
      if old[k]!=val and c.execute('SELECT 1 FROM orders WHERE remote IS NOT NULL OR status IN (\'Submitting\',\'Needs review\') LIMIT 1').fetchone():raise Problem('Cannot switch provider URL while existing provider orders are stored')
     if k=='provider_url' and old[k]!=val:c.execute('UPDATE services SET available=0')
     put(c,k,val)
    for k,lo,hi in [('fx','.000001',100000),('markup_percent',0,10000),('markup_fixed',0,1000000)]:
     if k in a:put(c,k,str(decimalval(a[k],lo,hi)))
    if 'qr' in a:
     qr=str(a['qr']);
     if qr and not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',qr):raise Problem('Upload a PNG, JPEG or WebP QR image')
     if len(qr)>2000000:raise Problem('QR image too large')
     put(c,'qr',qr)
   elif p=='bulk-service':
    ids=a.get('ids',[])
    if not isinstance(ids,list) or not 1<=len(ids)<=1000 or any(not isinstance(i,str) for i in ids):raise Problem('Select up to 1,000 services')
    c.executemany('UPDATE services SET active=? WHERE id=?',[(int(a.get('active') is True),i) for i in ids])
   elif p=='notice':
    conf=settings(c);title=str(a['title']).strip()[:120];msg=str(a['message']).strip()[:2000]
    if not title or not msg:raise Problem('Title and message required')
    notices=[{'id':secrets.token_hex(12),'title':title,'message':msg,'date':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}]+conf['notices'];put(c,'notices',notices[:100])
   elif p=='delete-notice':put(c,'notices',[n for n in settings(c)['notices'] if n['id']!=a['id']])
   elif p=='service':
    sid=str(a['id']);override=None if a.get('override','')=='' else str(decimalval(a['override'],'.01',100000000));alias=str(a.get('alias','')).strip()[:300];r=c.execute('UPDATE services SET active=?,override=?,alias=? WHERE id=?',(1 if a.get('active') is True else 0,override,alias,sid))
    if not r.rowcount:raise Problem('Service not found',404)
   elif p=='deposit':
    dep=c.execute('SELECT * FROM deposits WHERE id=?',(a['id'],)).fetchone();decision=a['decision']
    if not dep or dep['status']!='Pending' or decision not in ('Approved','Rejected'):raise Problem('Deposit already handled or invalid',409)
    c.execute('UPDATE deposits SET status=? WHERE id=?',(decision,dep['id']))
    if decision=='Approved':credit(c,dep['uid'],dep['amount'],f'Deposit #{dep["id"]}')
   elif p=='review':
    order=c.execute('SELECT * FROM orders WHERE id=?',(a['id'],)).fetchone();decision=a['decision']
    if not order or order['status'] not in ('Needs review','Submitting') or (order['status']=='Submitting' and now()-order['created']<600) or decision not in ('Refunded','Submitted'):raise Problem('Only unresolved orders can be reviewed (submitting orders must be at least 10 minutes old)',409)
    if decision=='Refunded':credit(c,order['uid'],order['total'],f'Manual refund #{order["id"]}');c.execute('UPDATE orders SET status=? WHERE id=?',(decision,order['id']))
    else:
     remote=str(a.get('remote','')).strip()[:100]
     if not remote:raise Problem('Provider order ID required')
     c.execute('UPDATE orders SET status=?,remote=? WHERE id=?',(decision,remote,order['id']))
   else:raise Problem('Not found',404)
   actor=self.session(c,admin=True);c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor['id'],p,str(a.get('id',''))[:100],now()))
   return {'ok':True}
if __name__=='__main__':
 init();threading.Thread(target=telegram_worker,daemon=True).start();port=int(os.environ.get('PORT','8080'));print(f'NOTIVA listening on {port}',flush=True);ThreadingHTTPServer((os.environ.get('HOST','0.0.0.0'),port),Handler).serve_forever()
