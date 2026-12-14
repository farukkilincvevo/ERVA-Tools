"""User-local native messaging registration and login startup."""
from pathlib import Path
import os,sys,json,subprocess,shutil,urllib.request
from download_core import config_dir,atomic_json
HOST="com.erva.download"
CHROMIUM_ID="ncnpieeompndflgmekpamffdeagnpmmb"
FIREFOX_ID="ervadownload@fkunlock.com"
PORT=48763
def app_root():
    p=Path(sys.executable).resolve()
    return p.parents[2] if sys.platform=="darwin" and p.parent.name=="MacOS" else p.parent
def executable():
    return Path(sys.executable).resolve()
def host_exe():
    return app_root()/"Contents"/"MacOS"/"ErvaBrowserHost" if sys.platform=="darwin" else app_root()/("ErvaBrowserHost.exe" if os.name=="nt" else "ErvaBrowserHost")
def extension_dir():
    return app_root()/"Contents"/"Resources"/"extension" if sys.platform=="darwin" else app_root()/"extension"
def manifest(firefox,path):
    data={"name":HOST,"description":"ERVA Software Tools - Faruk KILINÇ","path":str(path),"type":"stdio"}
    if firefox:data["allowed_extensions"]=[FIREFOX_ID]
    else:data["allowed_origins"]=["chrome-extension://"+CHROMIUM_ID+"/"]
    return data
def targets():
    h=Path.home()
    if os.name=="nt":
        l=Path(os.environ.get("LOCALAPPDATA",h/"AppData/Local"));r=Path(os.environ.get("APPDATA",h/"AppData/Roaming"))
        return [
            ("Chrome",l/"Google/Chrome",r"Google\Chrome",False),
            ("Edge",l/"Microsoft/Edge",r"Microsoft\Edge",False),
            ("Brave",l/"BraveSoftware/Brave-Browser",r"BraveSoftware\Brave-Browser",False),
            ("Chromium",l/"Chromium",r"Chromium",False),
            ("Vivaldi",l/"Vivaldi",r"Vivaldi",False),
            ("Opera",r/"Opera Software",r"Opera Software",False),
            ("Firefox",r/"Mozilla/Firefox",r"Mozilla",True)]
    if sys.platform=="darwin":
        b=h/"Library/Application Support"
        return [
            ("Chrome",b/"Google/Chrome",None,False),
            ("Chrome for Testing",b/"Google/Chrome for Testing",None,False),
            ("Edge",b/"Microsoft Edge",None,False),
            ("Brave",b/"BraveSoftware/Brave-Browser",None,False),
            ("Chromium",b/"Chromium",None,False),
            ("Vivaldi",b/"Vivaldi",None,False),
            ("Opera",b/"com.operasoftware.Opera",None,False),
            ("Firefox",b/"Mozilla",None,True)]
    b=Path(os.environ.get("XDG_CONFIG_HOME",h/".config"))
    return [
        ("Chrome",b/"google-chrome",None,False),
        ("Chrome for Testing",b/"google-chrome-for-testing",None,False),
        ("Edge",b/"microsoft-edge",None,False),
        ("Brave",b/"BraveSoftware/Brave-Browser",None,False),
        ("Chromium",b/"chromium",None,False),
        ("Vivaldi",b/"vivaldi",None,False),
        ("Opera",b/"opera",None,False),
        ("Firefox",h/".mozilla",None,True)]
def register():
    if not getattr(sys,"frozen",False) or not host_exe().is_file():return [],[]
    detected=[];errors=[]
    for name,base,key,ff in targets():
        if base.exists():detected.append(name)
        try:
            if os.name=="nt":
                import winreg
                # Register for current user only. No browser policies or extension force-install.
                p=config_dir()/("native-firefox.json" if ff else "native-chromium.json")
                atomic_json(p,manifest(ff,host_exe()))
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER,"Software\\"+key+"\\NativeMessagingHosts\\"+HOST) as k:winreg.SetValueEx(k,"",0,winreg.REG_SZ,str(p))
            elif base.exists() or ff:
                d=base/("native-messaging-hosts" if ff and sys.platform!="darwin" else "NativeMessagingHosts")
                d.mkdir(parents=True,exist_ok=True)
                atomic_json(d/(HOST+".json"),manifest(ff,host_exe()))
        except Exception as e:errors.append(name+": "+str(e))
    return detected,errors
def unregister():
    for name,base,key,ff in targets():
        try:
            if os.name=="nt":
                import winreg
                k="Software\\"+key+"\\NativeMessagingHosts\\"+HOST
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER,k) as h:value=winreg.QueryValueEx(h,"")[0]
                if Path(value).parent==config_dir():winreg.DeleteKey(winreg.HKEY_CURRENT_USER,k)
            else:
                p=base/("native-messaging-hosts" if ff and sys.platform!="darwin" else "NativeMessagingHosts")/(HOST+".json")
                if p.is_file() and json.loads(p.read_text()).get("name")==HOST:p.unlink()
        except (OSError,ValueError):pass
    startup(False)
