"""ERVA Software Tools - Faruk KILINÇ."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer,run_app
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading
import time
import tempfile
from queue import Queue,Empty
import backup_core as core

def human(n):
    for u in ("B","KiB","MiB","GiB","TiB"):
        if n<1024 or u=="TiB":return f"{n:.1f} {u}"
        n/=1024
class App(tk.Tk):
    def __init__(self,smoke=False):
        super().__init__();attach_footer(self,core.VERSION)
        self.title("ErvaBackup | Yedekleme merkezi");self.geometry("1250x790");self.minsize(960,650);self.configure(bg="#edf5f5")
        self.events=Queue();self.cancel=threading.Event();self.busy=False;self.smoke=smoke;self.cfg={} if smoke else core.load_settings();self.retry=0;self.items=[]
        self.source=tk.StringVar(value=self.cfg.get("source",""));self.dest=tk.StringVar(value=self.cfg.get("destination",""));self.interval=tk.StringVar(value=str(self.cfg.get("hours",0)));self.status=tk.StringVar(value="Kaynak ve hedef klasör seçin.");self.progress=tk.StringVar(value="Henüz işlem yok.")
        style=ttk.Style(self);style.theme_use("clam");style.configure(".",font=("Arial",10),background="#edf5f5",foreground="#20383e");style.configure("TButton",padding=(10,7));style.configure("Accent.TButton",background="#087e83",foreground="white");style.configure("Treeview",rowheight=28,background="white",fieldbackground="white");style.configure("Treeview.Heading",background="#dceeed",foreground="#17464a",font=("Arial",10,"bold"))
        top=tk.Frame(self,bg="#087e83",height=72);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="ERVA",font=("Arial",24,"bold"),bg="#087e83",fg="white").pack(side="left",padx=(22,6))
        tk.Label(top,text="Backup",font=("Arial",24),bg="#087e83",fg="#c6f5ee").pack(side="left")
        tk.Label(top,text="YEDEKLEME MERKEZİ / v"+core.VERSION,bg="#087e83",fg="white").pack(side="right",padx=22)
        ttk.Label(self,textvariable=self.status,padding=(12,6)).pack(side="bottom",fill="x")
        body=ttk.Panedwindow(self,orient="horizontal");body.pack(fill="both",expand=True,padx=15,pady=14)
        left=ttk.Frame(body,padding=12);right=ttk.Frame(body,padding=12);body.add(left,weight=0);body.add(right,weight=1)
        def heading(parent,t):ttk.Label(parent,text=t,font=("Arial",11,"bold")).pack(fill="x",pady=(10,5))
        heading(left,"YEDEKLEME AYARLARI")
        for title,var in [("Kaynak klasör",self.source),("Hedef / harici disk klasörü",self.dest)]:
            ttk.Label(left,text=title).pack(anchor="w");ttk.Entry(left,textvariable=var,width=34,state="readonly").pack(fill="x",pady=4)
            ttk.Button(left,text="Klasör seç",command=lambda v=var:self.choose(v)).pack(fill="x",pady=(0,8))
        heading(left,"OTOMATİK PLAN")
        ttk.Label(left,text="Aralık (saat), 0 = kapalı").pack(anchor="w")
        ttk.Combobox(left,textvariable=self.interval,values=["0","1","6","12","24","168"],state="readonly").pack(fill="x",pady=5)
        ttk.Button(left,text="Planı kaydet",command=self.save_plan).pack(fill="x")
        ttk.Label(left,text="Zamanlama uygulama açıkken çalışır. Bilgisayar kapalıysa sonraki açılışta geciken yedek alınır.",wraplength=255).pack(fill="x",pady=9)
        self.backup=ttk.Button(left,text="Şimdi yedekle",style="Accent.TButton",command=self.start_backup);self.backup.pack(fill="x",pady=5)
        self.stop=ttk.Button(left,text="İptal",command=self.cancel.set,state="disabled");self.stop.pack(fill="x")
        heading(left,"GÜVENLİ YEDEK")
        ttk.Label(left,text="Her başarılı çalışma ayrı bir tam kopyadır. Eski sürümler silinmez. SHA-256 doğrulaması yapılır. Geri yükleme yeni klasöre yapılır.",wraplength=255).pack(fill="x",pady=5)
        heading(right,"YEDEK GEÇMİŞİ")
        toolbar=ttk.Frame(right);toolbar.pack(fill="x",pady=(0,8))
        ttk.Button(toolbar,text="Listeyi yenile",command=self.refresh).pack(side="left")
        self.verifybtn=ttk.Button(toolbar,text="Bütünlüğü doğrula",command=self.start_verify);self.verifybtn.pack(side="left",padx=5)
        self.restorebtn=ttk.Button(toolbar,text="Geri yükle",command=self.start_restore);self.restorebtn.pack(side="left")
        self.tree=ttk.Treeview(right,columns=("date","files","size","source"),show="headings")
        for c,t,w in [("date","Tarih (UTC)",190),("files","Dosya",85),("size","Boyut",105),("source","Kaynak",340)]:
            self.tree.heading(c,text=t);self.tree.column(c,width=w,stretch=False)
        sy=ttk.Scrollbar(right,command=self.tree.yview);sx=ttk.Scrollbar(right,orient="horizontal",command=self.tree.xview);self.tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);sy.pack(side="right",fill="y");sx.pack(side="bottom",fill="x");self.tree.pack(fill="both",expand=True)
        ttk.Label(right,textvariable=self.progress,wraplength=730,padding=(0,8)).pack(fill="x")
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(100,self.poll)
        if not smoke:self.after(500,self.refresh);self.after(1000,self.tick)
    def choose(self,var):
        if self.busy:return
        p=filedialog.askdirectory()
        if p:
            var.set(p)
            if var is self.dest:self.refresh()
    def save_plan(self):
        if self.busy:return
        try:
            source,dest=core.validate(self.source.get(),self.dest.get())
            hours=int(self.interval.get())
            if hours not in (0,1,6,12,24,168):raise ValueError("Geçersiz aralık.")
            same=self.cfg.get("source")==str(source) and self.cfg.get("destination")==str(dest)
            self.cfg={"source":str(source),"destination":str(dest),"hours":hours,"last_success":self.cfg.get("last_success",0) if same else 0}
            core.write_json(core.settings_path(),self.cfg);self.status.set("Plan kaydedildi.")
        except Exception as e:messagebox.showerror("ErvaBackup",str(e))
    def refresh(self):
        if self.busy:return
        try:self.items=core.snapshots(self.dest.get()) if self.dest.get() else []
        except Exception as e:self.status.set("Yedek listesi okunamadı: "+str(e));return
        self.tree.delete(*self.tree.get_children())
        for m in self.items:self.tree.insert("","end",iid=m["id"],values=(m["created"][:19].replace("T"," "),m["file_count"],human(m["bytes"]),m["source"]))
    def launch(self,kind,fn):
        if self.busy:return
        self.busy=True;self.cancel.clear();self.backup.configure(state="disabled");self.verifybtn.configure(state="disabled");self.restorebtn.configure(state="disabled");self.stop.configure(state="normal");self.status.set("İşlem başladı…")
        def work():
            try:self.events.put(("done",(kind,fn())))
            except InterruptedError:self.events.put(("cancel",kind))
            except Exception as e:self.events.put(("error",(kind,str(e))))
        threading.Thread(target=work,daemon=True).start()
    def report_progress(self,n,b,p):
        if n%25==0 or n==1:self.events.put(("progress",f"{n:,} dosya • {human(b)} • {p}"))
    def start_backup(self,scheduled=False):
        if self.busy:return
        source=self.cfg.get("source","") if scheduled else self.source.get()
        dest=self.cfg.get("destination","") if scheduled else self.dest.get()
        try:
            if not source or not dest:raise ValueError("Kaynak ve hedef seçin.")
            source,dest=core.validate(source,dest)
        except Exception as e:
            self.retry=time.time()+600;self.status.set(str(e))
            if not scheduled:messagebox.showerror("ErvaBackup",str(e))
            return
        self.launch("backup",lambda:(core.create_backup(source,dest,self.cancel.is_set,self.report_progress),str(source),str(dest)))
    def selected(self):
        s=self.tree.selection()
        if not s:messagebox.showwarning("ErvaBackup","Bir yedek seçin.");return None
        return s[0]
    def start_verify(self):
        if self.busy:return
        ident=self.selected()
        if ident:
            dest=self.dest.get();self.launch("verify",lambda:core.verify(dest,ident,self.cancel.is_set,self.report_progress))
    def start_restore(self):
        if self.busy:return
        ident=self.selected()
        if not ident:return
        target=filedialog.askdirectory(title="Geri yükleme hedefi (yeni alt klasör oluşturulacak)")
        if target:
            dest=self.dest.get();self.launch("restore",lambda:core.restore(dest,ident,target,self.cancel.is_set,self.report_progress))
    def tick(self):
        if not self.busy and time.time()>=self.retry and core.due(self.cfg):self.start_backup(True)
        self.after(30000,self.tick)
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="progress":self.progress.set(value);continue
                self.busy=False;self.backup.configure(state="normal");self.verifybtn.configure(state="normal");self.restorebtn.configure(state="normal");self.stop.configure(state="disabled")
                if kind=="done":
                    task,result=value
                    if task=="backup":
                        m,source,dest=result
                        if self.cfg.get("source")==source and self.cfg.get("destination")==dest:
                            self.cfg["last_success"]=time.time()
                            try:core.write_json(core.settings_path(),self.cfg)
                            except OSError as e:self.status.set("Yedek alındı; plan yazılamadı: "+str(e));continue
                        self.status.set(f"Doğrulanmış yedek hazır: {m['file_count']} dosya • {human(m['bytes'])}");self.refresh()
                    elif task=="verify":self.status.set("SHA-256 bütünlük doğrulaması başarılı.")
                    else:self.status.set("Geri yüklendi: "+str(result))
                elif kind=="cancel":self.retry=time.time()+600;self.status.set("İptal edildi. Tamamlanmamış kopya yayımlanmadı.")
                else:
                    task,error=value;self.retry=time.time()+600;self.status.set("İşlem başarısız: "+error);messagebox.showerror("ErvaBackup",error)
        except Empty:pass
        self.after(100,self.poll)
    def close(self):
        if self.busy:self.cancel.set();self.status.set("İptal tamamlanınca kapatın.");return
        self.destroy()

def smoke(screenshot=None):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();source=root/"source";dest=root/"dest";target=root/"restore"
        for p in (source,dest,target):p.mkdir()
        (source/"demo.txt").write_text("ERVA backup example",encoding="utf-8")
        m=core.create_backup(source,dest);core.verify(dest,m["id"]);r=core.restore(dest,m["id"],target)
        assert (r/"demo.txt").read_text()=="ERVA backup example"
        a=App(smoke=True);a.geometry("1250x790+0+0");a.source.set(str(source));a.dest.set(str(dest));a.refresh();a.update_idletasks();a.update()
        if screenshot:
            from PIL import ImageGrab
            p=Path(screenshot);p.parent.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab(bbox=(a.winfo_rootx(),a.winfo_rooty(),a.winfo_rootx()+a.winfo_width(),a.winfo_rooty()+a.winfo_height())).save(p)
        a.destroy()
if __name__=="__main__":
    if "--smoke" in sys.argv:smoke(sys.argv[sys.argv.index("--screenshot")+1] if "--screenshot" in sys.argv else None)
    else:run_app(App,"ErvaBackup",core.VERSION)
