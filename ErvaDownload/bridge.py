"""Opt-in loopback bridge. Never accepts unauthenticated browser requests."""
import json
import hmac
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from download_core import url_check

PORT=48763
MAX_BODY=16384

class Bridge:
    def __init__(self,enqueue,token=None,port=PORT,show=lambda:None):
        self.token=token or secrets.token_urlsafe(32);self.enqueue=enqueue
        owner=self;self.show=show
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def origin(self):
                o=self.headers.get("Origin","")
                return o if re.fullmatch(r"(?:chrome-extension://[a-p]{32}|moz-extension://[a-fA-F0-9-]{36})",o) else None
            def reply(self,code,body):
                b=json.dumps(body).encode();self.send_response(code)
                if self.origin():self.send_header("Access-Control-Allow-Origin",self.origin());self.send_header("Vary","Origin")
                self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.end_headers()
                if b:self.wfile.write(b)
            def local(self):
                return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}") and self.client_address[0]=="127.0.0.1"
            def do_OPTIONS(self):
                if not self.local() or not self.origin() or self.path!="/download":self.reply(403,{});return
                self.send_response(204);self.send_header("Access-Control-Allow-Origin",self.origin());self.send_header("Access-Control-Allow-Methods","POST");self.send_header("Access-Control-Allow-Headers","Authorization, Content-Type");self.send_header("Vary","Origin");self.end_headers()
            def do_POST(self):
                if not self.local() or self.path!="/download":self.reply(404,{});return
                if self.headers.get("Origin") and not self.origin():self.reply(403,{});return
                if not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+owner.token):self.reply(401,{"error":"Eşleştirme kodu yanlış"});return
                if self.headers.get("Content-Type","").split(";")[0]!="application/json":self.reply(415,{});return
                try:
                    n=int(self.headers.get("Content-Length","0"))
                    if not 0<n<=MAX_BODY:raise ValueError("İstek boyutu geçersiz.")
                    self.connection.settimeout(5)
                    data=json.loads(self.rfile.read(n));action=data.get("action","download")
                    if action=="ping":self.reply(200,{"ok":True});return
                    if action=="show":owner.show();self.reply(200,{"ok":True});return
                    if action!="download":raise ValueError("Invalid command")
                    url=url_check(data["url"]);owner.enqueue(url);self.reply(202,{"ok":True})
                except Exception:self.reply(400,{"error":"Geçersiz bağlantı veya kuyruk dolu"})
        self.server=ThreadingHTTPServer(("127.0.0.1",port),Handler);self.server.daemon_threads=True
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def close(self):self.server.shutdown();self.server.server_close()
