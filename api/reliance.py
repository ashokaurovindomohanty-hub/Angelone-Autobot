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
  ltp=obj.ltpData("NSE","RELIANCE-EQ","2885")['data']['ltp']
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({"symbol":"RELIANCE-EQ","ltp":ltp,"ready":8000//ltp}).encode())
