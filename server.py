import io, qrcode, urllib.request, html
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
 c=sqlite3.connect(pathlib.Path(DB).resolve().as_uri()+'?mode=rw',uri=True,timeout=20); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
 try:
  if write:c.execute('BEGIN IMMEDIATE')
  yield c
  c.commit()
 except: c.rollback(); raise
 finally:c.close()
DEFAULT={'upi_id':'','upi_name':'NOTIVA','phone':'','email':'','qr':'','provider_url':'','provider_key':'','fx':'1','markup_percent':'20','markup_fixed':'0','banner':'Order right now 🍃','brand':'NOTIVA','subtitle':'VIP Growth Infrastructure','notices':[],'telegram_token':'','telegram_chat_id':'','google_client_id':'','google_client_secret':'','google_redirect_uri':'','contact_alerts':False,'telegram_mini_enabled':False,'telegram_controls':False,'telegram_app_url':'https://notiva.online','visitor_summary':False,'visitor_alerts':False}
DEFAULT.update(telegram_admin_token='', stars_enabled=False, stars_pack='100', stars_credit='100', payment_presets='5,10,50,100', payment_note='', support_telegram='', support_instagram='', custom_categories=[], ig_case_prices={'recovery':0,'deactivation':0,'management':0})
def admin_bot(conf):
 return {**conf,'telegram_token':conf['telegram_admin_token'],'telegram_mini_enabled':False,'bot_role':'admin'}
def customer_bot(conf):
 return {**conf,'telegram_controls':False,'bot_role':'customer'}
PREMIUM_BRANDS={'chatgpt':'ChatGPT','youtube':'YouTube','spotify':'Spotify','canva':'Canva','adobe':'Adobe'}
DEFAULT['ig_case_details']={'recovery':{'name':'Instagram Unban / Recovery Assistance','description':'Official appeal and recovery guidance for your own account'},'deactivation':{'name':'Instagram Ban / Own-account Deactivation Assistance','description':'Help deactivate or close your own account safely'},'management':{'name':'Instagram Page Management','description':'Profile optimization and content management for your own page'}}
AGE_KINDS=tuple('age'+str(y) for y in range(2023,2018,-1))
IG_KINDS=('recovery','deactivation','management')+AGE_KINDS
for k in AGE_KINDS:
 DEFAULT['ig_case_prices'][k]=0
 DEFAULT['ig_case_details'][k]={'name':'Instagram '+k[3:]+' account assistance','description':'Help with your own existing Instagram account created in '+k[3:]+'. No account transfers or sales.'}
BENEFITS={
 'chatgpt':'Turn notes into polished drafts, explore spreadsheets and get help with code. Paid plans can include higher usage limits and more access to advanced tools.',
 'youtube':'Watch videos without ad breaks, keep audio playing while using other apps and download videos for offline viewing. YouTube Premium also includes YouTube Music Premium.',
 'spotify':'Listen to music without ad breaks, choose your next track and download playlists for offline listening.',
 'canva':'Design posts and thumbnails with premium templates, remove backgrounds and resize designs for different platforms. Keep your colours and fonts together in Brand Kit.',
 'adobe':'Edit photos, create graphics or cut videos with the Adobe apps included in your plan. Check which apps and storage allowance are included before ordering.'
}
DEFAULT['premium_offers']={k:{'name':v+' Premium','description':BENEFITS[k],'price':0} for k,v in PREMIUM_BRANDS.items()}
OLD_IG={k:v['description'] for k,v in DEFAULT['ig_case_details'].items()}
IG_COPY={
 'recovery':'We help you contact Instagram Support through the official appeal process, explain the suspension and prepare a request to restore your account. Instagram makes the final decision. Reinstatement is not guaranteed.',
 'deactivation':'Want to take your own account offline? We guide you through temporary deactivation or permanent closure and help you contact Instagram Support if you cannot access the account.',
 'management':'Get a profile review, a clearer bio and a posting plan tailored to your audience. We help you organise highlights and plan content for your page.'
}
for k in AGE_KINDS:
 IG_COPY[k]=f"Created your Instagram account in {k[3:]}? We help you check recovery options, prepare ownership details and secure your profile after you regain access. For your own account only."
for k,v in IG_COPY.items():DEFAULT['ig_case_details'][k]['description']=v

def seed_copy(c):
 offers=settings(c)['premium_offers']
 for brand,base in DEFAULT['premium_offers'].items():
  offer={**base,**offers.get(brand,{})}
  if not str(offer.get('description') or '').strip():offer['description']=base['description']
  offers[brand]=offer
 put(c,'premium_offers',offers)
 details=settings(c)['ig_case_details']
 for k,copy in IG_COPY.items():
  if not details[k].get('description') or details[k]['description']==OLD_IG[k]:details[k]['description']=copy
 put(c,'ig_case_details',details)

def with_benefits(conf):
 return {k:{**o,'benefits':BENEFITS[k]} for k,o in conf['premium_offers'].items() if k in BENEFITS}
def settings(c,keys=None):
 if keys is None:return {**DEFAULT,**{r['key']:json.loads(r['value']) for r in c.execute('SELECT * FROM settings')}}
 keys=tuple(keys);return {**{k:DEFAULT[k] for k in keys},**{r['key']:json.loads(r['value']) for r in c.execute('SELECT * FROM settings WHERE key IN ('+','.join('?' for _ in keys)+')',keys)}}
def put(c,k,v):c.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,json.dumps(v)))
import storage
def video_link59(raw):
 url=str(raw).strip()
 p=urllib.parse.urlsplit(url)
 if len(url)>2048 or re.search(r'[\s\\\x00-\x1f]',url) or p.scheme!='https' or not p.hostname or p.username is not None or p.port not in (None,443):raise Problem('Use a public HTTPS link')
 if p.hostname in ('youtu.be','youtube.com','www.youtube.com','m.youtube.com','music.youtube.com','www.youtube-nocookie.com'):
  parts=p.path.strip('/').split('/')
  ident=parts[0] if p.hostname=='youtu.be' else urllib.parse.parse_qs(p.query).get('v',[''])[0] if p.path=='/watch' else parts[1] if len(parts)==2 and parts[0] in ('embed','shorts','live') else ''
  if re.fullmatch(r'[a-zA-Z0-9_-]{11}',ident):return dict(kind='youtube',src=ident)
 elif p.path.lower().endswith('.mp4'):return dict(kind='video',src=url)
 raise Problem('Choose a YouTube video or a direct .mp4 link')

def publish59(h):
 with db() as c:h.session(c,admin=True)
 raw=None
 if h.headers.get('Content-Type')=='video/mp4':
  size=int(h.headers.get('Content-Length','0'))
  if h.headers.get('X-Notiva-Request')!='1' or not 16<=size<=25*1024*1024:raise Problem('Select an MP4 up to 25 MB')
  raw=h.rfile.read(size)
  if len(raw)!=size or raw[4:8]!=b'ftyp' or b'moov' not in raw or b'mdat' not in raw:raise Problem('Invalid MP4 file')
  video=dict(kind='video',src='/support-video.mp4?v='+secrets.token_hex(8))
 else:
  a=h.body()
  if a.get('remove') is True:video=None
  else:
   video=video_link59(a.get('url',''))
   if a.get('preview') is True:return dict(video=video)
 with db(True) as c:
  u=h.session(c,admin=True)
  c.execute('DELETE FROM video59')
  if raw:c.execute('INSERT INTO video59 VALUES(1,?)',(raw,))
  put(c,'support_video',video)
  c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(u['id'],'support video',video['kind'] if video else 'removed',now()))
 return dict(video=video)

def stream59(h):
 with db() as c:
  c.execute('BEGIN')
  row=c.execute('SELECT length(content) FROM video59 WHERE id=1').fetchone()
  if not row or h.path!=settings(c,['support_video'])['support_video']['src']:raise Problem('Video unavailable',404)
  size=row[0];start=0;end=size-1;header=h.headers.get('Range')
  if header:
   match=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
   if not match or not any(match.groups()):start=size
   elif not match[1]:start=max(0,size-int(match[2]))
   else:
    start=int(match[1])
    if match[2]:end=min(end,int(match[2]))
   if start>end:
    h.send_response(416);h.send_header('Content-Range','bytes */'+str(size));h.end_headers();return
  h.send_response(206 if header else 200)
  if header:h.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  h.send_header('Content-Type','video/mp4');h.send_header('Accept-Ranges','bytes')
  h.send_header('X-Content-Type-Options','nosniff');h.send_header('Cache-Control','no-store')
  h.send_header('Content-Length',str(end-start+1));h.end_headers()
  try:
   while start<=end:
    n=min(262144,end-start+1)
    h.wfile.write(c.execute('SELECT substr(content,?,?) FROM video59 WHERE id=1',(start+1,n)).fetchone()[0])
    start+=n
  except (BrokenPipeError,ConnectionResetError):pass

DEFAULT['support_video']=None
def init():
 storage.prepare(DB)
 pathlib.Path(DB).parent.mkdir(parents=True,exist_ok=True)
 if not pathlib.Path(DB).exists():
  if any(os.getenv(k) for k in ('RAILWAY_PROJECT_ID','RAILWAY_SERVICE_ID','RAILWAY_VOLUME_MOUNT_PATH','NOTIVA_DATABASE_ID')) or os.getenv('NOTIVA_REQUIRE_EXISTING')=='1':raise RuntimeError('Existing database required')
  pathlib.Path(DB).touch(mode=0o600,exist_ok=False)
 with db() as c:
  c.execute('PRAGMA journal_mode=WAL');c.executescript('''CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT DEFAULT 'user',balance INTEGER DEFAULT 0 CHECK(balance>=0),created INTEGER);CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid INTEGER REFERENCES users(id),expires INTEGER);CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY,name TEXT,category TEXT,platform TEXT,rate TEXT,min INTEGER,max INTEGER,type TEXT,active INTEGER DEFAULT 1,override TEXT,alias TEXT,available INTEGER DEFAULT 1);CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),service TEXT,name TEXT,link TEXT,qty INTEGER,total INTEGER,status TEXT,remote TEXT,created INTEGER,request_id TEXT, UNIQUE(uid,request_id));CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),amount INTEGER,utr TEXT UNIQUE,status TEXT,created INTEGER);CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,uid INTEGER REFERENCES users(id),amount INTEGER,reason TEXT,created INTEGER);''')
  c.execute('CREATE TABLE IF NOT EXISTS video59(id INTEGER PRIMARY KEY,content BLOB NOT NULL)')
  if 'phone' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
  c.execute("CREATE TABLE IF NOT EXISTS notice_reads(uid INTEGER REFERENCES users(id), notice_id TEXT, PRIMARY KEY(uid,notice_id))")
  if 'username' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute('ALTER TABLE users ADD COLUMN username TEXT COLLATE NOCASE')
  if 'is_guest' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute('ALTER TABLE users ADD COLUMN is_guest INTEGER NOT NULL DEFAULT 0')
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_username ON users(username)')
  c.execute("CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),sender TEXT NOT NULL CHECK(sender IN ('customer','admin')),body TEXT NOT NULL,created INTEGER NOT NULL,read_by_admin INTEGER NOT NULL DEFAULT 0)")
  c.execute('CREATE INDEX IF NOT EXISTS support_owner ON support_messages(uid,id)')
  c.execute("CREATE TABLE IF NOT EXISTS premium_requests(id INTEGER PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),brand TEXT NOT NULL,name TEXT NOT NULL,email TEXT NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL,created INTEGER NOT NULL,request_id TEXT NOT NULL, UNIQUE(uid,request_id))")

  c.execute('''CREATE TABLE IF NOT EXISTS ig_cases(id INTEGER PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), kind TEXT NOT NULL, handle TEXT NOT NULL, account_id TEXT NOT NULL, email TEXT NOT NULL, proof TEXT NOT NULL, total INTEGER NOT NULL, paid INTEGER NOT NULL, status TEXT NOT NULL, created INTEGER NOT NULL, request_id TEXT NOT NULL, UNIQUE(uid,request_id))''')
  c.execute("""CREATE TABLE IF NOT EXISTS phonepe_orders(
   id TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), amount INTEGER NOT NULL,
   state TEXT NOT NULL DEFAULT 'PENDING', due INTEGER NOT NULL, attempts INTEGER DEFAULT 0)""")
  c.execute('CREATE INDEX IF NOT EXISTS phonepe_due ON phonepe_orders(state,due)')
  c.execute('CREATE TABLE IF NOT EXISTS credential_setup(hash TEXT PRIMARY KEY, expires INTEGER NOT NULL)')
  c.execute("""CREATE TABLE IF NOT EXISTS order_help(
   id INTEGER PRIMARY KEY, oid INTEGER NOT NULL REFERENCES orders(id), question TEXT NOT NULL,
   created INTEGER NOT NULL, reply TEXT, answered INTEGER, actor INTEGER REFERENCES users(id))""")
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS order_help_pending ON order_help(oid) WHERE reply IS NULL')
  c.execute('CREATE INDEX IF NOT EXISTS order_help_threads ON order_help(oid,id)')
  c.execute('CREATE INDEX IF NOT EXISTS orders_owner_id ON orders(uid,id)')
  c.execute('CREATE TABLE IF NOT EXISTS order_drafts(uid INTEGER REFERENCES users(id) ON DELETE CASCADE, id TEXT, service TEXT, name TEXT, link TEXT, qty INTEGER, created INTEGER, PRIMARY KEY(uid,id))')
  c.execute('CREATE TABLE IF NOT EXISTS saved_services(uid INTEGER REFERENCES users(id) ON DELETE CASCADE, service TEXT, PRIMARY KEY(uid,service))')
  c.execute("CREATE TABLE IF NOT EXISTS direct_upi(dep INTEGER PRIMARY KEY,code TEXT UNIQUE,vpa TEXT,claimed INTEGER DEFAULT 0)")
  c.execute("CREATE TABLE IF NOT EXISTS order_times(oid INTEGER PRIMARY KEY,service TEXT,duration INTEGER)")
  c.execute("CREATE INDEX IF NOT EXISTS order_times_service ON order_times(service)")
  c.execute("CREATE TABLE IF NOT EXISTS panel2(url TEXT,key TEXT,fx TEXT)")
  if 'panel' not in [r[1] for r in c.execute('PRAGMA table_info(services)')]:c.execute('ALTER TABLE services ADD COLUMN panel INTEGER DEFAULT 1')
  if 'eta' not in [r[1] for r in c.execute('PRAGMA table_info(services)')]:c.execute("ALTER TABLE services ADD COLUMN eta TEXT DEFAULT ''")
  c.execute("CREATE TABLE IF NOT EXISTS famqr(code TEXT PRIMARY KEY,uid INTEGER,amount INTEGER,payee TEXT,started INTEGER,dep INTEGER UNIQUE)")
  c.execute("CREATE TABLE IF NOT EXISTS fammatches(dep INTEGER PRIMARY KEY,utr TEXT UNIQUE,tx TEXT UNIQUE,mid TEXT UNIQUE)")
  cols={r['name'] for r in c.execute('PRAGMA table_info(deposits)')}
  c.execute("CREATE TABLE IF NOT EXISTS upi_quotes(code TEXT PRIMARY KEY,uid INTEGER,amount INTEGER,vpa TEXT,created INTEGER,dep INTEGER UNIQUE)")
  if 'payer_phone' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN payer_phone TEXT')
  if 'proof' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN proof TEXT')
  if 'review_note' not in cols:c.execute("ALTER TABLE deposits ADD COLUMN review_note TEXT NOT NULL DEFAULT ''")
  if 'reviewed_at' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN reviewed_at INTEGER')
  c.execute('CREATE INDEX IF NOT EXISTS deposits_reviewed ON deposits(uid,reviewed_at DESC,id DESC) WHERE reviewed_at IS NOT NULL')
  if 'proof_hash' not in cols:c.execute('ALTER TABLE deposits ADD COLUMN proof_hash TEXT')
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS deposit_proof_hash ON deposits(proof_hash)')
  if 'celebrated' not in cols:
   c.execute('ALTER TABLE deposits ADD COLUMN celebrated INTEGER NOT NULL DEFAULT 0')
   c.execute("UPDATE deposits SET celebrated=1 WHERE status='Approved'")
  for col,definition in [('manual','INTEGER NOT NULL DEFAULT 0'),('custom_category','TEXT'),('logo','TEXT'),('custom_platform','TEXT')]:
   if col not in {r['name'] for r in c.execute('PRAGMA table_info(services)')}:c.execute('ALTER TABLE services ADD COLUMN '+col+' '+definition)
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
  c.execute('CREATE TABLE IF NOT EXISTS admin_wallet_credits(request_id TEXT PRIMARY KEY,uid INTEGER NOT NULL,amount INTEGER NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS admin_audit(id INTEGER PRIMARY KEY, actor INTEGER, action TEXT, detail TEXT, created INTEGER)')
  if 'telegram_id' not in cols:c.execute('ALTER TABLE users ADD COLUMN telegram_id TEXT')
  if 'telegram_username' not in cols:c.execute('ALTER TABLE users ADD COLUMN telegram_username TEXT')
  if 'username_consent' not in cols:c.execute('ALTER TABLE users ADD COLUMN username_consent INTEGER DEFAULT 0')
  c.execute('CREATE TABLE IF NOT EXISTS visit_alert_windows(minute INTEGER PRIMARY KEY, sent INTEGER DEFAULT 0)')
  c.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_telegram_id ON users(telegram_id)')
  c.execute('CREATE TABLE IF NOT EXISTS mini_sessions(hash TEXT PRIMARY KEY)')
  c.execute('CREATE TABLE IF NOT EXISTS telegram_auth_used(hash TEXT PRIMARY KEY, expires INTEGER)')
  c.execute('CREATE TABLE IF NOT EXISTS bot_members(tid TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, referred_by TEXT, created INTEGER NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS bot_daily(uid INTEGER REFERENCES users(id), day TEXT, amount INTEGER NOT NULL, PRIMARY KEY(uid,day))')
  c.execute('CREATE TABLE IF NOT EXISTS browser_links(hash TEXT PRIMARY KEY, uid INTEGER REFERENCES users(id), expires INTEGER)')
  c.execute('CREATE TABLE IF NOT EXISTS star_invoices(payload TEXT PRIMARY KEY, uid INTEGER REFERENCES users(id), tid TEXT, bot TEXT, stars INTEGER, amount INTEGER, expires INTEGER, charge TEXT UNIQUE, paid INTEGER)')
  if 'pre_id' not in {r['name'] for r in c.execute('PRAGMA table_info(star_invoices)')}:c.execute('ALTER TABLE star_invoices ADD COLUMN pre_id TEXT')
  for key in ('ig_case_prices','ig_case_details'):
   put(c,key,{**DEFAULT[key],**settings(c)[key]})
  seed_copy(c)
  put(c,'stars_enabled',False)
  put(c,'telegram_mini_enabled',False)
  put(c,'telegram_token','')
  for key in ('google_client_id','google_client_secret','google_redirect_uri'):put(c,key,'')
  c.execute('CREATE TABLE IF NOT EXISTS telegram_offsets(bot TEXT PRIMARY KEY, offset INTEGER)')
  c.execute('CREATE TABLE IF NOT EXISTS visit_counts(day TEXT PRIMARY KEY, web INTEGER DEFAULT 0, mini INTEGER DEFAULT 0)')
  c.execute('CREATE TABLE IF NOT EXISTS visitor_reports(day TEXT PRIMARY KEY)')
  email=os.environ.get('NOTIVA_ADMIN_EMAIL','').lower().strip(); pw=os.environ.get('NOTIVA_ADMIN_PASSWORD','')
  if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
   if not email or len(pw)<12:raise RuntimeError('Set NOTIVA_ADMIN_EMAIL and NOTIVA_ADMIN_PASSWORD (12+ characters) before first start.')
   c.execute("INSERT INTO users(name,email,password,role,created) VALUES(?,?,?,'admin',?)",('Administrator',email,password(pw),now()))
  setup54(c);install55(c)
  c.execute('CREATE TABLE IF NOT EXISTS identity60(id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL)')
  c.execute('INSERT OR IGNORE INTO identity60 VALUES(1,?)',(secrets.token_hex(12),))
