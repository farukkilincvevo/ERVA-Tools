"""Exercise the packaged extension's real native messaging in Chromium."""
import os,sys,json,time,tempfile,subprocess,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
from browser_integration import CHROMIUM_ID,HOST,manifest
DATA=b"ERVA browser integration fixture\n"*100
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200);self.send_header("Content-Length",str(len(DATA)));self.end_headers();self.wfile.write(DATA)
    def log_message(self,*a):pass
def main():
    root=Path("dist/ErvaDownload").resolve();ext=root/"extension/chromium";assert ext.is_dir()
    with tempfile.TemporaryDirectory(prefix="erva-browser-test-") as d:
        home=Path(d);(home/"Downloads").mkdir();conf=home/".config";conf.mkdir()
        cfg=conf/"ERVA Software Tools"/"ErvaDownload";cfg.mkdir(parents=True)
        # Precreate only a local destination, not an authentication token.
        (cfg/"settings.json").write_text(json.dumps({"folder":str(home/"Downloads")}))
        for p in ("chromium","google-chrome","google-chrome-for-testing"):
            m=conf/p/"NativeMessagingHosts";m.mkdir(parents=True)
            (m/(HOST+".json")).write_text(json.dumps(manifest(False,root/"ErvaBrowserHost")))
        # Chromium uses the actual user-data directory for per-user hosts.
        m=home/"profile"/"NativeMessagingHosts";m.mkdir(parents=True)
        (m/(HOST+".json")).write_text(json.dumps(manifest(False,root/"ErvaBrowserHost")))
        env=os.environ.copy();env.update(HOME=str(home),XDG_CONFIG_HOME=str(conf),XDG_CACHE_HOME=str(home/".cache"))
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
        app=subprocess.Popen([str(root/"ErvaDownload"),"--background"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                if app.poll() is not None:raise RuntimeError("Desktop application exited")
                if (cfg/"settings.json").is_file() and json.loads((cfg/"settings.json").read_text()).get("token"):break
                time.sleep(.5)
            else:raise RuntimeError("Native bridge did not start")
            with sync_playwright() as p:
                context=p.chromium.launch_persistent_context(str(home/"profile"),channel="chromium",headless=True,env=env,args=["--disable-extensions-except="+str(ext),"--load-extension="+str(ext),"--no-sandbox"])
                try:
                    worker=next((w for w in context.service_workers if CHROMIUM_ID in w.url),None)
                    if worker is None:worker=context.wait_for_event("serviceworker",timeout=30000)
                    assert CHROMIUM_ID in worker.url,worker.url
                    result=worker.evaluate("()=>chrome.runtime.sendNativeMessage('com.erva.download',{action:'ping'})")
                    assert result.get("ok"),result
                    url=f"http://127.0.0.1:{server.server_port}/fixture.bin"
                    result=worker.evaluate("url=>chrome.runtime.sendNativeMessage('com.erva.download',{action:'download',url})",url)
                    assert result.get("ok"),result
                    target=home/"Downloads/fixture.bin"
                    for _ in range(60):
                        if target.exists() and target.stat().st_size==len(DATA):break
                        time.sleep(.5)
                    assert target.read_bytes()==DATA
                    print("Real Chromium extension -> native host -> desktop download: OK")
                finally:context.close()
        finally:
            app.terminate()
            try:app.wait(timeout=10)
            except subprocess.TimeoutExpired:app.kill();app.wait()
            server.shutdown();server.server_close()
if __name__=="__main__":main()
