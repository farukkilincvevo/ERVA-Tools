"""Single-message native host; only the browser's explicit action is forwarded."""
import json,os,struct,subprocess,sys,time
from pathlib import Path
from browser_integration import command
from download_core import url_check
MAX=16384
def receive(stream):
    h=stream.read(4)
    if len(h)!=4:raise ValueError("Missing message header")
    n=struct.unpack("<I",h)[0]
    if not 0<n<=MAX:raise ValueError("Message size")
    b=stream.read(n)
    if len(b)!=n:raise ValueError("Incomplete message")
    return json.loads(b)
def respond(stream,data):
    b=json.dumps(data).encode();stream.write(struct.pack("<I",len(b))+b);stream.flush()
def launch():
    host=Path(sys.executable).resolve()
    exe=host.parent/("ErvaDownload.exe" if os.name=="nt" else "ErvaDownload")
    env=os.environ.copy();env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
    for k in ("LD_LIBRARY_PATH","DYLD_LIBRARY_PATH"):
        if k+"_ORIG" in env:env[k]=env[k+"_ORIG"]
        else:env.pop(k,None)
    kw={"stdin":subprocess.DEVNULL,"stdout":subprocess.DEVNULL,"stderr":subprocess.DEVNULL,"env":env}
    if os.name=="nt":
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
        kw["creationflags"]=subprocess.DETACHED_PROCESS|subprocess.CREATE_NO_WINDOW
    else:kw["start_new_session"]=True
    subprocess.Popen([str(exe),"--background"],**kw)
def handle(data):
    action=data.get("action")
    if action not in ("download","ping","show"):raise ValueError("Unknown action")
    url=url_check(data.get("url")) if action=="download" else None
    try:return command(action,url)
    except (OSError,KeyError,ValueError):pass
    launch()
    for _ in range(24):
        time.sleep(.5)
        try:return command(action,url)
        except (OSError,KeyError,ValueError):continue
    raise RuntimeError("ErvaDownload açılmadı. Uygulamayı bir kez açın.")
def main():
    if sys.argv[1:]==["--self-test"]:
        import io
        b=io.BytesIO();respond(b,{"action":"ping"});b.seek(0);assert receive(b)=={"action":"ping"};return
    try:respond(sys.stdout.buffer,handle(receive(sys.stdin.buffer)))
    except Exception as e:respond(sys.stdout.buffer,{"ok":False,"error":str(e)[:300]})
if __name__=="__main__":main()
