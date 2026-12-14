"""ERVA user-local installer for macOS and Linux."""
import json,os,sys,shutil,subprocess,tempfile,threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from erva_update import extract,marker,app_exe,Lock,version

BASE=Path(getattr(sys,"_MEIPASS",Path(__file__).parent))
META=json.loads((BASE/"setup-meta.json").read_text(encoding="utf-8"))
APP=META["app"];VER=META["version"]
def location(home):
    return home/"Applications"/(APP+".app") if sys.platform=="darwin" else home/".local"/"share"/"ERVA Software Tools"/APP
def desktop_entry(root,home):
    if sys.platform=="darwin":return
    entries=home/".local"/"share"/"applications";entries.mkdir(parents=True,exist_ok=True)
    exe=str(app_exe(root,APP)).replace("\\","\\\\").replace('"','\\"').replace('$','\\$').replace(chr(96),'\\'+chr(96)).replace('%','%%')
    content=f'[Desktop Entry]\nType=Application\nName={APP}\nExec="{exe}"\nTerminal=false\nCategories=Utility;\nIcon={root}/branding/app.png\nComment=ERVA Software Tools - Faruk KILINÇ\n'
    p=entries/f"erva-{APP.lower()}.desktop";p.write_text(content,encoding="utf-8");p.chmod(0o755)
    desktop=home/"Desktop"
    try:
        for line in (home/".config"/"user-dirs.dirs").read_text().splitlines():
            if line.startswith('XDG_DESKTOP_DIR="') and line.endswith('"'):
                candidate=Path(line[len('XDG_DESKTOP_DIR="'):-1].replace("$HOME",str(home)))
                if candidate.is_absolute() and candidate.is_relative_to(home):desktop=candidate
    except OSError:pass
    if desktop.is_dir() and desktop!=home:
        dest=desktop/p.name
        if not dest.exists():shutil.copy2(p,dest)
def install(home):
    root=location(home);root.parent.mkdir(parents=True,exist_ok=True)
    if root.is_symlink():raise ValueError("Kurulum yolu bağlantı olamaz.")
    lock=Lock(root)
    if not lock.acquire(2):raise RuntimeError("Uygulamayı kapatıp tekrar deneyin.")
    try:
        if root.exists():
            old=marker(root)
            if old["app"]!=APP:raise ValueError("Farklı uygulama kurulu.")
            if version(old["version"])>=version(VER):
                desktop_entry(root,home);return root
        with tempfile.TemporaryDirectory(prefix=".erva-setup-",dir=root.parent) as d:
            p=extract(BASE/META["archive"],Path(d),APP)
            if marker(p)["version"]!=VER:raise ValueError("Kurulum paketi uyuşmuyor.")
            previous=None
            if root.exists():
                import time
                previous=root.with_name(root.name+".setup-backup-"+str(time.time_ns()));root.rename(previous)
            try:p.rename(root)
            except BaseException:
                if previous:previous.rename(root)
                raise
        desktop_entry(root,home);return root
    finally:lock.close()
def main():
    if len(sys.argv)==3 and sys.argv[1]=="--test-install":
        home=Path(sys.argv[2]);home.mkdir(parents=True,exist_ok=True)
        root=install(home);assert marker(root)["app"]==APP;assert app_exe(root,APP).is_file();return
    a=tk.Tk();a.title(APP+" Kurulum");a.geometry("570x280");a.resizable(False,False)
    ttk.Label(a,text=APP+" "+VER,font=("Arial",22,"bold")).pack(pady=(24,8))
    ttk.Label(a,text="ERVA Software Tools - Faruk KILINÇ").pack()
    ttk.Label(a,text="Kurulum konumu:\n"+str(location(Path.home())),wraplength=520,justify="center").pack(pady=14)
    status=tk.StringVar(value="Kuruluma hazır");ttk.Label(a,textvariable=status).pack()
    from queue import Queue,Empty
    q=Queue()
    def work():
        try:q.put((True,install(Path.home())))
        except Exception as e:q.put((False,str(e)))
    def poll():
        try:ok,val=q.get_nowait()
        except Empty:a.after(150,poll);return
        if not ok:messagebox.showerror(APP,val);button.configure(state="normal");status.set("Kurulum tamamlanamadı");return
        messagebox.showinfo(APP,"Kurulum tamamlandı.")
        if sys.platform=="darwin":subprocess.Popen(["open",str(val)])
        else:
            env=os.environ.copy();env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
            old=env.get("LD_LIBRARY_PATH_ORIG")
            if old is None:env.pop("LD_LIBRARY_PATH",None)
            else:env["LD_LIBRARY_PATH"]=old
            subprocess.Popen([str(app_exe(val,APP))],env=env,start_new_session=True)
        a.destroy()
    def go():
        button.configure(state="disabled");status.set("Kuruluyor…");threading.Thread(target=work,daemon=True).start();poll()
    button=ttk.Button(a,text="Kur ve aç",command=go);button.pack(pady=8)
    a.mainloop()
if __name__=="__main__":main()
