"""Build a platform-specific, verified ErvaTransfer portable release."""
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare,verify_archive
from transfer_core import VERSION

root = Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                "--windowed","--icon","branding/app.png","--version-file",
                "branding/version.txt","--name","ErvaTransfer","--paths","../shared",
                "ervatransfer.py"],cwd=root,check=True)
dist = root/"dist"
out = root/"packages"
out.mkdir(exist_ok=True)
osname = platform.system()
app = dist/("ErvaTransfer.app" if osname=="Darwin" else "ErvaTransfer")
exe = app/("Contents/MacOS/ErvaTransfer" if osname=="Darwin" else "ErvaTransfer.exe" if osname=="Windows" else "ErvaTransfer")
assert exe.is_file(), "Application executable is missing"
prepare(app,"ErvaTransfer",VERSION)
cmd = [str(exe),"--smoke"]
if osname=="Linux":
    cmd = ["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=120)
if osname=="Windows":
    archive = out/f"ErvaTransfer-{VERSION}-Windows.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():
                z.write(p,p.relative_to(dist))
        z.write(root.parent/"LICENSE","LICENSE")
        z.write(root/"README.md","README.md")
else:
    archive = out/f"ErvaTransfer-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(archive,"w:gz",dereference=False) as t:
        t.add(app,arcname=app.name)
        t.add(root.parent/"LICENSE",arcname="LICENSE")
        t.add(root/"README.md",arcname="README.md")
verify_archive(archive,"ErvaTransfer")
print("Packaged, smoke-tested and updater-tested:",archive)
