"""ERVA Software Tools - Faruk KILINÇ. Official release updater.
Unprivileged, HTTPS + GitHub asset SHA-256, no document access or telemetry.
"""
from __future__ import annotations
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import urllib.parse
import zipfile
from pathlib import Path, PurePosixPath
from queue import Queue, Empty

BRAND = "ERVA Software Tools - Faruk KILINÇ"
REPO = "farukkilincvevo/ERVA-Tools"
APPS = {"ErvaBelge", "ErvaPDF", "ErvaExcel", "ErvaOCR", "ErvaFatura", "ErvaPC", "ErvaBackup", "ErvaDownload", "ErvaTransfer", "ErvaArsiv", "ErvaServer", "ErvaTools-Manager"}
MARKER = ".erva-install.json"
MAX_DOWNLOAD = 512 * 1024 * 1024
MAX_EXTRACT = 2 * 1024 * 1024 * 1024
CHECK_MS = 60 * 60 * 1000

def version(s):
    if not re.fullmatch(r"\d+\.\d+\.\d+", s):raise ValueError("Invalid release version")
    return tuple(map(int,s.split(".")))

def system():
    return {"Windows":"Windows","Darwin":"macOS","Linux":"Linux"}[platform.system()]

def arch():
    v=platform.machine().lower()
    return {"amd64":"x86_64","aarch64":"arm64"}.get(v,v)

def cache_root():
    if os.name=="nt":base=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData/Local")))
    elif sys.platform=="darwin":base=Path.home()/"Library"/"Caches"
    else:base=Path(os.environ.get("XDG_CACHE_HOME",str(Path.home()/".cache")))
    p=base/"ERVA Software Tools"/"updates";p.mkdir(parents=True,exist_ok=True);return p

def installation(executable=None):
    exe=Path(executable or sys.executable).absolute()
    return exe.parent.parent.parent if sys.platform=="darwin" and exe.parent.name=="MacOS" and exe.parent.parent.name=="Contents" else exe.parent

def app_exe(root,name):
    return root/"Contents"/"MacOS"/name if system()=="macOS" else root/(name+".exe" if os.name=="nt" else name)

def helper_path(root):
    return root/"Contents"/"MacOS"/"ErvaUpdater" if system()=="macOS" else root/("ErvaUpdater.exe" if os.name=="nt" else "ErvaUpdater")

def marker_path(root):
    return root/"Contents"/"Resources"/MARKER if system()=="macOS" else root/MARKER

def marker(root):
    p=marker_path(root)
    if p.is_symlink() or not p.is_file():raise ValueError("Official installation marker missing")
    data=json.loads(p.read_text(encoding="utf-8"))
    if data.get("app") not in APPS or data.get("system")!=system() or data.get("arch")!=arch():raise ValueError("Incompatible installation")
    version(data["version"])
    managed=data.get("managed")
    if not isinstance(managed,list) or not all(isinstance(x,str) and x not in ("",".","..") and "/" not in x and "\\" not in x for x in managed):raise ValueError("Invalid managed paths")
    if not app_exe(root,data["app"]).is_file():raise ValueError("Application executable missing")
    return data

class Lock:
    """One running process per official installation, also held by installer."""
    def __init__(self,root):
        self.path=cache_root()/(hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()+".lock")
        self.f=None
    def acquire(self,timeout=0):
        self.f=self.path.open("a+b")
        self.f.seek(0,2)
        if self.f.tell()==0:self.f.write(b"0");self.f.flush()
        end=time.monotonic()+timeout
        while True:
            try:
                self.f.seek(0)
                if os.name=="nt":
                    import msvcrt
                    msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(self.f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                return True
            except OSError:
                if time.monotonic()>=end:self.f.close();self.f=None;return False
                time.sleep(.25)
    def close(self):
        if self.f:self.f.close();self.f=None

def release_asset(releases,name,current,osname):
    best=None
    for r in releases:
        if r.get("draft") or r.get("prerelease"):continue
        tag=r.get("tag_name","")
        if not tag.startswith(name+"-v"):continue
        v=tag[len(name)+2:]
        try:
            if version(v)<=version(current):continue
        except ValueError:continue
        filename=f"{name}-{v}-{osname}."+("zip" if osname=="Windows" else "tar.gz")
        url=f"https://github.com/{REPO}/releases/download/{tag}/{filename}"
        for a in r.get("assets",[]):
            digest=a.get("digest") or "";size=a.get("size",0)
            if a.get("name")!=filename or a.get("browser_download_url")!=url or a.get("state")!="uploaded":continue
            if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}",digest) or not isinstance(size,int) or not 0<size<=MAX_DOWNLOAD:continue
            if best is None or version(v)>version(best["version"]):
                best={"version":v,"name":filename,"url":url,"digest":digest[7:].lower(),"size":size}
    return best