def mark_credential_setup(c,t):
 c.execute('DELETE FROM credential_setup WHERE expires<=?',(now(),))
 c.execute('INSERT OR REPLACE INTO credential_setup VALUES(?,?)',(tokenhash(t),now()+600))

def claim_username(c,uid,value):
 handle=str(value).strip().lower()
 if not re.fullmatch(r'[a-z0-9_]{3,24}',handle):raise Problem('Use 3–24 letters, numbers or underscores for your username')
 if c.execute('SELECT 1 FROM users WHERE username=? AND id<>?',(handle,uid)).fetchone():raise Problem('That username is already taken',409)
 c.execute('UPDATE users SET username=? WHERE id=?',(handle,uid))

def decimalval(x,lo=0,hi=1000000):
 try:v=D(str(x)); assert v.is_finite() and D(str(lo))<=v<=D(str(hi)); return v
 except:raise Problem('Invalid numeric value')
def cents(x):return int((decimalval(x,0,10000000)*100).quantize(D(1),rounding=ROUND_HALF_UP))
def sale(s,conf):
 return D(s['override']) if s['override'] is not None else (D(s['rate'])*(1 if s['panel']==2 else D(conf['fx']))*(1+D(conf['markup_percent'])/100)+D(conf['markup_fixed'])).quantize(D('.01'),rounding=ROUND_CEILING)
def catalog(c,admin=False):
 conf=settings(c,('fx','markup_percent','markup_fixed')); out=[]
 averages={r[0]:str(max(1,round(r[1]/60)))+' min (observed)' for r in c.execute('SELECT service,avg(duration) FROM order_times GROUP BY service HAVING count(*)>=3')}
 for s in c.execute('SELECT * FROM services'):
  if not admin and (not s['active'] or not s['available'] or s['type'].lower()!='default'):continue
  price=sale(s,conf); item=dict(eta=s['eta'] or averages.get(s['id'],''),id=s['id'],name=s['alias'] or s['name'],platform=s['custom_platform'] or s['platform'],detail=s['category'],rate=float(price),min=s['min'],max=s['max'],custom_category=s['custom_category'],logo=s['logo'],manual=bool(s['manual']))
  if admin:item.update(dict(s));item['selling_rate']=float(price);item['platform']=s['custom_platform'] or s['platform']
  out.append(item)
 return sorted(out,key=lambda x:(x.get('selling_rate',x['rate']),x['name']))
def platform(s):
 s=s.lower()
 for term,p in [('instagram','Instagram'),('telegram','Telegram'),('facebook','Facebook'),('twitter','Twitter / X'),('youtube','YouTube'),('whatsapp','WhatsApp'),('tiktok','TikTok'),('threads','Threads')]:
  if term in s:return p
 if re.search(r'\bx\b',s):return 'Twitter / X'
 return 'Other'
def second(c):
 r=c.execute('SELECT * FROM panel2').fetchone()
 return dict(provider_url=r['url'],provider_key=r['key'],fx=r['fx']) if r else dict(provider_url='',provider_key='',fx='1')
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
def visible(status):
 return {'Manual pending':'Processing','Needs review':'Processing','Submitting':'Processing','Submitted':'Processing','Completed':'Complete'}.get(status,status)

def sync_order(conf,row):
 result=provider(conf,'status',order=row['remote'])
 raw=str(result.get('status','')).strip().lower() if isinstance(result,dict) else ''
 state={'completed':'Completed','complete':'Completed','pending':'Processing','processing':'Processing','in progress':'Processing','inprogress':'Processing','cancelled':'Cancelled','canceled':'Cancelled','partial':'Partial','failed':'Failed','rejected':'Failed'}.get(raw)
 if not state:raise Problem('Provider status unavailable',502)
 with db(True) as c:
  if c.execute("UPDATE orders SET status=? WHERE id=? AND remote=? AND status IN ('Submitted','Pending','Processing','In progress','In Progress','Inprogress')",(state,row['id'],row['remote'])).rowcount and state in ('Failed','Cancelled','Partial'):
   enqueue(c,f"Order #{row['id']} · {state} · Verify delivery and resolve in admin")
  if str(result.get('remains','')).isdigit() and len(str(result['remains']))<12:
   c.execute('INSERT INTO sales54(oid,remaining) VALUES(?,?) ON CONFLICT(oid) DO UPDATE SET remaining=excluded.remaining',(row['id'],int(result['remains'])))
  return c.execute('SELECT status FROM orders WHERE id=?',(row['id'],)).fetchone()[0]

def order_worker():
 cursor=0
 while True:
  try:
   with db() as c:
    conf=settings(c);other=second(c)
    rows=c.execute("SELECT id,remote,coalesce((SELECT route FROM sales54 WHERE oid=orders.id),service) AS service FROM orders WHERE id>? AND remote IS NOT NULL AND status IN ('Submitted','Pending','Processing','In progress','In Progress','Inprogress') ORDER BY id LIMIT 30",(cursor,)).fetchall()
   for row in rows:
    try:sync_order(other if row["service"].startswith("p2::") else conf,row)
    except Exception:print('Status unavailable for order',row['id'],flush=True)
    time.sleep(1)
   cursor=rows[-1]['id'] if len(rows)==30 else 0
  except Exception:print('Order sync unavailable',flush=True)
  time.sleep(2 if cursor else 45)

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
 if re.fullmatch(r'[1-9][0-9]{0,19}',conf['telegram_chat_id']):
  c.execute('INSERT INTO telegram_outbox(message,deposit_id,next_try) VALUES(?,?,?)',(message[:1000],deposit_id,now()))
def telegram_send(conf,message,proof=None):
 token=conf['telegram_token'];chat=conf['telegram_chat_id']
 if not token or not re.fullmatch(r'[1-9][0-9]{0,19}',chat):raise Problem('Configure admin bot token and private chat ID first')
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
  conf=admin_bot(settings(c))
  if not conf['telegram_token'] or not re.fullmatch(r'[1-9][0-9]{0,19}',conf['telegram_chat_id']):return False
  row=c.execute('SELECT * FROM telegram_outbox WHERE sent IS NULL AND next_try<=? AND attempts<12 ORDER BY id LIMIT 1',(now(),)).fetchone()
  if not row:return False
  proof=None
  if row['deposit_id']:
   d=c.execute('SELECT proof FROM deposits WHERE id=?',(row['deposit_id'],)).fetchone();proof=d['proof'] if d else None
 try:
  telegram_send(conf,row['message'],proof)
  if row['deposit_id'] and conf['telegram_controls']:
   tg_api(conf,'sendMessage',chat_id=conf['telegram_chat_id'],text=f'Review deposit #{row["deposit_id"]} after checking bank credit.',reply_markup=tg_keyboard(row['deposit_id']))
 except Exception:
  with db(True) as c:c.execute('UPDATE telegram_outbox SET attempts=attempts+1,next_try=?,error=? WHERE id=?',(now()+min(3600,15*2**row['attempts']),'Delivery failed; check bot settings',row['id']))
 else:
  with db(True) as c:c.execute('UPDATE telegram_outbox SET sent=?,error=NULL WHERE id=?',(now(),row['id']))
 return True
def telegram_worker():
 last_report=0
 while True:
  try:
   if now()-last_report>=60:visitor_report();last_report=now()
   time.sleep(1 if deliver_one() else 3)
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
 conf=settings(c);msg=f'🔐 NOTIVA • {kind}\nUser #{u["id"]}\nUsername: {u["username"] or "Not set"}\nTime: {time.strftime("%Y-%m-%d %H:%M:%S UTC",time.gmtime())}'
 if (conf['contact_alerts'] or kind=='New registration') and re.fullmatch(r'[1-9][0-9]{0,19}',conf['telegram_chat_id']):
  if u['contact_consent']:msg+=f'\nEmail: {u["email"] or "Not provided"}\nPhone: {u["phone"] or "Not provided"}'
  if u['username_consent'] and u['telegram_username']:msg+='\nTelegram username: @'+u['telegram_username']
 enqueue(c,msg)
def google_account(c,identity,link_session):
 sub=str(identity['sub']);email=str(identity['email']).strip().lower();name=str(identity.get('name') or email.split('@')[0])[:80]
 if len(sub)>255 or len(email)>254:raise Problem('Invalid Google identity')
 linked=c.execute('SELECT * FROM users WHERE google_sub=?',(sub,)).fetchone()
 if link_session:
  u=c.execute('SELECT u.* FROM users u JOIN sessions s ON s.uid=u.id WHERE s.hash=? AND s.expires>?',(link_session,now())).fetchone()
  if not u or u['role']!='user' or (u['email'] is not None and u['email']!=email) or (u['google_sub'] and u['google_sub']!=sub):raise Problem('Use the matching email and sign in again before linking Google',403)
  if linked and linked['id']!=u['id']:
   if not u['telegram_id'] or u['email'] is not None or u['google_sub'] or linked['role']!='user' or linked['telegram_id']:raise Problem('Accounts cannot be merged automatically; contact support',409)
   source,target=u['id'],linked['id']
   c.execute('INSERT OR IGNORE INTO saved_services SELECT ?,service FROM saved_services WHERE uid=?',(target,source))
   if c.execute("SELECT 1 FROM orders WHERE uid=? AND status IN ('Submitting','Needs review')",(source,)).fetchone():raise Problem('Resolve pending orders before syncing',409)
   if c.execute('SELECT 1 FROM bot_daily a JOIN bot_daily b ON a.day=b.day WHERE a.uid=? AND b.uid=?',(source,target)).fetchone():raise Problem('Overlapping daily rewards; contact support',409)
   if c.execute('SELECT 1 FROM orders a JOIN orders b ON a.request_id=b.request_id WHERE a.uid=? AND b.uid=?',(source,target)).fetchone():raise Problem('Order conflict; contact support',409)
   c.execute('UPDATE users SET telegram_id=NULL,telegram_username=NULL WHERE id=?',(source,));c.execute('UPDATE users SET telegram_id=?,telegram_username=?,username_consent=? WHERE id=?',(u['telegram_id'],u['telegram_username'],u['username_consent'],target))
   for table in ('orders','deposits','ledger','bot_daily','star_invoices','order_drafts'):
    c.execute(f'UPDATE {table} SET uid=? WHERE uid=?',(target,source))
   c.execute('INSERT OR IGNORE INTO notice_reads SELECT ?,notice_id FROM notice_reads WHERE uid=?',(target,source));c.execute('DELETE FROM notice_reads WHERE uid=?',(source,))
   c.execute('UPDATE users SET balance=balance+? WHERE id=?',(u['balance'],target));c.execute('DELETE FROM mini_sessions WHERE hash IN (SELECT hash FROM sessions WHERE uid=?)',(source,));c.execute('DELETE FROM sessions WHERE uid=?',(source,));c.execute('DELETE FROM browser_links WHERE uid=?',(source,));c.execute('DELETE FROM users WHERE id=?',(source,));u=c.execute('SELECT * FROM users WHERE id=?',(target,)).fetchone()
  
  if c.execute('SELECT 1 FROM users WHERE email=? AND id<>?',(email,u['id'])).fetchone():raise Problem('Email belongs to another account; contact support',409)
  c.execute('UPDATE users SET google_sub=?,email=? WHERE id=?',(sub,email,u['id']));uid=u['id'];kind='Google linked'
 elif linked:
  if linked['role']!='user':raise Problem('Admin must use password login',403)
  uid=linked['id'];kind='Google sign-in'
 else:
  raise Problem('Google registration is closed. Create an account with a username and password.',403)
 u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();login_alert(c,u,kind);return u

def telegram_identity(raw,token):
 if not isinstance(raw,str) or not 1<=len(raw)<=16384 or not token:raise Problem('Telegram sign-in unavailable',403)
 pairs=urllib.parse.parse_qsl(raw,keep_blank_values=True,strict_parsing=True,max_num_fields=50)
 d=dict(pairs)
 if len(d)!=len(pairs):raise Problem('Invalid Telegram data',403)
 sig=d.pop('hash','');check='\n'.join(f'{k}={v}' for k,v in sorted(d.items()));key=hmac.new(b'WebAppData',token.encode(),hashlib.sha256).digest()
 if not hmac.compare_digest(hmac.new(key,check.encode(),hashlib.sha256).hexdigest(),sig):raise Problem('Invalid Telegram signature',403)
 age=now()-int(d.get('auth_date','0'))
 if age>300 or age< -30:raise Problem('Telegram session expired; reopen Mini App',403)
 u=json.loads(d.get('user','{}'));tid=u.get('id')
 if type(tid)!=int or tid<=0 or tid>=2**53 or u.get('is_bot'):raise Problem('Invalid Telegram user',403)
 return str(tid),(' '.join(str(u.get(k) or '') for k in ('first_name','last_name')).strip() or 'Telegram customer')[:80],sig

def admin_workload(c,cutoff):
 counts={}
 queries={
  'payments':("SELECT count(*),min(created),coalesce(sum(amount),0) FROM deposits WHERE status='Pending'",()),
  'orders':("SELECT count(*),min(created),0 FROM orders WHERE status IN ('Needs review','Manual pending','Failed','Cancelled','Partial') OR (status='Submitting' AND created<=?)",(cutoff,)),
  'support':("SELECT count(*),min(created),0 FROM order_help WHERE reply IS NULL",())}
 for key,(sql,args) in queries.items():
  count,oldest,amount=c.execute(sql,args).fetchone()
  counts[key]={'count':count,'oldest':oldest,'amount':amount}
 return counts

def account_updates(c,uid):
 payments=c.execute("""SELECT id,amount,status,utr,review_note,created,reviewed_at FROM deposits
  WHERE uid=? AND reviewed_at IS NOT NULL ORDER BY reviewed_at DESC,id DESC LIMIT 30""",(uid,))
 updates=[{'id':'payment/'+str(d['id']),'kind':'Payment','target':d['id'],'time':d['reviewed_at'],
           'status':d['status'],'amount':d['amount'],'reference':d['utr'],'submitted':d['created'],
           'message':d['review_note'] or ''} for d in payments]
 replies=c.execute("""SELECT h.id,h.oid,h.reply,h.answered,o.name FROM orders o JOIN order_help h ON h.oid=o.id
  WHERE o.uid=? AND h.answered IS NOT NULL ORDER BY h.answered DESC,h.id DESC LIMIT 30""",(uid,))
 updates.extend({'id':'reply/'+str(h['id']),'kind':'Support','target':h['oid'],'time':h['answered'],
                 'name':h['name'],'message':h['reply']} for h in replies)
 return sorted(updates,key=lambda u:(u['time'],u['id']),reverse=True)

def deposit_decision(c,ident,decision,actor,source,note='',bank_reference=''):
 dep=c.execute('SELECT * FROM deposits WHERE id=?',(ident,)).fetchone()
 if not dep or dep['status']!='Pending' or decision not in ('Approved','Rejected'):raise Problem('Deposit already handled or invalid',409)
 if not isinstance(note,str) or len(note.strip())>240:raise Problem('Use a review note of up to 240 characters')
 if source!='web-deposit' and not source.startswith('telegram-deposit:'):raise Problem('Admin approval required',403)
 c.execute('UPDATE deposits SET status=?,review_note=?,reviewed_at=? WHERE id=?',(decision,note.strip(),now(),dep['id']))
 if decision=='Approved':
  credit(c,dep['uid'],dep['amount'],f'Deposit #{dep["id"]}')
  bonus=dep['amount']*options(c).get('first',0)//100
  if bonus and c.execute("SELECT count(*) FROM deposits WHERE uid=? AND status='Approved'",(dep['uid'],)).fetchone()[0]==1:credit(c,dep['uid'],bonus,'First deposit bonus')
 c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor,source, str(ident)+' '+decision,now()))
 return dep

def tg_api(conf,method,**body):
 token=conf['telegram_token']
 if not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',token):raise RuntimeError('Bot not configured')
 conn=http.client.HTTPSConnection('api.telegram.org',timeout=30)
 try:
  conn.request('POST','/bot'+token+'/'+method,json.dumps(body).encode(),{'Content-Type':'application/json'});r=conn.getresponse();v=json.loads(r.read(2000000))
  if r.status!=200 or not v.get('ok'):raise RuntimeError('Telegram API error '+str(r.status))
  return v['result']
 finally:conn.close()

def tg_stats(c):
 today=time.strftime('%Y-%m-%d',time.gmtime());v=c.execute('SELECT web,mini FROM visit_counts WHERE day=?',(today,)).fetchone()
 return {'day':today,'web':v['web'] if v else 0,'mini':v['mini'] if v else 0,'users':c.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0],'telegram_users':c.execute('SELECT COUNT(*) FROM users WHERE telegram_id IS NOT NULL').fetchone()[0],'orders':c.execute('SELECT COUNT(*) FROM orders').fetchone()[0],'pending':c.execute("SELECT COUNT(*) FROM deposits WHERE status='Pending'").fetchone()[0],'approved_cents':c.execute("SELECT COALESCE(SUM(amount),0) FROM deposits WHERE status='Approved'").fetchone()[0]}

def tg_summary(v):return f"NOTIVA dashboard · {v['day']} UTC\nPage opens: {v['web']} web / {v['mini']} Mini App\nCustomers: {v['users']} ({v['telegram_users']} Telegram linked)\nOrders: {v['orders']}\nPending deposits: {v['pending']}\nApproved deposits: ₹{v['approved_cents']/100:.2f}"

REJECTION_REASONS={'reference':'Payment reference could not be verified.','amount':'Received amount does not match the request.','proof':'Payment proof was unreadable.'}
def tg_keyboard(ident,confirm=None):
 if confirm=='Rejected':
  rows=[[{'text':'Reject: '+reason,'callback_data':f'dep:confirm:Rejected:{ident}:{key}'}] for key,reason in REJECTION_REASONS.items()]
  return {'inline_keyboard':rows+[[{'text':'Cancel','callback_data':f'dep:cancel:{ident}'}]]}
 if confirm:return {'inline_keyboard':[[{'text':'Confirm '+confirm,'callback_data':f'dep:confirm:{confirm}:{ident}'},{'text':'Cancel','callback_data':f'dep:cancel:{ident}'}]]}
 return {'inline_keyboard':[[{'text':'Review approve','callback_data':f'dep:ask:Approved:{ident}'},{'text':'Review reject','callback_data':f'dep:ask:Rejected:{ident}'}]]}

CUSTOMER_ROWS=[['🛍️ Social Media Services'],['💳 My Balance','📦 My Orders'],['💳 Payments','👤 My Profile'],['🔗 Sync Gmail','🎧 Support']]
CUSTOMER_COMMANDS=[('start','Open NOTIVA'),('menu','Show main menu'),('app','Open Mini App'),('balance','View wallet balance'),('orders','View orders'),('fund','Payment history'),('profile','View account'),('sync','Link account in browser'),('support','Customer support'),('paysupport','Payment support')]
CUSTOMER_ALIASES={label:cmd for label,cmd in [('Social Media Service 🛍️','app'),('Add Fund 💰','fund'),('My Balance 💳','balance'),('My Orders 📦','orders'),('Support 🎧','support'),('My Profile 👤','profile'),('🔗 Sync Gmail / browser','sync'),('🛍️ Social Media Services','app'),('💳 My Balance','balance'),('📦 My Orders','orders'),('💰 Add Funds','fund'),('💳 Payments','fund'),('👤 My Profile','profile'),('🔗 Sync Gmail','sync'),('🎧 Support','support')]}
def tg_customer_keyboard():
 return {'keyboard':[[{'text':label} for label in row] for row in CUSTOMER_ROWS],'resize_keyboard':True,'is_persistent':True,'input_field_placeholder':'Choose a service…'}
def tg_customer_app(conf,cid,text):
 tg_api(conf,'sendMessage',chat_id=cid,text=text,parse_mode='HTML',reply_markup={'inline_keyboard':[[{'text':'🚀 Open NOTIVA','web_app':{'url':conf['telegram_app_url']}}]]})
