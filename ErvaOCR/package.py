"""Package desktop application; Windows also bundles the native OCR runtime."""
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive
root=Path(__file__).resolve().parent
system=platform.system()
cmd=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--windowed","--icon","branding/app.png","--version-file","branding/version.txt","--name","ErvaOCR","--paths","../shared","--collect-all","pypdfium2","--collect-all","pypdfium2_raw","--collect-all","docx","--collect-all","openpyxl"]
if system=="Windows":
    prefix=Path(os.environ["ERVAOCR_NATIVE_PREFIX"])
    staging=root/"native-stage";shutil.rmtree(staging,ignore_errors=True);staging.mkdir()
    shutil.copy2(prefix/"bin"/"tesseract.exe",staging)
    for dll in (prefix/"bin").glob("*.dll"):shutil.copy2(dll,staging)
    tessdata=prefix/"share"/"tessdata"
    if not tessdata.is_dir():raise RuntimeError(f"Missing tessdata: {tessdata}")
    shutil.copytree(tessdata,staging/"tessdata")
    for lang in ("eng","tur","deu","ara"):
        assert (staging/"tessdata"/(lang+".traineddata")).is_file(),lang
    licenses=prefix/"share"/"licenses"
    if licenses.exists():shutil.copytree(licenses,staging/"licenses")
    cmd.extend(["--add-data",f"{staging};engine"])
cmd.append("ervaocr.py")
subprocess.run(cmd,cwd=root,check=True)
dist=root/"dist";out=root/"packages";out.mkdir(exist_ok=True)
app=dist/("ErvaOCR.app" if system=="Darwin" else "ErvaOCR")
exe=app/("Contents/MacOS/ErvaOCR" if system=="Darwin" else "ErvaOCR.exe" if system=="Windows" else "ErvaOCR")
assert exe.is_file()
prepare(app,"ErvaOCR","1.0.3")
env=os.environ.copy()
if system=="Windows":
    prefix=env.pop("ERVAOCR_NATIVE_PREFIX","")
    env.pop("ERVAOCR_TESSERACT",None);env.pop("ERVAOCR_TESSDATA",None);env.pop("TESSDATA_PREFIX",None)
    env["PATH"]=os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if prefix.lower().replace("/","\\") not in p.lower().replace("/","\\"))
subprocess.run([str(exe),"--smoke"],env=env,check=True,timeout=180)
if system=="Windows":
    target=out/"ErvaOCR-1.0.3-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in app.rglob("*"):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(root/"README.md","ErvaOCR/README.md")
else:
    target=out/f"ErvaOCR-1.0.3-{'macOS' if system=='Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as z:
        z.add(app,arcname=app.name);z.add(root.parent/"LICENSE",arcname="LICENSE");z.add(root/"README.md",arcname="README.md")
verify_archive(target,"ErvaOCR")
print(target,target.stat().st_size)
