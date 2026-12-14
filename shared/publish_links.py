"""Update README only from real published assets, retry concurrent pushes."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path
app,ver=sys.argv[1:3]
def cmd(*args):return subprocess.check_output(args,text=True)
assets={a["name"]:a["url"] for a in json.loads(cmd("gh","release","view",f"{app}-v{ver}","--json","assets"))["assets"]}
names=[f"{app}-{ver}-Windows.zip",f"{app}-{ver}-macOS.tar.gz",f"{app}-{ver}-Linux.tar.gz"]
setup=[f"{app}-{ver}-Windows-Setup.exe",f"{app}-{ver}-macOS.dmg",f"{app}-{ver}-Linux-amd64.deb",f"{app}-{ver}-Linux-Setup.run"]
def install_link(name,label):
    return f"[{label}]({assets[name]})" if name in assets else ""
row=f"| **{app} {ver}** | "+(install_link(setup[0],"Kurulum EXE") or "Kurulum hazırlanıyor")+" | "+(install_link(setup[1],"DMG") or "Kurulum hazırlanıyor")+" | "+(" · ".join(x for x in (install_link(setup[2],"DEB"),install_link(setup[3],"RUN")) if x) or "Kurulum hazırlanıyor")+" |"
for attempt in range(5):
    cmd("git","fetch","origin","main");cmd("git","reset","--hard","origin/main")
    p=Path("README.md");s=p.read_text()
    s="\n".join(row if line.startswith(f"| **{app} ") else line for line in s.splitlines())+"\n"
    p.write_text(s)
    guide=Path(app)/"README.md"
    text=guide.read_text()
    for name in names:
        ext=name.split(f"{app}-{ver}-",1)[1]
        pattern=r"https://github\.com/farukkilincvevo/ERVA-Tools/releases/download/"+re.escape(app)+r"-v\d+\.\d+\.\d+/"+re.escape(app)+r"-\d+\.\d+\.\d+-"+re.escape(ext)
        text=re.sub(pattern,assets[name],text)
    guide.write_text(text)
    cmd("git","add","README.md",str(guide))
    if subprocess.run(["git","diff","--cached","--quiet"]).returncode==0:break
    cmd("git","commit","-m",f"Link verified {app} {ver} downloads")
    if subprocess.run(["git","push","origin","HEAD:main"]).returncode==0:break
    time.sleep(2)
else:raise SystemExit("Could not publish README links")
