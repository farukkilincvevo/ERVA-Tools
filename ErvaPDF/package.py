"""Build distribution archives preserving runtime files and permissions."""
import sys, tarfile, zipfile, shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive

HERE=Path(__file__).resolve().parent
dist=HERE/"dist"
out=HERE/"packages"; out.mkdir(exist_ok=True)
version="1.0.4"
if sys.platform=="win32":
    app=dist/"ErvaPDF"
    assert (app/"ErvaPDF.exe").is_file(), "Windows executable missing"
    prepare(app,"ErvaPDF",version)
    target=out/f"ErvaPDF-{version}-Windows.zip"
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(app.rglob("*")):
            if p.is_file():z.write(p,p.relative_to(dist))
        z.write(HERE.parent/"LICENSE","ErvaPDF/LICENSE")
        z.write(HERE/"README.md","ErvaPDF/README.md")
else:
    mac=sys.platform=="darwin"
    app=dist/("ErvaPDF.app" if mac else "ErvaPDF")
    assert app.is_dir(),"Application directory missing"
    prepare(app,"ErvaPDF",version)
    assert (app/"Contents/MacOS/ErvaPDF" if mac else app/"ErvaPDF").is_file(),"Executable missing"
    target=out/f"ErvaPDF-{version}-{'macOS' if mac else 'Linux'}.tar.gz"
    with tarfile.open(target,"w:gz",dereference=False) as t:
        t.add(app,arcname=app.name)
        t.add(HERE.parent/"LICENSE",arcname="LICENSE")
        t.add(HERE/"README.md",arcname="README.md")
verify_archive(target,"ErvaPDF")
print(target.name,target.stat().st_size)
