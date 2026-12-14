import platform, subprocess, sys, tarfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive
from fatura_core import VERSION
root=Path(__file__).resolve().parent
subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--icon","branding/app.png","--version-file","branding/version.txt","--name","ErvaFatura","--paths","../shared","--collect-all","openpyxl","ervafatura.py"],cwd=root,check=True)
dist=root/"dist";out=root/"packages";out.mkdir(exist_ok=True);osname=platform.system()
app=dist/("ErvaFatura.app" if osname=="Darwin" else "ErvaFatura")
exe=app/("Contents/MacOS/ErvaFatura" if osname=="Darwin" else "ErvaFatura.exe" if osname=="Windows" else "ErvaFatura")
assert exe.is_file()
prepare(app,"ErvaFatura",VERSION)
cmd=[str(exe),"--smoke"]
if osname=="Linux":cmd=["xvfb-run","-a"]+cmd
subprocess.run(cmd,check=True,timeout=120)
if osname=="Windows":
    target=out/f"ErvaFatura-{VERSION}-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(root/"README.md","ErvaFatura/README.md")
else:
    target=out/f"ErvaFatura-{VERSION}-{'macOS' if osname=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as z:
        z.add(app,arcname=app.name);z.add(root.parent/"LICENSE",arcname="LICENSE");z.add(root/"README.md",arcname="README.md")
verify_archive(target,"ErvaFatura")
print(target,target.stat().st_size)
