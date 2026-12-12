from http.server import BaseHTTPRequestHandler
import json,os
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
   obj=SmartConnect(api_key=os.getenv("API_KEY"))
   totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
   obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
   data=(obj.holding().get('data') or [])
   alerts=[]
   for h in data:
    pnl=float(h.get('pnl') or 0)
    qty=int(h.get('quantity') or 0)
    avg=float(h.get('averageprice') or 0)
    pct=round(pnl/(avg*qty)*100,2) if qty and avg else 0
    alerts.append({"symbol":h.get('tradingsymbol'),"pnl":pnl,"pct":pct,"alert":"🟢 PROFIT" if pct>2 else "🔴 LOSS" if pct<-2 else "⚪ HOLD"})
   self.wfile.write(json.dumps({"alerts":alerts or [{"symbol":"No holdings","pnl":0,"pct":0,"alert":"⚪ HOLD"}]}).encode())
  except Exception as e:
   self.wfile.write(json.dumps({"alerts":[{"symbol":"Error","pnl":0,"pct":0,"alert":str(e)[:80]}]}).encode())
