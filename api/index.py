import os, pyotp
from SmartApi import SmartConnect
from http.server import BaseHTTPRequestHandler
import json
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            obj = SmartConnect(api_key=os.getenv("API_KEY"))
            totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
            obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
            # example LTP fetch for RELIANCE
            data = obj.ltpData("NSE", "RELIANCE-EQ", "2885")
            ltp = data['data']['ltp']
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"ltp": ltp}).encode())
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())
