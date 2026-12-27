from http.server import BaseHTTPRequestHandler
import json,os,traceback
import time
import os as _os
_orig=_os.makedirs
_os.makedirs=lambda *a,**k: None
import logzero
logzero.logfile=lambda *a,**k: None
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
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
for attempt in range(3):
    try:
        try:
        data = obj.generateSession(clientcode, password, totp)
    except Exception as e:
        self.send_response(200)
        self.send_header('Content-type','application/json')
        self.end_headers()
        self.wfile.write(b'{"holdings":[],"error":"AngelOne timeout - retrying","status":"retry"}')
except Exception as e:
    self.send_response(200)
    self.send_header('Content-type','application/json')
    self.end_headers()
    self.wfile.write(f'{{"holdings":[],"error":"{str(e)[:100]}"}}'.encode())
    return
        return
        break
    except Exception as e:
        if "timed out" in str(e).lower() and attempt < 2:
            time.sleep(2)
            continue
        raise
   data=obj.holding()
   self.send_response(200)
   self.send_header('Content-type','application/json')
   self.end_headers()
   self.wfile.write(json.dumps(data).encode())
  except Exception as e:
   self.send_response(500)
   self.send_header('Content-type','application/json')
   self.end_headers()
   self.wfile.write(json.dumps({"error":str(e),"trace":traceback.format_exc()[:1000]}).encode())
