"""Build and archive platform-specific ErvaBelge distributions."""
import os
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from package_update import prepare, verify_archive

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
version = "1.0.5"
system = platform.system()
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
       "--windowed", "--icon", "branding/app.png", "--version-file", "branding/version.txt", "--name", "ErvaBelge", "--paths", "../shared", "--collect-all", "weasyprint",
       "--collect-all", "pypdfium2", "--collect-all", "pypdfium2_raw",
       "--collect-all", "pyphen", "--collect-all", "tinycss2",
       "--collect-all", "cssselect2"]
if system == "Windows":
    dll_dir = Path(os.environ["WEASYPRINT_DLL_DIRECTORIES"]).resolve()
    dlls = sorted(dll_dir.glob("*.dll"))
    if not (dll_dir / "libgobject-2.0-0.dll").is_file():
        raise RuntimeError(f"Missing Pango libraries: {dll_dir}")
    # Keep native libraries in a separate directory, avoiding collisions with
    # Python/Tk's own DLLs. WeasyPrint loads these dynamically via CFFI.
    for dll in dlls:
        if dll.name.lower().startswith(("python", "tcl", "tk")):
            continue
        cmd.extend(["--add-data", f"{dll};pango"])
    licenses = dll_dir.parent / "share" / "licenses"
    if licenses.exists():
        cmd.extend(["--add-data", f"{licenses};pango-licenses"])
cmd.append("launcher.py")
subprocess.run(cmd, check=True)
dist = ROOT / "dist"
out = ROOT / "packages"
out.mkdir(exist_ok=True)
app = dist / ("ErvaBelge.app" if system == "Darwin" else "ErvaBelge")
executable = app / ("Contents/MacOS/ErvaBelge" if system == "Darwin" else "ErvaBelge.exe" if system == "Windows" else "ErvaBelge")
assert executable.is_file()
prepare(app,"ErvaBelge","1.0.5")
smoke_env = os.environ.copy()
if system == "Windows":
    native = smoke_env.pop("WEASYPRINT_DLL_DIRECTORIES", "")
    smoke_env.pop("FONTCONFIG_PATH", None)
    smoke_env.pop("FONTCONFIG_FILE", None)
    smoke_env["PATH"] = os.pathsep.join(x for x in smoke_env["PATH"].split(os.pathsep)
        if native.lower().replace("/", "\\") not in x.lower().replace("/", "\\"))
subprocess.run([str(executable), "--smoke"], check=True, env=smoke_env, timeout=120)
if system == "Windows":
    target = out / f"ErvaBelge-{version}-Windows.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(app.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(dist))
        archive.write(ROOT / "README.md", "ErvaBelge/README.md")
else:
    target = out / f"ErvaBelge-{version}-{'macOS' if system == 'Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target, "w:gz", dereference=False) as archive:
        archive.add(app, arcname=app.name)
        archive.add(ROOT.parent / "LICENSE", arcname="LICENSE")
        archive.add(ROOT / "README.md", arcname="README.md")
verify_archive(target,"ErvaBelge")
print(target, target.stat().st_size)
