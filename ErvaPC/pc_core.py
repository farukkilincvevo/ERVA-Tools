"""Local system diagnostics. ERVA Software Tools - Faruk KILINÇ."""
from __future__ import annotations
import os
import platform
import stat
import time
import json
import tempfile
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone
import psutil

VERSION = "1.0.1"
MAX_FILES = 200_000
MAX_DIRS = 30_000

def human(n):
    if n is None:return "—"
    n=float(n)
    for unit in ("B","KiB","MiB","GiB","TiB"):
        if abs(n)<1024 or unit=="TiB":return f"{n:.1f} {unit}"
        n/=1024

def attempt(fn,default=None):
    try:return fn()
    except (OSError,ValueError,psutil.Error,NotImplementedError):return default

def snapshot():
    vm=psutil.virtual_memory()
    swap=psutil.swap_memory()
    freq=attempt(psutil.cpu_freq) if hasattr(psutil,'cpu_freq') else None
    battery=attempt(psutil.sensors_battery) if hasattr(psutil,"sensors_battery") else None
    temps=[]
    if hasattr(psutil,"sensors_temperatures"):
        for group,entries in (attempt(psutil.sensors_temperatures,{}) or {}).items():
            for e in entries:
                temps.append({"sensor":group,"label":e.label,"current":e.current,"high":e.high,"critical":e.critical})
    return {"system":platform.system(),"release":platform.release(),"architecture":platform.machine(),
        "processor":platform.processor() or platform.machine(),"logical_cores":psutil.cpu_count(),
        "physical_cores":psutil.cpu_count(logical=False),"cpu_percent":psutil.cpu_percent(),
        "per_cpu":psutil.cpu_percent(percpu=True),"frequency_mhz":freq.current if freq else None,
        "ram_total":vm.total,"ram_available":vm.available,"ram_percent":vm.percent,
        "swap_total":swap.total,"swap_used":swap.used,
        "uptime_seconds":max(0,int(time.time()-psutil.boot_time())),
        "battery_percent":battery.percent if battery else None,"plugged":battery.power_plugged if battery else None,
        "temperatures":temps}

def disks():
    out=[];seen=set()
    for p in psutil.disk_partitions(all=False):
        if p.mountpoint in seen:continue
        seen.add(p.mountpoint)
        d=attempt(lambda:psutil.disk_usage(p.mountpoint))
        out.append({"device":p.device,"mount":p.mountpoint,"filesystem":p.fstype,
                    "total":d.total if d else None,"used":d.used if d else None,
                    "free":d.free if d else None,"percent":d.percent if d else None})
    return out

def processes():
    out=[]
    for p in psutil.process_iter(["pid","name","memory_info","status","num_threads","create_time"],ad_value=None):
        try:
            i=p.info
            m=i.get("memory_info")
            out.append({"pid":i["pid"],"name":i.get("name") or "—","rss":m.rss if m else None,
                        "status":i.get("status"),"threads":i.get("num_threads"),"created":i.get("create_time")})
        except (psutil.NoSuchProcess,psutil.AccessDenied):continue
    return sorted(out,key=lambda p:p["rss"] or 0,reverse=True)

def network():
    addrs=psutil.net_if_addrs();stats=psutil.net_if_stats();counts=psutil.net_io_counters(pernic=True)
    out=[]
    for name,addresses in addrs.items():
        info=stats.get(name);io=counts.get(name)
        out.append({"name":name,"up":info.isup if info else None,"speed_mbps":info.speed if info else None,
            "mtu":info.mtu if info else None,"sent":io.bytes_sent if io else None,"received":io.bytes_recv if io else None})
    return out

def scan_folder(root,cancel=lambda:False,progress=lambda n:None,limit=MAX_FILES):
    """Do not follow symlinks, junctions, or other mounted filesystems.
    Totals are logical file sizes; hard links may be counted more than once.
    """
    root=Path(root).absolute()
    if root.is_symlink() or (hasattr(root,"is_junction") and root.is_junction()):raise ValueError("Bağlantı dizinleri taranmaz.")
    base=root.stat();device=base.st_dev
    if not root.is_dir():raise ValueError("Bir klasör seçin.")
    stack=[root];totals=defaultdict(lambda:[0,0]);largest=[];count=0;directories=0;skipped=0;truncated=False
    import heapq
    while stack:
        if cancel():truncated=True;break
        d=stack.pop();directories+=1
        if directories>MAX_DIRS:truncated=True;break
        try:
            with os.scandir(d) as entries:
                for e in entries:
                    if cancel() or count>=limit:truncated=True;break
                    try:
                        st=Path(e.path).lstat()
                        if e.is_symlink() or getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0) or st.st_dev!=device:
                            skipped+=1;continue
                        p=Path(e.path)
                        if stat.S_ISDIR(st.st_mode):
                            stack.append(p);continue
                        if not stat.S_ISREG(st.st_mode):skipped+=1;continue
                        count+=1;size=st.st_size
                        group=p.relative_to(root).parts[0] if p.parent!=root else "(Kök dosyalar)"
                        totals[group][0]+=size;totals[group][1]+=1
                        item=(size,str(p))
                        if len(largest)<100:heapq.heappush(largest,item)
                        elif item>largest[0]:heapq.heapreplace(largest,item)
                        if count%1000==0:progress(count)
                    except OSError:skipped+=1
                if truncated:break
        except OSError:skipped+=1
    return {"root":str(root),"files":count,"directories":directories,"skipped":skipped,"partial":truncated,
        "bytes":sum(v[0] for v in totals.values()),
        "groups":[{"name":k,"bytes":v[0],"files":v[1]} for k,v in sorted(totals.items(),key=lambda kv:kv[1][0],reverse=True)],
        "largest":[{"path":p,"bytes":s} for s,p in sorted(largest,reverse=True)]}

def maintenance_notes(s,volumes):
    out=[]
    if s["ram_percent"]>=90:out.append(("Bellek","RAM kullanımı %90 üzerinde. Kullanılmayan uygulamaları normal yoldan kapatmayı değerlendirin."))
    for d in volumes:
        if d["percent"] is not None and d["percent"]>=90:out.append(("Disk",d["mount"]+" doluluk %90 üzerinde. Önemli dosyaları yedekleyip yer açın."))
    for t in s["temperatures"]:
        if t["high"] is not None and t["current"]>=t["high"]:out.append(("Sıcaklık",t["sensor"]+" bildirilen yüksek sıcaklık eşiğinde."))
    if not out:out.append(("Genel","Ölçülebilen göstergelerde belirlenen eşikler aşılmadı. Bu bir donanım sağlık garantisi değildir."))
    if not s["temperatures"]:out.append(("Sensör","Bu sistemde sıcaklık verisi sağlanmadı."))
    return out

def report(path,s,volumes,procs,interfaces,scan=None):
    """User-selected local report. Hostname, IP/MAC, usernames and command lines omitted."""
    path=Path(path)
    if path.suffix.lower()!=".json":raise ValueError("Rapor JSON olmalıdır.")
    data={"generator":"ERVA Software Tools - Faruk KILINÇ","version":VERSION,
        "time":datetime.now(timezone.utc).isoformat(),"system":s,"disks":volumes,"processes":procs,
        "network_interfaces":interfaces,"notes":maintenance_notes(s,volumes)}
    if scan is not None:data["folder_scan"]=scan
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix=".json",delete=False) as f:tmp=Path(f.name)
    try:tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)