def startup(enabled):
    exe=str(executable())
    if os.name=="nt":
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            if enabled:winreg.SetValueEx(k,"ErvaDownload",0,winreg.REG_SZ,'"'+exe+'" --background')
            else:
                try:winreg.DeleteValue(k,"ErvaDownload")
                except FileNotFoundError:pass
    elif sys.platform=="darwin":
        import plistlib
        p=Path.home()/"Library/LaunchAgents/com.erva.download.plist"
        if enabled:
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("wb") as f:plistlib.dump({"Label":"com.erva.download","ProgramArguments":[exe,"--background"],"RunAtLoad":True},f)
        else:p.unlink(missing_ok=True)
    else:
        p=Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))/"autostart/ervadownload.desktop"
        if enabled:
            p.parent.mkdir(parents=True,exist_ok=True)
            e=exe.replace("\\","\\\\").replace('"','\\"').replace('$','\\$').replace(chr(96),'\\'+chr(96)).replace('%','%%')
            p.write_text('[Desktop Entry]\nType=Application\nName=ErvaDownload\nExec="'+e+'" --background\nTerminal=false\n',encoding="utf-8")
        else:p.unlink(missing_ok=True)
def command(action,url=None,timeout=3):
    s=json.loads((config_dir()/"settings.json").read_text(encoding="utf-8"))
    data={"action":action}
    if url:data["url"]=url
    req=urllib.request.Request(f"http://127.0.0.1:{PORT}/download",data=json.dumps(data).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+s["token"]})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout) as response:return json.loads(response.read(16384))

def open_browser_setup(name):
    """Open browser-managed extension settings, never modify browser policies."""
    pages={"Chrome":"chrome://extensions","Edge":"edge://extensions","Brave":"brave://extensions","Chromium":"chrome://extensions","Vivaldi":"vivaldi://extensions","Opera":"opera://extensions","Firefox":"about:debugging#/runtime/this-firefox"}
    if name not in pages:raise ValueError("Desteklenen tarayıcıyı seçin.")
    page=pages[name]
    if sys.platform=="darwin":
        apps={"Chrome":"Google Chrome","Edge":"Microsoft Edge","Brave":"Brave Browser","Chromium":"Chromium","Vivaldi":"Vivaldi","Opera":"Opera","Firefox":"Firefox"}
        subprocess.Popen(["open","-a",apps[name],page]);return
    if os.name=="nt":
        dirs=[Path(os.environ.get(k,"")) for k in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA") if os.environ.get(k)]
        rel={"Chrome":["Google/Chrome/Application/chrome.exe"],"Edge":["Microsoft/Edge/Application/msedge.exe"],"Brave":["BraveSoftware/Brave-Browser/Application/brave.exe"],"Chromium":["Chromium/Application/chrome.exe"],"Vivaldi":["Vivaldi/Application/vivaldi.exe"],"Opera":["Programs/Opera/launcher.exe","Opera/launcher.exe"],"Firefox":["Mozilla Firefox/firefox.exe"]}
        p=next((d/r for d in dirs for r in rel[name] if (d/r).is_file()),None)
    else:
        cmds={"Chrome":["google-chrome","google-chrome-stable"],"Edge":["microsoft-edge","microsoft-edge-stable"],"Brave":["brave-browser","brave"],"Chromium":["chromium","chromium-browser"],"Vivaldi":["vivaldi","vivaldi-stable"],"Opera":["opera"],"Firefox":["firefox"]}
        p=next((shutil.which(c) for c in cmds[name] if shutil.which(c)),None)
    if not p:raise FileNotFoundError("Tarayıcı çalıştırılabilir dosyası bulunamadı. Uzantı sayfasını tarayıcıdan açın: "+page)
    subprocess.Popen([str(p),page])

def default_browser():
    try:
        if os.name=="nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k:
                value=winreg.QueryValueEx(k,"ProgId")[0]
        elif sys.platform=="darwin":
            import plistlib
            path=Path.home()/"Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure.plist"
            data=plistlib.loads(path.read_bytes())
            value=next(x["LSHandlerRoleAll"] for x in data.get("LSHandlers",[]) if x.get("LSHandlerURLScheme")=="https" and x.get("LSHandlerRoleAll"))
        else:value=subprocess.check_output(["xdg-settings","get","default-web-browser"],text=True,timeout=3).strip()
        value=value.casefold()
        for key,name in [("firefox","Firefox"),("msedge","Edge"),("microsoft.edge","Edge"),("microsoft-edge","Edge"),("brave","Brave"),("vivaldi","Vivaldi"),("opera","Opera"),("chromium","Chromium"),("chrome","Chrome")]:
            if key in value:return name
    except (OSError,ValueError,KeyError,StopIteration,subprocess.SubprocessError):pass
    return None
