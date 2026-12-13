"""Build and archive platform-specific ErvaBelge distributions."""
import os
import platform
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
version = "1.0.2"
system = platform.system()
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
       "--windowed", "--name", "ErvaBelge", "--collect-all", "weasyprint",
       "--collect-all", "pypdfium2", "--collect-all", "pypdfium2_raw",
       "--collect-all", "pyphen", "--collect-all", "tinycss2",
       "--collect-all", "cssselect2"]
if system == "Windows":
    dll_dir = Path(r"C:\msys64\mingw64\bin")
    dlls = sorted(dll_dir.glob("*.dll"))
    if not dlls:
        raise RuntimeError("Missing MSYS2 Pango libraries")
    for dll in dlls:
        cmd.extend(["--add-binary", f"{dll};."])
    fonts = Path(r"C:\msys64\mingw64\etc\fonts")
    if fonts.exists():
        cmd.extend(["--add-data", f"{fonts};fonts"])
cmd.append("launcher.py")
subprocess.run(cmd, check=True)
dist = ROOT / "dist"
out = ROOT / "packages"
out.mkdir(exist_ok=True)
app = dist / ("ErvaBelge.app" if system == "Darwin" else "ErvaBelge")
executable = app / ("Contents/MacOS/ErvaBelge" if system == "Darwin" else "ErvaBelge.exe" if system == "Windows" else "ErvaBelge")
assert executable.is_file()
subprocess.run([str(executable), "--smoke"], check=True)
if system == "Windows":
    target = out / f"ErvaBelge-{version}-Windows.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(app.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(dist))
        archive.write(ROOT.parent / "LICENSE", "ErvaBelge/LICENSE")
        archive.write(ROOT / "README.md", "ErvaBelge/README.md")
else:
    target = out / f"ErvaBelge-{version}-{'macOS' if system == 'Darwin' else 'Linux'}.tar.gz"
    with tarfile.open(target, "w:gz", dereference=False) as archive:
        archive.add(app, arcname=app.name)
        archive.add(ROOT.parent / "LICENSE", arcname="LICENSE")
        archive.add(ROOT / "README.md", arcname="README.md")
print(target, target.stat().st_size)
