"""Update README only from real published assets, retry concurrent pushes."""
import json
import subprocess
import sys
import time
from pathlib import Path
app,ver=sys.argv[1:3]
def cmd(*args):return subprocess.check_output(args,text=True)
assets={a["name"]:a["url"] for a in json.loads(cmd("gh","release","view",f"{app}-v{ver}","--json","assets"))["assets"]}
names=[f"{app}-{ver}-Windows.zip",f"{app}-{ver}-macOS.tar.gz",f"{app}-{ver}-Linux.tar.gz"]
row=f"| **{app} {ver}** | "+" | ".join(f"[İndir]({assets[n]})" for n in names)+" |"
for attempt in range(5):
    cmd("git","fetch","origin","main");cmd("git","reset","--hard","origin/main")
    p=Path("README.md");s=p.read_text()
    s="\n".join(row if line.startswith(f"| **{app} ") else line for line in s.splitlines())+"\n"
    p.write_text(s)
    cmd("git","add","README.md")
    if subprocess.run(["git","diff","--cached","--quiet"]).returncode==0:break
    cmd("git","commit","-m",f"Link verified {app} {ver} downloads")
    if subprocess.run(["git","push","origin","HEAD:main"]).returncode==0:break
    time.sleep(2)
else:raise SystemExit("Could not publish README links")
