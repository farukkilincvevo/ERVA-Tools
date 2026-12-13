"""Verified, versioned local directory backups. ERVA Software Tools - Faruk KILINÇ."""
from __future__ import annotations
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
import uuid
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone
from contextlib import contextmanager

VERSION="1.0.0"
MAX_FILES=200000
MAX_DIRS=50000
CHUNK=1024*1024
MANIFEST="manifest.json"
ID_PATTERN=r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}"
def plain(st,directory=False):
    return not getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0) and (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
def root_dir(path):
    if not str(path).strip():raise ValueError("Klasör seçin.")
    p=Path(path).expanduser().absolute()
    if not plain(p.lstat(),True):raise ValueError("Klasör bağlantı veya geçerli olmayan dizin.")
    return p.resolve(strict=True)
def validate(source,destination):
    s,d=root_dir(source),root_dir(destination)
    if s==d or s.is_relative_to(d) or d.is_relative_to(s):raise ValueError("Kaynak ve yedek hedefi birbirinin içinde olamaz.")
    return s,d
def check_cancel(cancel):
    if cancel():raise InterruptedError("İşlem iptal edildi.")
def digest(path,cancel=lambda:False):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        while b:=f.read(CHUNK):check_cancel(cancel);h.update(b)
    return h.hexdigest()
def write_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
    try:
        with tmp.open("w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

@contextmanager
def repo_lock(repo):
    p=repo/".backup.lock"
    if p.is_symlink():raise ValueError("Geçersiz kilit.")
    f=p.open("a+b")
    try:
        f.seek(0,2)
        if f.tell()==0:f.write(b"0");f.flush()
        f.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise RuntimeError("Yedek deposu başka işlemde kullanılıyor.")
        yield
    finally:f.close()

def repository(destination,create=False):
    dest=root_dir(destination);repo=dest/"ErvaBackup"
    if create:repo.mkdir(exist_ok=True)
    if not plain(repo.lstat(),True):raise ValueError("Geçersiz yedek deposu.")
    return repo

def relative(value):
    if not isinstance(value,str) or not value or "\\" in value or ":" in value or "\x00" in value:raise ValueError("Geçersiz dosya yolu.")
    p=PurePosixPath(value)
    if p.is_absolute() or not p.parts or any(x in (".","..") for x in p.parts) or p.as_posix()!=value:raise ValueError("Geçersiz dosya yolu.")
    if os.name=="nt":
        for part in p.parts:
            if part.endswith((" ",".")) or re.search(r'[<>:"|?*]',part) or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])",part.split(".")[0]):raise ValueError("Windows için geçersiz dosya adı.")
    return p.parts

def safe_under(root,parts,directory=False):
    p=root
    if not plain(p.lstat(),True):raise ValueError("Geçersiz kök.")
    for n,part in enumerate(parts):
        p=p/part
        st=p.lstat()
        if not plain(st,directory or n<len(parts)-1):raise ValueError("Bağlantı veya özel dosya reddedildi.")
    return p

def state(st):
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns

def open_source(path):
    # On Windows, deny concurrent writes/deletion while reading and do not
    # follow reparse points. The CRT fstat and path lstat use different
    # identity representations; compare each against its own initial state.
    if os.name!="nt":
        return os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    import ctypes
    import msvcrt
    from ctypes import wintypes
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    create=k.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=k.CloseHandle
    close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    handle=create(str(path),0x80000000,1,None,3,0x00200000|0x08000000,None)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:return msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except BaseException:close(handle);raise

