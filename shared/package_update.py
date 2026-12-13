"""Install the independently executable updater into each official archive."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from erva_update import BRAND, MARKER, arch, system, helper_path

def prepare(app, name, version):
    app=Path(app).resolve()
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="erva-updater-build-") as d:
        d=Path(d)
        subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onefile","--console","--name","ErvaUpdater","--distpath",str(d/"dist"),"--workpath",str(d/"build"),"--specpath",str(d),str(root/"erva_update.py")],check=True)
        exe=d/"dist"/("ErvaUpdater.exe" if sys.platform=="win32" else "ErvaUpdater")
        subprocess.run([str(exe),"--self-test"],check=True,timeout=60)
        dst=helper_path(app);shutil.copy2(exe,dst)
    dest=app/"NOTICE.md"
    dest.write_text(BRAND+"\n\nCopyright (c) 2026 Faruk Kılınç. MIT License. See LICENSE.\nOfficial packages support automatic updates from the ERVA-Tools GitHub repository.\n",encoding="utf-8")
    shutil.copy2(root.parent/"LICENSE",app/"LICENSE")
    managed=sorted({p.name for p in app.iterdir()}|{MARKER,"README.md"})
    (app/MARKER).write_text(json.dumps({"app":name,"version":version,"system":system(),"arch":arch(),"managed":managed},ensure_ascii=False),encoding="utf-8")
    if sys.platform=="darwin":
        subprocess.run(["codesign","--force","--deep","--sign","-",str(app)],check=True)

def verify_archive(archive,name):
    from erva_update import extract,marker,helper_path
    with tempfile.TemporaryDirectory(prefix="erva-archive-test-") as tmp:
        root=extract(archive,Path(tmp),name)
        assert marker(root)["app"]==name
        assert helper_path(root).is_file()
    print("Verified archive extraction and installation metadata:",archive.name)
