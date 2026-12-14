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
class NoDirect(ValueError):pass
def direct_uri(d,amount):
 import io,base64
 from PIL import Image
 if not exact(d.get('payable_amount',amount/100),amount):raise ValueError()
 def candidates(obj,depth=0):
  if depth>4:return
  if isinstance(obj,dict):
   for k,v in obj.items():
    if isinstance(v,(dict,list)):yield from candidates(v,depth+1)
    if not isinstance(v,str):continue
    if v.startswith('upi://pay?'):yield v
    if v.startswith('https://quickchart.io/qr?'):
     yield from url.parse_qs(url.urlsplit(v).query).get('text',[])
    if v.startswith('data:image/png;base64,') or ('qr' in k.lower() and v.startswith('iVBOR')):
     try:
      import zxingcpp
      im=Image.open(io.BytesIO(base64.b64decode(v.split(',')[-1],validate=True)),formats=['PNG'])
      if max(im.size)>2048:continue
      results=zxingcpp.read_barcodes(im.convert('L'),formats=zxingcpp.BarcodeFormat.QRCode)
      if len(results)==1:yield results[0].text
     except Exception:continue
  elif isinstance(obj,list):
   for it in obj:yield from candidates(it,depth+1)
 for uri in candidates(d):
  if not uri.startswith('upi://pay?') or len(uri)>1600:continue
  q=url.parse_qs(url.urlsplit(uri).query,keep_blank_values=True)
  if any(len(v)!=1 or k!=k.lower() for k,v in q.items() if k.lower() in ('am','cu','pa')):raise ValueError()
  if not exact(q.get('am',[''])[0],amount) or q.get('cu',['INR'])!=['INR'] or not re.fullmatch(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9.-]+',q.get('pa',[''])[0]):raise ValueError()
  if config()['secret'] and config()['secret'] in uri:raise ValueError()
  return uri
 raise NoDirect()
def create(amount):
 d=request('/api/v1/create',dict(amount=amount/100,payment_provider='fampay',client_order_id='NV'+secrets.token_hex(12),expiry_minutes=20))
 order=d.get('order_id')
 if not isinstance(order,str) or not re.fullmatch('[a-zA-Z0-9_-]{1,128}',order):raise ValueError()
 if not exact(d.get('amount',amount/100),amount) or d.get('currency','INR')!='INR':raise ValueError()
 uri=direct_uri(d,amount)
 return order,uri,CHECK
def check(remote):
 return request(CHECK+'?'+url.urlencode(dict(order_id=remote)))
def diagnose():
 try:r,uri,_=create(100)
 except NoDirect:return 'No direct UPI link or readable UPI QR received. Hosted checkout blocked.'
 except Exception:return 'PayZapi create failed. Check API key, FamPay setup and connectivity.'
 try:d=check(r)
 except Exception:return 'Order created. Status lookup failed.'
 if d.get('order_id')!=r or d.get('status') not in ('pending','completed','paid','expired') or not exact(d.get('amount',1),100):return 'Unexpected PayZapi status response.'
 return 'Create and status lookup passed. No funds credited. QR type · '+('UPI' if uri.startswith('upi:') else 'hosted checkout')
def receipt(d,remote,amount):
 if d.get('order_id')!=remote or str(d.get('status')).lower() not in ('paid','completed') or d.get('currency','INR')!='INR' or not exact(d.get('amount'),amount) or not exact(d.get('payable_amount',d.get('amount')),amount):return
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
