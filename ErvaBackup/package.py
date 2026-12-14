import platform, subprocess, sys, tarfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive
from backup_core import VERSION
root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--icon","branding/app.png","--version-file","branding/version.txt","--name","ErvaBackup","--paths","../shared","ervabackup.py"],cwd=root,check=True)
dist=root/"dist";out=root/"packages";out.mkdir(exist_ok=True);osname=platform.system()
app=dist/("ErvaBackup.app" if osname=="Darwin" else "ErvaBackup")
exe=app/("Contents/MacOS/ErvaBackup" if osname=="Darwin" else "ErvaBackup.exe" if osname=="Windows" else "ErvaBackup")
assert exe.is_file()
prepare(app,"ErvaBackup",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=120)
if osname=="Windows":
    target=out/f"ErvaBackup-{VERSION}-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(root/"README.md","ErvaBackup/README.md")
else:
    target=out/f"ErvaBackup-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as z:
        z.add(app,arcname=app.name);z.add(root.parent/"LICENSE",arcname="LICENSE");z.add(root/"README.md",arcname="README.md")
verify_archive(target,"ErvaBackup")
print(target,target.stat().st_size)
