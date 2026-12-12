from http.server import BaseHTTPRequestHandler
import json,os
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  import pyotp
  from SmartApi import SmartConnect
  obj=SmartConnect(api_key=os.getenv("API_KEY"))
  totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
  obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
  data=obj.holding()['data'] or []
  alerts=[]
  for h in data:
   try:
    pnl=float(h.get('pnl') or 0)
    qty=int(h.get('quantity') or 0)
    avg=float(h.get('averageprice') or 0)
    pct=(pnl/(avg*qty)*100) if qty and avg else 0
    alerts.append({"symbol":h.get('tradingsymbol'),"pnl":pnl,"pct":round(pct,2),"alert":"🟢 PROFIT" if pct>2 else "🔴 LOSS" if pct<-2 else "⚪ HOLD"})
   except: pass
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({"alerts":alerts}).encode())
