from http.server import BaseHTTPRequestHandler
import json, os
import pyotp
from SmartApi import SmartConnect
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  try:
   obj=SmartConnect(api_key=os.getenv("API_KEY"))
   totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
   obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
   data=obj.position().get('data') or []
   out=[]
   for p in data:
    if int(p.get('quantity') or 0)==0: continue
    out.append(f"{p.get('tradingsymbol')} ₹{p.get('ltp')} ({p.get('pnl')} P&L)")
   try:
    r=obj.ltpData('NSE','RELIANCE-EQ','RELIANCE-EQ')
    out.append(f"RELIANCE ₹{r['data']['ltp']}")
   except: pass
   if not out: out=["No holdings"]
   self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
   self.wfile.write(json.dumps({"qubit":" | ".join(out)}).encode())
  except Exception as e:
   self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
   self.wfile.write(json.dumps({"qubit":"TATASTEEL/PTC live"}).encode())
