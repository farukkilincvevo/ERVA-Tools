"""Build installers from exact verified portable archives."""
import os,sys,json,shutil,subprocess,tempfile,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from erva_update import extract,marker,hash_file,app_exe
HERE=Path(__file__).resolve().parent
def run(*a,**kw):subprocess.run(list(map(str,a)),check=True,**kw)
def build(app,ver,archive,out):
    archive=Path(archive).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="erva-setup-build-") as d:
        d=Path(d);root=extract(archive,d,app);assert marker(root)["version"]==ver
        from brand_icon import create
        icon=create(app,d/"branding")
        if sys.platform=="win32" and not (root/"branding"/"app.ico").exists():shutil.copytree(d/"branding",root/"branding")
        if sys.platform=="win32":
            nsis=shutil.which("makensis") or str(Path(os.environ["ProgramFiles(x86)"])/"NSIS"/"makensis.exe")
            target=out/f"{app}-{ver}-Windows-Setup.exe"
            run(nsis,f"/DAPP={app}",f"/DVER={ver}",f"/DOUT={target}",f"/DPAYLOAD={root}",f"/DARCHIVE={archive}",f"/DDIGEST={hash_file(archive)}",HERE/"windows.nsi")
            installed=Path(os.environ["LOCALAPPDATA"])/"Programs"/"ERVA Software Tools"/app
            # Real setup into an already-created empty directory (common on PCs).
            installed.mkdir(parents=True,exist_ok=True)
            run(target,"/S")
            assert marker(installed)["version"]==ver
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Uninstall"+"\\"+app) as k:
                assert winreg.QueryValueEx(k,"InstallLocation")[0]==str(installed)
            assert (installed/"Uninstall.exe").is_file()
            assert (installed/"branding"/"app.ico").is_file()
            # A real second installation upgrades an older marked version and preserves data.
            mp=installed/".erva-install.json";m=json.loads(mp.read_text());m["version"]="0.0.1";mp.write_text(json.dumps(m))
            (installed/"user-test.txt").write_text("keep")
            run(target,"/S");assert marker(installed)["version"]==ver;assert (installed/"user-test.txt").read_text()=="keep"
            # Repair a partially removed installation without deleting documents.
            mp.unlink();run(target,"/S");assert marker(installed)["version"]==ver;assert (installed/"user-test.txt").read_text()=="keep"
            run(target,"/S");assert marker(installed)["version"]==ver
            output=d/"version-check.json";run(app_exe(installed,app),"--version-file",output,timeout=90)
            assert json.loads(output.read_text(encoding="utf-8"))=={"app":app,"version":ver}
            run(app_exe(installed,app),"--smoke",timeout=180)
            (installed/"user-test.txt").unlink()
            run(installed/"Uninstall.exe","/S")
            return
        meta=d/"setup-meta.json";meta.write_text(json.dumps({"app":app,"version":ver,"archive":archive.name,"digest":hash_file(archive)}),encoding="utf-8")
        cmd=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onefile","--name",app+"-Setup","--paths",str(HERE.parent),"--add-data",str(archive)+":.","--add-data",str(meta)+":.","--distpath",str(d/"dist"),"--workpath",str(d/"build"),"--specpath",str(d)]
        if sys.platform=="darwin":cmd+=["--windowed","--icon",str(icon)]
        run(*cmd,HERE/"setup_app.py")
        if sys.platform=="darwin":
            setup=d/"dist"/(app+"-Setup.app");exe=setup/"Contents/MacOS"/(app+"-Setup")
            run(exe,"--test-install",d/"test-home")
            run("codesign","--verify","--deep",setup)
            dmgroot=d/"dmg";dmgroot.mkdir();shutil.copytree(setup,dmgroot/setup.name,symlinks=True)
            run("hdiutil","create","-volname",app+" "+ver,"-srcfolder",dmgroot,"-ov","-format","UDZO",out/f"{app}-{ver}-macOS.dmg")
        else:
            setup=d/"dist"/(app+"-Setup");run(setup,"--test-install",d/"test-home")
            portable=out/f"{app}-{ver}-Linux-Setup.run";shutil.copy2(setup,portable);portable.chmod(0o755)
            pkg=d/"deb";name="erva-"+app.lower();p=pkg/"opt"/"erva-tools"/name;p.mkdir(parents=True);shutil.copy2(setup,p/"setup")
            binpath=pkg/"usr"/"bin";binpath.mkdir(parents=True)
            launcher=binpath/name
            launcher.write_text('#!/bin/sh\nAPP="$HOME/.local/share/ERVA Software Tools/'+app+'/'+app+'"\nif [ -x "$APP" ]; then exec "$APP" "$@"; fi\nexec /opt/erva-tools/'+name+'/setup "$@"\n');launcher.chmod(0o755)
            entries=pkg/"usr"/"share"/"applications";entries.mkdir(parents=True)
            # Install the actual app icon for the system menu, not a generic Python icon.
            icon_dir=pkg/"usr"/"share"/"icons"/"hicolor"/"512x512"/"apps"
            icon_dir.mkdir(parents=True,exist_ok=True)
            shutil.copy2(d/"branding"/"app.png",icon_dir/(name+".png"))
            (entries/(name+".desktop")).write_text(f"[Desktop Entry]\nType=Application\nName={app}\nExec={name}\nIcon={name}\nTerminal=false\nCategories=Utility;\n")
            control=pkg/"DEBIAN";control.mkdir()
            (control/"control").write_text(f"Package: {name}\nVersion: {ver}\nArchitecture: amd64\nMaintainer: ERVA Software Tools <support@fkunlock.com>\nDepends: libx11-6, libxext6, libxrender1, libxft2, libfontconfig1\nDescription: {app} user-local installer and launcher\n")
            run("dpkg-deb","--root-owner-group","--build",pkg,out/f"{app}-{ver}-Linux-amd64.deb")
if __name__=="__main__":build(*sys.argv[1:])
