import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive
root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--icon","branding/app.png","--version-file","branding/version.txt","--name","ErvaExcel","--paths","../shared","--collect-all","openpyxl","--collect-all","xlrd","ervaexcel.py"],cwd=root,check=True)
dist=root/"dist";out=root/"packages";out.mkdir(exist_ok=True)
osname=platform.system()
app=dist/("ErvaExcel.app" if osname=="Darwin" else "ErvaExcel")
exe=app/("Contents/MacOS/ErvaExcel" if osname=="Darwin" else "ErvaExcel.exe" if osname=="Windows" else "ErvaExcel")
assert exe.is_file()
prepare(app,"ErvaExcel","1.0.3")
cmd=[str(exe),"--smoke"]
if osname=="Linux":cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=90)
if osname=="Windows":
    target=out/"ErvaExcel-1.0.3-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(root/"README.md","ErvaExcel/README.md")
else:
    target=out/f"ErvaExcel-1.0.3-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as z:
        z.add(app,arcname=app.name);z.add(root.parent/"LICENSE",arcname="LICENSE");z.add(root/"README.md",arcname="README.md")
verify_archive(target,"ErvaExcel")
print(target,target.stat().st_size)
