from http.server import BaseHTTPRequestHandler
import os, json, urllib.parse
import pyotp
from SmartApi import SmartConnect
class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        side = q.get('side',['BUY'])[0]
        qty = q.get('qty',['2'])[0]
        price = q.get('price',['0'])[0]
        symbol = q.get('symbol',['RELIANCE'])[0]
        exchange = q.get('exchange',['NSE'])[0]
        try:
            obj = SmartConnect(api_key=os.getenv("API_KEY"))
            totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
            obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
            orderparams = {
                "variety": "NORMAL",
                "tradingsymbol": symbol,
                "symboltoken": "2885", # RELIANCE token
                "transactiontype": side,
                "exchange": exchange,
                "ordertype": "MARKET" if price=="0" else "LIMIT",
                "producttype": "DELIVERY",
                "duration": "DAY",
                "price": price,
                "quantity": qty
            }
            data = obj.placeOrder(orderparams)
            self.send_response(200)
            self.send_header('Content-type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"status":"placed","data":data}).encode())
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({"error":str(e)}).encode())