def copy_verified(source,dest,cancel,expected=None):
    before=source.lstat()
    if not plain(before):raise ValueError("Özel dosya reddedildi.")
    h=hashlib.sha256();count=0
    fd=open_source(source)
    try:
        with os.fdopen(fd,"rb") as src,dest.open("xb") as out:
            fd=None
            opened=os.fstat(src.fileno())
            if not plain(opened) or opened.st_size!=before.st_size or state(source.lstat())!=state(before) or (os.name!="nt" and state(opened)!=state(before)):
                raise ValueError("Dosya okuma sırasında değişti.")
            while b:=src.read(CHUNK):
                check_cancel(cancel);h.update(b);out.write(b);count+=len(b)
            out.flush();os.fsync(out.fileno())
            if state(os.fstat(src.fileno()))!=state(opened) or state(source.lstat())!=state(before):raise ValueError("Dosya yedekleme sırasında değişti.")
    finally:
        if fd is not None:os.close(fd)
    value=h.hexdigest()
    if count!=before.st_size or expected is not None and value!=expected:raise ValueError("Dosya bütünlüğü uyuşmuyor.")
    # Preserve modification time, not ownership, ACLs or executable permissions.
    os.utime(dest,ns=(before.st_atime_ns,before.st_mtime_ns))
    return {"size":count,"sha256":value,"mtime_ns":before.st_mtime_ns}

def walk(source,cancel):
    dev=source.stat().st_dev;stack=[source];dirs=0
    while stack:
        check_cancel(cancel);d=stack.pop();dirs+=1
        if dirs>MAX_DIRS:raise ValueError("Klasör sınırı aşıldı.")
        if not plain(d.lstat(),True):raise ValueError("Klasör tarama sırasında değişti.")
        with os.scandir(d) as entries:
            for e in entries:
                check_cancel(cancel);p=Path(e.path);st=p.lstat()
                if st.st_dev!=dev:raise ValueError("Ayrı dosya sistemi bulundu: "+str(p))
                if plain(st,True):yield "dir",p;stack.append(p)
                elif plain(st):yield "file",p
                else:raise ValueError("Bağlantı veya özel dosya bulundu; eksik yedek oluşturulmadı: "+str(p))

def create_backup(source,destination,cancel=lambda:False,progress=lambda *_:None):
    source,destination=validate(source,destination);repo=repository(destination,True)
    ident=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:12]
    with repo_lock(repo):
        stage=Path(tempfile.mkdtemp(prefix=".partial-",dir=repo));data=stage/"data";data.mkdir()
        manifest={"format":1,"id":ident,"created":datetime.now(timezone.utc).isoformat(),"source":str(source),"files":[],"directories":[]}
        count=0;total=0
        try:
            for kind,p in walk(source,cancel):
                rel=p.relative_to(source).as_posix();parts=relative(rel);dst=data.joinpath(*parts)
                if kind=="dir":
                    dst.mkdir();manifest["directories"].append(rel);continue
                count+=1
                if count>MAX_FILES:raise ValueError("Dosya sınırı aşıldı.")
                safe_under(source,parts)
                meta=copy_verified(p,dst,cancel);manifest["files"].append({"path":rel,**meta});total+=meta["size"]
                progress(count,total,rel)
            manifest["bytes"]=total;manifest["file_count"]=count
            write_json(stage/MANIFEST,manifest)
            verify_snapshot(stage,cancel,lambda *_:None,allow_stage=True)
            check_cancel(cancel);stage.rename(repo/ident)
            return manifest
        finally:
            if stage.exists():shutil.rmtree(stage)

def read_manifest(snapshot,allow_stage=False):
    p=Path(snapshot)
    if not plain(p.lstat(),True):raise ValueError("Geçersiz yedek dizini.")
    f=p/MANIFEST
    if not plain(f.lstat()) or f.stat().st_size>128*1024*1024:raise ValueError("Geçersiz manifest.")
    m=json.loads(f.read_text(encoding="utf-8"))
    if m.get("format")!=1 or not re.fullmatch(ID_PATTERN,m.get("id","")) or not allow_stage and p.name!=m["id"]:raise ValueError("Geçersiz yedek kimliği.")
    fs=m.get("files");ds=m.get("directories")
    if not isinstance(fs,list) or not isinstance(ds,list) or len(fs)>MAX_FILES or len(ds)>MAX_DIRS:raise ValueError("Manifest sınırı.")
    seen=set()
    for path in ds+[x["path"] for x in fs]:
        parts=relative(path);key="/".join(parts)
        if os.name=="nt" or os.sys.platform=="darwin":key=key.casefold()
        if key in seen:raise ValueError("Yinelenen dosya yolu.")
        seen.add(key)
    for x in fs:
        if type(x.get("size")) is not int or x["size"]<0 or not re.fullmatch(r"[a-f0-9]{64}",x.get("sha256","")):raise ValueError("Geçersiz dosya özeti.")
    if m.get("file_count")!=len(fs) or m.get("bytes")!=sum(x["size"] for x in fs):raise ValueError("Manifest toplamları uyuşmuyor.")
    return m

