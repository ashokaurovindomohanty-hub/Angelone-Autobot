from http.server import BaseHTTPRequestHandler
import json,os,traceback,time
import os as _os
_orig=_os.makedirs
_os.makedirs=lambda *a,**k: None
import logzero
logzero.logfile=lambda *a,**k: None
_cache={"data":None,"time":0}
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _cache
        try:
            if time.time() - _cache["time"] < 30 and _cache["data"]:
                self.send_response(200)
                self.send_header('Content-type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps(_cache["data"]).encode())
                return
            import pyotp
            from SmartApi import SmartConnect
            obj=SmartConnect(api_key=os.getenv("API_KEY"))
            totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
            obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
            data=obj.holding()
            _cache={"data":data,"time":time.time()}
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error":str(e),"trace":traceback.format_exc()[:1000]}).encode())
