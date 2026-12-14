"""Build, launch-smoke and updater-test ErvaServer portable release."""
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare,verify_archive
from server_core import VERSION

root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                "--windowed","--icon","branding/app.png","--version-file",
                "branding/version.txt","--name","ErvaServer","--paths","../shared",
                "ervaserver.py"],cwd=root,check=True)
dist=root/"dist"
out=root/"packages"
out.mkdir(exist_ok=True)
osname=platform.system()
app=dist/("ErvaServer.app" if osname=="Darwin" else "ErvaServer")
exe=app/("Contents/MacOS/ErvaServer" if osname=="Darwin" else "ErvaServer.exe" if osname=="Windows" else "ErvaServer")
assert exe.is_file(), "Frozen executable missing"
prepare(app,"ErvaServer",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":
    cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=150)
if osname=="Windows":
    archive=out/f"ErvaServer-{VERSION}-Windows.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():
                z.write(p,p.relative_to(dist))
        z.write(root.parent/"LICENSE","LICENSE")
        z.write(root/"README.md","README.md")
else:
    archive=out/f"ErvaServer-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(archive,"w:gz",dereference=False) as t:
        t.add(app,arcname=app.name)
        t.add(root.parent/"LICENSE",arcname="LICENSE")
        t.add(root/"README.md",arcname="README.md")
verify_archive(archive,"ErvaServer")
print("Verified frozen smoke, updater, archive and version:",archive)
