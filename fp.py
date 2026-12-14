import hashlib,hmac,os,re,http.client,json,secrets,urllib.parse as url
from decimal import Decimal
reader=None
BASE='https://payzapi.in/api/v1'
CHECK='/api/v1/check'
def config():
 row=reader() if reader else None
 if row and row['create_url']==BASE:return row
 return dict(secret=os.getenv('PAYZAPI_API_KEY',''),create_url=BASE,status_url=CHECK,active=True,auto=True)
def active():
 v=config()
 return bool(v['active'] and v['secret'])
def enabled():return bool(config()['secret'])
def endpoint(value):
 if value.strip().rstrip('/') not in (BASE,BASE+'/create'):raise ValueError()
 return BASE
def request(path,body=None):
 key=config()['secret']
 if not key:raise ValueError()
 conn=http.client.HTTPSConnection('payzapi.in',timeout=10)
 try:
  conn.request('POST' if body else 'GET',path,json.dumps(body) if body else None,{'x-api-key':key,'Content-Type':'application/json','Accept':'application/json'})
  r=conn.getresponse()
  if r.status!=200 and r.status!=201:raise ValueError()
  d=json.loads(r.read(524288),parse_float=Decimal)
  if not isinstance(d,dict) or d.get('ok') is False or d.get('success') is False:raise ValueError()
  if isinstance(d.get('data'),dict):d.update(d['data'])
  if d.get('ok') is False or d.get('success') is False:raise ValueError()
  return d
 finally:conn.close()
def exact(v,amount):
 return bool(re.fullmatch(r'[0-9]{1,9}(?:[.][0-9]{1,2}0*)?',str(v))) and Decimal(str(v))==Decimal(amount)/100
def create(amount):
 d=request('/api/v1/create',dict(amount=amount/100,payment_provider='fampay',client_order_id='NV'+secrets.token_hex(12),expiry_minutes=20))
 order=d.get('order_id')
 if not isinstance(order,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,128}',order):raise ValueError()
 if not exact(d.get('amount',amount/100),amount) or d.get('currency','INR')!='INR':raise ValueError()
 uri='https://payzapi.in/pay/'+order
 for k in ('upi_link','upi_url','upi_uri','upi_deeplink','deep_link','deeplink','payment_url'):
  v=d.get(k)
  if not isinstance(v,str) or not v.startswith('upi://pay?'):continue
  q=url.parse_qs(url.urlsplit(v).query,keep_blank_values=True)
  if len(q.get('am',[]))!=1 or not exact(q['am'][0],amount) or q.get('cu',['INR'])!=['INR'] or len(q.get('pa',[]))!=1 or '@' not in q['pa'][0]:raise ValueError()
  uri=v;break
 if config()['secret'] in uri:raise ValueError()
 return order,uri,CHECK
def check(remote):
 return request(CHECK+'?'+url.urlencode(dict(order_id=remote)))
def diagnose():
 try:r,uri,_=create(100)
 except Exception:return 'PayZapi create failed. Check API key, FamPay setup and connectivity.'
 try:d=check(r)
 except Exception:return 'Order created. Status lookup failed.'
 if d.get('order_id')!=r or d.get('status') not in ('pending','completed','expired') or not exact(d.get('amount',1),100):return 'Unexpected PayZapi status response.'
 return 'Create and status lookup passed. No funds credited. QR type · '+('UPI' if uri.startswith('upi:') else 'hosted checkout')
def receipt(d,remote,amount):
 if d.get('order_id')!=remote or d.get('status')!='completed' or d.get('currency','INR')!='INR' or not exact(d.get('amount'),amount):return
 utr=str(d.get('utr',''))
 if re.fullmatch('[0-9]{12}',utr):return utr
def verify(remote,amount,status):
 if status==CHECK and enabled():return receipt(check(remote),remote,amount)
def signed_event(raw,headers):
 secret=os.getenv('PAYZAPI_WEBHOOK_SECRET','')
 sig=headers.get('X-PayZapi-Signature') or headers.get('X-FamPay-Signature','')
 if not secret or not hmac.compare_digest(hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest(),sig):raise ValueError()
 event=json.loads(raw,parse_float=Decimal)
 if not isinstance(event,dict) or event.get('event')!='payment.completed' or not isinstance(event.get('data'),dict):raise ValueError()
 return event['data']
