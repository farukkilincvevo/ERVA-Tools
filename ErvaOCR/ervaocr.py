"""ErvaOCR desktop workspace."""
from pathlib import Path
import sys as _erva_sys
_erva_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
from erva_update import attach_footer, run_app
from queue import Queue, Empty
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageGrab, ImageDraw, ImageFont
import ocr_core as core

class App(tk.Tk):
    def __init__(self):
        super().__init__(); attach_footer(self,core.VERSION)
        self.title("ErvaOCR | ERVA Tools");self.geometry("1300x840");self.minsize(1000,650)
        self.configure(bg="#edf5f5");self.temp=tempfile.TemporaryDirectory(prefix="ervaocr-");self.paths=[];self.results={};self.edits={};self.current=None;self.page=0;self.busy=False;self.events=Queue();self.cancel=threading.Event();self.seq=0
        self.status=tk.StringVar(value="Belge veya fotoğraf ekleyin.");self.info=tk.StringVar(value="Henüz OCR sonucu yok.");self.dpi=tk.StringVar(value="300");self.mode=tk.StringVar(value="Otomatik");self.rotation=tk.StringVar(value="0");self.enhance=tk.BooleanVar(value=True);self.binary=tk.BooleanVar();self.deskew=tk.BooleanVar();self.lang={n:tk.BooleanVar(value=n in ("Türkçe","İngilizce")) for n in core.LANGS}
        style=ttk.Style(self);style.theme_use("clam")
        style.configure(".",background="#edf5f5",foreground="#20383e",font=("Arial",10))
        style.configure("Card.TFrame",background="white");style.configure("TButton",padding=(10,7))
        style.configure("Accent.TButton",background="#087e83",foreground="white")
        style.map("Accent.TButton",background=[("active","#05686c"),("disabled","#a0c5c5")])
        style.configure("Treeview",rowheight=27,background="white",fieldbackground="white")
        style.configure("Treeview.Heading",background="#dceeed",foreground="#17464a")
        top=tk.Frame(self,bg="#087e83",height=72);top.pack(fill="x");top.pack_propagate(False)
        tk.Label(top,text="ERVA",font=("Arial",24,"bold"),bg="#087e83",fg="white").pack(side="left",padx=(22,6))
        tk.Label(top,text="OCR",font=("Arial",24),bg="#087e83",fg="#c6f5ee").pack(side="left")
        tk.Label(top,text="BELGE TANIMA  /  ÇEVRİMDIŞI  /  v"+core.VERSION,bg="#087e83",fg="white").pack(side="right",padx=22)
        body=ttk.Panedwindow(self,orient="horizontal");body.pack(fill="both",expand=True,padx=14,pady=14)
        left=ttk.Frame(body,padding=12,style="Card.TFrame");right=ttk.Frame(body,padding=12,style="Card.TFrame")
        body.add(left,weight=0);body.add(right,weight=1)
        def label(parent,text):return tk.Label(parent,text=text,anchor="w",bg="white",fg="#17464a",font=("Arial",11,"bold"))
        label(left,"BELGELER").pack(fill="x")
        self.add=ttk.Button(left,text="+ Dosya ekle",command=self.add_files);self.add.pack(fill="x",pady=(5,3))
        self.paste=ttk.Button(left,text="Panodan görüntü al",command=self.paste_image);self.paste.pack(fill="x",pady=3)
        self.list=tk.Listbox(left,width=32,height=5,exportselection=False,selectbackground="#caeeea",selectforeground="#17464a");self.list.pack(fill="both",expand=True,pady=5);self.list.bind("<<ListboxSelect>>",self.choose)
        ttk.Button(left,text="Seçili belgeyi kaldır",command=self.remove).pack(fill="x")
        label(left,"OCR DİLLERİ").pack(fill="x",pady=(10,3))
        grid=ttk.Frame(left,style="Card.TFrame");grid.pack(fill="x")
        for i,(name,var) in enumerate(self.lang.items()):ttk.Checkbutton(grid,text=name,variable=var).grid(row=i//2,column=i%2,sticky="w")
        label(left,"GÖRÜNTÜ AYARLARI").pack(fill="x",pady=(10,3))
        ttk.Checkbutton(left,text="Kontrast ve keskinlik",variable=self.enhance).pack(anchor="w")
        ttk.Checkbutton(left,text="Siyah-beyaz eşikleme",variable=self.binary).pack(anchor="w")
        ttk.Checkbutton(left,text="Küçük eğiklikleri düzelt",variable=self.deskew).pack(anchor="w")
        settings=ttk.Frame(left);settings.pack(fill="x",pady=5)
        for i,(name,var,values) in enumerate([("PDF DPI",self.dpi,["150","200","300"]),("Döndür",self.rotation,["0","90","180","270"]),("Düzen",self.mode,["Otomatik","Tek blok","Dağınık metin"])]):
            ttk.Label(settings,text=name).grid(row=i,column=0,sticky="w",pady=3)
            ttk.Combobox(settings,textvariable=var,values=values,state="readonly",width=15).grid(row=i,column=1,sticky="ew",pady=3,padx=5)
        self.start=ttk.Button(left,text="Tüm belgeleri oku",style="Accent.TButton",command=self.start_ocr);self.start.pack(fill="x",pady=(9,3))
        self.stop=ttk.Button(left,text="İptal",command=self.cancel.set,state="disabled");self.stop.pack(fill="x",pady=3)
        label(left,"DIŞA AKTAR").pack(fill="x",pady=(9,3))
        self.format=tk.StringVar(value="pdf")
        ttk.Combobox(left,textvariable=self.format,values=["pdf","txt","docx","xlsx"],state="readonly").pack(fill="x")
        self.save=ttk.Button(left,text="Seçili sonucu kaydet",command=self.save_one,state="disabled");self.save.pack(fill="x",pady=3)
        self.batch=ttk.Button(left,text="Tüm sonuçları kaydet",command=self.save_all,state="disabled");self.batch.pack(fill="x",pady=3)
        heading=ttk.Frame(right,style="Card.TFrame");heading.pack(fill="x")
        label(heading,"BELGE ÇALIŞMA ALANI").pack(side="left")
        ttk.Label(heading,textvariable=self.info).pack(side="right")
        self.tabs=ttk.Notebook(right);self.tabs.pack(fill="both",expand=True,pady=(8,0))
        preview=ttk.Frame(self.tabs);self.tabs.add(preview,text="Görüntü")
        self.canvas=tk.Canvas(preview,bg="#dfe8e8",highlightthickness=0);self.canvas.pack(fill="both",expand=True);self.canvas.bind("<Configure>",lambda e:self.draw())
        nav=ttk.Frame(preview);nav.pack(fill="x")
        self.navlabel=tk.StringVar(value="Sayfa —")
        ttk.Button(nav,text="← Önceki",command=lambda:self.move(-1)).pack(side="left")
        ttk.Label(nav,textvariable=self.navlabel).pack(side="left",expand=True)
        ttk.Button(nav,text="Sonraki →",command=lambda:self.move(1)).pack(side="right")
        textframe=ttk.Frame(self.tabs);self.tabs.add(textframe,text="Düzenlenebilir metin")
        scroll=ttk.Scrollbar(textframe);scroll.pack(side="right",fill="y")
        self.text=tk.Text(textframe,wrap="word",font=("Arial",12),padx=12,pady=12,undo=True,yscrollcommand=scroll.set);self.text.pack(fill="both",expand=True);scroll.config(command=self.text.yview)
        table=ttk.Frame(self.tabs);self.tabs.add(table,text="Kelime / güven")
        self.words=ttk.Treeview(table,columns=("page","text","conf","x","y"),show="headings")
        for c,n,w in [("page","Sayfa",65),("text","Metin",260),("conf","Güven %",95),("x","X",80),("y","Y",80)]:self.words.heading(c,text=n);self.words.column(c,width=w)
        vs=ttk.Scrollbar(table,command=self.words.yview);self.words.configure(yscrollcommand=vs.set);vs.pack(side="right",fill="y");self.words.pack(fill="both",expand=True)
        ttk.Label(self,textvariable=self.status,padding=(18,8)).pack(fill="x",side="bottom")
        self.photo=None;self.preview=None;self.protocol("WM_DELETE_WINDOW",self.close);self.after(100,self.poll)
    def append(self,paths):
        for p in map(Path,paths):
            if p.suffix.lower() in core.EXTS and p not in self.paths:self.paths.append(p);self.list.insert("end",p.name)
        if self.paths and not self.list.curselection():self.list.selection_set(0);self.choose()
    def add_files(self):
        if not self.busy:self.append(filedialog.askopenfilenames(filetypes=[("Belgeler","*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp")]))
    def paste_image(self):
        if self.busy:return
        try:
            im=ImageGrab.grabclipboard()
            if isinstance(im,list):self.append(im);return
            if not isinstance(im,Image.Image):raise ValueError("Panoda desteklenen görüntü yok.")
            self.seq+=1;p=Path(self.temp.name)/f"pano-{self.seq}.png";core.limit_image(im).save(p);self.append([p])
        except Exception as e:messagebox.showerror("ErvaOCR",str(e))
    def remember(self):
        if self.current in self.results:self.edits[self.current]=self.text.get("1.0","end-1c")
    def choose(self,event=None):
        if self.busy:return
        self.remember();s=self.list.curselection()
        if not s:return
        self.current=self.paths[s[0]];self.page=0;self.show_current()
    def remove(self):
        if self.busy or not self.list.curselection():return
        i=self.list.curselection()[0];p=self.paths.pop(i);self.list.delete(i);self.results.pop(p,None);self.edits.pop(p,None)
        self.current=None
        if self.paths:self.list.selection_set(min(i,len(self.paths)-1));self.choose()
        else:self.show_current()
    def show_current(self):
        p=self.current;r=self.results.get(p)
        self.text.delete("1.0","end");self.words.delete(*self.words.get_children());self.preview=None
        if r:
            self.text.insert("1.0",self.edits.get(p,r.text))
            remaining=3000
            for n,page in enumerate(r.pages,1):
                for w in page.words[:remaining]:
                    self.words.insert("","end",values=(n,w["text"],f'{w["conf"]:.1f}',w["left"],w["top"]))
                remaining-=min(remaining,len(page.words))
                if not remaining:break
            self.info.set(f"{len(r.pages)} sayfa • ort. güven %{r.confidence:.1f}")
        else:self.info.set("Henüz OCR sonucu yok.")
        self.save.configure(state="normal" if r else "disabled");self.batch.configure(state="normal" if self.results else "disabled");self.load_preview()
    def load_preview(self):
        self.preview=None;r=self.results.get(self.current)
        try:
            if r:
                with Image.open(r.pages[self.page].image) as im:self.preview=im.copy()
                self.navlabel.set(f"Sayfa {self.page+1} / {len(r.pages)}")
            elif self.current:
                gen=core.iter_images(self.current,150)
                try:self.preview=next(gen)[0]
                finally:gen.close()
                self.navlabel.set("İlk sayfa • OCR öncesi")
            else:self.navlabel.set("Sayfa —")
        except Exception as e:self.status.set(str(e))
        self.draw()
    def draw(self):
        self.canvas.delete("all")
        if self.preview:
            im=self.preview.copy();im.thumbnail((max(40,self.canvas.winfo_width()-25),max(40,self.canvas.winfo_height()-25)))
            self.photo=ImageTk.PhotoImage(im);self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo)
        else:self.canvas.create_text(max(150,self.canvas.winfo_width()/2),max(70,self.canvas.winfo_height()/2),text="Belge önizlemesi burada gösterilir",fill="#547377",font=("Arial",13))
    def move(self,n):
        r=self.results.get(self.current)
        if r:self.page=max(0,min(len(r.pages)-1,self.page+n));self.load_preview()
    def start_ocr(self):
        if self.busy or not self.paths:return
        langs="+".join(core.LANGS[n] for n,v in self.lang.items() if v.get())
        if not langs:messagebox.showerror("ErvaOCR","En az bir dil seçin.");return
        opt=core.Options(langs,int(self.dpi.get()),{"Otomatik":3,"Tek blok":6,"Dağınık metin":11}[self.mode.get()],self.enhance.get(),self.binary.get(),self.deskew.get(),int(self.rotation.get()))
        paths=list(self.paths);self.remember();self.busy=True;self.cancel.clear()
        for w in (self.add,self.paste,self.start,self.save,self.batch):w.configure(state="disabled")
        self.stop.configure(state="normal");self.list.configure(state="disabled")
        self.seq+=1;root=Path(self.temp.name)/f"run-{self.seq}"
        def work():
            errors=[]
            for n,p in enumerate(paths):
                if self.cancel.is_set():break
                try:r=core.recognize(p,opt,root/str(n),lambda m:self.events.put(("progress",m)),self.cancel.is_set);self.events.put(("result",(p,r)))
                except InterruptedError:break
                except Exception as e:errors.append(f"{p.name}: {e}")
            self.events.put(("done",errors))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,v=self.events.get_nowait()
                if kind=="progress":self.status.set(v)
                elif kind=="result":p,r=v;self.results[p]=r;self.edits.pop(p,None)
                else:
                    self.busy=False;self.page=0
                    for w in (self.add,self.paste,self.start):w.configure(state="normal")
                    self.stop.configure(state="disabled");self.list.configure(state="normal");self.show_current()
                    self.status.set(f"{len(self.results)} belge hazır • {len(v)} hata"+(" • İptal edildi" if self.cancel.is_set() else ""))
                    if v:messagebox.showerror("OCR sonucu","\n".join(v[:10]))
        except Empty:pass
        self.after(100,self.poll)
    def save_one(self):
        if self.busy or self.current not in self.results:return
        self.remember();kind=self.format.get();r=self.results[self.current]
        p=filedialog.asksaveasfilename(defaultextension="."+kind,initialfile=r.source.stem+"."+kind,filetypes=[(kind.upper(),"*."+kind)])
        if p:
            try:
                if Path(p).suffix.lower()!="."+kind:raise ValueError("Çıktı uzantısı seçilen biçimle eşleşmiyor.")
                if any(Path(p).resolve()==x.resolve() for x in self.paths):raise ValueError("Kaynak dosya üzerine yazılamaz.")
                core.save_result(r,p,kind,self.edits.get(self.current));self.status.set("Kaydedildi: "+Path(p).name)
            except Exception as e:messagebox.showerror("ErvaOCR",str(e))
    def save_all(self):
        if self.busy or not self.results:return
        self.remember();folder=filedialog.askdirectory();kind=self.format.get()
        if not folder:return
        count=0;errors=[]
        for p,r in self.results.items():
            try:core.save_result(r,core.unique_path(folder,p.name,kind),kind,self.edits.get(p));count+=1
            except Exception as e:errors.append(f"{p.name}: {e}")
        self.status.set(f"{count} dosya kaydedildi • {len(errors)} hata")
        if errors:messagebox.showerror("ErvaOCR","\n".join(errors[:10]))
    def close(self):
        if self.busy:self.cancel.set();self.status.set("Sayfa işlemi tamamlanınca kapatın.");return
        self.temp.cleanup();self.destroy()

