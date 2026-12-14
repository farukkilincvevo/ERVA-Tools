"""Install the independently executable updater into each official archive."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from erva_update import BRAND, MARKER, arch, system, helper_path, marker_path

def prepare(app, name, version):
    app=Path(app).resolve()
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="erva-updater-build-") as d:
        d=Path(d)
        subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onefile","--console","--name","ErvaUpdater","--distpath",str(d/"dist"),"--workpath",str(d/"build"),"--specpath",str(d),str(root/"erva_update.py")],check=True)
        exe=d/"dist"/("ErvaUpdater.exe" if sys.platform=="win32" else "ErvaUpdater")
        subprocess.run([str(exe),"--self-test"],check=True,timeout=60)
        dst=helper_path(app);shutil.copy2(exe,dst)
    meta_dir=app/"Contents"/"Resources" if sys.platform=="darwin" else app
    meta_dir.mkdir(parents=True,exist_ok=True)
    from brand_icon import create
    create(name,meta_dir/"branding")
    dest=meta_dir/"NOTICE.md"
    dest.write_text(BRAND+"\n\nCopyright (c) 2026 Faruk Kılınç. MIT License. See LICENSE.\nOfficial packages support automatic updates from the ERVA-Tools GitHub repository.\n",encoding="utf-8")
    shutil.copy2(root.parent/"LICENSE",meta_dir/"LICENSE")
    managed=sorted({p.name for p in app.iterdir()}|{MARKER,"README.md"})
    marker_path(app).write_text(json.dumps({"app":name,"version":version,"system":system(),"arch":arch(),"managed":managed},ensure_ascii=False),encoding="utf-8")
    if sys.platform=="darwin":
        import plistlib
        plist=app/"Contents"/"Info.plist"
        info=plistlib.loads(plist.read_bytes());info["CFBundleShortVersionString"]=version;info["CFBundleVersion"]=version;plist.write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign","--force","--deep","--sign","-",str(app)],check=True)

def verify_archive(archive,name):
    """Exercise the actual standalone installer with the real release archive."""
    from erva_update import extract,marker,helper_path,app_exe,hash_file,marker_path,version
    with tempfile.TemporaryDirectory(prefix="erva-archive-test-") as tmp:
        tmp=Path(tmp);staged=tmp/"extract";staged.mkdir()
        root=extract(archive,staged,name)
        info=marker(root)
        assert info["app"]==name and helper_path(root).is_file()
        helper=tmp/helper_path(root).name
        shutil.copy2(helper_path(root),helper)
        # Simulate an older install in an isolated directory, including user data.
        old=tmp/("Previous.app" if sys.platform=="darwin" else "Previous")
        old.mkdir()
        exe=app_exe(old,name);exe.parent.mkdir(parents=True,exist_ok=True);exe.write_text("old")
        old_marker=marker_path(old);old_marker.parent.mkdir(parents=True,exist_ok=True)
        old_marker.write_text(json.dumps({**info,"version":"0.0.1"}),encoding="utf-8")
        if sys.platform!="darwin":(old/"personal.txt").write_text("keep me")
        # The helper deletes the downloaded archive on success, so use a copy.
        copied=tmp/Path(archive).name;shutil.copy2(archive,copied)
        subprocess.run([str(helper),"--apply",str(old),str(copied),hash_file(copied),info["version"]],cwd=tmp,check=True,timeout=180)
        assert marker(old)["version"]==info["version"]
        assert (tmp/(old.name+".erva-backup-0.0.1")).is_dir()
        if sys.platform!="darwin":assert (old/"personal.txt").read_text()=="keep me"
        output=tmp/"version.json"
        cmd=[str(app_exe(root,name)),"--version-file",str(output)]
        subprocess.run(cmd,check=True,timeout=120)
        assert json.loads(output.read_text(encoding="utf-8"))=={"app":name,"version":info["version"]}, "Packaged executable version mismatch"
    print("Verified archive, version and real updater install:",archive.name)
