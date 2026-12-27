from http.server import BaseHTTPRequestHandler
import json, os
import os as _os
_os.makedirs=lambda *a,**k: None
import logzero
logzero.logfile=lambda *a,**k: None
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  try:
   import pyotp
   from SmartApi import SmartConnect
   obj = SmartConnect(api_key=os.getenv("API_KEY"))
# patch AngelOne timeout 7s->20s
try:
    import SmartApi.smartConnect as sc
    _orig_post = sc.requests.post
    def _patched_post(*args, **kwargs):
        kwargs['timeout'] = 20
        return _orig_post(*args, **kwargs)
    sc.requests.post = _patched_post
except: pass

   obj._timeout = 20
   totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
   obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
   data=obj.holding().get('data') or []
   out=[]
   for p in data:
    if int(p.get('quantity') or 0)==0: continue
    out.append(f"{p.get('tradingsymbol')} ₹{p.get('ltp')} ({p.get('pnl')} P&L)")
   if not out: out=["No holdings"]
   self.wfile.write(json.dumps({"qubit":" | ".join(out)}).encode())
  except Exception as e:
   self.wfile.write(json.dumps({"qubit": f"Error:{str(e)[:80]}"}).encode())
