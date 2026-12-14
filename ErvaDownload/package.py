import platform, subprocess, sys, tarfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive
from download_core import VERSION
root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--icon","branding/app.png","--version-file","branding/version.txt","--name","ErvaDownload","--paths","../shared","ervadownload.py"],cwd=root,check=True)
dist=root/"dist";out=root/"packages";out.mkdir(exist_ok=True);osname=platform.system()
app=dist/("ErvaDownload.app" if osname=="Darwin" else "ErvaDownload")
exe=app/("Contents/MacOS/ErvaDownload" if osname=="Darwin" else "ErvaDownload.exe" if osname=="Windows" else "ErvaDownload")
assert exe.is_file()
# Bundle browser assets and the native host in the installed application.
import shutil,tempfile
ext=app/"Contents/Resources/extension" if osname=="Darwin" else app/"extension"
shutil.copytree(root/"extension",ext,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.py"))
for kind in ("chromium","firefox"):
    shutil.copy2(root/"branding/app.png",ext/kind/"icon.png")
with tempfile.TemporaryDirectory(prefix="erva-browser-host-") as td:
    t=Path(td)
    subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onefile","--console","--name","ErvaBrowserHost","--distpath",str(t/"dist"),"--workpath",str(t/"build"),"--specpath",str(t),"native_host.py"],cwd=root,check=True)
    exehost=t/"dist"/("ErvaBrowserHost.exe" if osname=="Windows" else "ErvaBrowserHost")
    subprocess.run([str(exehost),"--self-test"],check=True,timeout=60)
    shutil.copy2(exehost,app/"Contents/MacOS/ErvaBrowserHost" if osname=="Darwin" else app/exehost.name)
prepare(app,"ErvaDownload",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=120)
if osname=="Windows":
    target=out/f"ErvaDownload-{VERSION}-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(root/"README.md","ErvaDownload/README.md")
else:
    target=out/f"ErvaDownload-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as z:
        z.add(app,arcname=app.name);z.add(root.parent/"LICENSE",arcname="LICENSE");z.add(root/"README.md",arcname="README.md")
verify_archive(target,"ErvaDownload")
print(target,target.stat().st_size)
