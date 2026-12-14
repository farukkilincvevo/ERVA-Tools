import subprocess,json,re,time
from pathlib import Path
REPO="farukkilincvevo/ERVA-Tools"
APPS=["ErvaPDF","ErvaBelge","ErvaExcel","ErvaOCR","ErvaFatura","ErvaPC","ErvaBackup","ErvaDownload"]
def cmd(*args):return subprocess.check_output(args,text=True)
def table():
    releases=json.loads(cmd("gh","api","repos/"+REPO+"/releases?per_page=100"))
    rows=[]
    for app in APPS:
        candidates=[r for r in releases if not r["draft"] and not r["prerelease"] and re.fullmatch(re.escape(app)+r"-v\d+\.\d+\.\d+",r["tag_name"])]
        if not candidates:continue
        r=max(candidates,key=lambda x:tuple(map(int,x["tag_name"].split("-v")[-1].split("."))))
        v=r["tag_name"].split("-v")[-1]
        assets={a["name"]:a["browser_download_url"] for a in r["assets"] if a["state"]=="uploaded" and a.get("digest")}
        def link(name,label):return f"[{label}]({assets[name]})" if name in assets else ""
        win=link(f"{app}-{v}-Windows-Setup.exe","Kurulum EXE") or "Kurulum hazırlanıyor"
        mac=link(f"{app}-{v}-macOS.dmg","DMG") or "Kurulum hazırlanıyor"
        lin=" · ".join(x for x in (link(f"{app}-{v}-Linux-amd64.deb","DEB"),link(f"{app}-{v}-Linux-Setup.run","RUN")) if x) or "Kurulum hazırlanıyor"
        rows.append(f"| **{app} {v}** | {win} | {mac} | {lin} |")
    return "| Uygulama | Windows | macOS | Linux |\n| --- | --- | --- | --- |\n"+"\n".join(rows)
def update():
    p=Path("README.md");text=p.read_text(encoding="utf-8")
    block=table()
    start=text.index("| Uygulama | Windows | macOS | Linux |")
    end=start
    for l in text[start:].splitlines(keepends=True):
        if not l.startswith("|"):break
        end+=len(l)
    text=text[:start]+block+"\n"+text[end:]
    p.write_text(text,encoding="utf-8")
if __name__=="__main__":
    for attempt in range(6):
        cmd("git","fetch","origin","main");cmd("git","reset","--hard","origin/main");update()
        cmd("git","add","README.md")
        if subprocess.run(["git","diff","--cached","--quiet"]).returncode==0:break
        cmd("git","commit","-m","Link verified ERVA installers")
        if subprocess.run(["git","push","origin","HEAD:main"]).returncode==0:break
        time.sleep(3)
    else:raise SystemExit("Installer link publication failed")
