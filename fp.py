import hashlib,hmac,time,os,re,http.client,json,urllib.parse as url
from decimal import Decimal
reader=None
def config():
 row=reader() if reader else None
 if row:return row
 return dict(secret=os.getenv('FAMPAI_API_KEY',''),create_url='/api/create',status_url=os.getenv('FAMPAI_STATUS_PATH',''),active=True,auto=True)
def active():
 v=config()
 return bool(v['active'] and v['secret'])
def enabled():
 return active()
def endpoint(value):
 p=url.urlsplit(value.strip())
 if p.scheme!='https' or p.netloc!='fampai.online' or p.fragment or not re.fullmatch('/api/[a-zA-Z0-9_/-]+',p.path):raise ValueError()
 return p.path
def request(path,**args):
 key=config()['secret']
 conn=http.client.HTTPSConnection('fampai.online',timeout=8)
 try:
  conn.request('GET',path+'?'+url.urlencode(dict(args,api_key=key)),headers={'Accept':'application/json'})
  res=conn.getresponse()
  raw=res.read(65537)
  if res.status!=200 or len(raw)>65536:raise ValueError()
  obj=json.loads(raw)
  if obj.get('success') is False or obj.get('error'):raise ValueError()
  return obj.get('data',obj)
 finally:conn.close()
CALLBACK='https://notiva.online/api/fampai/callback'
def new_order(amount):
 return request(config()['create_url'],amount=format(Decimal(amount)/100,'f'),callback_url=CALLBACK)
def signed_mode():
 return os.getenv('FAMPAI_SIGNED_CALLBACK')=='1'
def signed_event(raw,headers):
 if not enabled():raise ValueError()
 stamp=headers.get('X-Fampai-Timestamp','')
 signature=headers.get('X-Fampai-Signature','').removeprefix('sha256=')
 if not re.fullmatch('[0-9]{10}',stamp) or abs(int(stamp)-time.time())>300:raise ValueError()
 if not re.fullmatch('[a-f0-9]{64}',signature):raise ValueError()
 expected=hmac.new(config()['secret'].encode(),stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
 if not hmac.compare_digest(expected,signature):raise ValueError()
 obj=json.loads(raw)
 if not isinstance(obj,dict) or obj.get('error') or obj.get('success') is False:raise ValueError()
 data=obj.get('data',obj)
 if not isinstance(data,dict):raise ValueError()
 return data
def parse_order(d,amount):
 order=str(d.get('order_id') or d.get('payment_id') or d.get('id') or '')
 if not re.fullmatch('[a-zA-Z0-9_-]{1,128}',order):raise ValueError()
 uri=d.get('upi_url') or d.get('upi_intent') or d.get('intent_url') or d.get('upi_link') or d.get('upi_uri') or d.get('payment_url') or d.get('payment_link') or d.get('pay_url')
 p=url.urlsplit(uri)
 if not uri or len(uri)>1400 or 'api_key' in url.unquote(uri).lower() or config()['secret'] in url.unquote(uri) or p.username or p.fragment:raise ValueError()
 if p.scheme=='upi' and p.netloc=='pay':
  q=url.parse_qs(p.query)
  if len(q['pa'])!=1 or not re.fullmatch(r'[\w.+-]+@[\w.-]+',q['pa'][0]) or len(q['am'])!=1 or Decimal(q['am'][0])*100!=amount or q.get('cu',['INR'])!=['INR']:raise ValueError()
 elif p.scheme!='https' or p.netloc!='fampai.online' or p.path.startswith('/api/'):raise ValueError()
 status=config()['status_url']
 check=d.get('status_url') or d.get('check_status_url') or d.get('verify_url')
 if check:status=endpoint(check)
 if not status:return order,uri,''
 if not re.fullmatch('/api/[a-zA-Z0-9_/-]+',status) or status==config()['create_url']:raise ValueError()
 return order,uri,status
def create(amount):
 result=parse_order(new_order(amount),amount)
 if not result[2] and not signed_mode():raise ValueError()
 return result
def diagnose():
 try:d=new_order(100)
 except Exception:return 'Create request failed. Check the key, API URL and server connectivity.'
 if not isinstance(d,dict):return 'Unexpected payment response. Expected a JSON object.'
 keys=' '.join(k for k in d if re.fullmatch('[A-Za-z_]{1,24}',k) and k!=config()['secret'])[:300]
 try:order,uri,path=parse_order(d,100)
 except Exception:return 'Unsupported order, payment link or status URL. Fields: '+keys
 return ('Payment link accepted. '+('Status URL found.' if path else 'No status URL found. Signed callback support is unconfirmed.')+' Fields: '+keys)
def verify(remote,amount,status):
 if not enabled():return
 if not status:return
 d=request(status,order_id=remote)
 return receipt(d,remote,amount)
def receipt(d,remote,amount):
 if str(d.get('order_id',''))!=remote or d.get('currency')!='INR':return
 if str(d.get('status')).lower() not in ('paid','success','completed') or Decimal(str(d['amount']))*100!=amount:return
 utr=str(d.get('utr',''))
 if re.fullmatch('[0-9]{12}',utr):return utr
