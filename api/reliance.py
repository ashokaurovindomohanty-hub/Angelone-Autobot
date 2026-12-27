from http.server import BaseHTTPRequestHandler
import json, os, time
from datetime import datetime
import os as _os
_orig=_os.makedirs
_os.makedirs=lambda *a,**k: None
import logzero
logzero.logfile=lambda *a,**k: None
_cache = {"ltp": None, "time": 0}
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
        # 5-min cache + market hours 9:15-15:30 IST
        now = datetime.now()
        is_market = 9 <= now.hour < 16 and now.weekday() < 5
        if not is_market:
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"market_closed": True}).encode())
            return
        if _cache["ltp"] and time.time() - _cache["time"] < 300:
            ltp = _cache["ltp"]
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"symbol":"RELIANCE-EQ","ltp":ltp,"ready":8000//ltp,"cached":True}).encode())
            return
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
        ltp=obj.ltpData("NSE","RELIANCE-EQ","2885")['data']['ltp']
        _cache["ltp"] = ltp
        _cache["time"] = time.time()
        self.send_response(200)
        self.send_header('Content-type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps({"symbol":"RELIANCE-EQ","ltp":ltp,"ready":8000//ltp}).encode())
