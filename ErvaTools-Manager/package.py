"""Build, launch-smoke and updater-test ErvaTools-Manager portable release."""
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare,verify_archive
from manager_core import VERSION

root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                "--windowed","--icon","branding/app.png","--version-file",
                "branding/version.txt","--name","ErvaTools-Manager","--paths","../shared",
                "ervamanager.py"],cwd=root,check=True)
dist=root/"dist"
out=root/"packages"
out.mkdir(exist_ok=True)
osname=platform.system()
app=dist/("ErvaTools-Manager.app" if osname=="Darwin" else "ErvaTools-Manager")
exe=app/("Contents/MacOS/ErvaTools-Manager" if osname=="Darwin" else "ErvaTools-Manager.exe" if osname=="Windows" else "ErvaTools-Manager")
assert exe.is_file(), "Frozen executable missing"
prepare(app,"ErvaTools-Manager",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":
    cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=150)
if osname=="Windows":
    archive=out/f"ErvaTools-Manager-{VERSION}-Windows.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():
                z.write(p,p.relative_to(dist))
        z.write(root.parent/"LICENSE","LICENSE")
        z.write(root/"README.md","README.md")
else:
    archive=out/f"ErvaTools-Manager-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(archive,"w:gz",dereference=False) as t:
        t.add(app,arcname=app.name)
        t.add(root.parent/"LICENSE",arcname="LICENSE")
        t.add(root/"README.md",arcname="README.md")
verify_archive(archive,"ErvaTools-Manager")
print("Verified frozen smoke, updater, archive and version:",archive)
