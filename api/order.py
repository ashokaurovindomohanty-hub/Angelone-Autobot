from http.server import BaseHTTPRequestHandler
import os, json, urllib.parse
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
  side = q.get('side',['BUY'])[0]
  price = q.get('price',['0'])[0]
  qty = q.get('qty',['1'])[0]
  client = os.getenv('CLIENT_ID')
  api_key = os.getenv('API_KEY')
  if not api_key:
   self.send_response(500); self.end_headers(); self.wfile.write(b'{"error":"Secrets missing"}'); return
  # TODO: Add AngelOne SDK order call here
  self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
  self.wfile.write(json.dumps({"status":"ready","side":side,"price":price,"qty":qty,"client":client}).encode())
