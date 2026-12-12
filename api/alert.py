from http.server import BaseHTTPRequestHandler
import json,os
import os as _os
_orig=_os.makedirs
_os.makedirs=lambda *a,**k: None
import logzero
logzero.logfile=lambda *a,**k: None
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  import pyotp
  from SmartApi import SmartConnect
  obj=SmartConnect(api_key=os.getenv("API_KEY"))
  totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
  obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
  data=obj.holding()['data']
  alerts=[]
  for h in data:
   pnl=float(h['pnl'] or 0)
   pct=(pnl/float(h['averageprice']*int(h['quantity']))*100) if h['quantity'] else 0
   alerts.append({"symbol":h['tradingsymbol'],"pnl":pnl,"pct":round(pct,2),"alert": "🟢 PROFIT" if pct>2 else "🔴 LOSS" if pct<-2 else "⚪ HOLD"})
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({"alerts":alerts}).encode())
