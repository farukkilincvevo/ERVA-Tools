"""Build and validate ErvaArsiv portable packages on each target OS."""
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare,verify_archive
from arsiv_core import VERSION

root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                "--windowed","--icon","branding/app.png","--version-file","branding/version.txt",
                "--name","ErvaArsiv","--paths","../shared","ervaar siv.py".replace(" ","")],
               cwd=root,check=True)
dist=root/"dist"
out=root/"packages"
out.mkdir(exist_ok=True)
osname=platform.system()
app=dist/("ErvaArsiv.app" if osname=="Darwin" else "ErvaArsiv")
exe=app/("Contents/MacOS/ErvaArsiv" if osname=="Darwin" else
         "ErvaArsiv.exe" if osname=="Windows" else "ErvaArsiv")
assert exe.is_file()
prepare(app,"ErvaArsiv",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":
    cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=120)
details=[str(exe),"--smoke-details"]
if osname=="Linux":
    details=["xvfb-run","-a"]+details
subprocess.run(details,check=True,timeout=120)
if osname=="Windows":
    archive=out/f"ErvaArsiv-{VERSION}-Windows.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():
                z.write(p,p.relative_to(dist))
        z.write(root.parent/"LICENSE","LICENSE")
        z.write(root/"README.md","README.md")
else:
    archive=out/f"ErvaArsiv-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(archive,"w:gz",dereference=False) as t:
        t.add(app,arcname=app.name)
        t.add(root.parent/"LICENSE",arcname="LICENSE")
        t.add(root/"README.md",arcname="README.md")
verify_archive(archive,"ErvaArsiv")
print("Verified archive, frozen GUI, version and update install:",archive)