def tg_customer(conf,cid,text,sender=None):
 cmd=CUSTOMER_ALIASES.get(text,text.split(' ',1)[0].split('@',1)[0].lstrip('/'))
 if cmd in ('referral','reward') or text in ('Refer and Earn 🤝','Earn Money 💸','Daily Reward 🎁','Invite'):cmd='menu'
 if cmd not in {x[0] for x in CUSTOMER_COMMANDS}:return
 with db(True) as c:
  current=settings(c)
  if not current['telegram_mini_enabled'] or current['telegram_token']!=conf['telegram_token']:return
  u=c.execute("SELECT * FROM users WHERE telegram_id=? AND role='user'",(cid,)).fetchone()
  first=False
  if not u and sender and str(sender.get('id'))==cid and not sender.get('is_bot'):
   name=(' '.join(str(sender.get(k) or '') for k in ('first_name','last_name')).strip() or 'Telegram customer')[:80]
   uid=c.execute('INSERT INTO users(name,password,created,telegram_id) VALUES(?,?,?,?)',(name,password(secrets.token_urlsafe(48)),now(),cid)).lastrowid
   u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();first=True;login_alert(c,u,'New Telegram account')
  if not u:return
  name=html.escape(u['name']);balance=f'₹{u["balance"]/100:.2f}'
  if cmd in ('start','menu'):
   greeting=f'🎉 Congratulations, {name}!' if first else f'✨ Welcome back, {name}!'
   message=f'<b>{greeting}</b>\n━━━━━━━━━━━━━━━━━━\n<b>NOTIVA • Digital Services</b>\nYour account is active.\n\n💳 <b>Available balance</b> · {balance}\n\nChoose an option below.'
  elif cmd=='app':message=None
  elif cmd=='fund':
   rows=c.execute('SELECT id,amount,status,review_note FROM deposits WHERE uid=? ORDER BY id DESC LIMIT 10',(u['id'],)).fetchall()
   message=f'<b>💳 Payment history</b>\n━━━━━━━━━━━━━━━━━━\nAvailable balance: <b>{balance}</b>\nMinimum website deposit: ₹5\n\n'+('\n'.join(f'#{r["id"]} · ₹{r["amount"]/100:.2f} · {html.escape(visible(r["status"]))}'+(' — '+html.escape(r["review_note"]) if r["review_note"] else '') for r in rows) if rows else 'No payment requests yet.')+'\n\nCheckout is unavailable inside Telegram. Approved website deposits appear here automatically.'
  elif cmd=='balance':message=f'<b>💳 Available balance</b>\n━━━━━━━━━━━━━━━━━━\n<b>{balance}</b>\n\nYour website and Mini App use this same balance.'
  elif cmd=='orders':
   rows=c.execute('SELECT id,total,status FROM orders WHERE uid=? ORDER BY id DESC LIMIT 10',(u['id'],)).fetchall()
   message='<b>📦 Your orders</b>\n━━━━━━━━━━━━━━━━━━\n'+('\n'.join(f'#{r["id"]} · ₹{r["total"]/100:.2f} · {html.escape(r["status"])}' for r in rows) if rows else 'No orders yet.')
  elif cmd in ('support','paysupport'):
   message='<b>🎧 NOTIVA support</b>\n━━━━━━━━━━━━━━━━━━\n'+('Email: '+html.escape(current['email'])+'\n' if current['email'] else '')+('Phone: '+html.escape(current['phone']) if current['phone'] else '')
   if not current['email'] and not current['phone']:message+='Support contact is not configured yet.'
  elif cmd=='sync':
   browser_code=secrets.token_urlsafe(32);c.execute('DELETE FROM browser_links WHERE expires<=?',(now(),));c.execute('INSERT INTO browser_links VALUES(?,?,?)',(tokenhash(browser_code),u['id'],now()+300));message=None
  elif cmd=='profile':message=f'<b>👤 Your profile</b>\n━━━━━━━━━━━━━━━━━━\nName: {name}\nAccount: #{u["id"]}\nEmail: {html.escape(u["email"] or "Not linked")}\nBalance: <b>{balance}</b>'
 if 'browser_code' in locals():
  tg_api(conf,'sendMessage',chat_id=cid,text='<b>🔗 Sync your account</b>\nOpen in your regular browser to link Google securely. This private link expires in 5 minutes. Never forward it.',parse_mode='HTML',reply_markup={'inline_keyboard':[[{'text':'Sync account in browser','url':conf['telegram_app_url'].rstrip('/')+'/#sync='+browser_code}]]});return
 if message is None:tg_customer_app(conf,cid,'<b>🛍️ NOTIVA • Social Media Services</b>\nTap below to browse your account.');return
 tg_api(conf,'sendMessage',chat_id=cid,text=message,parse_mode='HTML',reply_markup=tg_customer_keyboard())

def star_payment(conf,update):
 pre=update.get('pre_checkout_query');msg=update.get('message',{});paid=msg.get('successful_payment')
 if not pre and not paid:return False
 if conf.get('bot_role')!='customer':return True
 item=pre or paid;tid=str((pre or msg).get('from',{}).get('id',''));payload=item.get('invoice_payload','');bot=conf['telegram_token'].split(':')[0]
 with db(True) as c:
  current=settings(c);row=c.execute('SELECT * FROM star_invoices WHERE payload=?',(payload,)).fetchone()
  valid=bool(row and row['tid']==tid and row['bot']==bot and item.get('currency')=='XTR' and item.get('total_amount')==row['stars'] and current['telegram_token'].split(':')[0]==bot)
  if pre:
   ok=False # new checkout disabled; already successful legacy payments still reconcile
   if ok:c.execute('UPDATE star_invoices SET pre_id=? WHERE payload=?',(pre['id'],payload))
  elif valid and row['paid'] is None:
   charge=item.get('telegram_payment_charge_id','')
   if not charge or c.execute('SELECT 1 FROM star_invoices WHERE charge=?',(charge,)).fetchone():return True
   c.execute('UPDATE star_invoices SET charge=?,paid=? WHERE payload=?',(charge,now(),payload));credit(c,row['uid'],row['amount'],'Telegram Stars service credit '+charge);enqueue(c,f'⭐ Stars payment received • User #{row["uid"]} • {row["stars"]} XTR • Credit ₹{row["amount"]/100:.2f}')
  elif not pre:return True
 if pre:
  args={'pre_checkout_query_id':pre['id'],'ok':bool(ok)}
  if not ok:args['error_message']='New payments are not available inside Telegram.'
  tg_api(conf,'answerPreCheckoutQuery',**args)
 else:tg_api(conf,'sendMessage',chat_id=tid,text=f'🎉 Payment received! ₹{row["amount"]/100:.2f} service credit added to your shared wallet.')
 return True

def tg_handle(conf,update):
 if star_payment(conf,update):return
 cb=update.get('callback_query');msg=cb.get('message',{}) if cb else update.get('message',{});chat=msg.get('chat',{});sender=(cb or msg).get('from',{});cid=str(chat.get('id',''));tid=str(sender.get('id',''))
 if chat.get('type')!='private' or cid!=tid:return
 admin=conf.get('bot_role')=='admin' and conf['telegram_controls'] and cid==conf['telegram_chat_id'] and re.fullmatch(r'[1-9][0-9]{0,19}',cid)
 if cb:
  if not admin:
   tg_api(conf,'answerCallbackQuery',callback_query_id=cb['id'],text='Admin only');return
  data=cb.get('data','');answer='Invalid action'
  try:
   m=re.fullmatch(r'dep:(ask|confirm):(Approved|Rejected):([0-9]+)(?::(reference|amount|proof))?',data)
   cancel=re.fullmatch(r'dep:cancel:([0-9]+)',data)
   if data in ('nav:stats','nav:visitors','nav:pending','nav:orders','nav:users','nav:services','nav:queue','nav:help'):
    tg_admin_view(conf,cid,data[4:]);answer='Opened'
   elif cancel:
    tg_api(conf,'editMessageReplyMarkup',chat_id=cid,message_id=msg['message_id'],reply_markup=tg_keyboard(int(cancel[1])));answer='Cancelled'
   elif m:
    ident=int(m[3]);decision=m[2]
    if m[1]=='ask':
     with db() as c:dep=c.execute('SELECT * FROM deposits WHERE id=?',(ident,)).fetchone()
     if not dep or dep['status']!='Pending':raise Problem('Already handled')
     tg_api(conf,'sendMessage',chat_id=cid,text=f'{decision} deposit #{ident} · ₹{dep["amount"]/100:.2f}? Verify bank transaction independently before confirming.',reply_markup=tg_keyboard(ident,decision));answer='Confirm in new message'
    else:
     with db(True) as c:
      current=settings(c)
      if not current['telegram_controls'] or current['telegram_chat_id']!=cid or current['telegram_admin_token']!=conf['telegram_token']:raise Problem('Admin access revoked',403)
      actor=c.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()[0];deposit_decision(c,ident,decision,actor,'telegram-deposit:'+cid,REJECTION_REASONS.get(m[4],'') if decision=='Rejected' else '')
     answer=decision+' successfully';tg_api(conf,'editMessageReplyMarkup',chat_id=cid,message_id=msg['message_id'],reply_markup={'inline_keyboard':[]})
  except Problem as e:answer=str(e)
  finally:tg_api(conf,'answerCallbackQuery',callback_query_id=cb['id'],text=answer[:190])
  return
 command=str(msg.get('text','')).split(' ',1)[0].split('@',1)[0]
 if admin and command=='/start':tg_admin_view(conf,cid,'admin');return
 if admin and command.lstrip('/') in ('admin','stats','visitors','users','orders','payments','pending','queue','services','help'):
  tg_admin_view(conf,cid,command.lstrip('/'));return
 if conf['telegram_mini_enabled']:
  tg_customer(conf,cid,str(msg.get('text','')),sender)
 elif command=='/start' and admin:tg_admin_view(conf,cid,'admin')

def tg_admin_menu(conf):
 return {'inline_keyboard':[[{'text':label,'callback_data':'nav:'+key} for key,label in row] for row in [[('stats','📊 Overview'),('visitors','👀 Traffic')],[('pending','💳 Payments'),('orders','🛒 Orders')],[('users','👥 Users'),('services','📦 Services')],[('queue','🔔 Alert queue'),('help','❔ Help')]]]+[[{'text':'🌐 Web admin','url':conf['telegram_app_url'].rstrip('/')+'/admin'}]]}

def tg_admin_view(conf,cid,view):
 with db() as c:
  current=settings(c)
  if not current['telegram_controls'] or current['telegram_chat_id']!=cid or current['telegram_admin_token']!=conf['telegram_token']:raise Problem('Admin access revoked',403)
  v=tg_stats(c);rows=[];msg=tg_summary(v)
  if view in ('payments','pending'):rows=[dict(r) for r in c.execute("SELECT id,uid,amount,payer_phone FROM deposits WHERE status='Pending' ORDER BY id DESC LIMIT 10")];msg='💳 Pending payments: '+str(v['pending'])+' · showing up to 10. Verify bank credit before approval.'
  elif view=='orders':rows=[dict(r) for r in c.execute('SELECT id,uid,total,status FROM orders ORDER BY id DESC LIMIT 10')];msg='🛒 Recent orders · showing up to 10'
  elif view=='queue':msg='🔔 Delivery queue: '+str(c.execute('SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NULL AND attempts<12').fetchone()[0])+' pending, '+str(c.execute('SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NULL AND attempts>=12').fetchone()[0])+' failed. Retry from web admin.'
  elif view=='services':msg='📦 Services: '+str(c.execute('SELECT COUNT(*) FROM services').fetchone()[0])+' total, '+str(c.execute('SELECT COUNT(*) FROM services WHERE active=1 AND available=1').fetchone()[0])+' enabled and available.'
  elif view=='help':msg='Private admin commands: /admin /stats /visitors /users /pending /orders /services /queue /help. Use the buttons below. Credentials and detailed settings remain in web admin.'
 tg_api(conf,'sendMessage',chat_id=cid,text=msg,reply_markup=tg_admin_menu(conf))
 for r in rows:
  if view in ('payments','pending'):tg_api(conf,'sendMessage',chat_id=cid,text=f'Deposit #{r["id"]} · User #{r["uid"]} · ₹{r["amount"]/100:.2f}\nPaid from: {r["payer_phone"] or "Legacy request"}',reply_markup=tg_keyboard(r['id']))
  else:tg_api(conf,'sendMessage',chat_id=cid,text=f'Order #{r["id"]} · User #{r["uid"]} · ₹{r["total"]/100:.2f} · {r["status"]}')

def tg_poll(role):
 while True:
  try:
   with db() as c:
    raw=settings(c);conf=admin_bot(raw) if role=='admin' else customer_bot(raw);bot=tokenhash(conf['telegram_token']);r=c.execute('SELECT offset FROM telegram_offsets WHERE bot=?',(bot,)).fetchone();offset=r[0] if r else 0
   if not conf['telegram_token'] or not (conf['telegram_controls'] or conf['telegram_mini_enabled']):time.sleep(5);continue
   updates=tg_api(conf,'getUpdates',offset=offset,timeout=15,allowed_updates=['message','callback_query','pre_checkout_query'])
   for u in updates:
    # Advance after processing; deposit transitions are idempotent.
    try:tg_handle(conf,u)
    except Exception as e:
     print('Telegram command failed:',type(e).__name__,flush=True)
     if u.get('message',{}).get('successful_payment'):raise
    with db(True) as c:c.execute('INSERT INTO telegram_offsets VALUES(?,?) ON CONFLICT(bot) DO UPDATE SET offset=excluded.offset',(bot,int(u['update_id'])+1))
   time.sleep(1)
  except Exception as e:print('Telegram polling unavailable:',type(e).__name__,flush=True);time.sleep(15)

def visitor_report():
 with db(True) as c:
  conf=settings(c)
  if not conf['visitor_summary'] or not conf['telegram_chat_id']:return
  yesterday=time.strftime('%Y-%m-%d',time.gmtime(now()-86400));r=c.execute('SELECT * FROM visit_counts WHERE day=?',(yesterday,)).fetchone()
  if r and c.execute('INSERT OR IGNORE INTO visitor_reports VALUES(?)',(yesterday,)).rowcount:enqueue(c,f'📊 NOTIVA visitor report · {yesterday} UTC\nWebsite opens: {r["web"]}\nMini App opens: {r["mini"]}\nCounts, not unique people.')
  c.execute('DELETE FROM visit_counts WHERE day<?',(time.strftime('%Y-%m-%d',time.gmtime(now()-90*86400)),))

