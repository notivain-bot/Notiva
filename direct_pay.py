import os,re,urllib.parse
def vpa(c):
 import json
 row=c.execute("SELECT value FROM settings WHERE key='manual_vpa'").fetchone()
 return (json.loads(row[0]) if row else os.getenv('NOTIVA_UPI_ID','')).strip()
def valid(v):return bool(re.fullmatch('[A-Za-z0-9.+_-]{2,128}@[A-Za-z0-9.-]{2,64}',v))
def active(c):return valid(vpa(c))
def link(c,amount,code):
 return 'upi://pay?'+urllib.parse.urlencode(dict(pa=vpa(c),pn=os.getenv('NOTIVA_UPI_NAME','Notiva')[:50],am=f'{amount//100}.{amount%100:02}',cu='INR',tr=code,tn=code),quote_via=urllib.parse.quote)
