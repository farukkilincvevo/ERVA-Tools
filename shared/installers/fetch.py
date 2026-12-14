import json,sys,subprocess,hashlib,re
from pathlib import Path
app,osname=sys.argv[1:]
releases=json.loads(subprocess.check_output(["gh","api","repos/farukkilincvevo/ERVA-Tools/releases?per_page=100"],text=True))
rs=[r for r in releases if not r["draft"] and not r["prerelease"] and re.fullmatch(re.escape(app)+r"-v\d+\.\d+\.\d+",r["tag_name"])]
r=max(rs,key=lambda x:tuple(map(int,x["tag_name"].split("-v")[-1].split("."))))
ver=r["tag_name"].split("-v")[-1];name=f"{app}-{ver}-{osname}."+("zip" if osname=="Windows" else "tar.gz")
a=next(a for a in r["assets"] if a["name"]==name)
p=Path("installer-input");p.mkdir(exist_ok=True)
expected={"Windows":[f"{app}-{ver}-Windows-Setup.exe"],"macOS":[f"{app}-{ver}-macOS.dmg"],"Linux":[f"{app}-{ver}-Linux-amd64.deb",f"{app}-{ver}-Linux-Setup.run"]}[osname]
existing={x["name"] for x in r["assets"] if x["state"]=="uploaded" and x.get("digest")}
for k,v in {"app":app,"version":ver,"archive":str(p/name),"tag":r["tag_name"],"skip":"yes" if all(x in existing for x in expected) else "no"}.items():(p/k).write_text(v)
if all(x in existing for x in expected):sys.exit(0)
subprocess.run(["gh","release","download",r["tag_name"],"--pattern",name,"--dir",str(p),"--repo","farukkilincvevo/ERVA-Tools"],check=True)
h=hashlib.sha256()
with (p/name).open("rb") as f:
    while b:=f.read(1024*1024):h.update(b)
assert a["digest"]=="sha256:"+h.hexdigest()