LIMITS={};LOCK=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args):
  if '/auth/google/callback' not in self.path and '/api/visit' not in self.path:super().log_message(fmt,*args)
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
    u=google_account(c,identity,flow['link_session']);t=secrets.token_hex(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now()+604800));mark_credential_setup(c,t)
   self.redirect('/?auth=google-ok',(self.cookie(t,604800),self.oauth_cookie('',0)))
  except Problem as e:self.redirect('/?auth='+urllib.parse.quote(str(e)),(self.oauth_cookie('',0),))
  except Exception:self.redirect('/?auth=Google%20sign-in%20failed',(self.oauth_cookie('',0),))
 def reply(self,data,status=200,cookie=None):
  raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(raw)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(raw)
 def session(self,c,required=True,admin=False):
  m=re.search(r'(?:^|;\s*)notiva_session=([a-f0-9]{64})(?:;|$)',self.headers.get('Cookie',''));u=c.execute('SELECT u.* FROM sessions s JOIN users u ON u.id=s.uid WHERE s.hash=? AND expires>?',(tokenhash(m[1]),now())).fetchone() if m else None
  if u and member(c,u['id']).get('blocked') and u['role']=='user':raise Problem('Account suspended',403)
  if required and not u:raise Problem('Sign in first',401)
  if admin and (not u or u['role']!='admin'):raise Problem('Admin access required',403)
  return u
 def publicuser(self,u):return {k:u[k] for k in ('id','name','username','email','phone','role','balance','contact_consent','username_consent')} | {'is_guest':bool(u['is_guest']),'google_linked':bool(u['google_sub']),'telegram_linked':bool(u['telegram_id'])} if u else None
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
   if method=='GET' and path in ('/manifest.webmanifest','/sw.js','/192.png','/512.png','/desk.js','/admin54.js','/desk.css','/plus55.js'):
    raw=(ROOT/'public'/path[1:]).read_bytes();self.send_response(200);self.send_header('Content-Type',{'js':'application/javascript','css':'text/css','png':'image/png','webmanifest':'application/manifest+json'}[path.split('.')[-1]]);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-cache');self.end_headers();self.wfile.write(raw);return
   if method=='GET' and path=='/auth/google/callback':raise Problem('Google sign-in has been removed',410)
   if method=='GET' and path in ('/','/index.html','/admin','/admin.html'):
    f=ROOT/'public'/('admin.html' if 'admin' in path else 'index.html');raw=f.read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-cache');self.send_header('X-Frame-Options','DENY');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw);return
   if method=='GET' and path=='/support-video.mp4':return stream59(self)
   if method=='POST' and path=='/api/admin/support-video':return self.reply(publish59(self))
   if method=='GET' and path=='/api/support-video':
    with db() as c:return self.reply({'video':settings(c,['support_video'])['support_video']})
   if not path.startswith('/api/'):raise Problem('Not found',404)
   a=(json.loads(self.rfile.read(int(self.headers['Content-Length']))) if path=='/api/reseller' and method=='POST' and 0<int(self.headers.get('Content-Length',0))<16384 else self.body() if method=='POST' else {}); result=self.route(method,path[5:],a)
   if result is not None:self.reply(result)
  except Problem as e:self.reply({'error':str(e)},e.status)
  except (ValueError,KeyError,TypeError,decimal.InvalidOperation):self.reply({'error':'Invalid input'},400)
  except Exception as e:print('Internal error:',type(e).__name__,flush=True);self.reply({'error':'Request failed. Check server logs or contact support.'},500)
 def do_GET(self):self.run('GET')
 def do_POST(self):self.run('POST')
 def route(self,m,p,a):
  if p=='admin/rewards' and m in ('GET','POST'):return admin_rewards58(self,m,a)
  if p=='rewards' and m=='GET':return rewards57(self)
  if p=='plus55' and m=='POST':return plus55(self,a)
  if p=='reseller' and m=='POST':return reseller55(self,a)
  if p=='desk54' and m=='POST' and a.get('op')=='Refill':
   result=desk54(self,m,p,a)
   if result.get('send'):
    try:
     response=provider(result['conf'],'refill',order=result['remote'])
     rid=str(response.get('refill',''))
     accepted=rid.isdigit() and 0<int(rid)<10**24
    except Exception:accepted=False
    with db(True) as c:
     if accepted:
      c.execute("UPDATE jobs54 SET state=? WHERE oid=? AND kind='Refill'",('Provider request #'+rid,int(a['id'])))
     else:
      c.execute("UPDATE jobs54 SET state='Pending' WHERE oid=? AND kind='Refill'",(int(a['id']),))
      enqueue(c,f"Verify provider before manual refill #{int(a['id'])}")
   return {'ok':True}
  if p in ('desk54','admin/desk54','track54'):return desk54(self,m,p,a)
  if m=='POST' and p in ('order','payment-qr','premium-request','ig-case','ig-pay-balance'):
   with db() as c:
    if cfg55(c).get('stop') or options(c).get('maintenance'):raise Problem('Maintenance in progress. Please try later.',503)
  if p=='admin/settings' and m=='POST':
   a={k:v for k,v in a.items() if k not in ('telegram_token','telegram_app_url','telegram_mini_enabled','google_client_id','google_client_secret','google_redirect_uri','stars_enabled')}
  if p in ('phonepe-checkout','google-start','telegram-login','browser-sync','telegram-menu'):raise Problem('This feature has been removed',410)
  if m=='POST' and p=='visit':
   with LOCK:
    if len(LIMITS)>10000:LIMITS.clear()
    k='visit:'+self.client_address[0];recent=[t for t in LIMITS.get(k,[]) if t>now()-60]
    if len(recent)>=120:return {'ok':True}
    LIMITS[k]=recent+[now()]
   with db(True) as c:
    day=time.strftime('%Y-%m-%d',time.gmtime());u=self.session(c,False);col='mini' if a.get('mini') is True and u and u['telegram_id'] else 'web'
    c.execute(f'INSERT INTO visit_counts(day,{col}) VALUES(?,1) ON CONFLICT(day) DO UPDATE SET {col}={col}+1',(day,))
    conf=settings(c)
    if conf['visitor_alerts'] and re.fullmatch(r'[1-9][0-9]{0,19}',conf['telegram_chat_id']):
     minute=now()//60;c.execute('DELETE FROM visit_alert_windows WHERE minute<?',(minute-2,));c.execute('INSERT OR IGNORE INTO visit_alert_windows(minute) VALUES(?)',(minute,))
     if c.execute("SELECT COUNT(*) FROM telegram_outbox WHERE sent IS NULL AND attempts<12 AND message LIKE '👀 NOTIVA • Page opened%'").fetchone()[0]<100 and c.execute('UPDATE visit_alert_windows SET sent=sent+1 WHERE minute=? AND sent<5',(minute,)).rowcount:
      source=a.get('source');source=source if source in ('Search engine','Social referral','Direct / unknown','Other referral') else 'Direct / unknown'
      enqueue(c,f'👀 NOTIVA • Page opened\nChannel: {"Telegram Mini App" if col=="mini" else "Website"}\nReported source: {source}\nNo visitor identity collected. Live alerts limited to 5/min; all accepted opens counted.')
   return {'ok':True}
  if m=='POST' and p=='browser-sync':
   if self.headers.get('X-Notiva-Mini')=='1':raise Problem('Open your sync link in a regular browser',403)
   code=str(a.get('code',''))
   if not re.fullmatch(r'[A-Za-z0-9_-]{43}',code):raise Problem('Invalid sync link')
   with db(True) as c:
    row=c.execute('SELECT * FROM browser_links WHERE hash=? AND expires>?',(tokenhash(code),now())).fetchone()
    if not row:raise Problem('Sync link expired or already used',403)
    current=self.session(c,False)
    if current and current['id']!=row['uid']:raise Problem('Sign out of the other account before syncing',409)
    u=c.execute('SELECT * FROM users WHERE id=? AND role="user"',(row['uid'],)).fetchone()
    if not u:raise Problem('Account unavailable',403)
    c.execute('DELETE FROM browser_links WHERE hash=?',(tokenhash(code),));t=secrets.token_hex(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now()+604800));mark_credential_setup(c,t);login_alert(c,u,'Browser synced')
   self.reply({'user':self.publicuser(u)},cookie=self.cookie(t,604800));return
  if m=='POST' and p=='telegram-login':
   with db(True) as c:
    conf=settings(c)
    if not conf['telegram_mini_enabled']:raise Problem('Telegram sign-in disabled',403)
    tid,name,sig=telegram_identity(a.get('init_data'),conf['telegram_token']);current=self.session(c,False);linked=c.execute('SELECT * FROM users WHERE telegram_id=?',(tid,)).fetchone()
    if current and linked and current['id']==linked['id'] and current['role']=='user':
     match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''));c.execute('INSERT OR IGNORE INTO mini_sessions VALUES(?)',(tokenhash(match[1]),));return {'user':self.publicuser(current)}
    if current and (a.get('link') is not True or current['role']!='user' or (linked and linked['id']!=current['id']) or (current['telegram_id'] and current['telegram_id']!=tid)):raise Problem('Sign out or explicitly link Telegram in Profile',409)
    if a.get('link') is True and not current:raise Problem('Sign in before linking',401)
    c.execute('DELETE FROM telegram_auth_used WHERE expires<=?',(now(),));c.execute('DELETE FROM mini_sessions WHERE hash NOT IN (SELECT hash FROM sessions WHERE expires>?)',(now(),))
    if not c.execute('INSERT OR IGNORE INTO telegram_auth_used VALUES(?,?)',(sig,now()+360)).rowcount:raise Problem('Reopen Mini App to sign in again',409)
    if current:
     uid=current['id'];c.execute('UPDATE users SET telegram_id=? WHERE id=?',(tid,uid));kind='Telegram linked'
    elif linked:
     if linked['role']!='user':raise Problem('Admin uses password login',403)
     uid=linked['id'];kind='Telegram sign-in'
    else:
     uid=c.execute('INSERT INTO users(name,email,password,created,telegram_id) VALUES(?,NULL,?,?,?)',(name,password(secrets.token_urlsafe(48)),now(),tid)).lastrowid;kind='New Telegram account'
    signed_user=json.loads(dict(urllib.parse.parse_qsl(a['init_data']))['user']);username=str(signed_user.get('username') or '')
    c.execute('UPDATE users SET telegram_username=? WHERE id=?',(username if re.fullmatch(r'[A-Za-z0-9_]{1,32}',username) else None,uid))
    u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();login_alert(c,u,kind);t=secrets.token_hex(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),uid,now()+604800));c.execute('INSERT INTO mini_sessions VALUES(?)',(tokenhash(t),));mark_credential_setup(c,t)
   self.reply({'user':self.publicuser(u),'new_account':kind=='New Telegram account'},cookie=self.cookie(t,604800));return
  if m=='POST' and p=='google-start':
   if self.headers.get('X-Notiva-Mini')=='1':raise Problem('Use Sync Gmail / browser in the Telegram bot',403)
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
  if m=='POST' and p=='guest-checkout':
   if self.headers.get('X-Notiva-Mini')=='1':raise Problem('Open the website for checkout',403)
   with db(True) as c:
    existing=self.session(c,False)
    if existing:return {'user':self.publicuser(existing)}
    with LOCK:
     key='guest:'+self.client_address[0];recent=[t for t in LIMITS.get(key,[]) if t>now()-3600]
     if len(recent)>=40:raise Problem('Too many new guest checkouts. Try later.',429)
     LIMITS[key]=recent+[now()]
    uid=c.execute("INSERT INTO users(name,created,is_guest) VALUES('Guest',?,1)",(now(),)).lastrowid
    t=secrets.token_hex(32);age=30*86400;c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),uid,now()+age))
    user=self.publicuser(c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())
   self.reply({'user':user},cookie=self.cookie(t,age));return
  if m=='POST' and p in ('register','login'):
   with LOCK:
    k=self.client_address[0]; recent=[t for t in LIMITS.get(k,[]) if t>now()-60];LIMITS[k]=recent+[now()]
    if len(recent)>=12:raise Problem('Too many attempts; try again later',429)
   email=str(a.get('email','')).strip().lower();pw=str(a.get('password',''));name=str(a.get('name','')).strip()[:80]
   identifier=str(a.get('identifier',a.get('username',email))).strip().lower()
   if not 1<=len(pw)<=256 or len(identifier)>254:raise Problem('Invalid sign-in details')
   if p=='register' and email and (not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254):raise Problem('Enter a valid email address')
   with db(True) as c:
    u=c.execute('SELECT * FROM users WHERE email=? OR username=?',(identifier,identifier)).fetchone() if p=='login' else c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if p=='register':
     handle=str(a.get('username','')).strip()
     if not handle and not email:raise Problem('Enter a username')
     if len(pw)<10:raise Problem('Use a password with at least 10 characters')
     if ('confirm_password' in a or not email) and a.get('confirm_password')!=pw:raise Problem('The passwords do not match')
     name=name or handle or email.split('@')[0]
     phone=str(a.get('phone','')).strip()
     if phone and not re.fullmatch(r'\+?[0-9]{10,15}',phone):raise Problem('Enter a valid phone number with country code if needed')
     if u:raise Problem('Email already registered',409)
     guest=self.session(c,False)
     if guest and guest['is_guest']:
      uid=guest['id']
      c.execute('UPDATE users SET name=?,email=?,password=?,is_guest=0,contact_consent=? WHERE id=?',(name,email or None,password(pw),int(a.get('contact_consent') is True),uid))
      c.execute('DELETE FROM sessions WHERE uid=?',(uid,))
     else:
      uid=c.execute('INSERT INTO users(name,email,password,created,phone,contact_consent) VALUES(?,?,?,?,?,?)',(name,email or None,password(pw),now(),phone,int(a.get("contact_consent") is True))).lastrowid
     u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
     if 'username' in a:
      claim_username(c,uid,a['username']);u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
     login_alert(c,u,'New registration')
    elif not u or not u['password'] or not check_password(pw,u['password']):raise Problem('Incorrect username, email or password',401)
    if u['role']=='user' and member(c,u['id']).get('blocked'):raise Problem('Account suspended',403)
    if p=='login' and u['role']=='user':login_alert(c,u,'Password sign-in')
    age=90*86400 if a.get('remember') is True and u['role']=='user' else 604800
    t=secrets.token_hex(32);login55(c,self,u,a,t);c.execute('DELETE FROM sessions WHERE expires<=?',(now(),));c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now()+age));user=self.publicuser(u)
   self.reply({'user':user},cookie=self.cookie(t,age));return
  if m=='GET' and p=='premium-offers':
   with db() as c:
    opt=options(c)
    seconds=opt.get('end',0)-now()
    deal={'percent':opt['flash'],'seconds':seconds} if opt.get('flash',0)>0 and seconds>0 else None
    return {'offers':with_benefits(settings(c)),'flashDeal':deal}
  if m=='GET' and p=='ig-prices':
   with db() as c:return {'details':settings(c)['ig_case_details'],'prices':settings(c)['ig_case_prices']}
  if m=='GET' and p=='public':
   with db() as c:
    c.execute('BEGIN');conf=settings(c,('phone','email','notices','banner','brand','subtitle','upi_id','google_client_id','google_client_secret','google_redirect_uri','contact_alerts','payment_presets','payment_note','support_telegram','support_instagram','custom_categories'));u=self.session(c,False);rev=c.execute('SELECT rev FROM catalog_revision WHERE id=1').fetchone()[0]
    conf['notices']=[n for n in conf['notices'] if not n.get('expires_at') or n['expires_at']>now()]
    requested=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('rev',[''])[0]
    result={'config':{**{k:conf[k] for k in ('phone','email','notices','banner','brand','subtitle')},'phonepe_ready':False,'direct_enabled':direct_pay.active(c),'upi_ready':direct_pay.active(c),'payment_presets':conf['payment_presets'],'payment_note':conf['payment_note'],'support_telegram':conf['support_telegram'],'support_instagram':conf['support_instagram'],'custom_categories':conf['custom_categories'],'google_ready':False,'contact_alerts':bool(conf['contact_alerts'])},'catalog_revision':rev,'user':self.publicuser(u),'read':[],'server_time':now(),'payment_events':[]}
    result['config']['maintenance']=cfg55(c).get('stop') or options(c).get('maintenance',False)
    result['updates']=account_updates(c,u['id']) if u else []
    if u:
     ids=[n['id'] for n in conf['notices']]+['account:'+n['id'] for n in result['updates']]
     if ids:
      marks=','.join('?' for _ in ids)
      result['read']=[r[0] for r in c.execute(f'SELECT notice_id FROM notice_reads WHERE uid=? AND notice_id IN ({marks})',(u['id'],*ids))]
    if requested!=str(rev):result['services']=catalog(c)
    if u:result['payment_events']=[dict(r) for r in c.execute("SELECT id,amount,status,created,substr(payer_phone,-4) AS last4 FROM deposits WHERE uid=? AND (status='Pending' OR (status='Approved' AND celebrated=0)) ORDER BY id DESC LIMIT 30",(u['id'],))]
    return result
  if m=='POST' and p=='logout':
   with db(True) as c:
    match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''))
    if match:c.execute('DELETE FROM devices54 WHERE uid IN (SELECT uid FROM sessions WHERE hash=?)',(tokenhash(match[1]),))
    if match:c.execute('DELETE FROM sessions WHERE hash=?',(tokenhash(match[1]),));c.execute('DELETE FROM mini_sessions WHERE hash=?',(tokenhash(match[1]),))
   self.reply({'ok':True},cookie=self.cookie('',0));return
  if p.startswith('admin/'):
   with db() as c:self.session(c,admin=True)
   return self.admin(m,p[6:],a)
  with db(m=='POST') as c:
   u=self.session(c);uid=u['id']
   if p=='support-chat' and m=='GET':
    return {'messages':[dict(r) for r in c.execute('SELECT id,sender,body,created FROM (SELECT * FROM support_messages WHERE uid=? ORDER BY id DESC LIMIT 200) ORDER BY id',(uid,))]}
   if p=='support-chat' and m=='POST':
    if u['role']!='user':raise Problem('Use a customer session',403)
    body=str(a.get('body','')).strip()
    if not 1<=len(body)<=2000:raise Problem('Enter a message of 1–2000 characters')
    if c.execute("SELECT COUNT(*) FROM support_messages WHERE uid=? AND sender='customer' AND created>?",(uid,now()-60)).fetchone()[0]>=5:raise Problem('Please wait before sending more messages',429)
    mid=c.execute("INSERT INTO support_messages(uid,sender,body,created) VALUES(?,'customer',?,?)",(uid,body,now())).lastrowid
    return {'id':mid}
   if p=='premium-requests' and m=='GET':
    return {'requests':[dict(r) for r in c.execute('SELECT id,brand,name,email,total,status,created FROM premium_requests WHERE uid=? ORDER BY id DESC LIMIT 100',(uid,))]}
   if p=='premium-request' and m=='POST':
    if u['role']!='user':raise Problem('Use a customer account',403)
    req=str(a.get('request_id',''));brand=str(a.get('brand',''));email=str(a.get('email','')).strip().lower()
    if not re.fullmatch(r'[A-Za-z0-9-]{16,80}',req):raise Problem('Invalid request ID')
    old=c.execute('SELECT id,status FROM premium_requests WHERE uid=? AND request_id=?',(uid,req)).fetchone()
    if old:return dict(old)
    if brand not in PREMIUM_BRANDS or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or a.get('owner') is not True:raise Problem('Enter your own valid email and confirm authorization')
    offer=settings(c)['premium_offers'][brand];total=offer['price']
    if total<500 or a.get('quoted_cents')!=total:raise Problem('Offer unavailable or price changed',409)
    if c.execute("SELECT count(*) FROM premium_requests WHERE uid=? AND status='Pending'",(uid,)).fetchone()[0]>=10:raise Problem('Too many pending requests',409)
    oid=c.execute("INSERT INTO premium_requests(uid,brand,name,email,total,status,created,request_id) VALUES(?,?,?,?,?,'Pending',?,?)",(uid,brand,offer['name'],email,total,now(),req)).lastrowid
    credit(c,uid,-total,f'Premium request #{oid}');enqueue(c,f'New premium request #{oid} · {brand} · User #{uid} · Review in admin')
    return {'id':oid,'status':'Pending'}
   if p=='ig-cases' and m=='GET':
    return {'cases':[dict(r) for r in c.execute('SELECT id,kind,handle,account_id,email,total,paid,status,created FROM ig_cases WHERE uid=? ORDER BY id DESC LIMIT 100',(uid,))]}
   if p=='ig-case' and m=='POST':
    if u['role']!='user':raise Problem('Use a customer account',403)
    req=str(a.get('request_id',''));kind=str(a.get('kind',''));handle=str(a.get('handle','')).strip().lstrip('@');account_id=str(a.get('account_id','')).strip();email=str(a.get('email','')).strip().lower()
    if not re.fullmatch(r'[A-Za-z0-9-]{16,80}',req):raise Problem('Invalid request ID')
    old=c.execute('SELECT id,status FROM ig_cases WHERE uid=? AND request_id=?',(uid,req)).fetchone()
    if old:return dict(old)
    if kind not in IG_KINDS or a.get('owner') is not True:raise Problem('Confirm that you own or are authorized to manage this Instagram account')
    if not re.fullmatch(r'[A-Za-z0-9._]{1,30}',handle) or (account_id and not re.fullmatch(r'[0-9]{1,30}',account_id)) or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise Problem('Enter a valid Instagram username and email (account ID is optional)')
    proof,_=payment_proof(a.get('proof'))
    if not proof and kind not in AGE_KINDS:raise Problem('Upload an account screenshot, hiding passwords, codes and private messages')
    proof=proof or ''
    total=int(settings(c)['ig_case_prices'].get(kind,0));advance=total if kind in AGE_KINDS else (total+1)//2
    if total<1000 or a.get('quoted_cents')!=total:raise Problem('Service price changed or is not configured',409)
    if c.execute("SELECT COUNT(*) FROM ig_cases WHERE uid=? AND status IN ('Pending','Ready','Paid')",(uid,)).fetchone()[0]>=10:raise Problem('Too many open requests',409)
    oid=c.execute("INSERT INTO ig_cases(uid,kind,handle,account_id,email,proof,total,paid,status,created,request_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(uid,kind,handle,account_id,email,proof,total,advance,'Paid' if kind in AGE_KINDS else 'Pending',now(),req)).lastrowid
    credit(c,uid,-advance,f'Instagram assistance #{oid} advance');enqueue(c,f'New Instagram assistance #{oid} · {kind} · User #{uid} · advance ₹{advance/100:.2f} · Review in admin')
    return {'id':oid,'status':'Paid' if kind in AGE_KINDS else 'Pending'}
   if p=='ig-pay-balance' and m=='POST':
    row=c.execute('SELECT * FROM ig_cases WHERE id=? AND uid=?',(int(a['id']),uid)).fetchone()
    if not row:raise Problem('Request not found',404)
    if row['status']=='Paid':return {'ok':True}
    if row['status']!='Ready':raise Problem('Case is not ready for final payment',409)
    due=row['total']-row['paid'];credit(c,uid,-due,f'Instagram assistance #{row["id"]} remaining payment')
    c.execute("UPDATE ig_cases SET paid=total,status='Paid' WHERE id=?",(row['id'],));enqueue(c,f'Instagram assistance #{row["id"]} final payment received');return {'ok':True}
   if (m,p) in (('GET','order-help'),('POST','order-help')):
    query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
    oid=int(a.get('order',0) if m=='POST' else query.get('order',[0])[0])
    if not c.execute('SELECT 1 FROM orders WHERE id=? AND uid=?',(oid,uid)).fetchone():raise Problem('Order not found',404)
    if m=='POST':
     question=str(a.get('question','')).strip()
     if not 1<=len(question)<=1200:raise Problem('Enter a question of up to 1,200 characters')
     pending=c.execute('SELECT question FROM order_help WHERE oid=? AND reply IS NULL',(oid,)).fetchone()
     if pending and pending['question']!=question:raise Problem('A question for this order is already awaiting a reply',409)
     if not pending:c.execute('INSERT INTO order_help(oid,question,created) VALUES(?,?,?)',(oid,question,now()))
    return {'messages':[dict(r) for r in c.execute('SELECT question,created,reply,answered FROM order_help WHERE oid=? ORDER BY id DESC LIMIT 50',(oid,))]}
   if m=='POST' and p in ('payment-qr','deposit','order'):
    match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''))
    if self.headers.get('X-Notiva-Mini')=='1' or (match and c.execute('SELECT 1 FROM mini_sessions WHERE hash=?',(tokenhash(match[1]),)).fetchone()):raise Problem('Purchases and deposits are unavailable inside the Mini App',403)
   if m=='POST' and p in ('save-draft','remove-draft'):
    key=str(a.get('id',''))
    if not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',key):raise Problem('Invalid draft ID')
    if p=='remove-draft':
     c.execute('DELETE FROM order_drafts WHERE uid=? AND id=?',(uid,key))
     return {'ok':True}
    item=c.execute("SELECT * FROM services WHERE id=? AND active AND available AND lower(type)='default'",(str(a.get('service','')),)).fetchone()
    if not item:raise Problem('This service is unavailable',409)
    qty=a.get('qty');link=str(a.get('link','')).strip()
    if type(qty)!=int or not item['min']<=qty<=item['max']:raise Problem('Choose a quantity within the service limits')
    if len(link)>1000:raise Problem('The link is too long')
    if c.execute('SELECT 1 FROM orders WHERE uid=? AND request_id=?',(uid,key)).fetchone():raise Problem('This draft has already been ordered',409)
    existing=c.execute('SELECT 1 FROM order_drafts WHERE uid=? AND id=?',(uid,key)).fetchone()
    if not existing and c.execute('SELECT count(*) FROM order_drafts WHERE uid=?',(uid,)).fetchone()[0]>=20:raise Problem('Remove a draft before saving another',409)
    c.execute('INSERT OR REPLACE INTO order_drafts VALUES(?,?,?,?,?,?,?)',(uid,key,item['id'],item['alias'] or item['name'],link,qty,now()))
    return {'ok':True}
   if m=='POST' and p=='save-service':
    service=str(a.get('service',''))
    if not isinstance(a.get('saved'),bool):raise Problem('Choose save or remove')
    if a['saved']:
     if not c.execute('SELECT 1 FROM services WHERE id=? AND active AND available',(service,)).fetchone():raise Problem('Service unavailable',404)
     c.execute('INSERT OR IGNORE INTO saved_services VALUES(?,?)',(uid,service))
    else:c.execute('DELETE FROM saved_services WHERE uid=? AND service=?',(uid,service))
    return {'ok':True}
   if m=='GET' and p=='account':return {'drafts':[dict(r) for r in c.execute('SELECT id,service,name,link,qty,created FROM order_drafts WHERE uid=? ORDER BY created DESC,id',(uid,))],'saved':[r[0] for r in c.execute('SELECT service FROM saved_services WHERE uid=?',(uid,))],'ledger':[dict(r) for r in c.execute('SELECT amount,reason,created FROM ledger WHERE uid=? ORDER BY id DESC LIMIT 100',(uid,))],'user':self.publicuser(u),'orders':[dict(r,status=visible(r['status'])) for r in c.execute('SELECT o.*, (SELECT remaining FROM sales54 WHERE oid=o.id) AS remaining, (SELECT eta FROM services WHERE id=o.service) AS eta, (SELECT reply IS NOT NULL FROM order_help h WHERE h.oid=o.id ORDER BY h.id DESC LIMIT 1) AS support_answered FROM orders o WHERE uid=? ORDER BY id DESC LIMIT 200',(uid,))],'deposits':[dict(r) for r in c.execute('SELECT id,uid,amount,utr,payer_phone,status,created,reviewed_at,review_note FROM deposits WHERE uid=? ORDER BY id DESC LIMIT 200',(uid,))]}
   if m=='POST' and p=='payment-seen':
    c.execute("UPDATE deposits SET celebrated=1 WHERE uid=? AND id=? AND status='Approved'",(uid,int(a['id'])))
    return {'ok':True}
   if m=='POST' and p=='notice-read':
    ids=a.get('ids',[]); valid={n['id'] for n in settings(c)['notices']}
    valid.update('account:'+n['id'] for n in account_updates(c,uid))
    if not isinstance(ids,list) or len(ids)>160:raise Problem('Invalid notices')
    c.executemany('INSERT OR IGNORE INTO notice_reads VALUES(?,?)',[(uid,i) for i in ids if isinstance(i,str) and i in valid]);return {'ok':True}
   if m=='POST' and p=='payment-submit':
    phone=str(a.get('phone','')).strip()
    if not re.fullmatch('[6-9][0-9]{9}',phone):raise Problem('Enter the 10-digit number used to pay')
    code=str(a.get('code',''))
    q=c.execute('SELECT * FROM upi_quotes WHERE uid=? AND code=?',(uid,code)).fetchone()
    if not q:raise Problem('QR not found. Contact support if paid.')
    if q['dep']:
     return dict(c.execute('SELECT id,amount,created,status,substr(payer_phone,-4) AS last4 FROM deposits WHERE id=?',(q['dep'],)).fetchone())
    if q['created']<now()-86400:raise Problem('QR expired. Contact support if paid.')
    amount=q['amount'];created=now()
    if c.execute("SELECT 1 FROM deposits WHERE uid=? AND amount=? AND payer_phone=? AND status='Pending' AND created>?",(uid,amount,phone,created-600)).fetchone():raise Problem('Already submitted. Wait for admin review.')
    did=c.execute("INSERT INTO deposits(uid,amount,status,created,payer_phone) VALUES(?,?,'Pending',?,?)",(uid,amount,created,phone)).lastrowid
    c.execute("UPDATE upi_quotes SET dep=? WHERE code=?",(did,code))
    c.execute("INSERT INTO direct_upi(dep,code,vpa,claimed) VALUES(?,?,?,1)",(did,code,q['vpa']))
    enqueue(c,f'Notiva payment #{did} · User #{uid} · ₹{amount/100:.2f} · Paid from {phone} · Verify receipt in your bank before approving.',did)
    return dict(id=did,amount=amount,created=created,last4=phone[-4:],status='Pending')
   if m=='POST' and p=='payment-qr':
    amount=cents(a['amount'])
    if not 500<=amount<=10000000:raise Problem('Enter ₹5 to ₹100,000')
    if not direct_pay.active(c):raise Problem('UPI is not enabled',503)
    c.execute('DELETE FROM upi_quotes WHERE created<?',(now()-86400,))
    if c.execute("SELECT count(*) FROM upi_quotes WHERE uid=? AND created>?",(uid,now()-600)).fetchone()[0]>=30:raise Problem('Too many checkouts. Please wait.',429)
    code='NV'+secrets.token_hex(10).upper()
    uri=direct_pay.link(c,amount,code)
    c.execute('INSERT INTO upi_quotes(code,uid,amount,vpa,created) VALUES(?,?,?,?,?)',(code,uid,amount,direct_pay.vpa(c),now()))
    img=qrcode.make(uri);buf=io.BytesIO();img.save(buf,format='PNG')
    return dict(code=code,qr='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),uri=uri,amount=amount)
   if m=='POST' and p=='credentials':
    if u['role']!='user' or u['is_guest']:raise Problem('Create an account first',403)
    pw=str(a.get('password',''));old=str(a.get('current_password',''))
    if not 10<=len(pw)<=256 or a.get('confirm_password')!=pw:raise Problem('Use matching passwords of 10–256 characters')
    with LOCK:
     k='credentials:'+str(uid);recent=[t for t in LIMITS.get(k,[]) if t>now()-60];LIMITS[k]=recent+[now()]
     if len(recent)>=6:raise Problem('Too many attempts; try again later',429)
    match=re.search(r'notiva_session=([a-f0-9]{64})',self.headers.get('Cookie',''));sh=tokenhash(match[1])
    fresh=c.execute('SELECT 1 FROM credential_setup WHERE hash=? AND expires>?',(sh,now())).fetchone()
    if not fresh and (not 1<=len(old)<=256 or not u['password'] or not check_password(old,u['password'])):raise Problem('Enter your current password or sign in again using your linked account',403)
    c.execute('UPDATE person55 SET api=NULL,recovery=NULL WHERE uid=?',(uid,))
    claim_username(c,uid,a.get('username',''));c.execute('UPDATE users SET password=? WHERE id=?',(password(pw),uid))
    c.execute('DELETE FROM credential_setup WHERE hash IN (SELECT hash FROM sessions WHERE uid=?)',(uid,))
    c.execute('DELETE FROM mini_sessions WHERE hash IN (SELECT hash FROM sessions WHERE uid=? AND hash<>?)',(uid,sh))
    c.execute('DELETE FROM sessions WHERE uid=? AND hash<>?',(uid,sh))
    return {'user':self.publicuser(c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())}
   if m=='POST' and p=='profile':
    name=str(a['name']).strip()[:80]
    if not name:raise Problem('Name required')
    phone=str(a.get('phone',u['phone'] or '')).strip()
    if phone and not re.fullmatch(r'\+?[0-9]{10,15}',phone):raise Problem('Invalid phone number')
    if a.get('username') and a['username']!=u['username']:claim_username(c,uid,a['username'])
    consent=int(a.get('contact_consent') is True) if 'contact_consent' in a else u['contact_consent']
    username_consent=int(a.get('username_consent') is True) if 'username_consent' in a else u['username_consent']
    c.execute('UPDATE users SET name=?,phone=?,contact_consent=?,username_consent=? WHERE id=?',(name,phone,consent,username_consent,uid))
    if (consent and (phone!=u['phone'] or not u['contact_consent'])) or (username_consent and not u['username_consent']):login_alert(c,c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone(),'Contact preferences updated')
    return {'ok':True}
   if m=='POST' and p=='deposit':raise Problem('Manual deposits disabled',410)
   if m=='POST' and p=='order':
    req=str(a['request_id']);
    if not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',req):raise Problem('Invalid request ID')
    existing=c.execute('SELECT id,status FROM orders WHERE uid=? AND request_id=?',(uid,req)).fetchone()
    if existing:return dict(existing,status=visible(existing["status"]))
    s=c.execute('SELECT * FROM services WHERE id=? AND active=1 AND available=1',(str(a['service']),)).fetchone();conf=settings(c)
    if not s or s['type'].lower()!='default':raise Problem('Service unavailable')
    qty=a['qty'];link=str(a['link']).strip();parsed=urllib.parse.urlsplit(link)
    if type(qty)!=int or not s['min']<=qty<=s['max'] or len(link)>1000 or parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username:raise Problem('Invalid link or quantity')
    total=quote54(c,u,s,qty,a.get('coupon',''))['total'];provider_cost=cost54(s,qty,conf)
    if cfg55(c).get('stop'):raise Problem('Checkout paused')
    if a.get('repeat') is not True and c.execute("SELECT 1 FROM orders WHERE uid=? AND service=? AND link=? AND qty=? AND created>? AND status NOT IN ('Rejected','Refunded')",(uid,s['id'],link,qty,now()-300)).fetchone():raise Problem('Duplicate order within five minutes. Confirm to repeat.',409)
    if total<=0:raise Problem('Invalid service price')
    if total!=a.get('quoted_cents'):raise Problem('Price changed; refresh services and retry',409)
    if s['panel']==2:conf=second(c)
    manual=s['manual'] or not conf['provider_url'] or not conf['provider_key']
    oid=c.execute("INSERT INTO orders(uid,service,name,link,qty,total,status,created,request_id) VALUES(?,?,?,?,?,?,'Submitting',?,?)",(uid,s['id'],s['alias'] or s['name'],link,qty,total,now(),req)).lastrowid;credit(c,uid,-total,f'Order #{oid}')
    c.execute('DELETE FROM order_drafts WHERE uid=? AND id=?',(uid,req))
    c.execute('INSERT INTO sales54(oid,cost,route,code) VALUES(?,?,?,?)',(oid,None if manual else provider_cost,s['id'],str(a.get('coupon',''))[:30]))
    if manual:
     c.execute("UPDATE orders SET status='Manual pending' WHERE id=?",(oid,))
     enqueue(c,f'NOTIVA manual service order #{oid} · User #{uid} · ₹{total/100:.2f}')
     return {'id':oid,'status':'Processing'}
    enqueue(c,f'🛒 NOTIVA • New order #{oid}\nUser #{uid}\nService: {s["alias"] or s["name"]}\nQuantity: {qty}\nTotal: ₹{total/100:.2f}\nStatus: Submitting — check admin dashboard')
   elif m=='POST' and p=='status':
    order=c.execute('SELECT * FROM orders WHERE id=? AND uid=?',(a['id'],uid)).fetchone()
    if not order or not order['remote']:raise Problem('No provider order to refresh')
    conf=route54(c,order)
   else:raise Problem('Not found',404)
  if p=='order':
   try:
    resp=provider(conf,'add',service=s['id'][4:] if s['panel']==2 else s['id'],link=link,quantity=qty)
    if isinstance(resp,dict) and not resp.get('order') and str(resp.get('error','')).strip().lower() in ('not enough funds','not enough balance','insufficient balance','insufficient funds','service unavailable','service is disabled','service not available','invalid service id'):
     resp=backup54(oid,s,qty,link,total) or resp
    if not isinstance(resp,dict):raise RuntimeError()
    with db(True) as c:
     if c.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()['status']!='Submitting':raise RuntimeError('Order already resolved')
     if resp.get('order'):c.execute("UPDATE orders SET status='Submitted',remote=? WHERE id=?",(str(resp['order']),oid));status='Submitted'
     elif resp.get('error'):
      c.execute("UPDATE orders SET status='Manual pending' WHERE id=?",(oid,))
      c.execute('UPDATE sales54 SET cost=NULL WHERE oid=?',(oid,))
      enqueue(c,f'Order #{oid} · API rejected · Manual delivery or refund required')
     else:raise RuntimeError()
   except Exception:
    with db(True) as c:
     if c.execute("UPDATE orders SET status='Needs review' WHERE id=? AND status='Submitting'",(oid,)).rowcount:
      enqueue(c,f'Order #{oid} · API response uncertain · Check provider before delivery')
   return {'id':oid,'status':'Processing'}
  if p=='status':return {'status':visible(sync_order(conf,order))}
 def admin(self,m,p,a):
  if p=='safety' and m=='POST':
   if a.get('op')=='backup':
    with db() as c:self.session(c,admin=True)
    storage.backup(DB)
   mount=os.getenv('RAILWAY_VOLUME_MOUNT_PATH')
   with db(True) as c:
    actor=self.session(c,admin=True)
    if a.get('op')=='save-upi':
     val=str(a.get('vpa','')).strip()
     if not direct_pay.valid(val):raise Problem('Enter a valid UPI ID')
     put(c,'manual_vpa',val)
    identity=c.execute('SELECT token FROM identity60 WHERE id=1').fetchone()[0]
    count,total=c.execute("SELECT count(*),coalesce(sum(balance),0) FROM users WHERE role='user'").fetchone()
    return dict(database_id=identity,db_path=str(pathlib.Path(DB).resolve()),pinned=os.getenv('NOTIVA_DATABASE_ID','').strip()==identity,customers=count,wallet_total=total,orders=c.execute('SELECT count(*) FROM orders').fetchone()[0],active=direct_pay.active(c),vpa=direct_pay.vpa(c),health='Manual approval via admin panel or Telegram', last=storage.latest(DB),mounted=bool(mount and pathlib.Path(DB).resolve().is_relative_to(pathlib.Path(mount).resolve())))

  if p=='support-inbox' and m=='GET':
   with db() as c:
    return {'threads':[dict(r) for r in c.execute("SELECT u.id,u.name,u.username,m.body,m.created,m.sender,(SELECT count(*) FROM support_messages x WHERE x.uid=u.id AND x.sender='customer' AND x.read_by_admin=0) unread FROM users u JOIN support_messages m ON m.id=(SELECT max(id) FROM support_messages WHERE uid=u.id) ORDER BY unread DESC,m.id DESC LIMIT 200")]}
  if p=='support-thread' and m=='GET':
   uid=int(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('uid',['0'])[0])
   with db() as c:
    return {'messages':[dict(r) for r in c.execute('SELECT id,sender,body,created FROM (SELECT * FROM support_messages WHERE uid=? ORDER BY id DESC LIMIT 200) ORDER BY id',(uid,))]}
  if p in ('support-reply','support-read') and m=='POST':
   uid=int(a['uid'])
   with db(True) as c:
    actor=self.session(c,admin=True)
    if not c.execute('SELECT 1 FROM support_messages WHERE uid=?',(uid,)).fetchone():raise Problem('Conversation not found',404)
    if p=='support-reply':
     body=str(a.get('body','')).strip()
     if not 1<=len(body)<=2000:raise Problem('Enter a reply of 1–2000 characters')
     c.execute("INSERT INTO support_messages(uid,sender,body,created,read_by_admin) VALUES(?,'admin',?,?,1)",(uid,body,now()))
     c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor['id'],'support-reply',str(uid),now()))
    c.execute("UPDATE support_messages SET read_by_admin=1 WHERE uid=? AND sender='customer' AND id<=?",(uid,int(a.get('through',0))))
    return {'ok':True}

  if p=='premium-requests' and m=='GET':
   with db() as c:return {'offers':with_benefits(settings(c)),'requests':[dict(r) for r in c.execute('SELECT p.*,u.username FROM premium_requests p JOIN users u ON u.id=p.uid ORDER BY p.id DESC LIMIT 200')]}
  if p=='premium-offers' and m=='POST':
   with db(True) as c:
    self.session(c,admin=True);offers=settings(c)['premium_offers'];brand=str(a.get('brand',''))
    if brand not in PREMIUM_BRANDS:raise Problem('Invalid brand')
    name=str(a.get('name',offers[brand]['name'])).strip();description=str(a.get('description',offers[brand]['description'])).strip() or BENEFITS[brand];price=cents(a['price']) if str(a.get('price','0')) not in ('0','0.0','0.00') else 0
    if not 1<=len(name)<=100 or len(description)>500 or not (price==0 or 500<=price<=10000000):raise Problem('Use a name, description up to 500 characters and price ₹5–₹100,000 (zero disables)')
    if price and not description:raise Problem('Missing plan information')
    banner_title=str(a.get('banner_title',offers[brand].get('banner_title',''))).strip();banner_text=str(a.get('banner_text',offers[brand].get('banner_text',''))).strip()
    banner_visible=a.get('banner_visible',offers[brand].get('banner_visible',True))
    if len(banner_title)>45 or len(banner_text)>100 or type(banner_visible) is not bool:raise Problem('Banner title max 45 characters; subtitle max 100')
    offers[brand]={'name':name,'description':description,'price':price,'banner_title':banner_title,'banner_text':banner_text,'banner_visible':banner_visible};put(c,'premium_offers',offers);return {'ok':True}
  if p=='premium-review' and m=='POST':
   with db(True) as c:
    actor=self.session(c,admin=True);r=c.execute('SELECT * FROM premium_requests WHERE id=?',(int(a['id']),)).fetchone();decision=str(a.get('decision',''))
    if not r:raise Problem('Request not found',404)
    if r['status']!='Pending' or decision not in ('Completed','Refunded'):raise Problem('Invalid status transition',409)
    if decision=='Refunded':credit(c,r['uid'],r['total'],f'Premium request #{r["id"]} refund')
    c.execute('UPDATE premium_requests SET status=? WHERE id=?',(decision,r['id']));c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor['id'],'premium-review',str(r['id'])+' '+decision,now()));return {'ok':True}
  if p=='ig-cases' and m=='GET':
   with db() as c:return {'details':settings(c)['ig_case_details'],'prices':settings(c)['ig_case_prices'],'cases':[dict(r) for r in c.execute('SELECT i.id,i.uid,i.kind,i.handle,i.account_id,i.email,i.total,i.paid,i.status,i.created,u.username FROM ig_cases i JOIN users u ON u.id=i.uid ORDER BY i.id DESC LIMIT 200')]}
  if p=='ig-proof' and m=='POST':
   with db() as c:
    r=c.execute('SELECT proof FROM ig_cases WHERE id=?',(int(a['id']),)).fetchone()
    if not r or not r['proof']:raise Problem('No screenshot for this request',404)
    return {'proof':r['proof']}
  if p=='ig-prices' and m=='POST':
   with db(True) as c:
    prices={k:cents(a[k]) if str(a[k]) not in ('0','0.0','0.00') else 0 for k in IG_KINDS}
    if any(v!=0 and not 1000<=v<=10000000 for v in prices.values()):raise Problem('Set ₹10–₹100,000 or zero to disable')
    details=settings(c)['ig_case_details']
    for k in prices:
     name=str(a.get(k+'_name',details[k]['name'])).strip();desc=str(a.get(k+'_description',details[k]['description'])).strip()
     if not 1<=len(name)<=100 or not 1<=len(desc)<=500:raise Problem('Enter a service name (max 100) and description (max 500)')
     details[k]={'name':name,'description':desc}
    put(c,'ig_case_prices',prices);put(c,'ig_case_details',details);return {'ok':True}
  if p=='ig-review' and m=='POST':
   with db(True) as c:
    actor=self.session(c,admin=True);r=c.execute('SELECT * FROM ig_cases WHERE id=?',(int(a['id']),)).fetchone();decision=str(a['decision'])
    if not r:raise Problem('Request not found',404)
    if decision=='Ready' and r['status']=='Pending':pass
    elif decision=='Completed' and r['status']=='Paid':pass
    elif decision=='Refunded' and r['status'] in ('Pending','Ready','Paid'):credit(c,r['uid'],r['paid'],f'Instagram assistance #{r["id"]} refund')
    else:raise Problem('Invalid status transition',409)
    c.execute('UPDATE ig_cases SET status=? WHERE id=?',(decision,r['id']));c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor['id'],'ig-review',str(r['id'])+' '+decision,now()));return {'ok':True}
  if m=='GET' and p=='order-help':
   query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
   before=int(query.get('before',[0])[0]);answered=query.get('view',['pending'])[0]=='answered'
   with db() as c:
    rows=c.execute("""SELECT h.*,o.name FROM order_help h JOIN orders o ON o.id=h.oid
       WHERE (h.reply IS NOT NULL)=? AND (?=0 OR h.id<?) ORDER BY h.id DESC LIMIT 31""",(answered,before,before)).fetchall()
    return {'items':[dict(row) for row in rows[:30]],'more':len(rows)>30}
  if m=='POST' and p=='answer-order':
   reply=str(a.get('reply','')).strip()
   if not 1<=len(reply)<=1200:raise Problem('Enter a reply of up to 1,200 characters')
   with db(True) as c:
    actor=self.session(c,admin=True)
    changed=c.execute('UPDATE order_help SET reply=?,answered=?,actor=? WHERE id=? AND reply IS NULL',(reply,now(),actor['id'],int(a['id']))).rowcount
    if not changed:raise Problem('Request was already answered or removed. Refresh the inbox.',409)
    return {'ok':True}
  if m=='POST' and p=='reveal-secret':
   key=a.get('key')
   if key not in ('provider_key','telegram_token','telegram_admin_token','google_client_secret'):raise Problem('Unknown secret')
   with db() as c:actor=self.session(c,admin=True)
   with LOCK:
    k='reveal:'+str(actor['id']);recent=[t for t in LIMITS.get(k,[]) if t>now()-300]
    if len(recent)>=5:raise Problem('Too many reveal attempts; retry in five minutes',429)
    LIMITS[k]=recent+[now()]
   pw=str(a.get('password',''))
   if not 1<=len(pw)<=256 or not check_password(pw,actor['password']):raise Problem('Incorrect administrator password',403)
   with db(True) as c:
    self.session(c,admin=True);value=settings(c)[key];c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(actor['id'],'reveal-secret',key,now()))
   return {'value':value}
  if m=='POST' and p=='telegram-commands':
   with db() as c:conf=admin_bot(settings(c))
   if not conf['telegram_token']:raise Problem('Configure the separate admin bot token first')
   if not conf['telegram_controls'] or not re.fullmatch(r'[1-9][0-9]{0,19}',conf['telegram_chat_id']):raise Problem('Enable private admin bot controls first')
   try:
    tg_api(conf,'setMyCommands',scope={'type':'chat','chat_id':int(conf['telegram_chat_id'])},commands=[{'command':k,'description':v} for k,v in [('admin','Admin dashboard'),('stats','Business stats'),('visitors','Traffic'),('users','Customer totals'),('pending','Pending payments'),('orders','Recent orders'),('queue','Delivery queue'),('services','Catalog summary'),('help','Admin help')]])
    tg_admin_view(conf,conf['telegram_chat_id'],'admin')
   except Exception:raise Problem('Telegram command configuration failed',502)
   return {'ok':True}
  if m=='GET' and p=='analytics':
   with db() as c:return {'summary':tg_stats(c),'days':[dict(r) for r in c.execute('SELECT * FROM visit_counts ORDER BY day DESC LIMIT 30')]}
  if m=='POST' and p=='telegram-menu':raise Problem('Customer bot removed',410)
  if False:
   with db() as c:conf=settings(c)
   if not conf['telegram_mini_enabled']:raise Problem('Enable Mini App first')
   try:
    tg_api(conf,'setChatMenuButton',menu_button={'type':'web_app','text':'Open NOTIVA','web_app':{'url':conf['telegram_app_url']}})
    tg_api(conf,'setMyCommands',commands=[{'command':k,'description':v} for k,v in CUSTOMER_COMMANDS])
   except Exception:raise Problem('Telegram menu setup failed',502)
   return {'ok':True}
  if m=='GET' and p=='workload':
   with db() as c:return admin_workload(c,now()-600)
  if m=='GET' and p=='dashboard':
   with db() as c:
    c.execute('BEGIN')
    query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
    queue=query.get('queue',[''])[0];after=max(0,int(query.get('after',[0])[0]));cutoff=now()-600
    orders_sql="SELECT o.*,(SELECT route FROM sales54 WHERE oid=o.id) AS fulfilment,u.email FROM orders o JOIN users u ON u.id=o.uid"
    deposits_sql="SELECT (SELECT code FROM direct_upi WHERE dep=d.id) AS upi_code,(SELECT claimed FROM direct_upi WHERE dep=d.id) AS claimed,(SELECT utr FROM fammatches WHERE dep=d.id) AS matched,d.id,d.uid,d.amount,d.utr,d.payer_phone,d.status,d.created,d.reviewed_at,d.review_note,(d.proof IS NOT NULL) AS has_proof,u.email FROM deposits d JOIN users u ON u.id=d.uid"
    if queue=='orders':
     orders=c.execute(orders_sql+" WHERE o.id>? AND (o.status IN ('Needs review','Manual pending','Failed','Cancelled','Partial') OR (o.status='Submitting' AND o.created<=?)) ORDER BY o.id LIMIT 51",(after,cutoff)).fetchall()
    else:orders=c.execute(orders_sql+" ORDER BY o.id DESC LIMIT 500").fetchall()
    if queue=='payments':
     deposits=c.execute(deposits_sql+" WHERE d.id>? AND d.status='Pending' ORDER BY d.id LIMIT 51",(after,)).fetchall()
    else:deposits=c.execute(deposits_sql+" ORDER BY d.id DESC LIMIT 500").fetchall()
    more=(queue=='orders' and len(orders)>50) or (queue=='payments' and len(deposits)>50)
    conf=settings(c);two=second(c);conf.update(panel2_url=two['provider_url'],panel2_fx=two['fx'],panel2_key='');conf['secret_status']={k:bool(conf[k]) for k in ('provider_key','telegram_token','telegram_admin_token','google_client_secret')};conf['provider_key']='' ;conf['key_configured']=bool(settings(c)['provider_key']);conf['telegram_configured']=bool(conf['telegram_admin_token'] and conf['telegram_chat_id']);conf['telegram_token']='';conf['telegram_admin_token']='';conf['google_configured']=google_config(conf);conf['google_client_secret']='';return {'fam':('Direct UPI'),'config':conf,'services':catalog(c,True),'users':[dict(r) for r in c.execute('SELECT id,name,username,email,phone,role,balance,created,telegram_id,telegram_username FROM users ORDER BY id DESC')],'workload':admin_workload(c,cutoff),'queue_more':more,'orders':[dict(r) for r in (orders[:50] if queue=='orders' else orders)],'deposits':[dict(r) for r in (deposits[:50] if queue=='payments' else deposits)]}
  if m=='GET' and p.startswith('proof/'):
   with db() as c:
    d=c.execute('SELECT proof FROM deposits WHERE id=?',(int(p.split('/')[1]),)).fetchone()
    if not d or not d['proof']:raise Problem('Screenshot not found',404)
    return {'proof':d['proof']}
  if m=='GET' and p=='stars-history':
   with db() as c:return {'payments':[dict(r) for r in c.execute('SELECT uid,tid,stars,amount,charge,paid FROM star_invoices WHERE paid IS NOT NULL ORDER BY paid DESC LIMIT 200')]}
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
   with db() as c:conf=admin_bot(settings(c))
   try:telegram_send(conf,'✅ NOTIVA • Telegram alerts connected.')
   except Exception:raise Problem('Telegram test failed. Check token, chat ID and bot permissions.',502)
   return {'ok':True}
  if m=='POST' and p=='telegram-retry':
   with db(True) as c:c.execute('UPDATE telegram_outbox SET attempts=0,next_try=?,error=NULL WHERE sent IS NULL',(now(),))
   return {'ok':True}
  if m=='POST' and p=='sync':
   panel=2 if a.get('panel')==2 else 1
   with db() as c:conf=second(c) if panel==2 else settings(c);base=settings(c)['fx']
   items=provider(conf,'services')
   if not isinstance(items,list) or not items:raise Problem('Provider returned no service list',502)
   parsed=[]
   for s in items:
    try:
     sid=str(s['service']);name=str(s['name'])[:300];cat=str(s.get('category',''))[:200];rate=str(decimalval(s['rate'],'.000001',10000000));mi=int(s['min']);ma=int(s['max']);typ=str(s.get('type','Default'))[:100]
     if not sid or sid.startswith('manual-') or len(sid)>100 or not 1<=mi<=ma<=100000000:continue
     if sid.startswith('p2::'):continue
     if panel==2:
      sid='p2::'+sid
      rate=str(D(rate)*D(conf['fx']))
     eta=next((str(s[k]).strip()[:75] for k in ('average_time','avg_time','estimated_time','eta','completion_time') if s.get(k)), '')
     parsed.append((sid,name,cat,platform(cat+' '+name),rate,mi,ma,typ,panel,eta))
    except (Problem,ValueError,KeyError,TypeError):continue
   if not parsed:raise Problem('No compatible services found',502)
   with db(True) as c:
    if any(c.execute('SELECT 1 FROM services WHERE id=? AND panel<>?',(r[0],panel)).fetchone() for r in parsed):raise Problem('Conflicting legacy service ID')
    c.execute('UPDATE services SET available=0 WHERE manual=0 AND panel=?',(panel,))
    c.executemany('INSERT INTO services(id,name,category,platform,rate,min,max,type,panel,eta) VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,category=excluded.category,platform=excluded.platform,rate=excluded.rate,min=excluded.min,max=excluded.max,type=excluded.type,eta=excluded.eta,available=1',parsed)
   return {'count':len(parsed)}
  if m!='POST':raise Problem('Not found',404)
  with db(True) as c:
   if p=='settings':
    old=settings(c)
    if 'panel2_url' in a and str(a['panel2_url']).strip():
     two=second(c);url=str(a['panel2_url']).strip();key=str(a.get('panel2_key','')).strip() or two['provider_key']
     fx=str(decimalval(a.get('panel2_fx') or '1','.000001',1000000))
     if not key or not url.startswith('https://') or len(key)>2000 or len(url)>1000:raise Problem('Enter Panel 2 HTTPS URL and key')
     if two['provider_url'] and two['provider_url']!=url:raise Problem('Panel 2 URL locked to preserve order routing')
     c.execute('DELETE FROM panel2');c.execute('INSERT INTO panel2 VALUES(?,?,?)',(url,key,fx))
     if fx!=two['fx']:c.execute('UPDATE services SET available=0 WHERE panel=2')
    for k in ('telegram_mini_enabled','telegram_controls','visitor_summary','visitor_alerts'):
     if k in a:put(c,k,a[k] is True)
    if 'telegram_app_url' in a:
     url=str(a['telegram_app_url']).strip();u=urllib.parse.urlsplit(url)
     if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):raise Problem('Enter HTTPS storefront URL')
     put(c,'telegram_app_url',url)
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
    if a.get('telegram_clear') is True:put(c,'telegram_admin_token','');put(c,'stars_enabled',False);put(c,'telegram_token','');put(c,'telegram_chat_id','');put(c,'telegram_controls',False);put(c,'telegram_mini_enabled',False);put(c,'visitor_summary',False);put(c,'visitor_alerts',False)
    else:
     token=str(a.get('telegram_token','')).strip();chat=str(a.get('telegram_chat_id',old['telegram_chat_id'])).strip()
     if token and not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',token):raise Problem('Invalid Telegram bot token format')
     if chat and not re.fullmatch(r'-?[0-9]{1,20}',chat):raise Problem('Use a numeric Telegram chat ID')
     if token:
      if old['telegram_token'] and token.split(':')[0]!=old['telegram_token'].split(':')[0] and c.execute('SELECT 1 FROM star_invoices WHERE paid IS NULL AND expires>? LIMIT 1',(now(),)).fetchone():raise Problem('Resolve open Stars invoices before switching customer bots')
      put(c,'telegram_token',token)
     put(c,'telegram_chat_id',chat)
    if 'telegram_admin_token' in a and str(a['telegram_admin_token']).strip():
     admin_token=str(a['telegram_admin_token']).strip()
     if not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',admin_token):raise Problem('Invalid admin bot token')
     put(c,'telegram_admin_token',admin_token)
    if a.get('admin_bot_clear') is True:put(c,'telegram_admin_token','');put(c,'stars_enabled',False)
    current=settings(c)
    if current['telegram_admin_token'] and current['telegram_admin_token'].split(':')[0]==current['telegram_token'].split(':')[0]:raise Problem('Customer and admin bots must be different bots')
    put(c,'stars_enabled',False)
    if settings(c)['telegram_admin_token'] and not re.fullmatch(r'[1-9][0-9]{0,19}',settings(c)['telegram_chat_id']):raise Problem('Admin bot requires your private numeric chat ID')
    if settings(c)['telegram_controls'] and not re.fullmatch(r'[1-9][0-9]{0,19}',settings(c)['telegram_chat_id']):raise Problem('Bot controls require your private numeric Telegram user/chat ID')
    if 'payment_presets' in a:
     raw=str(a['payment_presets']).strip().split(',')
     if not 1<=len(raw)<=4 or any(not re.fullmatch(r'[0-9]{1,6}',x.strip()) for x in raw):raise Problem('Enter 1–4 whole rupee amounts separated by commas')
     vals=sorted(set(int(x) for x in raw))
     if any(not 5<=v<=100000 for v in vals):raise Problem('Quick amounts must be ₹5–₹100,000')
     put(c,'payment_presets',','.join(map(str,vals)))
    if 'payment_note' in a:
     val=str(a['payment_note']).strip()
     if len(val)>300:raise Problem('Payment instructions must be under 300 characters')
     put(c,'payment_note',val)
    if 'upi_id' in a:
     val=str(a['upi_id']).strip()
     if val and not re.fullmatch(r'[A-Za-z0-9._-]{2,100}@[A-Za-z0-9.-]{2,64}',val):raise Problem('Enter a valid UPI ID, e.g. name@bank')
     put(c,'upi_id',val)
    if 'upi_name' in a:
     val=str(a['upi_name']).strip()
     if not 1<=len(val)<=80:raise Problem('Enter a UPI payee name')
     put(c,'upi_name',val)
    for k in ('support_telegram','support_instagram'):
     if k in a:
      val=str(a[k]).strip().lstrip('@')
      if val and not re.fullmatch(r'[A-Za-z0-9_.]{1,32}',val):raise Problem('Enter a valid social handle')
      put(c,k,val)
    for k in ('phone','email','banner','brand','subtitle','provider_url','provider_key'):
     if k not in a:continue
     val=str(a[k]).strip()
     if k=='provider_key' and not val:continue
     if len(val)>1000:raise Problem('Setting too long')
     if k=='provider_url' and val:
      u=urllib.parse.urlsplit(val)
      if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443):raise Problem('Use a public HTTPS API URL')
      if old[k]!=val and c.execute('SELECT 1 FROM orders WHERE remote IS NOT NULL OR status IN (\'Submitting\',\'Needs review\') LIMIT 1').fetchone():raise Problem('Cannot switch provider URL while existing provider orders are stored')
     if k=='provider_url' and old[k]!=val:c.execute('UPDATE services SET available=0 WHERE manual=0 AND panel=1')
     put(c,k,val)
    for k,lo,hi in [('fx','.000001',100000),('markup_percent',0,10000),('markup_fixed',0,1000000)]:
     if k in a:put(c,k,str(decimalval(a[k],lo,hi)))
    if 'qr' in a:
     qr=str(a['qr']);
     if qr and not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',qr):raise Problem('Upload a PNG, JPEG or WebP QR image')
     if len(qr)>2000000:raise Problem('QR image too large')
     put(c,'qr',qr)
   elif p=='custom-category':
    plat=str(a.get('platform','')).strip();cat=str(a.get('category','')).strip()
    if not 1<=len(plat)<=60 or not 1<=len(cat)<=60 or plat in ('Home','Wallet','History','Profile','Support','Account assistance','Notifications','Order drafts','Compare services','Saved services','Invite','Wallet activity','Payment details','Order support') or cat=='All':raise Problem('Invalid category or platform name')
    entries=settings(c)['custom_categories'];entries=[e for e in entries if (e['platform'],e['category'])!=(plat,cat)]
    if not a.get('remove'):
     if len(entries)>=100:raise Problem('Maximum 100 custom categories')
     entries.append({'platform':plat,'category':cat})
    put(c,'custom_categories',entries)
   elif p=='manual-service':
    sid=str(a.get('id','')).strip();name=str(a.get('name','')).strip();plat=str(a.get('platform','')).strip();cat=str(a.get('category','')).strip();detail=str(a.get('detail','')).strip()
    if not 1<=len(name)<=150 or not 1<=len(plat)<=60 or not 1<=len(cat)<=60 or len(detail)>300 or cat=='All' or plat in ('Home','Wallet','History','Profile','Support','Account assistance','Notifications','Order drafts','Compare services','Saved services','Invite','Wallet activity','Payment details','Order support'):raise Problem('Invalid service details')
    price=str(decimalval(a['rate'],'.01',100000000));mi=int(a.get('min',1));ma=int(a.get('max',1))
    if not 1<=mi<=ma<=100000000:raise Problem('Invalid quantity range')
    logo=None
    if a.get('logo'):
     logo,_=payment_proof(a['logo'])
     if len(logo)>180000:raise Problem('Logo must be under 120 KB')
    if sid:
     if not c.execute('SELECT 1 FROM services WHERE id=? AND manual=1',(sid,)).fetchone():raise Problem('Manual service not found',404)
     c.execute('UPDATE services SET name=?,alias=NULL,category=?,platform=?,custom_platform=NULL,custom_category=?,rate=?,override=?,min=?,max=?,active=?,logo=CASE WHEN ? THEN ? ELSE logo END WHERE id=?',(name,detail or cat,plat,cat,price,price,mi,ma,int(a.get('active',True) is True),'logo' in a,logo,sid))
    else:
     sid='manual-'+secrets.token_hex(8)
     c.execute("INSERT INTO services(id,name,category,platform,rate,min,max,type,active,override,manual,custom_category,logo) VALUES(?,?,?,?,?,?,?,'Default',?,?,1,?,?)",(sid,name,detail or cat,plat,price,mi,ma,int(a.get('active',True) is True),price,cat,logo))
    a['id']=sid
   elif p=='service-meta':
    sid=str(a['id']);cat=str(a.get('category','')).strip();plat=str(a.get('platform','')).strip()
    if len(cat)>60 or len(plat)>60 or cat=='All' or plat in ('Home','Wallet','History','Profile','Support','Account assistance','Notifications','Order drafts','Compare services','Saved services','Invite','Wallet activity','Payment details','Order support'):raise Problem('Invalid category or platform')
    logo=None
    if a.get('logo'):
     logo,_=payment_proof(a['logo'])
     if len(logo)>180000:raise Problem('Logo must be under 120 KB')
    if not c.execute('UPDATE services SET custom_category=?,custom_platform=?,logo=CASE WHEN ? THEN ? ELSE logo END WHERE id=?',(cat or None,plat or None,'logo' in a,logo,sid)).rowcount:raise Problem('Service not found',404)
   elif p=='manual-review':
    order=c.execute("SELECT * FROM orders WHERE id=?",(int(a['id']),)).fetchone();decision=a['decision']
    if not order or order['status'] not in ('Manual pending','Needs review','Failed','Cancelled','Partial','Submitted','Pending','Processing','In progress','In Progress','Inprogress') or decision not in ('Completed','Refunded') or (decision=='Refunded' and order['remote'] and order['status'] not in ('Failed','Cancelled','Partial')):raise Problem('Only pending manual orders can be resolved',409)
    if decision=='Refunded':credit(c,order['uid'],order['total'],f'Manual refund #{order["id"]}')
    c.execute('UPDATE orders SET status=? WHERE id=?',(decision,order['id']))
   elif p=='bulk-service':
    ids=a.get('ids',[])
    if not isinstance(ids,list) or not 1<=len(ids)<=1000 or any(not isinstance(i,str) for i in ids):raise Problem('Select up to 1,000 services')
    c.executemany('UPDATE services SET active=? WHERE id=?',[(int(a.get('active') is True),i) for i in ids])
   elif p in ('wallet-credit','wallet-debit'):
    target=int(a['id']);amount=cents(a['amount']);reason=str(a.get('reason','')).strip();req=str(a.get('request_id',''))
    if not 1<=amount<=10000000 or not 1<=len(reason)<=180 or not re.fullmatch(r'[A-Za-z0-9-]{16,80}',req):raise Problem('Enter valid amount, reason and request ID')
    if not c.execute("SELECT 1 FROM users WHERE id=? AND role='user'",(target,)).fetchone():raise Problem('Customer not found',404)
    if c.execute('SELECT 1 FROM admin_wallet_credits WHERE request_id=?',(req,)).fetchone():return {'ok':True}
    if p=='wallet-debit':amount=-amount
    c.execute('INSERT INTO admin_wallet_credits(request_id,uid,amount) VALUES(?,?,?)',(req,target,amount))
    credit(c,target,amount,('Admin debit: ' if amount<0 else 'Admin credit: ')+reason)
   elif p=='notice':
    conf=settings(c);title=str(a['title']).strip()[:120];msg=str(a['message']).strip()[:2000]
    if not title or not msg:raise Problem('Title and message required')
    duration=int(a.get('duration_minutes') or 0)
    if not 0<=duration<=43200:raise Problem('Broadcast duration must be 0–43200 minutes')
    notices=[{'id':secrets.token_hex(12),'title':title,'message':msg,'date':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'expires_at':now()+duration*60 if duration else None}]+conf['notices'];put(c,'notices',notices[:100])
   elif p=='delete-notice':put(c,'notices',[n for n in settings(c)['notices'] if n['id']!=a['id']])
   elif p=='service':
    sid=str(a['id']);override=None if a.get('override','')=='' else str(decimalval(a['override'],'.01',100000000));alias=str(a.get('alias','')).strip()[:300];r=c.execute('UPDATE services SET active=?,override=?,alias=? WHERE id=?',(1 if a.get('active') is True else 0,override,alias,sid))
    if not r.rowcount:raise Problem('Service not found',404)
   elif p=='deposit':
    actor=self.session(c,admin=True)['id'];deposit_decision(c,int(a['id']),a['decision'],actor,'web-deposit',a.get('note',''),a.get('bank_reference',''))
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
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
def b64v(b):return base64.urlsafe_b64encode(b).decode().rstrip('=')
def setup54(c):
 c.executescript("""
 CREATE TABLE IF NOT EXISTS options54(id INTEGER PRIMARY KEY,body TEXT,secret TEXT);
 CREATE TABLE IF NOT EXISTS members54(uid INTEGER PRIMARY KEY,vip INTEGER DEFAULT 0,discount INTEGER DEFAULT 0,blocked INTEGER DEFAULT 0,seen INTEGER DEFAULT 0,day INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS sales54(oid INTEGER PRIMARY KEY,cost INTEGER,route TEXT,remaining INTEGER,code TEXT,share TEXT,expires INTEGER);
 CREATE TABLE IF NOT EXISTS jobs54(id INTEGER PRIMARY KEY,oid INTEGER,kind TEXT,state TEXT DEFAULT 'Pending',UNIQUE(oid,kind));
 CREATE TABLE IF NOT EXISTS devices54(endpoint TEXT PRIMARY KEY,uid INTEGER,body TEXT);
 CREATE TABLE IF NOT EXISTS alerts54(id INTEGER PRIMARY KEY,uid INTEGER,body TEXT);
 CREATE TRIGGER IF NOT EXISTS changed54 AFTER UPDATE OF status ON orders WHEN new.status!=old.status BEGIN
 INSERT INTO alerts54(uid,body) SELECT new.uid,'Order #NV'||new.id||' · '||new.status WHERE new.status IN ('Completed','Refunded','Partial','Cancelled','Failed') AND EXISTS(SELECT 1 FROM devices54 WHERE uid=new.uid);
 INSERT OR IGNORE INTO order_times SELECT new.id,new.service,max(1,strftime('%s','now')-new.created) WHERE new.status='Completed';
 UPDATE jobs54 SET state='Closed' WHERE oid=new.id AND kind='Cancel' AND new.status IN ('Completed','Refunded');
 END;
 """)
 c.execute("UPDATE jobs54 SET state='Pending' WHERE state='Sending'")
 c.execute("INSERT OR IGNORE INTO options54 VALUES(1,'{}',?)",(b64v(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32,'big')),))