def snapshots(destination):
    try:repo=repository(destination)
    except FileNotFoundError:return []
    out=[]
    for p in repo.iterdir():
        if not re.fullmatch(ID_PATTERN,p.name):continue
        try:out.append(read_manifest(p))
        except (OSError,ValueError,KeyError,TypeError):continue
    return sorted(out,key=lambda m:m["id"],reverse=True)

def get_snapshot(destination,ident):
    if not re.fullmatch(ID_PATTERN,ident):raise ValueError("Geçersiz yedek kimliği.")
    return repository(destination)/ident

def verify_snapshot(snapshot,cancel=lambda:False,progress=lambda *_:None,allow_stage=False):
    m=read_manifest(snapshot,allow_stage);data=Path(snapshot)/"data";count=0;total=0
    for rel in m["directories"]:check_cancel(cancel);safe_under(data,relative(rel),True)
    for x in m["files"]:
        check_cancel(cancel);p=safe_under(data,relative(x["path"]))
        if p.stat().st_size!=x["size"] or digest(p,cancel)!=x["sha256"]:raise ValueError("Bozuk veya değiştirilmiş dosya: "+x["path"])
        count+=1;total+=x["size"];progress(count,total,x["path"])
    return m

def verify(destination,ident,cancel=lambda:False,progress=lambda *_:None):
    repo=repository(destination)
    with repo_lock(repo):return verify_snapshot(get_snapshot(destination,ident),cancel,progress)

def restore(destination,ident,target,cancel=lambda:False,progress=lambda *_:None):
    repo=repository(destination);target=root_dir(target)
    if target==repo or target.is_relative_to(repo) or repo.is_relative_to(target):raise ValueError("Geri yükleme hedefi yedek deposuyla çakışıyor.")
    with repo_lock(repo):
        snapshot=get_snapshot(destination,ident);m=read_manifest(snapshot);data=snapshot/"data"
        final=target/("ErvaRestore-"+ident)
        if final.exists() or final.is_symlink():raise FileExistsError("Bu geri yükleme klasörü zaten var; başka hedef seçin.")
        stage=Path(tempfile.mkdtemp(prefix=".restore-",dir=target))
        try:
            for rel in sorted(m["directories"],key=lambda p:len(relative(p))):
                check_cancel(cancel);safe_under(data,relative(rel),True);stage.joinpath(*relative(rel)).mkdir(parents=True,exist_ok=True)
            count=0;total=0
            for x in m["files"]:
                check_cancel(cancel);parts=relative(x["path"]);src=safe_under(data,parts);dst=stage.joinpath(*parts);dst.parent.mkdir(parents=True,exist_ok=True)
                info=copy_verified(src,dst,cancel,x["sha256"])
                if info["size"]!=x["size"]:raise ValueError("Geri yükleme boyutu uyuşmuyor.")
                count+=1;total+=info["size"];progress(count,total,x["path"])
            check_cancel(cancel)
            if final.exists() or final.is_symlink():raise FileExistsError("Hedef oluşturulmuş; işlem durduruldu.")
            stage.rename(final);return final
        finally:
            if stage.exists():shutil.rmtree(stage)

def settings_path():
    if os.name=="nt":base=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData/Local")))
    elif os.sys.platform=="darwin":base=Path.home()/"Library"/"Application Support"
    else:base=Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))
    return base/"ERVA Software Tools"/"ErvaBackup"/"settings.json"
def load_settings():
    try:
        s=json.loads(settings_path().read_text(encoding="utf-8"))
        return s if isinstance(s,dict) else {}
    except (OSError,ValueError):return {}
def due(settings,now=None):
    now=time.time() if now is None else now
    hours=settings.get("hours",0)
    return hours in (1,6,12,24,168) and bool(settings.get("source") and settings.get("destination")) and now>=float(settings.get("last_success",0))+hours*3600
