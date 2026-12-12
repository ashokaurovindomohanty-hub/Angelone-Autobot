from http.server import BaseHTTPRequestHandler
import json
class handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({"note":"Journal ready - add notes via POST soon"}).encode())
 def do_POST(self):
  l=int(self.headers.get('Content-Length',0))
  body=self.rfile.read(l).decode()
  self.send_response(200)
  self.send_header('Content-type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({"saved":body}).encode())