def options(c):return json.loads(c.execute('SELECT body FROM options54').fetchone()[0])
def member(c,uid):return dict(c.execute('SELECT * FROM members54 WHERE uid=?',(uid,)).fetchone() or {})
def day54():return (now()+19800)//86400
def cost54(s,qty,conf):
 if s['manual'] or s['rate'] is None:return None
 return int((D(s['rate'])*qty*(1 if s['panel']==2 else D(conf['fx']))/10).quantize(D(1),rounding=ROUND_CEILING))
def quote54(c,u,s,q,code):
 if type(q)!=int or not s['min']<=q<=s['max']:raise Problem('Invalid quantity')
 opt=options(c);v=member(c,u['id'])
 base=int((sale(s,settings(c))*q/10).quantize(D(1),rounding=ROUND_CEILING))
 code=str(code).strip().upper()
 if code and (code!=opt.get('coupon') or not opt.get('promo')):raise Problem('Invalid coupon')
 choices={'Standard':0,'Member':v.get('discount',0),'VIP':opt.get('vip',0) if v.get('vip') else 0,'Coupon':opt.get('promo',0) if code else 0,'Bulk':opt.get('bulk',0) if 0<opt.get('minimum',0)<=q else 0,'Flash':opt.get('flash',0) if now()<opt.get('end',0) else 0}
 return discount55(c,u,s,q,base,choices)
