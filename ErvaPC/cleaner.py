"""Explicit, age-limited cleanup of known user-owned disposable files.

No registry changes, recursive deletion, elevation, or user-selected delete roots.
Scans are read-only. Permanent removal requires explicit UI confirmation.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from collections import Counter
import os
import re
import stat
import sys
import time
import tempfile
import psutil

MAX_ENTRIES=150_000
MAX_CANDIDATES=50_000
DAY=86400
CATEGORIES={
    "temp":"Eski geçici dosyalar",
    "thumb":"Küçük resim önbelleği",
    "browser":"Tarayıcı önbelleği",
    "shader":"Grafik / shader önbelleği",
    "package":"Paket indirme önbelleği",
    "crash":"Eski çökme raporları",
}
QUICK=("temp","thumb")
FULL=tuple(CATEGORIES)

@dataclass(frozen=True)
class Spec:
    category:str
    root:Path
    days:int
    pattern:str=""
    busy:tuple[str,...]=()
    recursive:bool=True

@dataclass(frozen=True)
class Candidate:
    category:str
    root:Path
    relative:tuple[str,...]
    size:int
    mtime_ns:int
    ctime_ns:int
    dev:int
    ino:int
    @property
    def path(self):return self.root.joinpath(*self.relative)

@dataclass
class Plan:
    files:list[Candidate]
    skipped:int=0
    partial:bool=False
    busy_categories:tuple[str,...]=()

def plain(st,directory=False):
    return not (getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)) and (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))

def safe_dir(path):
    path=Path(path).absolute()
    if not path.anchor:return False
    p=Path(path.anchor)
    try:
        if not plain(p.lstat(),True):return False
        for part in path.parts[1:]:
            if part in (".",".."):return False
            p=p/part
            if not plain(p.lstat(),True):return False
        return True
    except OSError:return False

def process_names():
    names=set()
    for p in psutil.process_iter(["name"],ad_value=None):
        try:
            n=(p.info.get("name") or "").casefold()
            names.add(n.removesuffix(".exe"))
        except (psutil.Error,OSError):pass
    return names

def busy(spec,names):
    return any(any(n==key or n.startswith(key+" ") or n.startswith(key+"-") for n in names) for key in spec.busy)

def specs():
    home=Path.home().absolute()
    out=[]
    def add(cat,p,days,pattern="",running=(),recursive=True):
        out.append(Spec(cat,Path(p).absolute(),days,pattern,running,recursive))
    def profiles(base,cache_names,process,firefox=False):
        if not safe_dir(base):return
        try:children=list(base.iterdir())
        except OSError:return
        for p in children[:300]:
            if not safe_dir(p):continue
            if not firefox and not (p.name=="Default" or re.fullmatch(r"Profile \d+",p.name) or p.name=="Guest Profile"):continue
            for n in cache_names:add("browser",p/n,7,running=process)
    chrome=("chrome","google chrome","chromium","chromium-browser")
    edge=("msedge","microsoft edge")
    brave=("brave","brave browser")
    firefox=("firefox","firefox-bin")
    if sys.platform=="win32":
        local=home/"AppData"/"Local"
        add("temp",local/"Temp",7,r"\.(tmp|temp|dmp|log)$")
        add("thumb",local/"Microsoft"/"Windows"/"Explorer",7,r"^thumbcache_.*\.db$")
        add("shader",local/"D3DSCache",14)
        add("shader",local/"NVIDIA"/"DXCache",14)
        add("shader",local/"NVIDIA"/"GLCache",14)
        add("shader",local/"AMD"/"DxCache",14)
        add("crash",local/"CrashDumps",30,r"\.dmp$")
        add("package",local/"pip"/"Cache"/"http-v2",14,running=("pip","python","pythonw"))
        for base,proc in [(local/"Google"/"Chrome"/"User Data",chrome),(local/"Microsoft"/"Edge"/"User Data",edge),(local/"BraveSoftware"/"Brave-Browser"/"User Data",brave)]:
            profiles(base,("Cache","Code Cache","GPUCache"),proc)
        profiles(local/"Mozilla"/"Firefox"/"Profiles",("cache2",),firefox,True)
    elif sys.platform=="darwin":
        cache=home/"Library"/"Caches"
        add("temp",home/"Library"/"Caches"/"TemporaryItems",7,r"\.(tmp|temp|log)$")
        tmp=Path(tempfile.gettempdir()).resolve()
        try:
            st=tmp.stat()
            if tmp.is_relative_to(Path("/private/var/folders")) and st.st_uid==os.getuid() and not st.st_mode&0o022:
                add("temp",tmp,7,r"\.(tmp|temp|log)$")
        except OSError:pass
        add("thumb",cache/"thumbnails",7)
        add("crash",home/"Library"/"Logs"/"DiagnosticReports",30,r"\.(ips|crash|hang|spin)$")
        add("package",cache/"pip"/"http-v2",14,running=("pip","python","python3"))
        for base,proc in [(cache/"Google"/"Chrome",chrome),(cache/"Microsoft Edge",edge),(cache/"BraveSoftware"/"Brave-Browser",brave)]:
            profiles(base,("Cache","Code Cache","GPUCache"),proc)
        profiles(cache/"Firefox"/"Profiles",("cache2",),firefox,True)
    else:
        cache=home/".cache"
        add("temp",home/".local"/"share"/"tmp",7,r"\.(tmp|temp|log)$")
        add("temp",Path("/tmp"),7,r"\.(tmp|temp|log)$",recursive=False)
        add("thumb",cache/"thumbnails",7)
        add("shader",cache/"mesa_shader_cache",14)
        add("shader",cache/"mesa_shader_cache_db",14)
        add("package",cache/"pip"/"http-v2",14,running=("pip","python","python3"))
        for base,proc in [(cache/"google-chrome",chrome),(cache/"chromium",chrome),(cache/"microsoft-edge",edge),(cache/"BraveSoftware"/"Brave-Browser",brave)]:
            profiles(base,("Cache","Code Cache","GPUCache"),proc)
        profiles(cache/"mozilla"/"firefox",("cache2",),firefox,True)
    return out

def allowed_file(st,spec,filename,now):
    if not plain(st) or st.st_nlink!=1:return False
    if hasattr(os,"getuid") and st.st_uid!=os.getuid():return False
    # Recent access/changes are excluded as well as recent writes.
    if max(st.st_mtime,st.st_atime,st.st_ctime)>now-spec.days*DAY:return False
    return not spec.pattern or re.search(spec.pattern,filename,re.I) is not None

def scan(categories,cancel=lambda:False,progress=lambda _:None,*,_specs=None,now=None):
    categories=set(categories)
    if not categories<=set(CATEGORIES):raise ValueError("Bilinmeyen temizlik kategorisi.")
    now=time.time() if now is None else now
    names=process_names();plan=Plan([]);visited=set();seen=set();count=0;blocked=set()
    for spec in specs() if _specs is None else _specs:
        if spec.category not in categories:continue
        if busy(spec,names):blocked.add(spec.category);continue
        root=spec.root
        if not safe_dir(root):continue
        try:dev=root.lstat().st_dev
        except OSError:continue
        stack=[root]
        while stack:
            if cancel():plan.partial=True;break
            d=stack.pop()
            if d in visited:continue
            visited.add(d)
            if not safe_dir(d):plan.skipped+=1;continue
            try:
                with os.scandir(d) as entries:
                    for e in entries:
                        count+=1
                        if cancel() or count>MAX_ENTRIES or len(plan.files)>=MAX_CANDIDATES:
                            plan.partial=True;break
                        if count%1000==0:progress(count)
                        try:
                            p=Path(e.path);st=p.lstat()
                            if st.st_dev!=dev:plan.skipped+=1;continue
                            if plain(st,True):
                                if spec.recursive:stack.append(p)
                                continue
                            if not allowed_file(st,spec,e.name,now):plan.skipped+=1;continue
                            key=os.path.normcase(str(p))
                            if key in seen:continue
                            seen.add(key)
                            plan.files.append(Candidate(spec.category,root,p.relative_to(root).parts,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_dev,st.st_ino))
                        except OSError:plan.skipped+=1
                if plan.partial:break
            except OSError:plan.skipped+=1
        if plan.partial:break
    plan.busy_categories=tuple(sorted(blocked))
    return plan

def totals(plan):
    result={k:[0,0] for k in CATEGORIES}
    for f in plan.files:result[f.category][0]+=1;result[f.category][1]+=f.size
    return result

def same(st,c):
    return plain(st) and st.st_nlink==1 and (st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_dev,st.st_ino)==(c.size,c.mtime_ns,c.ctime_ns,c.dev,c.ino) and (not hasattr(os,"getuid") or st.st_uid==os.getuid())

def remove_one(c,spec,now):
    if not c.relative or any(not p or p in (".","..") or "/" in p or "\\" in p for p in c.relative):raise ValueError("Geçersiz yol")
    if (not spec.recursive and len(c.relative)!=1) or c.root!=spec.root or c.category!=spec.category:raise ValueError("İzin dışı temizlik konumu")
    if os.name!="nt" and os.unlink in os.supports_dir_fd and hasattr(os,"O_NOFOLLOW"):
        flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
        fd=os.open(c.root.anchor,flags)
        try:
            for part in (*c.root.parts[1:],*c.relative[:-1]):
                child=os.open(part,flags,dir_fd=fd);os.close(fd);fd=child
            st=os.stat(c.relative[-1],dir_fd=fd,follow_symlinks=False)
            if not same(st,c) or not allowed_file(st,spec,c.relative[-1],now):raise ValueError("Dosya değişmiş veya kullanılmış.")
            os.unlink(c.relative[-1],dir_fd=fd)
        finally:os.close(fd)
    else:
        p=c.path
        if not safe_dir(p.parent):raise ValueError("Bağlantı dizini atlandı.")
        st=p.lstat()
        if not same(st,c) or not allowed_file(st,spec,p.name,now):raise ValueError("Dosya değişmiş veya kullanılmış.")
        p.unlink()

def clean(plan,categories,cancel=lambda:False,progress=lambda _:None,*,_specs=None,now=None):
    categories=set(categories)
    if not categories<=set(CATEGORIES):raise ValueError("Bilinmeyen kategori.")
    rules={(s.category,s.root):s for s in (specs() if _specs is None else _specs)}
    now=time.time() if now is None else now;names=process_names()
    result={"removed":0,"bytes":0,"skipped":0,"cancelled":False,"errors":[]}
    for i,c in enumerate(plan.files):
        if cancel():result["cancelled"]=True;break
        if c.category not in categories:continue
        try:
            s=rules.get((c.category,c.root))
            if s is None or busy(s,names):raise ValueError("Kategori kullanımda veya artık izinli değil.")
            remove_one(c,s,now);result["removed"]+=1;result["bytes"]+=c.size
        except (OSError,ValueError) as e:
            result["skipped"]+=1
            if len(result["errors"])<100:result["errors"].append((str(c.path),str(e)))
        if i%250==0:progress(i+1)
    return result
