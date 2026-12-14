import os,re,http.client,json,urllib.parse as url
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
 v=config()
 return bool(v['active'] and v['secret'] and v['auto'] and re.fullmatch('/api/[a-zA-Z0-9_/-]+',v['status_url']))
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
def create(amount,payee):
 d=request(config()['create_url'],amount=format(Decimal(amount)/100,'f'))
 order=str(d.get('order_id') or d.get('payment_id') or d.get('id') or '')
 if not re.fullmatch('[a-zA-Z0-9_-]{1,128}',order):raise ValueError()
 uri=d.get('upi_link') or d.get('upi_uri') or d.get('payment_url') or d.get('payment_link') or d.get('pay_url')
 p=url.urlsplit(uri)
 if not uri or config()['secret'] in url.unquote(uri) or p.username or p.fragment:raise ValueError()
 if p.scheme=='upi' and p.netloc=='pay':
  q=url.parse_qs(p.query)
  if [v.lower() for v in q['pa']]!=[payee.lower()] or len(q['am'])!=1 or Decimal(q['am'][0])*100!=amount or q.get('cu',['INR'])!=['INR']:raise ValueError()
 elif p.scheme!='https' or p.netloc!='fampai.online' or p.path.startswith('/api/'):raise ValueError()
 return order,uri
def verify(remote,amount):
 if not enabled():return
 d=request(config()['status_url'],order_id=remote)
 if str(d.get('order_id',''))!=remote or d.get('currency')!='INR':return
 if str(d.get('status')).lower() not in ('paid','success','completed') or Decimal(str(d['amount']))*100!=amount:return
 utr=str(d.get('utr',''))
 if re.fullmatch('[0-9]{12}',utr):return utr