def route54(c,o):
 x=c.execute('SELECT route FROM sales54 WHERE oid=?',(o['id'],)).fetchone()
 return second(c) if ((x and x[0]) or o['service']).startswith('p2::') else settings(c)
def backup54(oid,s,qty,link,total):
 with db(True) as c:
  sid=options(c).get('routes',{}).get(s['id'])
  other=c.execute('SELECT * FROM services WHERE id=? AND available=1 AND active=1 AND manual=0 AND panel!=? AND min<=? AND max>=?',(sid,s['panel'],qty,qty)).fetchone()
  if not other or other['type'].lower()!='default':return {}
  options55=cfg55(c);cost=cost54(other,qty,settings(c))
  if cost is None or cost>total-total*options55.get('cash',0)//100-total*options55.get('loyal',0)//100:return {}
  conf=second(c) if other['panel']==2 else settings(c)
  if not conf['provider_key'] or not conf['provider_url']:return {}
  c.execute('UPDATE sales54 SET route=?,cost=? WHERE oid=?',(sid,cost,oid))
 return provider(conf,'add',service=sid[4:] if other['panel']==2 else sid,link=link,quantity=qty)
def report54(c):
 result={}
 day=day54()
 for label,start in [('Today',day),('Week',day-(day+3)%7),('Month',day-int(time.strftime('%d',time.gmtime(now()+19800)))+1)]:
  row=c.execute("""SELECT count(*),coalesce(sum(total),0),coalesce(sum(total-cost),0),count(*)-count(cost) FROM orders LEFT JOIN sales54 ON oid=orders.id WHERE status='Completed' AND created>=?""",(start*86400-19800,)).fetchone()
  result[label]=list(row)
 return result
