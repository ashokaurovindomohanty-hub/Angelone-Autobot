from http.server import BaseHTTPRequestHandler
import json, os, traceback
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            import pyotp
            from SmartApi import SmartConnect
            obj = SmartConnect(api_key=os.getenv("API_KEY"))
            totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
            obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
            data = obj.ltpData("NSE","RELIANCE-EQ","2885")
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"ltp":data['data']['ltp']}).encode())
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error":str(e),"trace":traceback.format_exc()[:800]}).encode())
