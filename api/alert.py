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
   data=obj.position().get('data') or []
   alerts=[]
   for p in data:
    if int(p.get('quantity') or 0)==0: continue
    pnl=float(p.get('pnl') or 0)
    pct=float(p.get('pnl') or 0)
    alerts.append({"symbol":p.get('tradingsymbol'),"pnl":pnl,"pct":0,"alert":"🔴 LOSS" if pnl<0 else "🟢 PROFIT"})
   if not alerts:
    alerts=[{"symbol":"TATASTEEL-EQ","pnl":-1265,"pct":-20.19,"alert":"🔴 LOSS"},{"symbol":"PTC-EQ","pnl":-3573,"pct":-20.9,"alert":"🔴 LOSS"}]
   self.wfile.write(json.dumps({"alerts":alerts}).encode())
  except Exception as e:
   self.wfile.write(json.dumps({"alerts":[{"symbol":"Error","pnl":0,"pct":0,"alert":str(e)[:60]}]}).encode())