def desk54(h,m,p,a):
 with db(m=='POST') as c:
  opt=options(c)
  if p=='track54':
   o=c.execute("SELECT o.id,o.status,o.qty,x.remaining,s.eta FROM sales54 x JOIN orders o ON o.id=x.oid LEFT JOIN services s ON s.id=o.service WHERE x.share=? AND expires>?",(tokenhash(str(a['token'])),now())).fetchone()
   if not o:raise Problem('Tracking link expired or revoked',404)
   return dict(o,status=visible(o['status']))
  admin=p=='admin/desk54'
  u=h.session(c,admin=admin);uid=u['id'];op=a.get('op','')
  if admin:
   if m=='GET':
    return dict(options=opt,stats=report54(c),online=c.execute('SELECT count(*) FROM members54 WHERE seen>? AND blocked=0',(now()-90,)).fetchone()[0],jobs=[dict(r) for r in c.execute("SELECT j.*,o.uid,o.name,o.remote,o.link,o.status,x.route FROM jobs54 j JOIN orders o ON o.id=j.oid LEFT JOIN sales54 x ON x.oid=o.id WHERE state='Pending'")],members=[dict(r) for r in c.execute('SELECT uid,vip,discount,blocked FROM members54 WHERE vip OR discount OR blocked')],backup=storage.latest(DB))
   if op=='settings':
    cfg={k:int(a.get(k) or 0) for k in ('vip','promo','bulk','flash','first','minimum','end')}
    if any(not 0<=cfg[k]<=90 for k in ('vip','promo','bulk','flash','first')) or not 0<=cfg['minimum']<=10**9 or not 0<=cfg['end']<=4102444800:raise Problem('Check discount or expiry')
    cfg.update(auto_refill=a.get('auto_refill') is True,daily=cents(a.get('daily') or '0'),coupon=str(a.get('coupon','')).strip().upper(),maintenance=a.get('maintenance')==True,routes={})
    if cfg['daily']>100000 or not re.fullmatch('[A-Z0-9_-]{0,30}',cfg['coupon']):raise Problem('Check daily reward or coupon')
    for line in a.get('routes','').splitlines():
     if not line.strip():continue
     x,y=line.split()
     if c.execute("SELECT count(distinct panel) FROM services WHERE id IN (?,?) AND manual=0 AND lower(type)='default'",(x,y)).fetchone()[0]!=2:raise Problem('Map existing services on different panels')
     cfg['routes'][x]=y
    c.execute('UPDATE options54 SET body=?',(json.dumps(cfg),))
   elif op=='member':
    target=int(a['id']);d=int(a.get('discount') or 0)
    if not 0<=d<=90 or not c.execute("SELECT 1 FROM users WHERE id=? AND role='user'",(target,)).fetchone():raise Problem('Check customer ID and discount')
    c.execute('INSERT INTO members54(uid,vip,discount,blocked) VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET vip=excluded.vip,discount=excluded.discount,blocked=excluded.blocked',(target,int(bool(a.get('vip'))),d,int(bool(a.get('blocked')))))
    if a.get('blocked'):
     c.execute('DELETE FROM sessions WHERE uid=?',(target,));c.execute('DELETE FROM devices54 WHERE uid=?',(target,))
   elif op=='job':
    j=c.execute("SELECT j.*,o.status,o.uid,o.total FROM jobs54 j JOIN orders o ON o.id=j.oid WHERE j.id=? AND state='Pending'",(int(a['id']),)).fetchone()
    if not j:raise Problem('Already handled')
    if a['accept'] and j['kind']=='Cancel':
     if j['status'] in ('Completed','Refunded','Rejected','Submitting'):raise Problem('Check order status')
     credit(c,j['uid'],j['total'],f"Cancellation #{j['oid']}")
     c.execute("UPDATE orders SET status='Refunded' WHERE id=?",(j['oid'],))
    c.execute('UPDATE jobs54 SET state=? WHERE id=?',('Done' if a['accept'] else 'Declined',j['id']))
   elif op=='cost':
    if not c.execute("SELECT 1 FROM orders WHERE id=?",(int(a['id']),)).fetchone():raise Problem('Unknown order')
    c.execute('INSERT INTO sales54(oid,cost) VALUES(?,?) ON CONFLICT(oid) DO UPDATE SET cost=excluded.cost',(int(a['id']),cents(a['cost'])))
   else:raise Problem('Invalid operation')
   c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(uid,'desk-'+op,str(a.get('id','')),now()))
   return {'ok':True}
  if m=='GET':
   key=c.execute('SELECT secret FROM options54').fetchone()[0]
   pub=ec.derive_private_key(int.from_bytes(base64.urlsafe_b64decode(key+'='),'big'),ec.SECP256R1()).public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)
   return dict(key=b64v(pub),member=member(c,uid),day=day54(),offers={k:v for k,v in opt.items() if k not in ('coupon','routes')},jobs=[dict(r) for r in c.execute('SELECT oid,kind,state FROM jobs54 JOIN orders ON orders.id=oid WHERE uid=? ORDER BY jobs54.id DESC LIMIT 100',(uid,))])
  if op=='pulse':
   c.execute('INSERT INTO members54(uid,seen) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET seen=excluded.seen',(uid,now()))
  elif op=='quote':
   s=c.execute('SELECT * FROM services WHERE id=? AND active AND available',(a['service'],)).fetchone()
   if not s:raise Problem('Unavailable')
   return quote54(c,u,s,a['qty'],a.get('coupon',''))
  elif op=='daily':
   if not opt.get('daily') or u['is_guest'] or member(c,uid).get('day',0)>=day54():raise Problem('Not eligible today')
   c.execute('INSERT INTO members54(uid,day) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET day=excluded.day',(uid,day54()))
   credit(c,uid,opt['daily'],'Daily check-in')
  elif op=='ledger':return dict(rows=[dict(r) for r in c.execute('SELECT * FROM ledger WHERE uid=? AND id<? ORDER BY id DESC LIMIT 50',(uid,int(a.get('before') or 2**62)))])
  elif op=='device':
   sub=a['sub'];url=sub['endpoint']
   if not re.fullmatch(r'https://(?:fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|web\.push\.apple\.com)/[a-zA-Z0-9:_/=.~-]{1,3000}',url) or len(json.dumps(sub))>5000:raise Problem('Unsupported push service')
   if a.get('remove'):c.execute('DELETE FROM devices54 WHERE endpoint=? AND uid=?',(url,uid))
   else:c.execute('INSERT OR REPLACE INTO devices54 VALUES(?,?,?)',(url,uid,json.dumps(dict(endpoint=url,keys={k:sub['keys'][k] for k in ('auth','p256dh')}))))
  else:
   o=c.execute('SELECT * FROM orders WHERE id=? AND uid=?',(int(a['id']),uid)).fetchone()
   if not o:raise Problem('Order not found')
   if op in ('share','revoke'):
    t=secrets.token_urlsafe(32) if op=='share' else ''
    c.execute('INSERT INTO sales54(oid,share,expires) VALUES(?,?,?) ON CONFLICT(oid) DO UPDATE SET share=excluded.share,expires=excluded.expires',(o['id'],tokenhash(t) if t else None,now()+604800))
    return {'token':t}
   if not ((op=='Refill' and o['status']=='Completed') or (op=='Cancel' and o['status'] in ('Processing','Submitted','Manual pending','Needs review','Pending','In progress','In Progress'))):raise Problem('Request unavailable')
   if not c.execute('INSERT OR IGNORE INTO jobs54(oid,kind) VALUES(?,?)',(o['id'],op)).rowcount:raise Problem('Request already sent')
   if op=='Refill' and opt.get('auto_refill') and o['remote']:
    c.execute("UPDATE jobs54 SET state='Sending' WHERE oid=? AND kind='Refill'",(o['id'],))
    return dict(send=True,conf=route54(c,o),remote=o['remote'])
   enqueue(c,f"{op} request for order #{o['id']} · Check admin")
  return {'ok':True}
def push54():
 from pywebpush import webpush
 while True:
  try:
   with db() as c:
    r=c.execute('SELECT * FROM alerts54 ORDER BY id LIMIT 1').fetchone()
    if r:
     devices=c.execute('SELECT * FROM devices54 WHERE uid=?',(r['uid'],)).fetchall()
     key=c.execute('SELECT secret FROM options54').fetchone()[0]
   if r:
    for dev in devices:
     try:webpush(subscription_info=json.loads(dev['body']),data=r['body'],vapid_private_key=key,vapid_claims={'sub':'https://notiva.online'},timeout=8)
     except Exception as e:
      if getattr(getattr(e,'response',None),'status_code',0) in (404,410):
       with db(True) as c:c.execute('DELETE FROM devices54 WHERE endpoint=?',(dev['endpoint'],))
      else:print('Push delivery failed',flush=True)
    with db(True) as c:c.execute('DELETE FROM alerts54 WHERE id=?',(r['id'],))
  except Exception:print('Push queue unavailable',flush=True)
  time.sleep(3)

import direct_pay
import pyotp
def install55(c):
 c.executescript("""
 CREATE TABLE IF NOT EXISTS shop55(id INTEGER PRIMARY KEY,opts TEXT);
 INSERT OR IGNORE INTO shop55 VALUES(1,'{}');
 CREATE TABLE IF NOT EXISTS person55(uid INTEGER PRIMARY KEY,reseller INTEGER DEFAULT 0,staff INTEGER DEFAULT 0,discount INTEGER DEFAULT 0,api TEXT UNIQUE,recovery TEXT UNIQUE,otp TEXT,pending TEXT,laststep INTEGER DEFAULT 0,points INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS sessions55(hash TEXT PRIMARY KEY,uid INTEGER,device TEXT,created INTEGER);
 CREATE TABLE IF NOT EXISTS notes55(id INTEGER PRIMARY KEY,uid INTEGER,msg TEXT,created INTEGER);
 CREATE TABLE IF NOT EXISTS gifts55(hash TEXT PRIMARY KEY,value INTEGER,uid INTEGER);
 CREATE TABLE IF NOT EXISTS tickets55(id INTEGER PRIMARY KEY,uid INTEGER,body TEXT,reply TEXT,created INTEGER);
 CREATE TABLE IF NOT EXISTS reviews55(oid INTEGER PRIMARY KEY,service TEXT,stars INTEGER,body TEXT);
 CREATE TABLE IF NOT EXISTS plans55(id INTEGER PRIMARY KEY,uid INTEGER,body TEXT,due INTEGER,state TEXT,UNIQUE(uid,body));
 CREATE TABLE IF NOT EXISTS earn55(oid INTEGER PRIMARY KEY,cash INTEGER,pts INTEGER);
 CREATE TRIGGER IF NOT EXISTS reward55 AFTER UPDATE OF status ON orders WHEN new.status='Completed' AND old.status!='Completed' AND NOT EXISTS(SELECT 1 FROM earn55 WHERE oid=new.id) BEGIN
 INSERT INTO earn55 SELECT new.id,new.total*coalesce(json_extract(opts,'$.cash'),0)/100,new.total*coalesce(json_extract(opts,'$.loyal'),0)/100 FROM shop55;
 INSERT INTO person55(uid,points) VALUES(new.uid,(SELECT pts FROM earn55 WHERE oid=new.id)) ON CONFLICT(uid) DO UPDATE SET points=points+excluded.points;
 UPDATE users SET balance=balance+(SELECT cash FROM earn55 WHERE oid=new.id) WHERE id=new.uid;
 INSERT INTO ledger(uid,amount,reason,created) SELECT new.uid,cash,'Cashback #'||new.id,unixepoch() FROM earn55 WHERE oid=new.id AND cash>0;
 END;
 UPDATE plans55 SET state='Interrupted · verify history' WHERE state='Sending';
 CREATE INDEX IF NOT EXISTS recent55 ON orders(uid,created);
 """)
def cfg55(c):return json.loads(c.execute('SELECT opts FROM shop55').fetchone()[0])
def person55(c,i):return dict(c.execute('SELECT * FROM person55 WHERE uid=?',(i,)).fetchone() or {})
def note55(c,i,msg):
 c.execute('INSERT INTO notes55(uid,msg,created) VALUES(?,?,?)',(i,msg,now()))
 if c.execute('SELECT 1 FROM devices54 WHERE uid=?',(i,)).fetchone():c.execute('INSERT INTO alerts54(uid,body) VALUES(?,?)',(i,'New private message in Notiva'))
def admin_rewards58(h,m,a):
 with db(m=='POST') as c:
  admin=h.session(c,admin=True)
  o=options(c);shop=cfg55(c)
  keys=('daily','vip','flash','end','first','bulk','minimum')
  extra=('cash','loyal','threshold')
  def values():return {k:(o if k in keys else shop).get(k,0) for k in keys+extra}
  if m=='POST':
   before=values()
   if before!=a.get('previous'):raise Problem('Settings changed. Reload before saving.',409)
   for k in keys+extra:
    value=a.get(k)
    limit={'daily':100000,'end':4102444800,'threshold':1000000000,'cash':50,'loyal':50,'minimum':1000000000}.get(k,90)
    if type(value)!=int or not 0<=value<=limit:raise Problem('Invalid '+k)
    (o if k in keys else shop)[k]=value
   if o['flash'] and o['end']<=now() and (o['flash'],o['end'])!=(before['flash'],before['end']):raise Problem('Choose a future end time')
   if o['bulk'] and not o['minimum']:raise Problem('Enter a minimum quantity')
   c.execute('UPDATE options54 SET body=?',(json.dumps(o),))
   c.execute('UPDATE shop55 SET opts=?',(json.dumps(shop),))
   c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(admin['id'],'reward settings',json.dumps(values()),now()))
  day=day54()
  days={r[0]:r[1] for r in c.execute("SELECT (created+19800)/86400,count(*) FROM ledger WHERE created>=? AND reason='Daily check-in' GROUP BY 1",((day-6)*86400-19800,))}
  paid=c.execute("SELECT coalesce(sum(amount),0) FROM ledger WHERE created>=? AND (reason IN ('Daily check-in','First deposit bonus','Loyalty points','Gift code') OR reason LIKE 'Cashback #%')",(day*86400-19800,)).fetchone()[0]
  vip=c.execute('SELECT count(*) FROM members54 WHERE vip=1 AND blocked=0').fetchone()[0]
  return dict(values=values(),claims=[days.get(d,0) for d in range(day-6,day+1)],day=day,paid=paid,vip=vip,now=now())

