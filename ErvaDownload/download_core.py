"""ERVA Software Tools - Faruk KILINÇ. HTTP(S) download engine."""
from __future__ import annotations
import hashlib
import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

VERSION="1.0.2"
CHUNK=256*1024
MAX_JOBS=1000
class Paused(Exception):pass

def url_check(url):
    if not isinstance(url,str) or len(url)>8192 or any(ord(c)<32 for c in url):raise ValueError("Geçersiz bağlantı.")
    u=urllib.parse.urlsplit(url)
    if u.scheme not in ("http","https") or not u.hostname or u.username is not None or u.password is not None:raise ValueError("Yalnız HTTP/HTTPS bağlantıları desteklenir; URL içinde kullanıcı bilgisi bulunamaz.")
    return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path or "/",u.query,""))

def safe_name(name):
    name=urllib.parse.unquote(str(name)).replace("\\","/").split("/")[-1]
    name=re.sub(r'[\x00-\x1f<>:"/\\|?*]',"_",name).strip(" .")
    if not name:name="download"
    if re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])",name.split(".")[0]):name="_"+name
    return name[:180].rstrip(" .") or "download"

def name_from_url(url):return safe_name(urllib.parse.urlsplit(url).path or "download")
def config_dir():
    if os.name=="nt":base=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData/Local")))
    elif os.sys.platform=="darwin":base=Path.home()/"Library"/"Application Support"
    else:base=Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))
    p=base/"ERVA Software Tools"/"ErvaDownload";p.mkdir(parents=True,exist_ok=True);return p

