import email,email.policy,email.utils,hashlib,html,imaplib,os,re,ssl,time,threading
from decimal import Decimal
import urllib.parse
health='Gmail verification not configured'
def vpa():return os.getenv('NOTIVA_UPI_ID','').strip().lower()
def active():
 return bool(re.fullmatch('[a-z0-9.+_-]{2,128}@[a-z0-9.-]{2,64}',vpa()))
def link(amount,code):
 if not active():raise ValueError()
 return 'upi://pay?'+urllib.parse.urlencode(dict(pa=vpa(),pn=os.getenv('NOTIVA_UPI_NAME','Notiva')[:50],am=f'{amount//100}.{amount%100:02}',cu='INR',tr=code,tn=code),quote_via=urllib.parse.quote)


def alert(raw,sender):
 m=email.message_from_bytes(raw,policy=email.policy.default)
 if len(m.get_all('From',[]))!=1 or email.utils.parseaddr(str(m['From']))[1].lower()!=sender:return
 auth=str(m.get('Authentication-Results','')).lower()
 domain=re.escape(sender.split('@')[-1])
 if not re.match(r'^mx\.google\.com\s*;',auth.strip()) or not re.search(r'\bdkim=pass\b',auth) or not re.search(r'\bdmarc=pass\b[^;]*header\.from='+domain+r'(?=[;\s]|$)',auth):return
 part=m.get_body(preferencelist=('plain','html'))
 if not part:return
 body=part.get_content()
 if part.get_content_type()=='text/html':body=html.unescape(re.sub('<[^>]*>',' ',body))
 t=' '.join((str(m.get('Subject',''))+' '+body).split())
 if not re.search(r'\b(received|credited)\b',t,re.I) or re.search(r'\b(debited|reversed|refund(?:ed)?|failed|pending|declined|requested)\b',t,re.I):return
 amounts={int(Decimal(a.replace(',',''))*100) for a in re.findall(r'(?:₹|\bINR|\bRs\.?)\s*([0-9][0-9,]*(?:\.\d{1,2})?)(?![\d.])',t,re.I)}
 refs=set(re.findall(r'\b(?:UTR|RRN|UPI\s*Ref(?:erence)?)(?:\s*(?:No\.?|Number|ID))?\s*[:#-]?\s*(\d{12})\b',t,re.I))
 tx=set(re.findall(r'\b(?:Transaction|Txn)\s*ID\s*[:#-]?\s*([a-z0-9_-]{6,80})\b',t,re.I))
 if len(amounts)!=1 or len(refs)>1 or len(tx)>1 or not (refs or tx):return
 codes=set(re.findall(r'\bNV[A-F0-9]{20}\b',t.upper()))
 if len(codes)!=1 or not refs and not tx:return
 if not re.search(r'\b(?:received|credited)\s*(?:with\s*)?(?:₹|INR|Rs\.?)\s*\d|(?:₹|INR|Rs\.?)\s*[\d,.]+\s+(?:has been |is |was )?(?:received|credited)\b',t,re.I):return
 if re.search(r'\b(?:sent|paid to|collect request|withdrawn|transfer to|unsuccessful|not credited|not received)\b',t,re.I):return
 if not refs and tx and re.fullmatch('[0-9]{12}',next(iter(tx))):refs=tx;tx=set()
 return (codes.pop(),amounts.pop(),next(iter(refs),''),next(iter(tx),''),hashlib.sha256(raw).hexdigest())

def fetch(user,password,sender):
 with imaplib.IMAP4_SSL('imap.gmail.com',993,ssl_context=ssl.create_default_context(),timeout=20) as box:
  box.login(user,password)
  if box.select('INBOX',readonly=True)[0]!='OK':raise RuntimeError()
  since=time.strftime('%d-%b-%Y',time.gmtime(time.time()-172800))
  code,data=box.uid('search',None,'FROM','"'+sender+'"','SINCE',since,'SMALLER','524288')
  if code!='OK':raise RuntimeError()
  for uid in reversed(data[0].split()[-100:]):
   code,rows=box.uid('fetch',uid,'(BODY.PEEK[])')
   if code!='OK':continue
   for row in rows:
    if not isinstance(row,tuple):continue
    try:a=alert(row[1],sender)
    except Exception:continue
    if a:yield a

def approve(s,event):
 code,amount,utr,tx,mid=event
 ref=utr or 'TX-'+tx
 with s.db(True) as c:
  dep=c.execute("""SELECT d.* FROM direct_upi u JOIN deposits d ON d.id=u.dep
   WHERE u.code=? AND u.vpa=? AND d.status='Pending' AND d.amount=? AND d.created>=?""",(code,vpa(),amount,s.now()-86400)).fetchone()
  if not dep:return False
  if c.execute('SELECT 1 FROM fammatches WHERE mid=? OR tx=? OR utr=?',(mid,tx or None,utr or None)).fetchone():return False
  if c.execute('SELECT 1 FROM deposits WHERE utr=?',(ref,)).fetchone():return False
  c.execute('INSERT INTO fammatches(dep,utr,tx,mid) VALUES(?,?,?,?)',(dep['id'],utr or None,tx or None,mid))
  actor=c.execute("SELECT min(id) FROM users WHERE role='admin'").fetchone()[0]
  s.deposit_decision(c,dep['id'],'Approved',actor,'Gmail','Direct UPI receipt matched',ref)
 return True

def run(s,user,password,sender):
 global health
 while True:
  try:
   with s.db(True) as c:
    c.execute("UPDATE deposits SET status='Expired' WHERE status='Pending' AND created<? AND id IN (SELECT dep FROM direct_upi WHERE claimed=0)",(s.now()-86400,))
    waiting=c.execute("SELECT 1 FROM direct_upi u JOIN deposits d ON d.id=u.dep WHERE status='Pending' AND created>=? LIMIT 1",(s.now()-86400,)).fetchone()
   if waiting or health=='Connecting to Gmail':
    count=0
    for a in fetch(user,password,sender):
     if approve(s,a):count+=1
    health='Gmail checked at '+time.strftime('%H:%M:%S UTC',time.gmtime())+' · credited '+str(count)
   else:health='Ready for new UPI payments'
  except Exception as e:
   health='Verification paused · '+type(e).__name__+' · check Gmail settings'
   print(health,flush=True)
  time.sleep(30)
def start(s):
 global health
 sender=os.getenv('PAYMENT_ALERT_FROM','').strip().lower()
 user=os.getenv('GMAIL_EMAIL','').strip()
 password=''.join(os.getenv('GMAIL_APP_PASSWORD','').split())
 if active() and user and password and re.fullmatch(r'[a-z0-9._+-]+@[a-z0-9.-]+',sender):
  health='Connecting to Gmail'
  threading.Thread(target=run,args=(s,user,password,sender),daemon=True).start()