def demo_image(path):
    im=Image.new("RGB",(1200,550),"white");d=ImageDraw.Draw(im)
    candidates=["DejaVuSans.ttf","Arial.ttf","arial.ttf","/System/Library/Fonts/Supplemental/Arial.ttf",r"C:\Windows\Fonts\arial.ttf"]
    for f in candidates:
        try:font=ImageFont.truetype(f,50);break
        except OSError:pass
    else:font=ImageFont.load_default(size=50)
    for y,line in [(60,"ERVA OCR DOCUMENT"),(155,"HELLO WORLD 12345"),(250,"Example   Quantity   Total"),(345,"Paper        5              100")]:d.text((50,y),line,font=font,fill="black")
    im.save(path)

def smoke(screenshot=None,gui=False):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"demo.png";demo_image(p)
        r=core.recognize(p,core.Options(languages="eng",psm=6),Path(d)/"ocr")
        assert "HELLO WORLD" in r.text.upper(),r.text
        for kind in ("txt","docx","xlsx","pdf"):
            f=Path(d)/("result."+kind);core.save_result(r,f,kind);assert f.stat().st_size>0
        if gui:
            a=App();a.geometry("1300x840+0+0");a.append([p]);a.results[p]=r;a.show_current();a.tabs.select(0);a.update()
            if screenshot:ImageGrab.grab(bbox=(a.winfo_rootx(),a.winfo_rooty(),a.winfo_rootx()+a.winfo_width(),a.winfo_rooty()+a.winfo_height())).save(screenshot)
            a.destroy();a.temp.cleanup()

if __name__=="__main__":
    if "--smoke" in sys.argv:
        shot=sys.argv[sys.argv.index("--screenshot")+1] if "--screenshot" in sys.argv else None
        smoke(shot,"--gui" in sys.argv)
    else:run_app(App,"ErvaOCR",core.VERSION)
