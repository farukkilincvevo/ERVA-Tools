"""ErvaTools-Manager: installed-app discovery, trusted release metadata and installer handoff."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.0.0"
BRAND = "ERVA Software Tools - Faruk KILINÇ"
REPO = "farukkilincvevo/ERVA-Tools"
APPS = ("ErvaPDF", "ErvaBelge", "ErvaExcel", "ErvaOCR", "ErvaFatura",
        "ErvaPC", "ErvaBackup", "ErvaDownload", "ErvaTransfer",
        "ErvaArsiv", "ErvaServer", "ErvaTools-Manager")
API = "https://api.github.com/repos/" + REPO + "/releases?per_page=100"
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
DOWNLOAD_LIMIT = 1024 * 1024 * 1024


class ManagerError(Exception):
    pass


def data_home():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "ERVA Software Tools" / "ErvaTools-Manager"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/ERVA Software Tools/ErvaTools-Manager"
    return Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "ERVA Software Tools" / "ErvaTools-Manager"


def installation_root(app, home=None, system=None):
    if app not in APPS:
        raise ManagerError("Uygulama listede yok.")
    system = system or platform.system()
    home = Path(home or Path.home())
    if system == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", str(home/"AppData/Local")))
        return base/"Programs"/"ERVA Software Tools"/app
    if system == "Darwin":
        return home/"Applications"/(app+".app")
    if system == "Linux":
        return home/".local"/"share"/"ERVA Software Tools"/app
    raise ManagerError("Desteklenmeyen işletim sistemi.")


def marker_file(root, system=None):
    system = system or platform.system()
    root = Path(root)
    return root/"Contents"/"Resources"/".erva-install.json" if system == "Darwin" else root/".erva-install.json"


def installed(app, home=None, system=None):
    """Read official managed marker only; never infer installation from a name alone."""
    system = system or platform.system()
    root = installation_root(app, home, system)
    marker = marker_file(root, system)
    if root.is_symlink() or marker.is_symlink() or not marker.is_file():
        return None
    try:
        if marker.stat().st_size > 100 * 1024:
            return None
        info = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(info, dict) or info.get("app") != app or not SEMVER.fullmatch(str(info.get("version", ""))):
            return None
        exe = (root/"Contents"/"MacOS"/app if system == "Darwin" else root/(app+".exe" if system == "Windows" else app))
        if exe.is_symlink() or not exe.is_file():
            return None
        return {"name":app,"version":info["version"],"root":str(root),"system":system,
                "uninstall_available":(root/"Uninstall.exe").is_file() if system=="Windows" else True}
    except (OSError, ValueError, TypeError):
        return None


def list_installed(home=None, system=None):
    return {app: installed(app, home, system) for app in APPS}


def semver(value):
    if not isinstance(value, str) or not SEMVER.fullmatch(value):
        raise ManagerError("Sürüm numarası geçersiz.")
    return tuple(int(x) for x in value.split("."))


def app_release(releases, app):
    if app not in APPS:
        raise ManagerError("Bilinmeyen uygulama.")
    candidates=[]
    for r in releases:
        if not isinstance(r,dict) or r.get("draft") or r.get("prerelease"):
            continue
        tag=r.get("tag_name","")
        prefix=app+"-v"
        if not isinstance(tag,str) or not tag.startswith(prefix):
            continue
        try:
            ver=tag[len(prefix):]
            semver(ver)
        except ManagerError:
            continue
        candidates.append((semver(ver),r))
    if not candidates:
        return None
    return max(candidates,key=lambda item:item[0])[1]


def _allowed_url(url):
    if not isinstance(url,str) or len(url)>2048:
        raise ManagerError("Güvensiz indirme bağlantısı.")
    p=urllib.parse.urlparse(url)
    if p.scheme!="https" or p.username or p.password or p.port or p.fragment:
        raise ManagerError("HTTPS bağlantı gereklidir.")
    if p.hostname not in ("github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"):
        raise ManagerError("İndirme adresi güvenilir GitHub alan adı değil.")
    return url


class RedirectCheck(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _allowed_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def _opener():
    return urllib.request.build_opener(RedirectCheck())


def fetch_releases(timeout=15, opener=None):
    opener = opener or _opener()
    req = urllib.request.Request(API,headers={"User-Agent":"ErvaTools-Manager/"+VERSION,
                                               "Accept":"application/vnd.github+json"})
    with opener.open(req,timeout=timeout) as result:
        if result.geturl() != API:
            raise ManagerError("GitHub API isteği yönlendirildi.")
        body=result.read(3*1024*1024+1)
        if len(body)>3*1024*1024:
            raise ManagerError("Yayın verileri çok büyük.")
        data=json.loads(body.decode("utf-8"))
    if not isinstance(data,list):
        raise ManagerError("GitHub yayın yanıtı geçersiz.")
    return data


def choose_asset(release, app, system=None, machine=None, prefer_deb=False):
    if app not in APPS:
        raise ManagerError("Bilinmeyen uygulama.")
    if not isinstance(release,dict):
        raise ManagerError("Yayın bulunamadı.")
    tag=release.get("tag_name","")
    if not isinstance(tag,str) or not tag.startswith(app+"-v"):
        raise ManagerError("Yayın etiketi uygulamayla uyuşmuyor.")
    version=tag[len(app)+2:]
    semver(version)
    system=system or platform.system()
    machine=(machine or platform.machine()).lower()
    if system=="Windows":
        if machine not in ("amd64","x86_64"):
            raise ManagerError("Windows için yalnızca x64 paket doğrulandı.")
        suffix="Windows-Setup.exe"
    elif system=="Darwin":
        if machine not in ("arm64","aarch64"):
            raise ManagerError("macOS Intel paketi doğrulanmadı; Apple Silicon gerekli.")
        suffix="macOS.dmg"
    elif system=="Linux":
        if machine not in ("amd64","x86_64"):
            raise ManagerError("Linux için yalnızca x86_64 paket doğrulandı.")
        suffix="Linux-amd64.deb" if prefer_deb else "Linux-Setup.run"
    else:
        raise ManagerError("Bu platform için kurulum paketi yok.")
    filename=f"{app}-{version}-{suffix}"
    asset=next((x for x in release.get("assets",[]) if isinstance(x,dict) and x.get("name")==filename
               and x.get("state")=="uploaded"),None)
    if not asset:
        raise ManagerError("Kurulum dosyası henüz doğrulanmış yayında yok.")
    digest=asset.get("digest")
    if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
        raise ManagerError("SHA-256 özeti eksik; kurulum engellendi.")
    expected=f"https://github.com/{REPO}/releases/download/{tag}/{filename}"
    if asset.get("browser_download_url")!=expected:
        raise ManagerError("Kurulum adresi beklenenden farklı.")
    size=asset.get("size",0)
    if not isinstance(size,int) or size<=0 or size>DOWNLOAD_LIMIT:
        raise ManagerError("İndirme boyutu doğrulanamadı.")
    return {"name":filename,"app":app,"version":version,"url":expected,
            "digest":digest[7:],"size":size,"system":system}


def calculate_digest(path):
    sha=hashlib.sha256()
    with Path(path).open("rb") as f:
        while part:=f.read(1024*1024):
            sha.update(part)
    return sha.hexdigest()


def download_installer(asset, destination=None, opener=None, progress=None):
    """Download into private cache, then authenticate size and GitHub-provided SHA-256."""
    if not isinstance(asset,dict) or asset.get("app") not in APPS:
        raise ManagerError("Kurulum varlığı geçersiz.")
    name=asset.get("name","")
    if not isinstance(name,str) or "/" in name or "\\" in name or name.startswith("."):
        raise ManagerError("Dosya adı geçersiz.")
    if not DIGEST.fullmatch("sha256:"+str(asset.get("digest"))):
        raise ManagerError("SHA-256 geçersiz.")
    size=asset.get("size")
    if type(size) is not int or not 0<size<=DOWNLOAD_LIMIT:
        raise ManagerError("Dosya boyutu geçersiz.")
    url=_allowed_url(asset.get("url"))
    expected=f"https://github.com/{REPO}/releases/download/{asset['app']}-v{asset['version']}/{name}"
    if url!=expected:
        raise ManagerError("Yayın adresi beklenen depo değil.")
    folder=Path(destination or data_home()/"downloads").absolute()
    if folder.is_symlink():
        raise ManagerError("Sembolik bağlantıya indirme yapılamaz.")
    folder.mkdir(parents=True,exist_ok=True)
    if folder.is_symlink():
        raise ManagerError("Sembolik bağlantıya indirme yapılamaz.")
    final=folder/name
    if final.is_file() and final.stat().st_size==size and calculate_digest(final)==asset["digest"]:
        return final
    fd,tmp=tempfile.mkstemp(prefix=".erva-manager-",suffix=".part",dir=folder)
    opener=opener or _opener()
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"ErvaTools-Manager/"+VERSION})
        with opener.open(req,timeout=45) as response, os.fdopen(fd,"wb") as out:
            _allowed_url(response.geturl())
            count=0
            while chunk:=response.read(1024*1024):
                count+=len(chunk)
                if count>size or count>DOWNLOAD_LIMIT:
                    raise ManagerError("İndirme beyan edilen boyutu aştı.")
                out.write(chunk)
                if progress:
                    progress(count,size)
            out.flush()
            os.fsync(out.fileno())
        if count!=size or calculate_digest(tmp)!=asset["digest"]:
            raise ManagerError("SHA-256 / indirme boyutu uyuşmuyor; dosya çalıştırılmayacak.")
        os.replace(tmp,final)
        return final
    finally:
        Path(tmp).unlink(missing_ok=True)


def open_installer(asset, file, launcher=None):
    """Explicit caller approval required. Open native installer; never silently elevate."""
    file=Path(file).absolute()
    if file.is_symlink() or not file.is_file() or calculate_digest(file)!=asset["digest"]:
        raise ManagerError("İndirilen kurulum dosyası doğrulanamadı.")
    system=asset["system"]
    if system=="Windows" and file.name.endswith("-Windows-Setup.exe"):
        cmd=[str(file)]
    elif system=="Darwin" and file.name.endswith("-macOS.dmg"):
        cmd=["open",str(file)]
    elif system=="Linux" and file.name.endswith("-Linux-Setup.run"):
        # A self-contained, tested graphical setup binary; no shell command injection.
        file.chmod(file.stat().st_mode|stat.S_IXUSR)
        cmd=[str(file)]
    elif system=="Linux" and file.name.endswith("-Linux-amd64.deb"):
        cmd=["xdg-open",str(file)]
    else:
        raise ManagerError("Bu kurulum biçimi desteklenmiyor.")
    if launcher is not None:
        return launcher(cmd)
    return subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL,start_new_session=True)


def uninstall(app, home=None, system=None, launcher=None):
    """Only official managed install roots, never user document directories."""
    if app=="ErvaTools-Manager":
        raise ManagerError("Yönetici kendi kendini kaldıramaz.")
    system=system or platform.system()
    info=installed(app,home,system)
    if not info:
        raise ManagerError("Doğrulanmış ERVA kurulumu bulunamadı.")
    root=Path(info["root"])
    expected=installation_root(app,home,system)
    if root!=expected or root.is_symlink():
        raise ManagerError("Kurulum dizini güvenli değil.")
    if system=="Windows":
        uninstaller=root/"Uninstall.exe"
        if uninstaller.is_symlink() or not uninstaller.is_file():
            raise ManagerError("Windows kaldırıcı bulunamadı.")
        cmd=[str(uninstaller)]
        return launcher(cmd) if launcher else subprocess.Popen(cmd)
    if system=="Linux":
        raise ManagerError("Linux DEB kurulumunu sistem paket yöneticisinden kaldırın; "
                           "kullanıcı verileri korunmalıdır.")
    if system=="Darwin":
        raise ManagerError("macOS için ~/Applications klasöründe uygulamayı Çöp Kutusu'na taşıyın. "
                           "Kişisel veriler otomatik silinmez.")
    raise ManagerError("Desteklenmeyen platform.")


def compare_versions(installed_version, published_version):
    if not published_version:
        return "Yayın bulunamadı"
    if not installed_version:
        return "Kurulu değil"
    if semver(installed_version)<semver(published_version):
        return "Güncelleme var"
    if semver(installed_version)==semver(published_version):
        return "Güncel"
    return "Ön sürüm"