class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlsplit(newurl)
        if u.scheme!="https" or u.hostname not in ("github.com","api.github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"):
            raise ValueError("Untrusted update redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def request(url):
    return urllib.request.build_opener(TrustedRedirect()).open(urllib.request.Request(url,headers={"User-Agent":"ERVA-Software-Tools-Updater/1","Accept":"application/vnd.github+json" if "api.github.com" in url else "application/octet-stream"}),timeout=25)

def find_update(name,current):
    best=None
    for page in range(1,6):
        with request(f"https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}") as response:
            data=json.loads(response.read(8*1024*1024+1))
        if not isinstance(data,list):raise ValueError("Invalid release response")
        a=release_asset(data,name,current,system())
        if a and (best is None or version(a["version"])>version(best["version"])):best=a
        if len(data)<100:break
    return best

def hash_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()

def download(asset,folder):
    p=folder/asset["name"];part=p.with_suffix(p.suffix+".part")
    if p.is_file() and p.stat().st_size==asset["size"] and hash_file(p)==asset["digest"]:return p
    total=0;h=hashlib.sha256()
    try:
        with request(asset["url"]) as response,part.open("wb") as f:
            while b:=response.read(1024*1024):
                total+=len(b)
                if total>asset["size"]:raise ValueError("Unexpected update size")
                h.update(b);f.write(b)
        if total!=asset["size"] or h.hexdigest()!=asset["digest"]:raise ValueError("Update checksum mismatch")
        part.replace(p);return p
    finally:part.unlink(missing_ok=True)

def safe_member(name):
    p=PurePosixPath(name)
    if not name or "\\" in name or ":" in name or p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("Unsafe archive path")
    return p

def extract(archive,dest,app):
    expected=app+".app" if system()=="macOS" else app
    seen=set();total=0
    def check(name,size):
        nonlocal total
        p=safe_member(name);k=str(p).casefold() if os.name=="nt" or sys.platform=="darwin" else str(p)
        if k in seen:raise ValueError("Duplicate archive path")
        seen.add(k);total+=size
        if total>MAX_EXTRACT or len(seen)>100000:raise ValueError("Archive extraction limit exceeded")
        if p.parts[0] not in (expected,"LICENSE","README.md","NOTICE.md"):raise ValueError("Unexpected archive root")
        return p
    if str(archive).endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                check(m.filename,m.file_size)
                if stat.S_ISLNK(m.external_attr>>16):raise ValueError("ZIP link denied")
            z.extractall(dest)
    else:
        with tarfile.open(archive,"r:gz") as t:
            members=t.getmembers()
            for m in members:
                check(m.name,m.size)
                if not (m.isfile() or m.isdir() or m.issym() or m.islnk()):raise ValueError("Unsupported archive member")
                if m.issym() or m.islnk():
                    link=PurePosixPath(m.linkname)
                    if link.is_absolute():raise ValueError("Absolute symlink denied")
                    target=((dest/m.name).parent if m.issym() else dest)/m.linkname
                    if not target.resolve().is_relative_to((dest/expected).resolve()):raise ValueError("External symlink denied")
            t.extractall(dest,members=members,filter="data")
    return dest/expected

def apply_update(root,archive,digest,target_version):
    """Stage on same volume; preserve user files and rollback on rename failure."""
    root=Path(root).absolute()
    if root.is_symlink():raise ValueError("Symlink installation root is unsupported")
    old=marker(root)
    if version(target_version)<=version(old["version"]):return
    if hash_file(archive)!=digest:raise ValueError("Update checksum mismatch")
    with tempfile.TemporaryDirectory(prefix=".erva-stage-",dir=root.parent) as tmp:
        new=extract(archive,Path(tmp),old["app"])
        info=marker(new)
        if info["app"]!=old["app"] or info["version"]!=target_version:raise ValueError("Wrong update package")
        if not helper_path(new).is_file():raise ValueError("Update helper missing")
        managed=set(old["managed"])
        # Preserve unknown top-level items (documents, personal settings).
        for p in root.iterdir():
            if p.name in managed:continue
            # macOS bundle contents are sealed; unknown items remain in backup.
            if system()=="macOS":continue
            dst=new/p.name
            if dst.exists() or dst.is_symlink():continue  # retained in the complete recovery backup
            if p.is_symlink():dst.symlink_to(os.readlink(p),target_is_directory=p.is_dir())
            elif p.is_dir():shutil.copytree(p,dst,symlinks=True)
            else:shutil.copy2(p,dst)
        backup=root.parent/(root.name+".erva-backup-"+old["version"])
        n=2
        while backup.exists():backup=root.parent/(root.name+".erva-backup-"+old["version"]+"-"+str(n));n+=1
        root.rename(backup)
        try:new.rename(root)
        except BaseException:
            backup.rename(root)
            raise
        # The complete previous installation is retained for manual recovery.

def log(folder,text):
    try:
        folder.mkdir(parents=True,exist_ok=True)
        p=folder/"update.log"
        if p.exists() and p.stat().st_size>100000:p.unlink()
        with p.open("a",encoding="utf-8") as f:f.write(time.strftime("%Y-%m-%d %H:%M:%S ")+text+"\n")
    except OSError:pass

def folder_for(root):
    p=cache_root()/hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()
    p.mkdir(parents=True,exist_ok=True);return p

def attach_footer(app,current=None):
    import tkinter as tk
    bar=tk.Frame(app,bg="#e5f1f0",height=28);bar.pack(side="bottom",fill="x");bar.pack_propagate(False)
    tk.Label(bar,text=BRAND,bg="#e5f1f0",fg="#245c60",font=("TkDefaultFont",9,"bold")).pack(side="left",padx=12)
    app.update_status=tk.StringVar(value="")
    if current:
        tk.Label(bar,text="v"+current,bg="#e5f1f0",fg="#245c60",font=("TkDefaultFont",9,"bold")).pack(side="right",padx=12)
    try:
        root=installation();base=root/"Contents"/"Resources" if system()=="macOS" else root
        path=base/"branding"/"app.png"
        if path.is_file():
            app._erva_icon=tk.PhotoImage(file=str(path));app.iconphoto(True,app._erva_icon)
    except Exception:pass
    tk.Label(bar,textvariable=app.update_status,bg="#e5f1f0",fg="#46676a",font=("TkDefaultFont",9)).pack(side="right",padx=12)

def run_app(factory,name,current):
    """No updater on source runs or smoke tests. Never interrupt document work."""
    if "--version-file" in sys.argv:
        p=Path(sys.argv[sys.argv.index("--version-file")+1]);p.write_text(json.dumps({"app":name,"version":current}),encoding="utf-8");return
    if not getattr(sys,"frozen",False):
        factory().mainloop();return
    root=installation()
    try:
        info=marker(root)
        if info["app"]!=name or info["version"]!=current or not helper_path(root).is_file():raise ValueError("Unrecognized package")
        folder=folder_for(root);lock=Lock(root)
    except Exception:
        app=factory();app.update_status.set("");app.mainloop();return
    if not lock.acquire(4):
        import tkinter as tk
        from tkinter import messagebox
        a=tk.Tk();a.withdraw();messagebox.showinfo(name,"Uygulama açık veya güncelleniyor. Biraz sonra yeniden açın.");a.destroy();return
    app=None;prepared=None;events=Queue()
    def worker():
        try:
            asset=find_update(name,current)
            if not asset:events.put(("ready",None));return
            events.put(("status",""))
            archive=download(asset,folder)
            events.put(("ready",(asset,archive)))
        except Exception as e:
            log(folder,"Check failed: "+type(e).__name__+" "+str(e));events.put(("status",""))
    def check():
        if prepared is None:
            threading.Thread(target=worker,daemon=True).start()
            app.update_status.set("")
            app.after(CHECK_MS,check)
    def poll():
        nonlocal prepared
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=="ready":
                    prepared=value
                    app.update_status.set("")
                    if value and hasattr(app,"on_update_ready"):app.on_update_ready()
                else:app.update_status.set(value)
        except Empty:pass
        app.after(500,poll)
    try:
        app=factory()
        app.after(1200,check);app.after(500,poll)
        app.mainloop()
        # No abrupt restart. Installer runs after the application has exited.
        while True:
            try:kind,value=events.get_nowait()
            except Empty:break
            if kind=="ready" and value:prepared=value
        if prepared:
            a,archive=prepared
            launch=Path(tempfile.mkdtemp(prefix="helper-",dir=folder))
            executable=launch/helper_path(root).name
            shutil.copy2(helper_path(root),executable)
            env=os.environ.copy()
            env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
            for k in ("LD_LIBRARY_PATH","DYLD_LIBRARY_PATH"):
                old=env.get(k+"_ORIG")
                if old is None:env.pop(k,None)
                else:env[k]=old
            kw={"cwd":str(launch),"env":env,"stdin":subprocess.DEVNULL,"stdout":subprocess.DEVNULL,"stderr":subprocess.DEVNULL}
            if os.name=="nt":
                import ctypes
                ctypes.windll.kernel32.SetDllDirectoryW(None)
                kw["creationflags"]=subprocess.CREATE_NO_WINDOW|subprocess.DETACHED_PROCESS
            else:kw["start_new_session"]=True
            subprocess.Popen([str(executable),"--apply-restart" if getattr(app,"restart_after_update",False) else "--apply",str(root),str(archive),a["digest"],a["version"]],**kw)
    except Exception as e:
        log(folder,"Application/update error: "+type(e).__name__+" "+str(e))
        raise
    finally:lock.close()

def setup_install(root,archive,digest,name,target):
    """Install/repair atomically, including an empty or interrupted old install."""
    root=Path(root).absolute();archive=Path(archive)
    expected=name+".app" if system()=="macOS" else name
    if name not in APPS or root.name!=expected or root.is_symlink():
        raise ValueError("Invalid install target")
    version(target)
    if hash_file(archive)!=digest:raise ValueError("Installer checksum mismatch")
    root.parent.mkdir(parents=True,exist_ok=True)
    lock=Lock(root)
    if not lock.acquire(15):raise RuntimeError("Application is running. Close it completely and retry.")
    try:
        old=None
        if root.exists():
            if not root.is_dir():raise ValueError("Installation path is not a directory")
            try:old=marker(root)
            except (OSError,ValueError,KeyError,TypeError):pass
            if old and old["app"]!=name:raise ValueError("Wrong application at destination")
            if old and version(old["version"])>version(target):return old
        with tempfile.TemporaryDirectory(prefix=".erva-install-",dir=root.parent) as tmp:
            staged=extract(archive,Path(tmp),name)
            info=marker(staged)
            if info["app"]!=name or info["version"]!=target or not helper_path(staged).is_file():
                raise ValueError("Invalid installer payload")
            backup=None
            if root.exists():
                # Preserve all previous content in a separate recovery folder.
                # Non-conflicting user files are also copied into the new install.
                managed=set(old["managed"] if old else ())|set(info["managed"])
                if system()!="macOS":
                    for item in root.iterdir():
                        if item.name in managed:continue
                        dst=staged/item.name
                        if dst.exists() or dst.is_symlink():continue
                        if item.is_symlink():continue
                        if item.is_dir():shutil.copytree(item,dst,symlinks=True)
                        elif item.is_file():shutil.copy2(item,dst)
                backup=root.with_name(root.name+".erva-recovery-"+str(time.time_ns()))
                for attempt in range(12):
                    try:root.rename(backup);break
                    except PermissionError:
                        if attempt==11:raise
                        time.sleep(1)
            try:staged.rename(root)
            except BaseException:
                if backup:backup.rename(root)
                raise
        return marker(root)
    finally:lock.close()

def install_log_path(name):
    if name not in APPS:raise ValueError("Invalid app")
    p=cache_root().parent/"install-logs";p.mkdir(parents=True,exist_ok=True)
    return p/(name+".log")

def update_registry(root):
    if os.name!="nt":return
    try:
        import winreg
        info=marker(root)
        key=r"Software\Microsoft\Windows\CurrentVersion\Uninstall"+"\\"+info["app"]
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_SET_VALUE) as k:
            if Path(winreg.QueryValueEx(k,"InstallLocation")[0]).resolve()==root.resolve():
                winreg.SetValueEx(k,"DisplayVersion",0,winreg.REG_SZ,info["version"])
    except OSError:pass

