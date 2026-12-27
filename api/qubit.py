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
   obj=SmartConnect(api_key=os.getenv("API_KEY"))
   totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
   obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
   data=obj.holding().get('data') or []
   out=[]
   for p in data:
    if int(p.get('quantity') or 0)==0: continue
    out.append(f"{p.get('tradingsymbol')} ₹{p.get('ltp')} ({p.get('pnlpercentage')} P&L)")
   if not out: out=["No holdings"]
   self.wfile.write(json.dumps({"superposition": 75, "qubit":"error"}5, "qubit":" | ".join(out)}).encode())
  except Exception as e:
   self.wfile.write(json.dumps({"superposition": 75, "qubit":"error"}5, "qubit": f"Error:{str(e)[:80]}"}).encode())
