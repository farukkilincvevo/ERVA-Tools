"""ERVA Software Tools - Faruk KILINÇ."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer,run_app
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from queue import Queue,Empty,Full
import tempfile
import threading
import json
import secrets
import webbrowser
import download_core as core
import browser_integration as integration
from bridge import Bridge,PORT

STATES={"queued":"Kuyrukta","downloading":"İndiriliyor","paused":"Duraklatıldı","error":"Hata","complete":"Tamamlandı"}
def human(n):
    if n is None:return "—"
    for u in ("B","KiB","MiB","GiB","TiB"):
        if n<1024 or u=="TiB":return f"{n:.1f} {u}"
        n/=1024

class App(tk.Tk):
    def __init__(self,smoke=False):
        super().__init__();attach_footer(self,core.VERSION)
        self.title("ErvaDownload | İndirme merkezi");self.geometry("1250x790");self.minsize(960,650);self.configure(bg="#edf5f5")
        self.temp=tempfile.TemporaryDirectory() if smoke else None
        self.cfg=Path(self.temp.name) if smoke else core.config_dir()
        self.smoke=smoke;self.events=Queue(maxsize=1000);self.speeds={};self.bridge=None;self.closing=False;self.tray=None;self.quit_requested=False;self.hidden=False;self.pending_update=False
        try:self.settings=json.loads((self.cfg/"settings.json").read_text(encoding="utf-8"))
        except (OSError,ValueError):self.settings={}
        default=Path.home()/"Downloads";default=default if default.is_dir() else Path.home()
        self.folder=tk.StringVar(value=self.settings.get("folder",str(default)));self.url=tk.StringVar();self.token=tk.StringVar(value=self.settings.get("token") or secrets.token_urlsafe(32));self.status=tk.StringVar(value="HTTP/HTTPS bağlantısı ekleyin.");self.bridge_text=tk.StringVar(value="Tarayıcı bağlantısı kapalı")
        self.manager=core.Manager(self.cfg/"queue.json",self.speed)
        self.current_folder=self.folder.get();self.autostart=tk.BooleanVar(value=bool(self.settings.get("autostart",False)))
        style=ttk.Style(self);style.theme_use("clam");style.configure(".",font=("Arial",10),background="#edf5f5",foreground="#20383e");style.configure("TButton",padding=(10,7));style.configure("Accent.TButton",background="#087e83",foreground="white");style.configure("Treeview",rowheight=29,background="white",fieldbackground="white");style.configure("Treeview.Heading",background="#dceeed",foreground="#17464a",font=("Arial",10,"bold"))
        top=tk.Frame(self,bg="#087e83",height=70);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="ERVA",font=("Arial",24,"bold"),bg="#087e83",fg="white").pack(side="left",padx=(22,6))
        tk.Label(top,text="Download",font=("Arial",24),bg="#087e83",fg="#c6f5ee").pack(side="left")
        tk.Label(top,text="İNDİRME MERKEZİ / v"+core.VERSION,bg="#087e83",fg="white").pack(side="right",padx=22)
        ttk.Label(self,textvariable=self.status,padding=(12,6)).pack(side="bottom",fill="x")
        main=ttk.Frame(self,padding=14);main.pack(fill="both",expand=True)
        row=ttk.Frame(main);row.pack(fill="x",pady=5);ttk.Label(row,text="Bağlantı").pack(side="left")
        ent=ttk.Entry(row,textvariable=self.url);ent.pack(side="left",fill="x",expand=True,padx=8);ent.bind("<Return>",lambda _:self.add())
        ttk.Button(row,text="+ İndirme ekle",style="Accent.TButton",command=self.add).pack(side="left")
        row=ttk.Frame(main);row.pack(fill="x",pady=4);ttk.Label(row,text="Hedef").pack(side="left")
        ttk.Entry(row,textvariable=self.folder,state="readonly").pack(side="left",fill="x",expand=True,padx=8);ttk.Button(row,text="Klasör seç",command=self.choose).pack(side="left")
        row=ttk.Frame(main);row.pack(fill="x",pady=8)
        for t,fn in [("Başlat / devam",self.start),("Duraklat",self.pause),("Tümünü duraklat",self.pause_all),("Kaydı kaldır",self.remove),("Dosya konumunu aç",self.open_file),("Tamamen çık",self.quit_app)]:ttk.Button(row,text=t,command=fn).pack(side="left",padx=3)
        frame=ttk.Frame(main);frame.pack(fill="both",expand=True)
        self.tree=ttk.Treeview(frame,columns=("name","state","progress","size","speed"),show="headings")
        for c,t,w in [("name","Dosya",340),("state","Durum",120),("progress","İlerleme",180),("size","Toplam",110),("speed","Hız",120)]:self.tree.heading(c,text=t);self.tree.column(c,width=w)
        y=ttk.Scrollbar(frame,command=self.tree.yview);self.tree.configure(yscrollcommand=y.set);y.pack(side="right",fill="y");self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.details)
        self.detail=tk.StringVar(value="3 eşzamanlı indirme • HTTP Range ile güvenli devam");ttk.Label(main,textvariable=self.detail,wraplength=1100).pack(fill="x",pady=7)
        browser=ttk.LabelFrame(main,text="Tarayıcı entegrasyonu",padding=10);browser.pack(fill="x",pady=(5,0))
        ttk.Label(browser,textvariable=self.bridge_text).pack(anchor="w")
        br=ttk.Frame(browser);br.pack(fill="x",pady=4)
        ttk.Button(br,text="Tarayıcıları algıla",command=self.register_browsers).pack(side="left",padx=3)
        ttk.Button(br,text="Tarayıcı uzantısını kur",command=self.browser_setup).pack(side="left",padx=3)
        ttk.Button(br,text="Uzantı klasörünü aç",command=self.open_extensions).pack(side="left")
        ttk.Button(br,text="Kurulum kılavuzu",command=lambda:webbrowser.open("https://github.com/farukkilincvevo/ERVA-Tools/tree/main/ErvaDownload/extension")).pack(side="left",padx=3)
        ttk.Checkbutton(br,text="Oturum açılışında başlat",variable=self.autostart,command=self.set_autostart).pack(side="left",padx=8)
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(350,self.poll)
        if not smoke:
            self.enable_bridge();self.register_browsers()
            if "--background" in sys.argv:self.after(500,self.close)
    def register_browsers(self):
        detected,errors=integration.register()
        self.bridge_text.set("Yerel bağlantı "+("açık" if self.bridge else "kapalı")+" • "+("Algılanan: "+", ".join(detected) if detected else "Tarayıcı profili henüz algılanmadı")+(" • "+str(len(errors))+" kayıt hatası" if errors else ""))
    def browser_setup(self):
        self.register_browsers()
        win=tk.Toplevel(self);win.title("Tarayıcı uzantısını kur");win.geometry("540x255")
        ttk.Label(win,text="Tarayıcı seçin",font=("Arial",13,"bold")).pack(pady=12)
        chosen=tk.StringVar(value=integration.default_browser() or "Chrome")
        ttk.Combobox(win,textvariable=chosen,values=["Chrome","Edge","Brave","Chromium","Vivaldi","Opera","Firefox"],state="readonly").pack(pady=4)
        ttk.Label(win,text="Uzantı sayfası ve uygulamayla gelen uzantı klasörü açılır. Tarayıcıda ilk kurulumu onaylayın. Sonraki bağlantılar otomatik kurulur.",wraplength=490,justify="center").pack(padx=10,pady=12)
        def install():
            try:
                name=chosen.get();folder=integration.extension_dir()/("firefox" if name=="Firefox" else "chromium")
                self.clipboard_clear();self.clipboard_append(str(folder/"manifest.json" if name=="Firefox" else folder));self.update()
                integration.open_browser_setup(name);self.open_extensions();win.destroy()
                self.status.set("Uzantı yolu kopyalandı. Tarayıcıdaki yükleme ekranına yapıştırın.")
            except Exception as e:messagebox.showerror("ErvaDownload",str(e),parent=win)
        ttk.Button(win,text="Uzantı sayfasını aç",command=install).pack(pady=6)
    def open_extensions(self):
        p=integration.extension_dir() if getattr(sys,"frozen",False) else Path(__file__).parent/"extension"
        if p.is_dir():webbrowser.open(p.as_uri())
        else:messagebox.showwarning("ErvaDownload","Uzantı klasörü bulunamadı.")
    def set_autostart(self):
        if not getattr(sys,"frozen",False):
            self.autostart.set(False);return
        try:integration.startup(self.autostart.get());self.save_settings()
        except Exception as e:messagebox.showerror("ErvaDownload",str(e));self.autostart.set(not self.autostart.get())
    def accept_browser(self,url):
        # Acknowledge only after the queue entry is durably saved.
        self.manager.add(url,self.current_folder)
    def restore_window(self):
        self.hidden=False
        self.deiconify();self.lift();self.focus_force()
    def tray_start(self):
        if self.tray or sys.platform!="win32":return
        try:
            import pystray
            from PIL import Image,ImageDraw
            image=Image.new("RGB",(64,64),"#087e83");draw=ImageDraw.Draw(image);draw.line((32,12,32,43),fill="white",width=6);draw.line((16,28,32,44,48,28),fill="white",width=6)
            self.tray=pystray.Icon("ErvaDownload",image,"ErvaDownload",menu=pystray.Menu(pystray.MenuItem("Aç",lambda *_:self.events.put_nowait(("show",None)),default=True),pystray.MenuItem("Tamamen çık",lambda *_:self.events.put_nowait(("quit",None)))))
            self.tray.run_detached()
        except Exception:self.tray=None
    def speed(self,ident,value):
        self.speeds[ident]=value
    def save_settings(self):
        core.atomic_json(self.cfg/"settings.json",{"folder":self.folder.get(),"token":self.token.get(),"bridge":bool(self.bridge),"autostart":bool(self.autostart.get())})
    def choose(self):
        p=filedialog.askdirectory()
        if p:self.folder.set(p);self.current_folder=p;self.save_settings()
    def add_url(self,url):
        self.manager.add(url,self.folder.get());self.status.set("Bağlantı kuyruğa eklendi.")
    def add(self):
        try:self.add_url(self.url.get());self.url.set("")
        except Exception as e:messagebox.showerror("ErvaDownload",str(e))
    def selected(self):return self.tree.selection()
    def start(self):
        for ident in self.selected():self.manager.start(ident)
    def pause(self):
        for ident in self.selected():self.manager.pause(ident)
    def pause_all(self):
        for j in self.manager.list():self.manager.pause(j["id"])
    def remove(self):
        if not self.selected():return
        if not messagebox.askyesno("Kaydı kaldır","Seçili kayıtlar ve varsa tamamlanmamış geçici dosyalar kaldırılacak. Tamamlanmış dosyalar silinmez."):return
        try:
            for ident in self.selected():self.manager.remove(ident)
        except Exception as e:messagebox.showerror("ErvaDownload",str(e))
    def open_file(self):
        j=next((j for j in self.manager.list() if j["id"] in self.selected()),None)
        if j:webbrowser.open(Path(j["folder"]).resolve().as_uri())
    def details(self,event=None):
        j=next((j for j in self.manager.list() if j["id"] in self.selected()),None)
        if j:self.detail.set(j.get("error") or ("SHA-256: "+j["sha256"] if j.get("sha256") else j["name"]))
    def copy_token(self):
        self.clipboard_clear();self.clipboard_append(self.token.get());self.status.set("Eşleştirme kodu kopyalandı.")
    def enable_bridge(self):
        try:self.bridge=Bridge(self.accept_browser,self.token.get(),show=lambda:self.events.put_nowait(("show",None)));self.bridge_text.set(f"Bağlı • 127.0.0.1:{PORT} • yalnız eşleştirilmiş uzantılar");self.save_settings()
        except Exception as e:self.bridge=None;self.bridge_text.set("Bağlantı kurulamadı: "+str(e))
    def toggle_bridge(self):
        if self.bridge:self.bridge.close();self.bridge=None;self.bridge_text.set("Tarayıcı bağlantısı kapalı");self.save_settings()
        else:self.enable_bridge()
    def rotate_token(self):
        active=bool(self.bridge)
        if active:self.toggle_bridge()
        self.token.set(secrets.token_urlsafe(32));self.save_settings()
        if active:self.enable_bridge()
    def on_update_ready(self):
        self.pending_update=True
    def poll(self):
        try:
            while True:
                action,value=self.events.get_nowait()
                if action=="show":self.restore_window()
                elif action=="quit":self.quit_app()
        except Empty:pass
        if self.pending_update and self.hidden and self.manager.idle() and not any(j["status"]=="queued" for j in self.manager.list()):
            self.restart_after_update=True;self.quit_app()
        self.manager.pump()
        current=set(self.tree.get_children());jobs=self.manager.list()
        for j in jobs:
            ident=j["id"];n=j.get("received",0);total=j.get("total");pct=f"{min(100,100*n/total):.1f}%" if total else human(n)
            vals=(j["name"],STATES.get(j["status"],j["status"]),pct+" • "+human(n),human(total),human(self.speeds.get(ident,0))+"/s" if j["status"]=="downloading" else "—")
            if ident in current:self.tree.item(ident,values=vals);current.remove(ident)
            else:self.tree.insert("","end",iid=ident,values=vals)
        for ident in current:self.tree.delete(ident)
        self.details()
        if self.closing and self.manager.idle():
            if self.tray:self.tray.stop();self.tray=None
            if self.temp:self.temp.cleanup()
            self.destroy();return
        self.after(350,self.poll)
    def close(self):
        if self.smoke:self.destroy();return
        self.tray_start()
        if self.tray:self.withdraw()
        else:self.iconify()
        self.status.set("Arka planda çalışıyor. Tamamen çık seçeneğiyle kapatabilirsiniz.")
        self.hidden=True
    def quit_app(self):
        if not self.closing:
            self.closing=True;self.manager.shutdown()
            if self.bridge:self.bridge.close();self.bridge=None
            self.status.set("İndirmeler güvenli şekilde duraklatılıyor…")

def smoke(screenshot=None):
    a=App(smoke=True);a.geometry("1250x790+0+0")
    a.folder.set(a.temp.name);ident=a.manager.add("https://example.com/example.zip",a.temp.name);a.manager.pause(ident);a.poll();a.update_idletasks();a.update()
    assert len(a.tree.get_children())==1
    if screenshot:
        from PIL import ImageGrab
        p=Path(screenshot);p.parent.mkdir(parents=True,exist_ok=True)
        ImageGrab.grab(bbox=(a.winfo_rootx(),a.winfo_rooty(),a.winfo_rootx()+a.winfo_width(),a.winfo_rooty()+a.winfo_height())).save(p)
    a.destroy();a.temp.cleanup()
if __name__=="__main__":
    if "--smoke" in sys.argv:smoke(sys.argv[sys.argv.index("--screenshot")+1] if "--screenshot" in sys.argv else None)
    elif "--version-file" in sys.argv:run_app(App,"ErvaDownload",core.VERSION)
    elif "--unregister" in sys.argv:integration.unregister()
    else:
        try:already=integration.command("ping" if "--background" in sys.argv else "show").get("ok")
        except Exception:already=False
        if not already:run_app(App,"ErvaDownload",core.VERSION)