def atomic_json(path,data):
    path=Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:p=Path(f.name)
    try:
        with p.open("w",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        p.replace(path)
    finally:p.unlink(missing_ok=True)

def new_job(url,directory,name=""):
    url=url_check(url);folder=Path(directory).expanduser().resolve(strict=True)
    if not folder.is_dir():raise ValueError("İndirme klasörü geçersiz.")
    ident=uuid.uuid4().hex
    return {"id":ident,"url":url,"folder":str(folder),"name":safe_name(name) if name else name_from_url(url),"status":"queued","received":0,"total":None,"etag":None,"sha256":None,"error":"","final":None}

def part_path(job):
    if not re.fullmatch(r"[a-f0-9]{32}",job["id"]):raise ValueError("Geçersiz indirme kimliği")
    return Path(job["folder"])/(".erva-download-"+job["id"]+".part")

def valid_etag(tag):return isinstance(tag,str) and len(tag)<512 and tag.startswith('"') and tag.endswith('"') and "\r" not in tag and "\n" not in tag

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        url_check(newurl)
        if urllib.parse.urlsplit(req.full_url).scheme=="https" and urllib.parse.urlsplit(newurl).scheme!="https":raise ValueError("HTTPS bağlantısının HTTP'ye düşürülmesi reddedildi.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def open_response(url,headers,timeout=25):
    return urllib.request.build_opener(Redirect()).open(urllib.request.Request(url,headers=headers),timeout=timeout)

def claim_final(part,folder,name):
    # Atomic exclusive creation via hardlink when supported; otherwise
    # copy into an exclusive destination, never overwrite a user file.
    p=Path(name);base=p.stem;ext=p.suffix
    for n in range(1,10001):
        dest=folder/(name if n==1 else f"{base} ({n}){ext}")
        try:
            os.link(part,dest)
        except FileExistsError:continue
        except OSError:
            try:
                with dest.open("xb") as out:
                    try:
                        with part.open("rb") as inp:
                            while b:=inp.read(CHUNK):out.write(b)
                        out.flush();os.fsync(out.fileno())
                    except BaseException:
                        out.close();dest.unlink(missing_ok=True);raise
            except FileExistsError:continue
        part.unlink();return dest
    raise ValueError("Benzersiz dosya adı oluşturulamadı.")

def transfer(job,stop=lambda:False,progress=lambda *_:None,persist=lambda:None):
    url=url_check(job["url"]);part=part_path(job);folder=Path(job["folder"])
    if part.is_symlink():raise ValueError("Geçici dosya bağlantı olamaz.")
    offset=part.stat().st_size if part.exists() else 0
    etag=job.get("etag")
    if offset and not valid_etag(etag):offset=0
    headers={"User-Agent":"ErvaDownload/1.0","Accept-Encoding":"identity"}
    if offset:headers.update({"Range":f"bytes={offset}-","If-Range":etag})
    if stop():raise Paused()
    try:r=open_response(url,headers)
    except urllib.error.HTTPError as e:
        if e.code!=416 or not offset:raise
        e.close();offset=0;r=open_response(url,{"User-Agent":"ErvaDownload/1.0","Accept-Encoding":"identity"})
    with r:
        code=r.status
        tag=r.headers.get("ETag");encoding=r.headers.get("Content-Encoding","identity")
        if encoding.lower()!="identity":raise ValueError("Sunucu sıkıştırılmış aktarım gönderdi; güvenli devam mümkün değil.")
        if code==206:
            match=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers.get("Content-Range",""))
            if not offset or not match or int(match[1])!=offset or tag!=etag:raise ValueError("Sunucu beklenmeyen kısmi yanıt verdi.")
            end,total=int(match[2]),int(match[3])
            if end!=total-1 or end<offset:raise ValueError("Eksik aralık yanıtı.")
        elif code==200:
            offset=0
            size=r.headers.get("Content-Length");total=int(size) if size and size.isdigit() else None
        else:raise ValueError(f"HTTP {code}")
        if total is not None and total<offset:raise ValueError("Geçersiz içerik uzunluğu.")
        # Truncate old data BEFORE persisting the replacement validator.
        # A crash cannot associate old bytes with a new ETag.
        if offset==0:
            with part.open("wb"):pass
        job.update(received=offset,total=total,etag=tag if valid_etag(tag) else None,status="downloading",error="")
        persist()
        start=time.monotonic();last=start;received=offset
        with part.open("ab") as f:
            while True:
                if stop():raise Paused()
                chunk=r.read(CHUNK)
                if not chunk:break
                f.write(chunk);received+=len(chunk)
                if total is not None and received>total:raise ValueError("Sunucu beklenenden fazla veri gönderdi.")
                job["received"]=received
                now=time.monotonic()
                if now-last>=.3:progress(received,total,(received-offset)/max(.001,now-start));last=now
            f.flush();os.fsync(f.fileno())
        if total is not None and received!=total:raise ValueError("İndirme eksik; devam ettirin.")
    if stop():raise Paused()
    h=hashlib.sha256()
    with part.open("rb") as f:
        while b:=f.read(CHUNK):
            if stop():raise Paused()
            h.update(b)
    dest=claim_final(part,folder,safe_name(job["name"]))
    job.update(status="complete",received=received,total=received,sha256=h.hexdigest(),final=str(dest),error="")
    persist();progress(received,received,0);return dest

class Manager:
    """Persistent queue; independent downloads run concurrently."""
    def __init__(self,path,notify=lambda *_:None,parallel=3):
        self.path=Path(path);self.notify=notify;self.parallel=parallel;self.lock=threading.RLock();self.running={};self.closed=False
        try:
            raw=json.loads(self.path.read_text(encoding="utf-8"))
            self.jobs=[j for j in raw if isinstance(j,dict) and re.fullmatch(r"[a-f0-9]{32}",j.get("id",""))][:MAX_JOBS]
        except (OSError,ValueError,TypeError):self.jobs=[]
        for j in self.jobs:
            if j.get("status") in ("queued","downloading"):j["status"]="paused"
    def save(self):
        with self.lock:atomic_json(self.path,self.jobs)
    def list(self):
        with self.lock:return [dict(j) for j in self.jobs]
    def add(self,url,folder,name=""):
        with self.lock:
            if len(self.jobs)>=MAX_JOBS:raise ValueError("Kuyruk dolu; tamamlanan kayıtları kaldırın.")
            j=new_job(url,folder,name);self.jobs.append(j);self.save();return j["id"]
    def get(self,ident):return next((j for j in self.jobs if j["id"]==ident),None)
    def start(self,ident):
        with self.lock:
            j=self.get(ident)
            if j and j["status"]!="complete" and ident not in self.running:j.update(status="queued",error="");self.save()
    def pause(self,ident):
        with self.lock:
            if ident in self.running:self.running[ident].set()
            else:
                j=self.get(ident)
                if j and j["status"]=="queued":j["status"]="paused";self.save()
    def remove(self,ident):
        with self.lock:
            if ident in self.running:raise ValueError("Önce indirmeyi duraklatın.")
            j=self.get(ident)
            if j:
                if j["status"]!="complete":part_path(j).unlink(missing_ok=True)
                self.jobs.remove(j);self.save()
    def pump(self):
        with self.lock:
            if self.closed:return
            for j in self.jobs:
                if len(self.running)>=self.parallel:break
                if j["status"]!="queued" or j["id"] in self.running:continue
                stop=threading.Event();self.running[j["id"]]=stop;j["status"]="downloading"
                threading.Thread(target=self.worker,args=(j,stop),daemon=True).start()
    def worker(self,j,stop):
        try:transfer(j,stop.is_set,lambda n,t,s:self.notify(j["id"],s),self.save)
        except Paused:j["status"]="paused"
        except Exception as e:j.update(status="error",error=str(e)[:300])
        finally:
            with self.lock:
                self.running.pop(j["id"],None)
                try:self.save()
                except OSError:pass
            self.notify(j["id"],0)
    def shutdown(self):
        with self.lock:
            self.closed=True
            for e in self.running.values():e.set()
    def idle(self):
        with self.lock:return not self.running
