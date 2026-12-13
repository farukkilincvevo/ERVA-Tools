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
from bridge import Bridge,PORT

STATES={"queued":"Kuyrukta","downloading":"İndiriliyor","paused":"Duraklatıldı","error":"Hata","complete":"Tamamlandı"}
def human(n):
    if n is None:return "—"
    for u in ("B","KiB","MiB","GiB","TiB"):
        if n<1024 or u=="TiB":return f"{n:.1f} {u}"
        n/=1024

class App(tk.Tk):
    def __init__(self,smoke=False):
        super().__init__();attach_footer(self)
        self.title("ErvaDownload | İndirme merkezi");self.geometry("1250x790");self.minsize(960,650);self.configure(bg="#edf5f5")
        self.temp=tempfile.TemporaryDirectory() if smoke else None
        self.cfg=Path(self.temp.name) if smoke else core.config_dir()
        self.smoke=smoke;self.events=Queue(maxsize=1000);self.speeds={};self.bridge=None;self.closing=False
        try:self.settings=json.loads((self.cfg/"settings.json").read_text(encoding="utf-8"))
        except (OSError,ValueError):self.settings={}
        default=Path.home()/"Downloads";default=default if default.is_dir() else Path.home()
        self.folder=tk.StringVar(value=self.settings.get("folder",str(default)));self.url=tk.StringVar();self.token=tk.StringVar(value=self.settings.get("token") or secrets.token_urlsafe(32));self.status=tk.StringVar(value="HTTP/HTTPS bağlantısı ekleyin.");self.bridge_text=tk.StringVar(value="Tarayıcı bağlantısı kapalı")
        self.manager=core.Manager(self.cfg/"queue.json",self.speed)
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
        for t,fn in [("Başlat / devam",self.start),("Duraklat",self.pause),("Tümünü duraklat",self.pause_all),("Kaydı kaldır",self.remove),("Dosya konumunu aç",self.open_file)]:ttk.Button(row,text=t,command=fn).pack(side="left",padx=3)
        frame=ttk.Frame(main);frame.pack(fill="both",expand=True)
        self.tree=ttk.Treeview(frame,columns=("name","state","progress","size","speed"),show="headings")
        for c,t,w in [("name","Dosya",340),("state","Durum",120),("progress","İlerleme",180),("size","Toplam",110),("speed","Hız",120)]:self.tree.heading(c,text=t);self.tree.column(c,width=w)
        y=ttk.Scrollbar(frame,command=self.tree.yview);self.tree.configure(yscrollcommand=y.set);y.pack(side="right",fill="y");self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.details)
        self.detail=tk.StringVar(value="3 eşzamanlı indirme • HTTP Range ile güvenli devam");ttk.Label(main,textvariable=self.detail,wraplength=1100).pack(fill="x",pady=7)
        browser=ttk.LabelFrame(main,text="Tarayıcı uzantısı • yerel eşleştirme",padding=10);browser.pack(fill="x",pady=(5,0))
        ttk.Label(browser,textvariable=self.bridge_text).pack(anchor="w")
        br=ttk.Frame(browser);br.pack(fill="x",pady=4)
        ttk.Entry(br,textvariable=self.token,show="•",state="readonly").pack(side="left",fill="x",expand=True,padx=(0,5))
        ttk.Button(br,text="Kodu kopyala",command=self.copy_token).pack(side="left",padx=3)
        ttk.Button(br,text="Bağlantıyı aç / kapat",command=self.toggle_bridge).pack(side="left")
        ttk.Button(br,text="Kodu yenile",command=self.rotate_token).pack(side="left",padx=3)
        ttk.Button(br,text="Uzantı kılavuzu",command=lambda:webbrowser.open("https://github.com/farukkilincvevo/ERVA-Tools/tree/main/ErvaDownload/extension")).pack(side="left")
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(350,self.poll)
        if not smoke and self.settings.get("bridge"):self.enable_bridge()
    def speed(self,ident,value):
        self.speeds[ident]=value
    def save_settings(self):
        core.atomic_json(self.cfg/"settings.json",{"folder":self.folder.get(),"token":self.token.get(),"bridge":bool(self.bridge)})
    def choose(self):
        p=filedialog.askdirectory()
        if p:self.folder.set(p);self.save_settings()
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
        try:self.bridge=Bridge(lambda url:self.events.put_nowait(url),self.token.get());self.bridge_text.set(f"Bağlı • 127.0.0.1:{PORT} • yalnız eşleştirilmiş uzantılar");self.save_settings()
        except Exception as e:self.bridge=None;self.bridge_text.set("Bağlantı kurulamadı: "+str(e))
    def toggle_bridge(self):
        if self.bridge:self.bridge.close();self.bridge=None;self.bridge_text.set("Tarayıcı bağlantısı kapalı");self.save_settings()
        else:self.enable_bridge()
    def rotate_token(self):
        active=bool(self.bridge)
        if active:self.toggle_bridge()
        self.token.set(secrets.token_urlsafe(32));self.save_settings()
        if active:self.enable_bridge()
    def poll(self):
        try:
            while True:
                url=self.events.get_nowait()
                try:self.add_url(url)
                except Exception as e:self.status.set(str(e))
        except Empty:pass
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
            if self.temp:self.temp.cleanup()
            self.destroy();return
        self.after(350,self.poll)
    def close(self):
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
    else:run_app(App,"ErvaDownload",core.VERSION)
