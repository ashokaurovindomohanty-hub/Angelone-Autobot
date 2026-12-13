from http.server import BaseHTTPRequestHandler
import os, json, urllib.parse
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
  on = q.get('on',['false'])[0]
  self.send_response(200); self.send_header('Content-type','application/json'); self.end_headers()
  self.wfile.write(json.dumps({"autoTrade": on, "status":"wired"}).encode())
