"""ErvaExcel — ERVA Tools offline desktop spreadsheet studio."""
from pathlib import Path
import sys as _erva_sys
_erva_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
from erva_update import attach_footer, run_app
from queue import Queue, Empty
import sys
import threading
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import excel_core as core

VERSION="1.0.3"
OPS={
"Birleştir":"Eklenen dosyaların seçilen sayfalarını sütun adına göre tek sayfada birleştirir.",
"Karşılaştır":"İlk iki dosyayı ortak anahtar sütunlara göre karşılaştırır; farkları ve mükerrer anahtarları raporlar.",
"Mükerrerleri bul":"Seçili sütunlara göre tekrarlanan tüm satırları listeler.",
"Mükerrerleri kaldır":"Seçili sütunlara göre ilk kaydı korur.",
"Boş satırları sil":"Tamamen boş olan satırları kaldırır.",
"Boşlukları temizle":"Metinlerin başındaki ve sonundaki boşlukları siler.",
"Boş hücreleri doldur":"Boş hücrelere girilen değeri yazar.",
"Bul ve değiştir":"Tüm metin hücrelerinde belirtilen ifadeyi değiştirir.",
"Büyük harf":"Metinleri büyük harfe dönüştürür.",
"Küçük harf":"Metinleri küçük harfe dönüştürür.",
"Sütunları seç":"İşaretli sütunları liste sırasıyla yeni tabloya aktarır.",
"Filtrele":"Seçili sütunda belirtilen metni içeren satırları alır.",
"Artan sırala":"Seçili sütuna göre artan sıralar.",
"Azalan sırala":"Seçili sütuna göre azalan sıralar.",
"Grupla ve say":"Seçili sütundaki benzersiz değerleri ve tekrar sayısını verir.",
"Sayfalara ayır":"Seçili sütunun her değeri için ayrı çıktı sayfası üretir.",
"XLSX olarak kaydet":"Seçili sayfayı yeni, biçimlendirilmiş XLSX dosyasına dönüştürür.",
"CSV olarak kaydet":"Seçili sayfayı UTF-8 BOM ve noktalı virgül ile CSV olarak kaydeder."
}
class App(tk.Tk):
    def safe_close(self):
        if self.busy:
            messagebox.showwarning("ErvaExcel","İşlem bitmeden kapatmayın.");return
        self.destroy()
    def __init__(self):
        super().__init__(); attach_footer(self,VERSION); self.protocol('WM_DELETE_WINDOW',self.safe_close)
        self.title("ErvaExcel | ERVA Tools");self.geometry("1260x800");self.minsize(960,620)
        self.configure(bg="#edf5f5");self.paths=[];self.sheet_choices={};self.table=None;self.results=None;self.busy=False;self.q=Queue()
        self.op=tk.StringVar(value="Birleştir");self.sheet=tk.StringVar();self.status=tk.StringVar(value="Dosya ekleyerek başlayın.")
        self.search=tk.StringVar();self.replace=tk.StringVar();self.desc=tk.StringVar(value=OPS[self.op.get()])
        style=ttk.Style(self);style.theme_use("clam")
        style.configure(".",font=("Arial",10),background="#edf5f5",foreground="#20383e")
        style.configure("TFrame",background="#edf5f5")
        style.configure("Card.TFrame",background="white")
        style.configure("TButton",padding=(10,7))
        style.configure("Accent.TButton",background="#087e83",foreground="white")
        style.map("Accent.TButton",background=[("active","#05686c"),("disabled","#94b9ba")])
        style.configure("Treeview",background="white",fieldbackground="white",rowheight=26)
        style.configure("Treeview.Heading",background="#dceeed",foreground="#17464a",font=("Arial",10,"bold"))
        style.map("Treeview",background=[("selected","#caeeea")],foreground=[("selected","#17464a")])
        top=tk.Frame(self,bg="#087e83",height=72);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="ERVA",font=("Arial",24,"bold"),fg="white",bg="#087e83").pack(side="left",padx=(22,8))
        tk.Label(top,text="Excel",font=("Arial",24),fg="#c6f5ee",bg="#087e83").pack(side="left")
        tk.Label(top,text="ÇEVRİMDIŞI  /  v"+VERSION,fg="white",bg="#087e83",font=("Arial",10,"bold")).pack(side="right",padx=22)
        body=ttk.Panedwindow(self,orient="horizontal");body.pack(fill="both",expand=True,padx=14,pady=14)
        left=ttk.Frame(body,padding=12,style="Card.TFrame");right=ttk.Frame(body,padding=12,style="Card.TFrame");body.add(left,weight=0);body.add(right,weight=1)
        def label(parent,text):return tk.Label(parent,text=text,bg="white",fg="#17464a",font=("Arial",11,"bold"),anchor="w")
        label(left,"DOSYALAR").pack(fill="x")
        buttons=ttk.Frame(left,style="Card.TFrame");buttons.pack(fill="x",pady=6)
        self.add_button=ttk.Button(buttons,text="+ Dosya ekle",command=self.add_files);self.add_button.pack(side="left",fill="x",expand=True)
        ttk.Button(buttons,text="Sil",command=self.remove).pack(side="left",padx=(4,0))
        self.files=tk.Listbox(left,width=32,height=5,exportselection=False,selectbackground="#bfe9e3",selectforeground="#17464a",relief="flat",highlightthickness=1,highlightbackground="#d6e5e5");self.files.pack(fill="x");self.files.bind("<<ListboxSelect>>",self.choose_file)
        self.sheets=ttk.Combobox(left,textvariable=self.sheet,state="readonly",width=29);self.sheets.pack(fill="x",pady=6);self.sheets.bind("<<ComboboxSelected>>",lambda _:self.load())
        label(left,"İŞLEM").pack(fill="x",pady=(12,4))
        picker=ttk.Combobox(left,textvariable=self.op,values=list(OPS),state="readonly",width=29);picker.pack(fill="x");picker.bind("<<ComboboxSelected>>",self.change_op)
        tk.Label(left,textvariable=self.desc,bg="white",fg="#546a70",wraplength=270,justify="left",anchor="w").pack(fill="x",pady=7)
        label(left,"SÜTUNLAR  (çoklu seçim)").pack(fill="x")
        self.cols=tk.Listbox(left,height=5,selectmode="extended",exportselection=False,relief="flat",highlightthickness=1,highlightbackground="#d6e5e5");self.cols.pack(fill="both",expand=True,pady=5)
        self.field1=label(left,"Değer / aranacak ifade");self.field1.pack(fill="x")
        self.entry1=ttk.Entry(left,textvariable=self.search);self.entry1.pack(fill="x",pady=4)
        self.field2=label(left,"Yeni değer");self.field2.pack(fill="x")
        self.entry2=ttk.Entry(left,textvariable=self.replace);self.entry2.pack(fill="x",pady=4)
        self.run_button=ttk.Button(left,text="İşlemi uygula",style="Accent.TButton",command=self.apply);self.run_button.pack(fill="x",pady=(12,4))
        self.save_button=ttk.Button(left,text="Sonucu kaydet",command=self.save,state="disabled");self.save_button.pack(fill="x")
        heading=ttk.Frame(right,style="Card.TFrame");heading.pack(fill="x")
        self.title_label=label(heading,"VERİ ÖNİZLEME");self.title_label.pack(side="left")
        self.info=tk.Label(heading,text="0 satır",bg="white",fg="#547377");self.info.pack(side="right")
        self.tabs=ttk.Notebook(right);self.tabs.pack(fill="both",expand=True,pady=(10,0))
        self.raw_tree=self.make_tree("Kaynak");self.result_tree=self.make_tree("Sonuç")
        ttk.Label(self,textvariable=self.status,padding=(18,8)).pack(fill="x",side="bottom")
        self.after(80,self.poll);self.change_op()
    def make_tree(self,name):
        frame=ttk.Frame(self.tabs);self.tabs.add(frame,text=name)
        tree=ttk.Treeview(frame,show="headings")
        vs=ttk.Scrollbar(frame,orient="vertical",command=tree.yview);hs=ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        vs.pack(side="right",fill="y");hs.pack(side="bottom",fill="x");tree.pack(fill="both",expand=True);return tree
    def display(self,tree,t):
        tree.delete(*tree.get_children());ids=[str(i) for i in range(len(t.headers))]
        tree.configure(columns=ids)
        for i,h in zip(ids,t.headers):tree.heading(i,text=h);tree.column(i,width=min(260,max(115,len(h)*10)),stretch=False)
        for r in t.rows[:500]:tree.insert("","end",values=["" if v is None else str(v) for v in r])
        self.info.configure(text=f"{len(t.rows):,} satır • {len(t.headers)} sütun • ilk 500 satır")
    def task(self,fn,callback):
        if self.busy:return
        self.busy=True;self.run_button.configure(state="disabled");self.add_button.configure(state="disabled");self.save_button.configure(state="disabled")
        self.files.configure(state="disabled");self.sheets.configure(state="disabled")
        self.status.set("İşleniyor…")
        def work():
            try:self.q.put((callback,fn(),None))
            except Exception as e:self.q.put((callback,None,e))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            cb,r,e=self.q.get_nowait();self.busy=False;self.run_button.configure(state="normal");self.add_button.configure(state="normal")
            self.files.configure(state="normal");self.sheets.configure(state="readonly")
            if self.results:self.save_button.configure(state="normal")
            if e:self.status.set("İşlem başarısız.");messagebox.showerror("ErvaExcel",str(e))
            else:
                try:cb(r)
                except Exception as exc:messagebox.showerror("ErvaExcel",str(exc))
        except Empty:pass
        self.after(80,self.poll)
    def add_files(self):
        if self.busy:return
        p=filedialog.askopenfilenames(filetypes=[("Excel / CSV","*.xlsx *.xlsm *.xls *.csv")])
        for name in p:
            f=Path(name)
            if f not in self.paths:self.paths.append(f);self.files.insert("end",f.name)
        if p:self.files.selection_clear(0,"end");self.files.selection_set(0);self.choose_file()
    def remove(self):
        if self.busy:return
        s=self.files.curselection()
        if not s:return
        self.sheet_choices.pop(self.paths[s[0]],None);del self.paths[s[0]];self.files.delete(s[0]);self.table=None;self.invalidate()
        if self.paths:self.files.selection_set(0);self.choose_file()
        else:self.sheets["values"]=[];self.sheet.set("");self.raw_tree.delete(*self.raw_tree.get_children());self.cols.delete(0,"end")
    def invalidate(self):
        self.table=None;self.results=None;self.save_button.configure(state="disabled");self.result_tree.delete(*self.result_tree.get_children());self.cols.delete(0,"end")
        self.raw_tree.delete(*self.raw_tree.get_children());self.info.configure(text="0 satır")
    def choose_file(self,event=None):
        if self.busy or not self.files.curselection():return
        p=self.paths[self.files.curselection()[0]];self.invalidate()
        def loaded(names):
            self.sheets["values"]=names;self.sheet.set(self.sheet_choices.get(p,names[0]));self.load()
        self.task(lambda:core.sheet_names(p),loaded)
    def load(self):
        if self.busy or not self.files.curselection():return
        p=self.paths[self.files.curselection()[0]];sheet=self.sheet.get();self.sheet_choices[p]=sheet;self.invalidate()
        self.task(lambda:core.read_table(p,sheet),self.loaded)
    def loaded(self,t):
        self.table=t;self.cols.delete(0,"end")
        for h in t.headers:self.cols.insert("end",h)
        self.display(self.raw_tree,t);self.tabs.select(0);self.status.set("Sayfa hazır. Orijinal dosyalar değiştirilmez.")
    def change_op(self,event=None):
        self.desc.set(OPS[self.op.get()])
        op=self.op.get();self.entry1.configure(state="normal" if op in ("Boş hücreleri doldur","Bul ve değiştir","Filtrele") else "disabled")
        self.entry2.configure(state="normal" if op=="Bul ve değiştir" else "disabled")
    def apply(self):
        if self.busy or self.table is None:return
        op=self.op.get();t=self.table;paths=list(self.paths);choices=dict(self.sheet_choices);selected=[t.headers[i] for i in self.cols.curselection()]
        v=self.search.get();r=self.replace.get()
        def work():
            if op=="Birleştir":out=core.merge([core.read_table(p,choices.get(p)) for p in paths])
            elif op=="Karşılaştır":
                if len(paths)!=2:raise ValueError("Tam olarak iki dosya ekleyin. Her dosyada seçilen sayfayı kullanır.")
                out=core.compare(core.read_table(paths[0],choices.get(paths[0])),core.read_table(paths[1],choices.get(paths[1])),selected)
            elif op.startswith("Mükerrerleri"):out=core.duplicates(t,selected,remove=op.endswith("kaldır"))
            elif op=="Boş satırları sil":out=core.clean(t,empty=True)
            elif op=="Boşlukları temizle":out=core.clean(t,trim=True)
            elif op=="Boş hücreleri doldur":out=core.clean(t,fill=v)
            elif op=="Bul ve değiştir":
                if not v:raise ValueError("Aranacak ifade boş olamaz.")
                out=core.clean(t,replace=(v,r))
            elif op in ("Büyük harf","Küçük harf"):out=core.clean(t,case="upper" if op=="Büyük harf" else "lower")
            elif op=="Sütun seç / sırala":
                if not selected:raise ValueError("Sütun seçin.")
                out=core.select(t,selected)
            elif op in ("Filtrele","Artan sırala","Azalan sırala","Grupla ve say","Sayfalara ayır"):
                if len(selected)!=1:raise ValueError("Tek bir sütun seçin.")
                c=selected[0]
                if op=="Sayfalara ayır":return core.split(t,c)
                if op=="Filtrele":out=core.filter_rows(t,c,v)
                elif op=="Grupla ve say":out=core.summarize(t,c)
                else:out=core.sort_rows(t,c,op=="Azalan sırala")
            else:out=t
            return {"Sonuç":out}
        fmt=".csv" if op=="CSV olarak kaydet" else ".xlsx"
        self.task(work,lambda result:self.show_result(result,fmt))
    def show_result(self,result,fmt=".xlsx"):
        if not result:raise ValueError("Sonuç sayfası oluşturulamadı.")
        self.result_format=fmt;self.results=result;self.display(self.result_tree,next(iter(result.values())))
        self.tabs.select(1);self.save_button.configure(state="normal")
        self.status.set(f"Hazır: {len(result)} sayfa, {sum(len(t.rows) for t in result.values())} satır. Sonucu kaydedin.")
    def save(self):
        if self.busy or not self.results:return
        ext=self.result_format; result=self.results
        p=filedialog.asksaveasfilename(defaultextension=ext,filetypes=[("Excel" if ext==".xlsx" else "CSV","*"+ext)])
        if not p:return
        dest=Path(p)
        if dest.suffix.lower()!=ext:messagebox.showerror("ErvaExcel","Doğru dosya uzantısını seçin.");return
        if any(dest.resolve()==x.resolve() for x in self.paths):
            messagebox.showerror("ErvaExcel","Kaynak dosyanın üzerine yazılamaz.");return
        def work():
            # Write atomically to avoid partial output.
            with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=ext,delete=False) as f:tmp=Path(f.name)
            try:
                if ext==".csv":core.write_csv(tmp,next(iter(result.values())))
                else:core.write_xlsx(tmp,result)
                tmp.replace(dest)
            finally:tmp.unlink(missing_ok=True)
            return dest
        self.task(work,lambda path:self.status.set(f"Kaydedildi: {path.name}"))

def smoke():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"demo.xlsx";core.write_xlsx(p,{"Demo":core.Table(["No","Ad","Tutar"],[[1,"Örnek",100],[2,"İkinci",200],[1,"Örnek",100]])})
        t=core.read_table(p);assert len(core.duplicates(t,["No"],True).rows)==2
        app=App();app.geometry("1260x800+0+0");app.loaded(t);app.update()
        for name in OPS:app.op.set(name);app.change_op();app.update()
        app.op.set("Mükerrerleri bul");app.change_op();app.show_result({"Sonuç":core.duplicates(t,["No"])});app.update()
        if "--screenshot" in sys.argv:
            from PIL import ImageGrab
            out=Path(sys.argv[sys.argv.index("--screenshot")+1]);out.parent.mkdir(parents=True,exist_ok=True)
            ImageGrab.grab(bbox=(app.winfo_rootx(),app.winfo_rooty(),app.winfo_rootx()+app.winfo_width(),app.winfo_rooty()+app.winfo_height())).save(out)
        app.destroy()

if __name__=="__main__":
    if "--smoke" in sys.argv:smoke()
    else:run_app(App,"ErvaExcel",VERSION)
