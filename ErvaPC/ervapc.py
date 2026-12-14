"""ERVA Software Tools - Faruk KILINÇ."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer, run_app
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading
from queue import Queue,Empty
import tempfile
import pc_core as core
import cleaner

BG="#edf5f5";TEAL="#087e83";INK="#17464a"
class App(tk.Tk):
    def __init__(self):
        super().__init__();attach_footer(self,core.VERSION)
        self.title("ErvaPC | Sistem ve bakım");self.geometry("1240x780");self.minsize(960,650);self.configure(bg=BG)
        self.queue=Queue();self.cancel=threading.Event();self.busy=False;self.scan=None;self.info=None;self.volumes=[];self.procs=[];self.interfaces=[]
        self.cleanplan=None;self.cleanmode=tk.StringVar(value='Hızlı');self.cleanvars={k:tk.BooleanVar(value=k in cleaner.QUICK) for k in cleaner.CATEGORIES};self.cleanmode.trace_add('write',self.change_clean_mode);self.scan_categories=()
        self.status=tk.StringVar(value="Yerel sistem bilgileri okunuyor.");self.query=tk.StringVar()
        self.style=ttk.Style(self);self.style.theme_use("clam")
        self.style.configure(".",font=("Arial",10),background=BG,foreground="#20383e")
        self.style.configure("TButton",padding=(10,7));self.style.configure("Accent.TButton",background=TEAL,foreground="white")
        self.style.map("Accent.TButton",background=[("active","#05686c")]);self.style.configure("Treeview",background="white",fieldbackground="white",rowheight=27)
        self.style.configure("Treeview.Heading",background="#dceeed",foreground=INK,font=("Arial",10,"bold"))
        self.style.configure("TProgressbar",background=TEAL,troughcolor="#e0eeee")
        head=tk.Frame(self,bg=TEAL,height=70);head.pack(fill="x");head.pack_propagate(False)
        tk.Label(head,text="ERVA",font=("Arial",24,"bold"),bg=TEAL,fg="white").pack(side="left",padx=(22,6))
        tk.Label(head,text="PC",font=("Arial",24),bg=TEAL,fg="#c6f5ee").pack(side="left")
        tk.Label(head,text="SİSTEM MONİTÖRÜ / v"+core.VERSION,bg=TEAL,fg="white").pack(side="right",padx=22)
        ttk.Label(self,textvariable=self.status,padding=(12,6)).pack(side="bottom",fill="x")
        tools=tk.Frame(self,bg=BG);tools.pack(fill="x",padx=14,pady=(12,0))
        ttk.Button(tools,text="Bilgileri yenile",command=self.refresh_full).pack(side="left",padx=(0,6))
        ttk.Button(tools,text="Tanılama raporu kaydet",command=self.save_report).pack(side="left")
        ttk.Label(tools,text="Yerel bakım • yönetici yetkisi gerekmez").pack(side="right")
        cards=tk.Frame(self,bg=BG);cards.pack(fill="x",padx=14,pady=12);self.cards={}
        for key,title in [("cpu","İŞLEMCİ"),("ram","BELLEK"),("disk","ANA DİSK"),("uptime","ÇALIŞMA SÜRESİ")]:
            card=tk.Frame(cards,bg="white",padx=15,pady=12);card.pack(side="left",fill="both",expand=True,padx=3)
            tk.Label(card,text=title,bg="white",fg="#547377",font=("Arial",10,"bold")).pack(anchor="w")
            value=tk.StringVar(value="—");detail=tk.StringVar(value="");tk.Label(card,textvariable=value,bg="white",fg=INK,font=("Arial",23,"bold")).pack(anchor="w")
            tk.Label(card,textvariable=detail,bg="white",fg="#547377").pack(anchor="w")
            self.cards[key]=(value,detail)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill="both",expand=True,padx=17,pady=(0,10))
        overview=ttk.Frame(self.tabs,padding=10);self.tabs.add(overview,text="Genel bakış")
        self.sys=self.make_tree(overview,["Özellik","Değer"],[270,680])
        disktab=ttk.Frame(self.tabs,padding=10);self.tabs.add(disktab,text="Diskler")
        self.disk=self.make_tree(disktab,["Disk","Bağlama noktası","Dosya sistemi","Toplam","Kullanılan","Boş","Doluluk"],[150,200,110,110,110,110,100])
        proc=ttk.Frame(self.tabs,padding=10);self.tabs.add(proc,text="Çalışan işlemler")
        row=ttk.Frame(proc);row.pack(fill="x",pady=(0,8));ttk.Label(row,text="İşlem adı / PID ara").pack(side="left")
        ttk.Entry(row,textvariable=self.query,width=28).pack(side="left",padx=8);self.query.trace_add("write",lambda *_:self.show_processes())
        self.proc=self.make_tree(proc,["PID","İşlem","RAM (RSS)","Durum","İş parçacığı"],[85,300,140,120,130])
        nett=ttk.Frame(self.tabs,padding=10);self.tabs.add(nett,text="Ağ")
        self.net=self.make_tree(nett,["Arayüz","Durum","Hız (Mbps)","MTU","Gönderilen","Alınan"],[210,110,125,100,160,160])
        folder=ttk.Frame(self.tabs,padding=10);self.tabs.add(folder,text="Disk alanı analizi")
        r=ttk.Frame(folder);r.pack(fill="x",pady=(0,8))
        self.scanbtn=ttk.Button(r,text="Klasör seç ve analiz et",style="Accent.TButton",command=self.choose_folder);self.scanbtn.pack(side="left")
        self.tmpbtn=ttk.Button(r,text="Geçici klasörü incele",command=lambda:self.scan_folder(Path(tempfile.gettempdir())));self.tmpbtn.pack(side="left",padx=7)
        self.stop=ttk.Button(r,text="İptal",command=self.cancel.set,state="disabled");self.stop.pack(side="left")
        self.scanlabel=tk.StringVar(value="Dosyalar yalnızca listelenir; silinmez.");ttk.Label(folder,textvariable=self.scanlabel).pack(fill="x",pady=5)
        sub=ttk.Notebook(folder);sub.pack(fill="both",expand=True)
        group=ttk.Frame(sub);big=ttk.Frame(sub);sub.add(group,text="Klasör dağılımı");sub.add(big,text="En büyük 100 dosya")
        self.groups=self.make_tree(group,["Grup","Boyut","Dosya sayısı"],[570,150,130])
        self.big=self.make_tree(big,["Dosya yolu","Boyut"],[750,150])
        clean=ttk.Frame(self.tabs,padding=10);self.tabs.add(clean,text="Disk temizleme")
        top=ttk.Frame(clean);top.pack(fill="x")
        ttk.Label(top,text="Temizlik kapsamı").pack(side="left")
        ttk.Combobox(top,textvariable=self.cleanmode,values=["Hızlı","Tam"],state="readonly",width=12).pack(side="left",padx=8)
        self.clean_scan=ttk.Button(top,text="Tara ve önizle",style="Accent.TButton",command=self.start_clean_scan);self.clean_scan.pack(side="left",padx=4)
        self.clean_apply=ttk.Button(top,text="Seçilenleri temizle",command=self.start_clean,state="disabled");self.clean_apply.pack(side="left",padx=4)
        self.clean_stop=ttk.Button(top,text="İptal",command=self.cancel.set,state="disabled");self.clean_stop.pack(side="left",padx=4)
        choices=ttk.Frame(clean);choices.pack(fill="x",pady=8)
        for i,(key,name) in enumerate(cleaner.CATEGORIES.items()):
            ttk.Checkbutton(choices,text=name,variable=self.cleanvars[key],command=self.invalidate_clean).grid(row=i//3,column=i%3,sticky="w",padx=8,pady=4)
        self.clean_label=tk.StringVar(value="Önce tarayın. Yalnız eski, izinli önbellek ve geçici dosyalar aday olur.")
        ttk.Label(clean,textvariable=self.clean_label,wraplength=950).pack(fill="x",pady=4)
        subclean=ttk.Notebook(clean);subclean.pack(fill="both",expand=True)
        a=ttk.Frame(subclean);b=ttk.Frame(subclean);subclean.add(a,text="Kategori özeti");subclean.add(b,text="Dosya önizleme (ilk 1000)")
        self.clean_summary=self.make_tree(a,["Kategori","Dosya","Tahmini boyut"],[440,140,180])
        self.clean_files=self.make_tree(b,["Kategori","Dosya yolu","Boyut"],[210,650,110])
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(80,self.poll);self.after(100,self.refresh_full);self.after(2000,self.tick)

    def make_tree(self,parent,headers,widths):
        frame=ttk.Frame(parent);frame.pack(fill="both",expand=True)
        t=ttk.Treeview(frame,columns=[str(i) for i in range(len(headers))],show="headings")
        for i,(h,w) in enumerate(zip(headers,widths)):
            t.heading(str(i),text=h);t.column(str(i),width=w,stretch=False)
        vs=ttk.Scrollbar(frame,command=t.yview);hs=ttk.Scrollbar(frame,orient="horizontal",command=t.xview)
        t.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);vs.pack(side="right",fill="y");hs.pack(side="bottom",fill="x");t.pack(fill="both",expand=True);return t

    def fill(self,t,rows):
        t.delete(*t.get_children())
        for row in rows:t.insert("","end",values=row)

    def cards_update(self,s):
        self.cards["cpu"][0].set(f'{s["cpu_percent"]:.0f}%');self.cards["cpu"][1].set(f'{s["logical_cores"]} mantıksal çekirdek')
        self.cards["ram"][0].set(f'{s["ram_percent"]:.0f}%');self.cards["ram"][1].set(core.human(s["ram_available"])+" kullanılabilir")
        d=next((d for d in self.volumes if d["mount"]==str(Path.home().anchor)),self.volumes[0] if self.volumes else None)
        self.cards["disk"][0].set(f'{d["percent"]:.0f}%' if d and d["percent"] is not None else "—");self.cards["disk"][1].set(core.human(d["free"])+" boş" if d else "Disk yok")
        sec=s["uptime_seconds"];self.cards["uptime"][0].set(f"{sec//86400}g {(sec%86400)//3600}s");self.cards["uptime"][1].set(f"{(sec%3600)//60} dakika")

    def refresh_full(self):
        if self.busy:return
        self.busy=True;self.status.set("Sistem bilgileri okunuyor…")
        def work():
            try:self.queue.put(("system",(core.snapshot(),core.disks(),core.processes(),core.network())))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()

    def show_system(self):
        s=self.info;self.cards_update(s)
        rows=[("İşletim sistemi",s["system"]+" "+s["release"]),("Mimari",s["architecture"]),("İşlemci",s["processor"]),("Fiziksel çekirdek",s["physical_cores"] or "—"),("Mantıksal çekirdek",s["logical_cores"] or "—"),("Frekans (MHz)",s["frequency_mhz"] or "—"),("Toplam RAM",core.human(s["ram_total"])),("Kullanılabilir RAM",core.human(s["ram_available"])),("Swap",core.human(s["swap_used"])+" / "+core.human(s["swap_total"])),("Batarya",str(s["battery_percent"])+"%" if s["battery_percent"] is not None else "Veri yok")]
        rows.extend((t["sensor"]+" "+t["label"],f'{t["current"]:.1f} °C') for t in s["temperatures"])
        rows.extend(("Bakım notu / "+k,v) for k,v in core.maintenance_notes(s,self.volumes));self.fill(self.sys,rows)
        self.fill(self.disk,[(d["device"],d["mount"],d["filesystem"],core.human(d["total"]),core.human(d["used"]),core.human(d["free"]),f'{d["percent"]:.1f}%' if d["percent"] is not None else "—") for d in self.volumes])
        self.fill(self.net,[(n["name"],"Aktif" if n["up"] else "Kapalı" if n["up"] is False else "—",n["speed_mbps"] or "—",n["mtu"] or "—",core.human(n["sent"]),core.human(n["received"])) for n in self.interfaces]);self.show_processes()

    def show_processes(self):
        q=self.query.get().casefold().strip()
        self.fill(self.proc,[(p["pid"],p["name"],core.human(p["rss"]),p["status"] or "—",p["threads"] or "—") for p in self.procs if q in (str(p["pid"])+" "+p["name"]).casefold()])

    def tick(self):
        if not self.busy:
            try:
                s=core.snapshot();self.cards_update(s)
            except Exception:pass
        self.after(2000,self.tick)

    def choose_folder(self):
        if not self.busy:
            p=filedialog.askdirectory()
            if p:self.scan_folder(Path(p))

    def scan_folder(self,path):
        if self.busy:return
        self.busy=True;self.cancel.clear();self.scanbtn.configure(state="disabled");self.tmpbtn.configure(state="disabled");self.stop.configure(state="normal")
        self.status.set("Klasör analiz ediliyor…")
        def work():
            try:self.queue.put(("scan",core.scan_folder(path,self.cancel.is_set,lambda n:self.queue.put(("progress",n)))))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()

    def invalidate_clean(self):
        self.cleanplan=None
        if hasattr(self,"clean_apply"):
            self.clean_apply.configure(state="disabled")
            self.clean_label.set("Kapsam değişti. Yeniden tarayın.")
            self.fill(self.clean_summary,[]);self.fill(self.clean_files,[])
    def change_clean_mode(self,*_):
        mode=cleaner.FULL if self.cleanmode.get()=="Tam" else cleaner.QUICK
        for k,v in self.cleanvars.items():v.set(k in mode)
        self.invalidate_clean()
    def clean_selection(self):
        return tuple(k for k,v in self.cleanvars.items() if v.get())
    def start_clean_scan(self):
        if self.busy:return
        cats=self.clean_selection()
        if not cats:messagebox.showwarning("ErvaPC","En az bir kategori seçin.");return
        self.invalidate_clean();self.scan_categories=cats;self.busy=True;self.cancel.clear()
        self.clean_scan.configure(state="disabled");self.clean_stop.configure(state="normal")
        self.status.set("Temizlenebilir dosyalar taranıyor…")
        def work():
            try:self.queue.put(("clean_plan",cleaner.scan(cats,self.cancel.is_set,lambda n:self.queue.put(("progress",n)))))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()
    def show_clean_plan(self,plan):
        if self.clean_selection()!=self.scan_categories:
            self.invalidate_clean();self.status.set("Kapsam değişti; yeniden tarayın.");return
        self.cleanplan=plan
        totals=cleaner.totals(plan)
        self.fill(self.clean_summary,[(cleaner.CATEGORIES[k],n,core.human(b)) for k,(n,b) in totals.items()])
        self.fill(self.clean_files,[(cleaner.CATEGORIES[c.category],str(c.path),core.human(c.size)) for c in plan.files[:1000]])
        total=sum(c.size for c in plan.files)
        notes=(" • Kısmi tarama" if plan.partial else "")+(" • Açık uygulama nedeniyle atlanan: "+", ".join(cleaner.CATEGORIES[k] for k in plan.busy_categories) if plan.busy_categories else "")
        self.clean_label.set(f"{len(plan.files):,} aday • {core.human(total)} mantıksal boyut • {plan.skipped:,} atlandı"+notes)
        self.clean_apply.configure(state="normal" if plan.files else "disabled")
        self.status.set("Tarama tamamlandı. Henüz hiçbir dosya silinmedi.")
    def start_clean(self):
        if self.busy or not self.cleanplan:return
        cats=self.clean_selection();plan=self.cleanplan
        files=[x for x in plan.files if x.category in cats]
        if not files:return
        if not messagebox.askyesno("Kalıcı temizleme",f"{len(files):,} eski dosya, tahmini {core.human(sum(x.size for x in files))} silinecek.\n\nBu işlem geri alınamaz. Önce açık tarayıcıları ve diğer uygulamaları kapatın. Dosya listesi önizlemesi ilk 1000 aday ile sınırlıdır. Devam edilsin mi?",icon="warning",default="no"):return
        self.busy=True;self.cancel.clear();self.cleanplan=None
        self.clean_apply.configure(state="disabled");self.clean_scan.configure(state="disabled");self.clean_stop.configure(state="normal")
        self.status.set("Seçilen eski dosyalar temizleniyor…")
        def work():
            try:self.queue.put(("clean_result",cleaner.clean(plan,cats,self.cancel.is_set,lambda n:self.queue.put(("progress",n)))))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value=self.queue.get_nowait()
                if kind=="progress":self.status.set(f"{value:,} dosya incelendi…");continue
                self.busy=False;self.scanbtn.configure(state="normal");self.tmpbtn.configure(state="normal");self.stop.configure(state="disabled")
                self.clean_scan.configure(state="normal");self.clean_stop.configure(state="disabled")
                if kind=="clean_plan":self.show_clean_plan(value)
                elif kind=="clean_result":
                    self.fill(self.clean_summary,[]);self.fill(self.clean_files,[("Atlandı",p,reason) for p,reason in value["errors"]]);self.clean_label.set(f'{value["removed"]:,} dosya silindi • {core.human(value["bytes"])} mantıksal boyut • {value["skipped"]} atlandı'+(" • İptal edildi" if value["cancelled"] else ""));self.status.set("Temizlik tamamlandı. Diskleri yenileyerek boş alanı kontrol edin.")
                elif kind=="system":
                    self.info,self.volumes,self.procs,self.interfaces=value;self.show_system();self.status.set("Sistem bilgileri hazır.")
                elif kind=="scan":
                    self.scan=value
                    self.fill(self.groups,[(g["name"],core.human(g["bytes"]),g["files"]) for g in value["groups"]])
                    self.fill(self.big,[(f["path"],core.human(f["bytes"])) for f in value["largest"]])
                    self.scanlabel.set(f'{core.human(value["bytes"])} • {value["files"]:,} dosya • {value["skipped"]} atlandı'+(" • Kısmi sonuç" if value["partial"] else ""))
                    self.status.set("Analiz hazır. Hiçbir dosya değiştirilmedi.")
                else:messagebox.showerror("ErvaPC",value);self.status.set("İşlem tamamlanamadı.")
        except Empty:pass
        self.after(80,self.poll)

    def save_report(self):
        if self.busy or self.info is None:return
        if not messagebox.askyesno("Tanılama raporu","Rapor işlem adlarını, disk yollarını ve varsa seçili klasörün dosya yollarını içerebilir. Yerel JSON olarak kaydedilsin mi?"):return
        p=filedialog.asksaveasfilename(defaultextension=".json",initialfile="ErvaPC-rapor.json",filetypes=[("JSON","*.json")])
        if p:
            try:core.report(p,self.info,self.volumes,self.procs,self.interfaces,self.scan);self.status.set("Rapor kaydedildi: "+Path(p).name)
            except Exception as e:messagebox.showerror("ErvaPC",str(e))

    def close(self):
        if self.busy:
            self.cancel.set();messagebox.showinfo("ErvaPC","İşlem bitince kapatabilirsiniz.");return
        self.destroy()

def smoke(screenshot=None):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);(root/"demo.txt").write_text("demo")
        a=App();a.geometry("1240x780+0+0");a.info=core.snapshot();a.volumes=core.disks();a.procs=core.processes();a.interfaces=core.network();a.show_system()
        data=core.scan_folder(root);assert data["files"]==1
        core.report(root/"report.json",a.info,a.volumes,a.procs,a.interfaces,data)
        a.update_idletasks();a.update()
        if screenshot:
            from PIL import ImageGrab
            p=Path(screenshot);p.parent.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab(bbox=(a.winfo_rootx(),a.winfo_rooty(),a.winfo_rootx()+a.winfo_width(),a.winfo_rooty()+a.winfo_height())).save(p)
        a.destroy()
if __name__=="__main__":
    if "--smoke" in sys.argv:smoke(sys.argv[sys.argv.index("--screenshot")+1] if "--screenshot" in sys.argv else None)
    else:run_app(App,"ErvaPC",core.VERSION)