def main():
    if len(sys.argv)==7 and sys.argv[1]=="--install":
        root=Path(sys.argv[2]);name=sys.argv[5]
        try:
            info=setup_install(root,*sys.argv[3:]);update_registry(root)
            install_log_path(name).write_text("OK "+info["version"],encoding="utf-8")
            print("Installed "+info["version"],flush=True)
        except Exception as exc:
            import traceback
            message=type(exc).__name__+": "+str(exc)
            try:install_log_path(name).write_text(message+"\n"+traceback.format_exc(),encoding="utf-8")
            except OSError:pass
            print(message,flush=True);raise SystemExit(1)
        return
    if sys.argv[1:]==["--self-test"]:
        assert version("1.2.3")>(1,2,2);return
    if len(sys.argv)!=6 or sys.argv[1] not in ("--apply","--apply-restart"):raise SystemExit(2)
    restart=sys.argv[1]=="--apply-restart"
    root=Path(sys.argv[2]);archive=Path(sys.argv[3]);digest=sys.argv[4];target=sys.argv[5]
    folder=folder_for(root);lock=Lock(root)
    if not lock.acquire(120):log(folder,"Installation busy; retry on next launch");return
    try:
        # On Windows the GUI bootloader may still hold files for a short time.
        for attempt in range(12):
            try:apply_update(root,archive,digest,target);break
            except PermissionError:
                if attempt==11:raise
                time.sleep(1)
        update_registry(root);log(folder,"Installed "+target);archive.unlink(missing_ok=True)
    except Exception as e:
        log(folder,"Install failed: "+type(e).__name__+" "+str(e))
        if not restart:raise
    finally:lock.close()
        # Background applications are relaunched only after the installer
        # releases the lock; even on failed update, restore the old service.
    if restart:
        info=marker(root);exe=app_exe(root,info["app"])
        env=os.environ.copy();env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
        for k in ("LD_LIBRARY_PATH","DYLD_LIBRARY_PATH"):
            if k+"_ORIG" in env:env[k]=env[k+"_ORIG"]
            else:env.pop(k,None)
        kw={"env":env,"cwd":str(root),"stdin":subprocess.DEVNULL,"stdout":subprocess.DEVNULL,"stderr":subprocess.DEVNULL}
        if os.name=="nt":
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
            kw["creationflags"]=subprocess.CREATE_NO_WINDOW|subprocess.DETACHED_PROCESS
        else:kw["start_new_session"]=True
        subprocess.Popen([str(exe),"--background"],**kw)

if __name__=="__main__":main()
