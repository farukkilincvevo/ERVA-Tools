import unittest
import tempfile
import threading
import hashlib
import urllib.request
import urllib.error
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import download_core as c
from bridge import Bridge
DATA=b"erva-test-1234567890"*10000
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        start=0
        if self.headers.get("Range") and self.headers.get("If-Range")=='"test-v1"':
            start=int(self.headers["Range"].split("=")[1].split("-")[0]);self.send_response(206);self.send_header("Content-Range",f"bytes {start}-{len(DATA)-1}/{len(DATA)}")
        else:self.send_response(200)
        self.send_header("Content-Length",str(len(DATA)-start));self.send_header("ETag",'"test-v1"');self.end_headers();self.wfile.write(DATA[start:])
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=cls.s.serve_forever,daemon=True).start();cls.url=f"http://127.0.0.1:{cls.s.server_port}/test.bin"
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close()
    def test_download_resume(self):
        with tempfile.TemporaryDirectory() as d:
            j=c.new_job(self.url,d);p=c.part_path(j);p.write_bytes(DATA[:12345]);j["etag"]='"test-v1"'
            dest=c.transfer(j);self.assertEqual(dest.read_bytes(),DATA);self.assertEqual(j["sha256"],hashlib.sha256(DATA).hexdigest());self.assertFalse(p.exists())
    def test_restart_and_collision(self):
        with tempfile.TemporaryDirectory() as d:
            j=c.new_job(self.url,d);c.part_path(j).write_bytes(b"wrong");j["etag"]='"old"';old=Path(d)/"test.bin";old.write_bytes(b"preserve")
            new=c.transfer(j);self.assertEqual(old.read_bytes(),b"preserve");self.assertEqual(new.read_bytes(),DATA)
    def test_pause(self):
        with tempfile.TemporaryDirectory() as d:
            j=c.new_job(self.url,d)
            with self.assertRaises(c.Paused):c.transfer(j,lambda:True)
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"queue.json";m=c.Manager(p);i=m.add(self.url,d);m2=c.Manager(p);self.assertEqual(m2.get(i)["status"],"paused")
    def test_url_and_filename(self):
        for u in ("file:///etc/passwd","ftp://x","https://a:b@example.com/"):
            with self.assertRaises(ValueError):c.url_check(u)
        self.assertEqual(c.safe_name("../CON"),"_CON")
    def test_bridge(self):
        received=[];b=Bridge(received.append,port=0)
        try:
            url=f"http://127.0.0.1:{b.server.server_port}/download";data=json.dumps({"url":self.url}).encode()
            def send(token,origin=None):
                headers={"Content-Type":"application/json","Authorization":"Bearer "+token}
                if origin:headers["Origin"]=origin
                return urllib.request.urlopen(urllib.request.Request(url,data=data,headers=headers),timeout=5)
            with self.assertRaises(urllib.error.HTTPError) as e:send("wrong")
            self.assertEqual(e.exception.code,401)
            with self.assertRaises(urllib.error.HTTPError) as e:send(b.token,"https://example.com")
            self.assertEqual(e.exception.code,403)
            with send(b.token) as r:self.assertEqual(r.status,202)
            self.assertEqual(received,[self.url])
        finally:b.close()
if __name__=="__main__":unittest.main()