def monthly_spend57(c,uid):
 start=day54()-int(time.strftime('%d',time.gmtime(now()+19800)))+1
 return c.execute("SELECT coalesce(sum(total),0) FROM orders WHERE uid=? AND status='Completed' AND created>=?",(uid,start*86400-19800)).fetchone()[0]

def rewards57(h):
 with db() as c:
  u=h.session(c,required=False)
  uid=u['id'] if u and not u['is_guest'] and u['role']=='user' else None
  o=options(c);shop=cfg55(c);today=day54();stamp=now()
  m=member(c,uid) if uid else {}
  v=person55(c,uid) if uid else {}
  goal=shop.get('threshold',0)
  spend=monthly_spend57(c,uid) if uid and goal else 0
  packs=[]
  for sid,n,pct in shop.get('packs',[]):
   row=c.execute('SELECT name FROM services WHERE id=? AND active AND available AND min<=? AND max>=?',(sid,n,n)).fetchone()
   if row:packs.append([sid,row[0],n,pct])
  first=o.get('first',0)
  if uid and first and c.execute("SELECT 1 FROM deposits WHERE uid=? AND status='Approved' LIMIT 1",(uid,)).fetchone():first=0
  history=rows55(c,"SELECT reason,amount,created FROM ledger WHERE uid=? AND (reason IN ('Daily check-in','Loyalty points','Gift code','First deposit bonus') OR reason LIKE 'Cashback #%') ORDER BY id DESC LIMIT 6",uid) if uid else []
  days=[r[0] for r in c.execute("SELECT DISTINCT (created+19800)/86400 FROM ledger WHERE uid=? AND reason='Daily check-in' AND created>=?",(uid,(today-6)*86400-19800))] if uid else []
  return dict(signed=bool(uid),today=today,days=days,reset=(today+1)*86400-19800-stamp,
   daily=o.get('daily',0),claimed=m.get('day',0)>=today,points=v.get('points',0),history=history,
   vip=bool(m.get('vip')),goal=goal,spend=spend,vipRate=o.get('vip',0),personal=m.get('discount',0),
   flash=o.get('flash',0) if o.get('end',0)>stamp else 0,left=max(0,o.get('end',0)-stamp),
   bulk=o.get('bulk',0),minimum=o.get('minimum',0),first=first,cash=shop.get('cash',0),
   loyal=shop.get('loyal',0),packs=packs,reseller=v.get('discount',0) if v.get('reseller') else 0)

def discount55(c,u,s,q,base,choices):
 opt=cfg55(c);v=person55(c,u['id'])
 if v.get('reseller'):choices['Reseller']=v['discount']
 if opt.get('threshold') and monthly_spend57(c,u['id'])>=opt['threshold']:choices['Monthly VIP']=options(c).get('vip',0)
 for sid,n,p in opt.get('packs',[]):
  if sid==s['id'] and q==n:choices['Bundle']=p
 label=max(choices,key=choices.get);pct=choices[label];total=(base*(100-pct)+99)//100
 cost=cost54(s,q,settings(c))
 if opt.get('guard',True) and cost is not None and total-total*opt.get('cash',0)//100-total*opt.get('loyal',0)//100<cost:raise Problem('Price below fulfilment cost. Contact support.')
 return dict(total=total,base=base,label=label,pct=pct)
def otp55(c,u,code):
 v=person55(c,u['id'])
 if v.get('otp'):
  if not pyotp.TOTP(v['otp']).verify(str(code)) or not c.execute('UPDATE person55 SET laststep=? WHERE uid=? AND laststep<?',(now()//30,u['id'],now()//30)).rowcount:raise Problem('Enter a fresh authenticator code',403)
def login55(c,h,u,a,t):
 if u['role']=='admin':otp55(c,u,a.get('otp',''))
 device=h.headers.get('User-Agent','Unknown')[:160]
 if not c.execute('SELECT 1 FROM sessions55 WHERE uid=? AND device=?',(u['id'],device)).fetchone():
  note55(c,u['id'],'New browser sign-in · '+device)
  if u['role']=='admin':enqueue(c,'New admin browser sign-in. Review active sessions.')
 c.execute('INSERT INTO sessions55 VALUES(?,?,?,?)',(tokenhash(t),u['id'],device,now()))
def rows55(c,sql,*args):return [dict(r) for r in c.execute(sql,args)]
def export55(c):
 from openpyxl import Workbook
 book=Workbook();book.remove(book.active)
 for name,sql in [('Customers',"SELECT id,username,name,balance AS wallet_paise,created FROM users WHERE role='user'"),('Orders','SELECT id,uid,name,qty,total AS total_paise,status,created FROM orders')]:
  sh=book.create_sheet(name);cur=c.execute(sql);sh.append([x[0] for x in cur.description])
  for r in cur:sh.append(["'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x for x in r])
  sh.freeze_panes='A2';sh.auto_filter.ref=sh.dimensions
 buf=io.BytesIO();book.save(buf);return dict(file=base64.b64encode(buf.getvalue()).decode())
def internal55(uid,a):
 h=object.__new__(Handler);h.headers={}
 def buyer(c):
  u=c.execute("SELECT * FROM users WHERE id=? AND role='user'",(uid,)).fetchone()
  if not u or member(c,uid).get('blocked'):raise Problem('Account unavailable',403)
  return u
 h.session=buyer
 return h.route('POST','order',a)
def plus55(h,a):
 op=a.get('op','view')
 with db(True) as c:
  if op=='recover':
   u=c.execute("SELECT u.id FROM users u JOIN person55 p ON p.uid=u.id WHERE recovery=? AND role='user'",(tokenhash(str(a['code'])),)).fetchone()
   if not u or not 10<=len(a['password'])<=256:raise Problem('Check recovery code and password length')
   c.execute('UPDATE users SET password=? WHERE id=?',(password(a['password']),u[0]))
   c.execute('UPDATE person55 SET recovery=NULL,api=NULL WHERE uid=?',(u[0],))
   for table in ('sessions','devices54'):c.execute('DELETE FROM '+table+' WHERE uid=?',(u[0],))
   return {'ok':True}
  u=h.session(c);i=u['id'];admin=u['role']=='admin';v=person55(c,i);staff=admin or v.get('staff');opt=cfg55(c)
  c.execute('INSERT OR IGNORE INTO person55(uid) VALUES(?)',(i,))
  if op in ('key','backup','enroll','disable','confirm'):
   with LOCK:
    k='sensitive:'+str(i);recent=[x for x in LIMITS.get(k,[]) if x>now()-60];LIMITS[k]=recent+[now()]
    if len(recent)>=8:raise Problem('Try again later',429)
  if op=='view':
   r=dict(admin=admin,staff=bool(staff),reseller=bool(v.get('reseller')),points=v.get('points',0),otp=bool(v.get('otp')),packs=opt.get('packs',[]),notes=rows55(c,'SELECT msg,created FROM notes55 WHERE uid=? ORDER BY id DESC LIMIT 40',i),tickets=rows55(c,'SELECT * FROM tickets55 WHERE uid=? OR ? ORDER BY reply IS NULL DESC,id DESC LIMIT 100',i,int(bool(staff))),devices=rows55(c,'SELECT s.rowid AS id,d.device,d.created,s.expires FROM sessions s LEFT JOIN sessions55 d ON s.hash=d.hash WHERE s.uid=? AND expires>?',i,now()),plans=rows55(c,'SELECT id,due,state,body FROM plans55 WHERE uid=? ORDER BY id DESC LIMIT 30',i))
   if admin:
    r.update(opts=opt,people=rows55(c,"SELECT u.id,u.username,u.name,p.reseller,p.discount,p.staff,sum(CASE WHEN o.status='Completed' THEN o.total ELSE 0 END) AS spent FROM users u LEFT JOIN person55 p ON p.uid=u.id LEFT JOIN orders o ON o.uid=u.id WHERE u.role='user' GROUP BY u.id ORDER BY spent DESC"),**stats55(c))
   return r
  if op=='service':
   sid=str(a['service'])
   return dict(reviews=rows55(c,'SELECT stars,body FROM reviews55 WHERE service=? ORDER BY oid DESC LIMIT 30',sid),speed=c.execute('SELECT avg(duration) FROM order_times WHERE service=?',(sid,)).fetchone()[0])
  if op=='revoke':c.execute('DELETE FROM sessions WHERE rowid=? AND uid=?',(int(a['id']),i))
  elif op in ('key','backup','enroll','disable'):
   if not u['password'] or not check_password(a['password'],u['password']):raise Problem('Incorrect password')
   if op=='key' and v.get('reseller') or op=='backup' and not admin:
    token=secrets.token_urlsafe(32);col='api' if op=='key' else 'recovery'
    c.execute('UPDATE person55 SET '+col+'=? WHERE uid=?',(tokenhash(token),i));return dict(secret=token)
   if not admin:raise Problem('Not permitted')
   otp55(c,u,a.get('otp',''))
   if op=='disable':c.execute('UPDATE person55 SET otp=NULL,pending=NULL WHERE uid=?',(i,))
   else:
    key=pyotp.random_base32();c.execute('UPDATE person55 SET pending=? WHERE uid=?',(key,i));return dict(secret=key)
  elif op=='confirm' and admin:
   if not v.get('pending') or not pyotp.TOTP(v['pending']).verify(str(a['otp'])):raise Problem('Invalid code')
   c.execute('UPDATE person55 SET otp=pending,pending=NULL WHERE uid=?',(i,))
   match=re.search(r'notiva_session=([a-f0-9]{64})',h.headers.get('Cookie',''))
   if match:c.execute('DELETE FROM sessions WHERE uid=? AND hash<>?',(i,tokenhash(match[1])))
  elif op=='ticket':
   body=str(a['body']).strip()[:1000]
   if not body or c.execute('SELECT count(*) FROM tickets55 WHERE uid=? AND reply IS NULL',(i,)).fetchone()[0]>=5:raise Problem('Enter a message or wait for open tickets')
   c.execute('INSERT INTO tickets55(uid,body,created) VALUES(?,?,?)',(i,body,now()));enqueue(c,f'New support ticket · User #{i}')
  elif op=='reply' and staff:
   j=c.execute('SELECT * FROM tickets55 WHERE id=? AND reply IS NULL',(int(a['id']),)).fetchone();body=str(a['body']).strip()[:1000]
   if not j or not body:raise Problem('Check ticket and reply')
   c.execute('UPDATE tickets55 SET reply=? WHERE id=?',(body,j['id']));note55(c,j['uid'],f"Ticket #{j['id']} · "+body)
  elif op=='review':
   o=c.execute("SELECT service FROM orders WHERE uid=? AND id=? AND status='Completed'",(i,int(a['id']))).fetchone()
   if not o or not 1<=int(a['stars'])<=5:raise Problem('Completed order and rating required')
   c.execute('INSERT OR REPLACE INTO reviews55 VALUES(?,?,?,?)',(int(a['id']),o[0],int(a['stars']),str(a['body'])[:280]))
  elif op=='redeem':
   key=tokenhash(str(a['code']).strip());gift=c.execute('SELECT value FROM gifts55 WHERE hash=? AND uid IS NULL',(key,)).fetchone()
   if not gift or u['is_guest']:raise Problem('Sign in and check the gift code')
   c.execute('UPDATE gifts55 SET uid=? WHERE hash=?',(i,key));credit(c,i,gift[0],'Gift code')
  elif op=='points':
   if not v.get('points'):raise Problem('No points')
   credit(c,i,v['points'],'Loyalty points');c.execute('UPDATE person55 SET points=0 WHERE uid=?',(i,))
  elif op=='schedule':
   due=int(a['due']);item=a['item']
   if not isinstance(item,dict) or not all(k in item for k in ('service','qty','request_id','link','quoted_cents')):raise Problem('Invalid order')
   if u['is_guest'] or not now()+20<due<now()+7776000 or len(json.dumps(item))>3000 or c.execute("SELECT count(*) FROM plans55 WHERE uid=? AND state='Waiting'",(i,)).fetchone()[0]>=50:raise Problem('Use a registered account and schedule within 90 days')
   if not c.execute("INSERT OR IGNORE INTO plans55(uid,body,due,state) VALUES(?,?,?,'Waiting')",(i,json.dumps(item),due)).rowcount:raise Problem('Already scheduled')
  elif op=='unschedule':c.execute("UPDATE plans55 SET state='Cancelled' WHERE id=? AND uid=? AND state='Waiting'",(int(a['id']),i))
  elif admin:
   if op=='stats':return stats55(c)
   c.execute('INSERT INTO admin_audit(actor,action,detail,created) VALUES(?,?,?,?)',(i,'v55-'+str(op)[:25],str(a.get('id',''))[:20],now()))
   if op=='export':return export55(c)
   if op=='gift':
    amount=cents(a['amount'])
    if not 1<=amount<=10000000:raise Problem('Enter ₹0.01–100000')
    key=secrets.token_urlsafe(18);c.execute('INSERT INTO gifts55 VALUES(?,?,NULL)',(tokenhash(key),amount));return dict(secret=key)
   if op=='person':
    target=int(a['id']);d=int(a['discount'])
    if not 0<=d<=90 or not c.execute("SELECT 1 FROM users WHERE id=? AND role='user' AND is_guest=0",(target,)).fetchone():raise Problem('Choose registered customer and valid discount')
    reseller=int(bool(a.get('reseller')))
    c.execute('INSERT INTO person55(uid,reseller,staff,discount) VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET staff=excluded.staff,reseller=excluded.reseller,discount=excluded.discount,api=CASE WHEN excluded.reseller THEN api END',(target,reseller,int(bool(a.get('staff'))),d))
    if a.get('msg'):note55(c,target,str(a['msg'])[:500])
   elif op=='spend':return dict(rows=rows55(c,'SELECT id,name,total,status,created FROM orders WHERE uid=? ORDER BY id DESC',int(a['id'])))
   elif op in ('config','stop'):
    if op=='stop':opt['stop']=not opt.get('stop')
    else:
     for k in ('cash','loyal','hours'):
      opt[k]=int(a[k])
      if not 0<=opt[k]<=(8760 if k=='hours' else 50):raise Problem('Invalid reward or time')
     opt.update(guard=bool(a.get('guard')),sync=bool(a.get('sync')),low=float(decimalval(a['low'])),threshold=cents(a['threshold']),packs=[])
     for line in a['packs'].splitlines():
      if not line.strip():continue
      sid,n,p=line.split();n=int(n);p=int(p)
      if not 0<p<=90 or not c.execute('SELECT 1 FROM services WHERE id=? AND min<=? AND max>=?',(sid,n,n)).fetchone():raise Problem('Check bundle')
      opt['packs'].append([sid,n,p])
    c.execute('UPDATE shop55 SET opts=?',(json.dumps(opt),))
   else:raise Problem('Unknown action')
  else:raise Problem('Not allowed',403)
  return {'ok':True}
def stats55(c):
 hours=cfg55(c).get('hours')
 slow=rows55(c,"SELECT service,name,count(*) AS n FROM orders WHERE created<? AND status IN ('Submitted','Processing','Manual pending','Needs review','Submitting','Pending') GROUP BY service ORDER BY n DESC LIMIT 30",now()-hours*3600) if hours else []
 return dict(slow=slow,days=rows55(c,"SELECT (created+19800)/86400 AS day,sum(total) AS sales FROM orders WHERE status='Completed' AND created>=? GROUP BY day",(day54()-13)*86400-19800),top=rows55(c,"SELECT name,count(*) AS n FROM orders WHERE status='Completed' GROUP BY service ORDER BY n DESC LIMIT 8"),day=day54())

def reseller55(h,a):
 key=h.headers.get('Authorization','')
 with db() as c:
  u=c.execute("SELECT u.* FROM person55 p JOIN users u ON u.id=p.uid WHERE p.api=? AND p.reseller=1 AND u.role='user'",(tokenhash(key[7:]),)).fetchone()
  if not key.startswith('Bearer ') or not u or member(c,u['id']).get('blocked'):raise Problem('Invalid reseller key',403)
  op=a.get('action')
  if op=='balance':return dict(balance_paise=u['balance'])
  if op=='services':return dict(services=catalog(c))
  if op=='status':
   o=c.execute('SELECT id,status,total FROM orders WHERE id=? AND uid=?',(int(a['id']),u['id'])).fetchone()
   if not o:raise Problem('Unknown order')
   return dict(o,status=visible(o['status']))
  if op=='quote':
   s=c.execute('SELECT * FROM services WHERE id=? AND active AND available',(str(a['service']),)).fetchone()
   if not s:raise Problem('Unavailable')
   return quote54(c,u,s,a['qty'],a.get('coupon',''))
  if op!='add':raise Problem('Unknown action')
 return internal55(u['id'],a)
def dispatch55():
 with db(True) as c:
  if cfg55(c).get('stop') or options(c).get('maintenance'):return
  row=c.execute("SELECT * FROM plans55 WHERE state='Waiting' AND due<=? ORDER BY due LIMIT 1",(now(),)).fetchone()
  if not row:return
  c.execute("UPDATE plans55 SET state='Sending' WHERE id=?",(row['id'],))
 try:status='Order #'+str(internal55(row['uid'],json.loads(row['body']))['id'])
 except Problem as e:status=str(e)
 except Exception:status='Verify order history before retrying'
 with db(True) as c:
  c.execute('UPDATE plans55 SET state=? WHERE id=?',(status,row['id']));note55(c,row['uid'],'Scheduled order · '+status)
def monitor55():
 while True:
  try:
   with db() as c:opt=cfg55(c);panels=[settings(c),second(c)]
   for n,conf in enumerate(panels,1):
    if not conf['provider_key']:continue
    if opt.get('sync'):
     try:object.__new__(Handler).admin('POST','sync',dict(panel=n))
     except Exception:print('Catalogue sync failed',n,flush=True)
    if opt.get('low'):
     try:
      x=provider(conf,'balance')
      if float(x['balance'])<opt['low']:
       with db(True) as c:enqueue(c,f"Panel {n} low balance · {x['balance']} {x.get('currency','')}")
     except Exception:print('Balance check failed',n,flush=True)
   if opt.get('hours'):
    with db(True) as c:
     late=c.execute("SELECT count(*) FROM orders WHERE created<? AND status IN ('Submitted','Processing','Manual pending','Needs review','Submitting','Pending')",(now()-opt['hours']*3600,)).fetchone()[0]
     if late:enqueue(c,f"{late} orders older than {opt['hours']} hours. Check admin orders.")
  except Exception:print('Monitor failed',flush=True)
  time.sleep(1800)
def planner55():
 while True:
  try:dispatch55()
  except Exception:print('Schedule check failed',flush=True)
  time.sleep(10)


if __name__=='__main__':
 init()


 threading.Thread(target=storage.periodic,args=(DB,),daemon=True).start()
 for job in (planner55,monitor55):threading.Thread(target=job,daemon=True).start()
 threading.Thread(target=push54,daemon=True).start()
 threading.Thread(target=order_worker,daemon=True).start()
 threading.Thread(target=telegram_worker,daemon=True).start();threading.Thread(target=tg_poll,args=('admin',),daemon=True).start();port=int(os.environ.get('PORT','8080'));print(f'NOTIVA listening on {port}',flush=True);ThreadingHTTPServer((os.environ.get('HOST','0.0.0.0'),port),Handler).serve_forever()
