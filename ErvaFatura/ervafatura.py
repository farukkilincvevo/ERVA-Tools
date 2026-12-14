"""ERVA Software Tools - Faruk KILINÇ."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer, run_app
from queue import Queue, Empty
import threading
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import fatura_core as core

def fmt(v):
    if v is None:return "—"
    return f"{v:,.2f}".replace(",","_").replace(".",",").replace("_",".")

class App(tk.Tk):
    def __init__(self):
        super().__init__();attach_footer(self,core.VERSION)
        self.title("ErvaFatura | ERVA Software Tools");self.geometry("1380x850");self.minsize(1030,660);self.configure(bg="#edf5f5")
        self.data=[];self.filtered=[];self.errors=[];self.paths=set();self.busy=False;self.queue=Queue();self.cancel=threading.Event()
        self.own=tk.StringVar();self.direction=tk.StringVar(value="Tümü");self.start=tk.StringVar();self.end=tk.StringVar();self.query=tk.StringVar();self.status=tk.StringVar(value="XML veya ZIP e-Fatura dosyalarını ekleyin.")
        style=ttk.Style(self);style.theme_use("clam");style.configure(".",font=("Arial",10),background="#edf5f5",foreground="#20383e");style.configure("Card.TFrame",background="white");style.configure("TButton",padding=(10,7));style.configure("Accent.TButton",background="#087e83",foreground="white");style.map("Accent.TButton",background=[("active","#05686c"),("disabled","#9bbfc0")]);style.configure("Treeview",rowheight=27,background="white",fieldbackground="white");style.configure("Treeview.Heading",background="#dceeed",foreground="#17464a",font=("Arial",10,"bold"))
        top=tk.Frame(self,bg="#087e83",height=70);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="ERVA",font=("Arial",24,"bold"),bg="#087e83",fg="white").pack(side="left",padx=(22,6))
        tk.Label(top,text="Fatura",font=("Arial",24),bg="#087e83",fg="#c6f5ee").pack(side="left")
        tk.Label(top,text="UBL FATURA ANALİZİ  /  v"+core.VERSION,bg="#087e83",fg="white").pack(side="right",padx=22)
        ttk.Label(self,textvariable=self.status,padding=(12,6)).pack(side="bottom",fill="x")
        body=ttk.Panedwindow(self,orient="horizontal");body.pack(fill="both",expand=True,padx=14,pady=12)
        left=ttk.Frame(body,padding=12,style="Card.TFrame");right=ttk.Frame(body,padding=12,style="Card.TFrame");body.add(left,weight=0);body.add(right,weight=1)
        def label(parent,t):return tk.Label(parent,text=t,bg="white",fg="#17464a",anchor="w",font=("Arial",11,"bold"))
        label(left,"BELGE AKTARIMI").pack(fill="x")
        self.add=ttk.Button(left,text="+ XML / ZIP ekle",style="Accent.TButton",command=self.add_files);self.add.pack(fill="x",pady=(8,4))
        self.folder=ttk.Button(left,text="Klasörden ekle",command=self.add_folder);self.folder.pack(fill="x",pady=4)
        self.stop=ttk.Button(left,text="İptal",command=self.cancel.set,state="disabled");self.stop.pack(fill="x",pady=4)
        ttk.Button(left,text="Çalışma alanını temizle",command=self.clear).pack(fill="x",pady=4)
        label(left,"FİLTRELER").pack(fill="x",pady=(16,4))
        for title,var in [("Kendi VKN/TCKN (alış/satış)",self.own),("Başlangıç (YYYY-AA-GG)",self.start),("Bitiş (YYYY-AA-GG)",self.end),("Fatura / firma / ETTN ara",self.query)]:
            ttk.Label(left,text=title).pack(anchor="w",pady=(5,2));ttk.Entry(left,textvariable=var,width=29).pack(fill="x")
        ttk.Label(left,text="Belge yönü").pack(anchor="w",pady=(5,2));ttk.Combobox(left,textvariable=self.direction,values=["Tümü","Alış","Satış","Diğer","Aynı taraf","Belirtilmedi"],state="readonly").pack(fill="x")
        ttk.Button(left,text="Filtreyi uygula",command=self.refresh).pack(fill="x",pady=(10,4))
        self.export=ttk.Button(left,text="Excel raporu oluştur",style="Accent.TButton",command=self.save,state="disabled");self.export.pack(fill="x",pady=(14,4))
        tk.Label(left,text="Faturalar, kalemler, vergiler, aylık özet ve kontrol notları. Orijinal XML değiştirilmez.",wraplength=235,justify="left",bg="white",fg="#547377").pack(fill="x",pady=8)
        self.metrics=tk.StringVar(value="0 belge • 0 kalem")
        label(right,"FATURA ÇALIŞMA ALANI").pack(fill="x");ttk.Label(right,textvariable=self.metrics,padding=(0,8)).pack(fill="x")
        self.tabs=ttk.Notebook(right);self.tabs.pack(fill="both",expand=True)
        self.invoices=self.tree("Faturalar",["Fatura no","Tarih","Yön","Satıcı","Alıcı","PB","Matrah","Vergi","Ödenecek","Kontrol"],[145,100,85,175,175,60,100,100,105,170]);self.invoices.bind("<<TreeviewSelect>>",self.details)
        self.lines=self.tree("Seçili fatura kalemleri",["No","Ürün/hizmet","Kod","Miktar","Birim","Fiyat","Net","İskonto"],[60,250,110,90,70,100,100,100])
        self.tax=self.tree("Seçili fatura vergileri",["Seviye","Kalem","Tür","Kod","Ad","Oran","Matrah","Tutar","PB"],[95,65,90,75,150,75,100,100,60])
        self.month=self.tree("Aylık özet",["Yön","PB","Ay","Fatura türü","Adet","Vergi hariç","Vergi","Ödenecek","Eksik tutar"],[95,70,95,130,75,125,125,125,100])
        self.issues=self.tree("Aktarım / kontrol",["Kaynak","Sorun"],[330,650])
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(100,self.poll)
    def tree(self,title,cols,widths):
        frame=ttk.Frame(self.tabs);self.tabs.add(frame,text=title)
        t=ttk.Treeview(frame,columns=[str(i) for i in range(len(cols))],show="headings")
        for n,(name,w) in enumerate(zip(cols,widths)):t.heading(str(n),text=name);t.column(str(n),width=w,stretch=False)
        y=ttk.Scrollbar(frame,command=t.yview);x=ttk.Scrollbar(frame,orient="horizontal",command=t.xview);t.configure(yscrollcommand=y.set,xscrollcommand=x.set);y.pack(side="right",fill="y");x.pack(side="bottom",fill="x");t.pack(fill="both",expand=True);return t
    def add_files(self):
        if not self.busy:self.import_paths(filedialog.askopenfilenames(filetypes=[("UBL XML / ZIP","*.xml *.zip")]))
    def add_folder(self):
        if self.busy:return
        p=filedialog.askdirectory()
        if p:self.import_paths(sorted(x for x in Path(p).iterdir() if x.is_file() and x.suffix.lower() in (".xml",".zip")))
    def import_paths(self,paths):
        paths=list(map(Path,paths))
        if not paths or self.busy:return
        existing=list(self.data);self.busy=True;self.cancel.clear();self.set_busy(True)
        def work():
            try:self.queue.put(("loaded",core.load(paths,existing,self.cancel.is_set,lambda n:self.queue.put(("status","Okunuyor: "+n)))))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()
    def set_busy(self,b):
        for w in (self.add,self.folder):w.configure(state="disabled" if b else "normal")
        self.stop.configure(state="normal" if b else "disabled");self.export.configure(state="disabled" if b or not self.filtered else "normal")
    def refresh(self):
        try:
            own=self.own.get().strip()
            if own and (not own.isascii() or not own.isdigit() or len(own) not in (10,11)):raise ValueError("VKN 10, TCKN 11 rakam olmalıdır.")
            self.filtered=core.filter_invoices(self.data,own,"" if self.direction.get()=="Tümü" else self.direction.get(),self.start.get().strip(),self.end.get().strip(),self.query.get())
        except ValueError as e:messagebox.showerror("Filtre",str(e));return
        for t in (self.invoices,self.lines,self.tax,self.month,self.issues):t.delete(*t.get_children())
        for k,i in enumerate(self.filtered):self.invoices.insert("","end",iid=str(k),values=(i.number,i.day,i.direction(own),i.seller,i.buyer,i.currency,fmt(i.exclusive),fmt(i.tax_total),fmt(i.payable),"; ".join(i.warnings) or "—"))
        for row in core.summary(self.filtered,own):self.month.insert("","end",values=tuple(row[:5])+tuple(fmt(v) for v in row[5:8])+(row[8],))
        for i in self.filtered:
            for w in i.warnings:self.issues.insert("","end",values=(i.source,w))
        for source,reason in self.errors:self.issues.insert("","end",values=(source,reason))
        self.metrics.set(f"{len(self.filtered)} / {len(self.data)} belge  •  {sum(len(i.lines) for i in self.filtered):,} kalem  •  {len(self.errors)} aktarım sorunu  •  para birimleri ayrı")
        self.export.configure(state="disabled" if self.busy or not self.filtered else "normal")
        if self.filtered:self.invoices.selection_set("0");self.details()
    def details(self,event=None):
        sel=self.invoices.selection()
        if not sel:return
        i=self.filtered[int(sel[0])]
        for t in (self.lines,self.tax):t.delete(*t.get_children())
        for l in i.lines:self.lines.insert("","end",values=(l.no,l.name,l.code,str(l.qty) if l.qty is not None else "—",l.unit,fmt(l.price),fmt(l.net),fmt(l.allowance)))
        for level,num,taxes in [("Belge","",i.taxes)]+[("Kalem",l.no,l.taxes) for l in i.lines]:
            for t in taxes:self.tax.insert("","end",values=(level,num,t.scope,t.code,t.name,str(t.rate) if t.rate is not None else "—",fmt(t.base),fmt(t.value),t.currency))
    def save(self):
        if self.busy or not self.filtered:return
        p=filedialog.asksaveasfilename(defaultextension=".xlsx",initialfile="ErvaFatura-rapor.xlsx",filetypes=[("Excel","*.xlsx")])
        if not p:return
        invoices=list(self.filtered);own=self.own.get().strip();errors=list(self.errors)
        self.busy=True;self.set_busy(True);self.stop.configure(state="disabled");self.status.set("Excel raporu hazırlanıyor…")
        def work():
            try:core.write_report(p,invoices,own,errors);self.queue.put(("saved",p))
            except Exception as e:self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                typ,v=self.queue.get_nowait()
                if typ=="status":self.status.set(v);continue
                self.busy=False;self.set_busy(False)
                if typ=="loaded":
                    out,errors=v;self.data.extend(out);self.errors.extend(errors);self.refresh();self.status.set(f"{len(out)} yeni belge • {len(errors)} sorun"+(" • İptal" if self.cancel.is_set() else ""))
                elif typ=="saved":self.status.set("Rapor kaydedildi: "+Path(v).name)
                else:messagebox.showerror("ErvaFatura",v);self.status.set("İşlem başarısız.")
        except Empty:pass
        self.after(100,self.poll)
    def clear(self):
        if self.busy:return
        if self.data and not messagebox.askyesno("Temizle","Aktarılan çalışma alanı temizlensin mi?"):return
        self.data=[];self.errors=[];self.refresh()
    def close(self):
        if self.busy:messagebox.showwarning("ErvaFatura","İşlem bitmeden kapatmayın.");return
        self.destroy()

def smoke(screenshot=None):
    from test_fatura import sample
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"sample.xml";p.write_bytes(sample());items,errors=core.load([p]);assert len(items)==1 and not errors
        core.write_report(Path(d)/"report.xlsx",items,"1234567890")
        a=App();a.geometry("1380x850+0+0");a.data=items;a.own.set("1234567890");a.refresh();a.update()
        if screenshot:
            from PIL import ImageGrab
            out=Path(screenshot);out.parent.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab(bbox=(a.winfo_rootx(),a.winfo_rooty(),a.winfo_rootx()+a.winfo_width(),a.winfo_rooty()+a.winfo_height())).save(out)
        assert len(a.invoices.get_children())==1;a.destroy()

if __name__=="__main__":
    if "--smoke" in sys.argv:smoke(sys.argv[sys.argv.index("--screenshot")+1] if "--screenshot" in sys.argv else None)
    else:run_app(App,"ErvaFatura",core.VERSION)
