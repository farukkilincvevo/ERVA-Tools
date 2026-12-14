"""ErvaPDF desktop interface."""
import sys, threading
from pathlib import Path
import sys as _erva_sys
_erva_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
from erva_update import attach_footer, run_app
from queue import Queue, Empty
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageOps
import pypdfium2 as pdfium
import pdf_core as core

BG="#F0F6F7"; WHITE="#FFFFFF"; INK="#17333D"; MUTED="#617882"; TEAL="#007F82"; LINE="#DCE8E9"; SOFT="#E3F5F2"
OPS={
 "merge":("PDF birleştir","Birden fazla PDF'yi listedeki sırayla birleştirin.","PDF dosyaları"),
 "split":("PDF böl","Seçilen her sayfayı ayrı bir PDF olarak kaydedin.","PDF"),
 "select":("Sayfa seç / sırala","İstediğiniz sayfaları belirlediğiniz sırada yeni PDF'ye alın.","PDF"),
 "remove":("Sayfa sil","Belirtilen sayfaları kaldırıp kalanları kaydedin.","PDF"),
 "rotate":("Sayfa döndür","Seçilen sayfaları 90°, 180° veya 270° döndürün.","PDF"),
 "compress":("PDF sıkıştır","Metin ve görüntü kalitesini düşürmeden dosya akışlarını optimize edin.","PDF"),
 "encrypt":("PDF şifrele","Belgeyi AES-256 şifreleme ile koruyun.","PDF"),
 "decrypt":("Şifre kaldır","Mevcut şifreyi bildiğiniz PDF'nin şifresiz kopyasını oluşturun.","PDF"),
 "watermark":("Filigran ekle","Her sayfaya yarı saydam bir metin ekleyin.","PDF"),
 "number":("Sayfa numarası","Her sayfanın altına sayfa numarası ekleyin.","PDF"),
 "images":("Görseller → PDF","PNG, JPG, BMP, TIFF veya WebP dosyalarını PDF'ye dönüştürün.","Görseller"),
 "export":("PDF → Görseller","Seçili sayfaları PNG veya JPG olarak dışa aktarın.","PDF"),
 "text":("Metin çıkar","PDF'nin mevcut metin katmanını UTF-8 TXT olarak kaydedin.","PDF"),
 "metadata":("Üst verileri temizle","Belge düzeyindeki PDF bilgi ve XMP alanlarını kaldırın.","PDF")
}
GROUPS=[("SAYFALAR",["merge","split","select","remove","rotate"]),("PDF ARAÇLARI",["compress","encrypt","decrypt","watermark","number","metadata"]),("DÖNÜŞTÜR",["images","export","text"])]
RANGED={"split","select","remove","rotate","export","text"}

def label(parent,text,fg=INK,bg=WHITE,size=10,bold=False,**kw):
    return tk.Label(parent,text=text,fg=fg,bg=bg,font=("TkDefaultFont",size,"bold" if bold else "normal"),**kw)

class App(tk.Tk):
    def __init__(self):
        super().__init__(); attach_footer(self,core.VERSION); self.title("ErvaPDF | ERVA Tools"); self.geometry("1280x810"); self.minsize(1020,740); self.configure(bg=BG)
        self.paths=[]; self.op="merge"; self.page=0; self.zoom=1.; self.doc=None; self.selected_path=None; self.busy=False; self.queue=Queue(); self.nav={}
        self.password=tk.StringVar(); self.new_password=tk.StringVar(); self.pages=tk.StringVar(); self.rotation=tk.StringVar(value="90"); self.dpi=tk.StringVar(value="150"); self.fmt=tk.StringVar(value="PNG"); self.watermark=tk.StringVar(value="ÖRNEK"); self.status=tk.StringVar(value="Hazır · Dosyalarınız cihazınızda kalır.")
        self.titlevar=tk.StringVar(); self.descvar=tk.StringVar(); self.count=tk.StringVar(value="0 dosya"); self.pageno=tk.StringVar(value="Önizleme yok")
        self.style=ttk.Style(self); self.style.theme_use("clam")
        self.style.configure("TButton",font=("TkDefaultFont",10),padding=(12,8),background=WHITE,foreground=INK,bordercolor=LINE,lightcolor=WHITE,darkcolor=WHITE)
        self.style.map("TButton",background=[("active",SOFT)])
        self.style.configure("Accent.TButton",background=TEAL,foreground=WHITE,bordercolor=TEAL,font=("TkDefaultFont",11,"bold"),padding=(14,10))
        self.style.map("Accent.TButton",background=[("disabled","#AAC6C6"),("active","#006B70")],foreground=[("disabled",WHITE)])
        self.style.configure("Treeview",background=WHITE,fieldbackground=WHITE,foreground=INK,rowheight=31,borderwidth=0)
        self.style.map("Treeview",background=[("selected",SOFT)],foreground=[("selected",TEAL)])
        self.style.configure("Treeview.Heading",background="#F4F9FA",foreground=MUTED,font=("TkDefaultFont",9,"bold"),relief="flat")
        self.style.configure("TEntry",padding=4,fieldbackground=WHITE,bordercolor=LINE)
        self.style.configure("TCombobox",padding=4)
        self.build()
        self.set_op("merge"); self.after(80,self.poll); self.bind("<Control-o>",lambda e:self.add()); self.protocol("WM_DELETE_WINDOW",self.close)
    def build(self):
        head=tk.Frame(self,bg=WHITE,padx=24,pady=12,highlightbackground=LINE,highlightthickness=1); head.pack(fill="x")
        self.brand_icon=tk.PhotoImage(data='iVBORw0KGgoAAAANSUhEUgAAADwAAABABAMAAAC0Mgn7AAAAJFBMVEX//////v7+/v7+/v3+/f3C+/bN6eeG39cL8doO1sQkp6AHYmUxxy+pAAAEIUlEQVR42n2VTWxUVRTHf/e+pr4pLfPuA5LSEnvnzkhsG7EfgImrIdYSXPiZEANREyEsdGnApHGrCbHGhIWJEBaSQGyoGyMqDSltYyFo+QrGEAPTUg0LpzCv44gUhrku3ny8adW3e/f3zrn/e9//nCMM//fI+tdcJqiDDfV0s/dT4FVfS/U41/CcSr+L9+/JrbMHGvbf/Y+98wMekDqQqS05qpZ6sAfhgt/1jVqJcxu3gXBBmI5Tajm2zbsoY7e9yivYFna7gAo/aY+Pqyi2+b0eQAzwlXs/uWpCRXAwqCnn9j2Eu/TEqklP2jLODfZSxmI9INxYW/NkvBxtV+8IFShEguy37S40tTVPejgKbOGdsvyYSMD07fPdLjS1LSwigfyeytlFAmuliR8JgLX75nAUuVAWoAzF0euriN8/1+1C02+LEhp6KrEGO764MONIHcZ3ILH9NcodaWR8xpG65UiAAEnl9wrj2ZNX+nuMjs840rQcKV/LhlYAkp49cfTcopDE/76cIvizpK/dktgweI3H2DGTGDs4ixTNo2g/iNjB15we1mASwWpH+xs+lSLiFpkgO2zABuDc7BOyKyQNIED0kt3lA8Kz8PQ1bYvoe4BEg+ijOORXDerf6RNVK84hDIzMe1CWKeJXtO9Unep72C80wOwcIEgEFcUNgIZHYbaBMxkKcS3jPTequLJPRj7+zJ6jxckR1vb1imoZlM2Y2fgm/Lx16K29LIxHqiRUnGn8MA25bcHO7WNp0FVsc0Cp8bgHvHL2XIEJXd1RQkAOQsrJq1yleKxaWGEB51pCuvDrgxdY7GUZpuABiM9lauLB1jf0fA1HukU+PfHHR+wrRqNrveDK5pe3zI6Kw2ZFcoDsVVemUslMdsKPYhs2m+zQfDJjMKa05eJUNNoGHmQPz+vcxUu+0TL1MIoDbKCyQ/O6tOXFzOyYMSv2trkT8xqQqVRp9uInm4DwssvSHv2gQc5sMshksv8CgExHnPoIIPfjx+NzYHoABqJOfWkOSs+//lr8wlcZALGt7tzbgykNGHpHDg5kquuOsk+1AqK7cCt2OSY8UcjfXFra2QkU3/ccxdQOANF559a66evx+78sxhr/ehsge9Z1lCilPADZNSrX35uezrul3w9oILt7PY7ise+7PACn84xQSrml2wfSQPFQ3sVRiJbTz7qAMIkzCu7e3Z8G7Jdft4KjpHWKDzsBRVvHqd5LpZCeOKZD5djYDScBMWjvON54/EmAsc8StXP7IzItAAadzeHfHTbRlqvOdycAlrpcgOwuU9+wV3+XbKVSMcVDctksERuGayNnZGrFqJFNH5Rroyx62SyJ3cj3exHRgLSRSaRm1nUC2feqZhJRzJrTLZ08fLVmNRudY1jvbHvLobqhK+oGdGkOqaML/wArfk/KzVG6WwAAAABJRU5ErkJggg==')
        self.iconphoto(True,self.brand_icon)
        tk.Label(head,image=self.brand_icon,bg=WHITE,bd=0).pack(side="left",padx=(0,12))
        brand=tk.Frame(head,bg=WHITE); brand.pack(side="left")
        label(brand,"ERVA  /  TOOLS",TEAL,size=9,bold=True).pack(anchor="w")
        label(brand,"ErvaPDF",size=23,bold=True).pack(anchor="w")
        label(head,"PDF çalışma alanı  ·  v"+core.VERSION,MUTED,size=11).pack(side="left",padx=25)
        label(head,"●  Çevrimdışı",TEAL,size=10,bold=True).pack(side="right")
        body=tk.Frame(self,bg=BG); body.pack(fill="both",expand=True,padx=18,pady=12)
        sidebar=tk.Frame(body,bg=WHITE,padx=12,pady=12,highlightbackground=LINE,highlightthickness=1,width=205); sidebar.pack(side="left",fill="y",padx=(0,14)); sidebar.pack_propagate(False)
        label(sidebar,"ARAÇLAR",MUTED,size=9,bold=True).pack(anchor="w",padx=8,pady=(0,8))
        sc=tk.Canvas(sidebar,bg=WHITE,highlightthickness=0,width=178); sc.pack(side="left",fill="both",expand=True); sb=ttk.Scrollbar(sidebar,orient="vertical",command=sc.yview); sb.pack(side="right",fill="y"); sc.configure(yscrollcommand=sb.set)
        menu=tk.Frame(sc,bg=WHITE); menu_window=sc.create_window((0,0),window=menu,anchor="nw"); menu.bind("<Configure>",lambda e:sc.configure(scrollregion=sc.bbox("all"))); sc.bind("<Configure>",lambda e:sc.itemconfigure(menu_window,width=e.width))
        for group,keys in GROUPS:
            label(menu,group,MUTED,size=8,bold=True).pack(anchor="w",padx=8,pady=(9,4))
            for key in keys:
                b=tk.Button(menu,text=OPS[key][0],anchor="w",bg=WHITE,fg=INK,activebackground=SOFT,activeforeground=TEAL,relief="flat",bd=0,padx=10,pady=4,font=("TkDefaultFont",10),command=lambda k=key:self.set_op(k)); b.pack(fill="x",pady=0); self.nav[key]=b; b.bind("<MouseWheel>",lambda e:sc.yview_scroll(-int(e.delta/120),"units")); b.bind("<Button-4>",lambda e:sc.yview_scroll(-2,"units")); b.bind("<Button-5>",lambda e:sc.yview_scroll(2,"units"))
        center=tk.Frame(body,bg=BG); center.pack(side="left",fill="both",expand=True)
        heading=tk.Frame(center,bg=BG); heading.pack(fill="x",pady=(0,10)); tk.Label(heading,textvariable=self.titlevar,bg=BG,fg=INK,font=("TkDefaultFont",22,"bold")).pack(anchor="w"); tk.Label(heading,textvariable=self.descvar,bg=BG,fg=MUTED,font=("TkDefaultFont",10),wraplength=510,justify="left").pack(anchor="w",pady=(4,0))
        content=tk.Frame(center,bg=BG); content.pack(fill="both",expand=True)
        work=tk.Frame(content,bg=WHITE,padx=15,pady=13,highlightbackground=LINE,highlightthickness=1,width=340); work.pack(side="left",fill="both",padx=(0,12)); work.pack_propagate(False)
        top=tk.Frame(work,bg=WHITE); top.pack(fill="x"); label(top,"Belgeler",size=13,bold=True).pack(side="left"); tk.Label(top,textvariable=self.count,bg=WHITE,fg=MUTED).pack(side="right")
        self.addbtn=ttk.Button(work,text="+ Dosya ekle",style="Accent.TButton",command=self.add); self.addbtn.pack(fill="x",pady=(9,6))
        # Pack the action and settings at the bottom first, so a long settings
        # form can never push the primary action out of the window.
        self.output=ttk.Button(work,text="İşlemi başlat",style="Accent.TButton",command=self.execute)
        self.output.pack(fill="x",side="bottom",pady=(10,0))
        settings=tk.Frame(work,bg=WHITE); settings.pack(fill="x",side="bottom")
        ttk.Separator(settings).pack(fill="x",pady=(6,7))
        label(settings,"İşlem ayarları",size=12,bold=True).pack(anchor="w",pady=(0,4))
        self.fields=tk.Frame(settings,bg=WHITE); self.fields.pack(fill="x")
        row=tk.Frame(work,bg=WHITE); row.pack(fill="x",side="bottom",pady=6)
        self.controls=[self.addbtn,self.output]
        for text,fn in [("↑",lambda:self.reorder(-1)),("↓",lambda:self.reorder(1)),("Sil",self.remove),("Temizle",self.clear)]:
            b=ttk.Button(row,text=text,command=fn,width=4 if len(text)<4 else 7); b.pack(side="left",padx=(0,3)); self.controls.append(b)
        listbox=tk.Frame(work,bg=WHITE); listbox.pack(fill="both",expand=True)
        self.tree=ttk.Treeview(listbox,columns=("name",),show="headings",height=2,selectmode="browse")
        self.tree.heading("name",text="DOSYA ADI"); self.tree.column("name",width=200)
        listscroll=ttk.Scrollbar(listbox,orient="vertical",command=self.tree.yview); listscroll.pack(side="right",fill="y")
        self.tree.configure(yscrollcommand=listscroll.set); self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.choose)
        preview=tk.Frame(content,bg=WHITE,padx=10,pady=10,highlightbackground=LINE,highlightthickness=1); preview.pack(side="left",fill="both",expand=True)
        bar=tk.Frame(preview,bg=WHITE); bar.pack(fill="x",pady=(0,8)); label(bar,"Önizleme",size=12,bold=True).pack(side="left"); ttk.Button(bar,text="−",width=3,command=lambda:self.zoom_by(-.15)).pack(side="right"); ttk.Button(bar,text="+",width=3,command=lambda:self.zoom_by(.15)).pack(side="right",padx=3)
        self.view=tk.Canvas(preview,bg="#E4ECEE",highlightthickness=0); sy=ttk.Scrollbar(preview,orient="vertical",command=self.view.yview); sx=ttk.Scrollbar(preview,orient="horizontal",command=self.view.xview)
        self.view.configure(yscrollcommand=sy.set,xscrollcommand=sx.set); sy.pack(side="right",fill="y"); sx.pack(side="bottom",fill="x"); self.view.pack(fill="both",expand=True)
        self.view.bind("<MouseWheel>",lambda e:self.view.yview_scroll(-int(e.delta/120),"units")); self.view.bind("<Button-4>",lambda e:self.view.yview_scroll(-2,"units")); self.view.bind("<Button-5>",lambda e:self.view.yview_scroll(2,"units"))
        bottom=tk.Frame(preview,bg=WHITE); bottom.pack(fill="x",pady=(8,0)); ttk.Button(bottom,text="‹",width=4,command=lambda:self.move(-1)).pack(side="left"); tk.Label(bottom,textvariable=self.pageno,bg=WHITE,fg=MUTED).pack(side="left",expand=True); ttk.Button(bottom,text="›",width=4,command=lambda:self.move(1)).pack(side="right")
        footer=tk.Frame(self,bg=WHITE,padx=20,pady=8); footer.pack(fill="x"); tk.Label(footer,textvariable=self.status,bg=WHITE,fg=MUTED,anchor="w").pack(side="left",fill="x",expand=True); self.progress=ttk.Progressbar(footer,mode="indeterminate",length=120); self.progress.pack(side="right")
        self.empty_view()
    def empty_view(self,msg="Önizleme için bir belge ekleyin"):
        self.view.delete("all"); self.view.create_text(22,34,anchor="nw",text=msg,fill=MUTED,font=("TkDefaultFont",11),width=320); self.view.configure(scrollregion=(0,0,340,180)); self.pageno.set("Önizleme yok")
    def field(self,title,var,choices=None,secret=False):
        label(self.fields,title,MUTED,size=9,bold=True).pack(anchor="w",pady=(2,2))
        widget=ttk.Combobox(self.fields,textvariable=var,values=choices,state="readonly") if choices else ttk.Entry(self.fields,textvariable=var,show="•" if secret else "")
        widget.pack(fill="x",pady=(0,3))
    def set_op(self,key):
        if self.busy:return
        self.op=key; self.titlevar.set(OPS[key][0]); self.descvar.set(OPS[key][1])
        for k,b in self.nav.items(): b.configure(bg=SOFT if k==key else WHITE,fg=TEAL if k==key else INK)
        for w in self.fields.winfo_children():w.destroy()
        if key in RANGED:self.field("Sayfalar (boş = tümü, ör. 1,3-5)",self.pages)
        if key=="rotate":self.field("Döndürme açısı",self.rotation,["90","180","270"])
        if key=="encrypt":self.field("Yeni PDF şifresi",self.new_password,secret=True)
        if key=="watermark":self.field("Filigran metni",self.watermark)
        if key=="export":
            pair=tk.Frame(self.fields,bg=WHITE); pair.pack(fill="x",pady=(2,3))
            for col,(title,var,choices) in enumerate([("Kalite (DPI)",self.dpi,["72","150","200","300"]),("Biçim",self.fmt,["PNG","JPEG"])]):
                panel=tk.Frame(pair,bg=WHITE); panel.grid(row=0,column=col,sticky="ew",padx=(0,5) if col==0 else 0)
                pair.columnconfigure(col,weight=1)
                label(panel,title,MUTED,size=9,bold=True).pack(anchor="w",pady=(0,2))
                ttk.Combobox(panel,textvariable=var,values=choices,state="readonly",width=8).pack(fill="x")
        if key!="images":
            label(self.fields,"Mevcut PDF şifresi (varsa)",MUTED,size=9,bold=True).pack(anchor="w",pady=(2,2))
            pw=tk.Frame(self.fields,bg=WHITE); pw.pack(fill="x",pady=(0,3))
            ttk.Entry(pw,textvariable=self.password,show="•",width=11).pack(side="left",fill="x",expand=True)
            ttk.Button(pw,text="Yenile",command=self.choose).pack(side="right",padx=(5,0))
        if key=="compress":label(self.fields,"Kayıpsız sıkıştırma; küçülme garantisi yok.",MUTED,size=9,wraplength=265,justify="left").pack(anchor="w")
        if key=="text":label(self.fields,"Taranmış belgeler OCR gerektirir.",MUTED,size=9).pack(anchor="w")
        if key=="metadata":label(self.fields,"Bu işlem tam anonimleştirme değildir.",MUTED,size=9).pack(anchor="w")
    def add(self):
        if self.busy:return
        paths=filedialog.askopenfilenames(filetypes=[("Görseller","*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp")] if self.op=="images" else [("PDF","*.pdf")])
        if paths:
            self.paths.extend(Path(p) for p in paths); self.refresh(len(self.paths)-len(paths))
    def refresh(self,index=None):
        self.tree.delete(*self.tree.get_children())
        for i,p in enumerate(self.paths):self.tree.insert("","end",iid=str(i),values=(p.name,))
        self.count.set(f"{len(self.paths)} dosya")
        if self.paths:
            i=min(index or 0,len(self.paths)-1); self.tree.selection_set(str(i)); self.tree.see(str(i)); self.choose()
        else:self.release_preview(); self.empty_view()
    def selected(self):
        return int(self.tree.selection()[0]) if self.tree.selection() else None
    def reorder(self,delta):
        if self.busy:return
        i=self.selected()
        if i is not None and 0<=i+delta<len(self.paths):
            self.paths[i],self.paths[i+delta]=self.paths[i+delta],self.paths[i]; self.refresh(i+delta)
    def remove(self):
        if self.busy:return
        i=self.selected()
        if i is not None:self.paths.pop(i); self.refresh(i)
    def clear(self):
        if self.busy:return
        self.paths.clear(); self.refresh()
    def release_preview(self):
        if self.doc:self.doc.close()
        self.doc=None; self.selected_path=None
    def choose(self,event=None):
        if self.busy:return
        i=self.selected()
        if i is None:return
        p=self.paths[i]; self.release_preview(); self.page=0; self.zoom=1
        try:
            if p.suffix.lower()==".pdf":
                self.doc=pdfium.PdfDocument(str(p),password=self.password.get() or None)
                self.selected_path=p
            else:self.selected_path=p
            self.draw()
        except Exception as e:self.release_preview(); self.empty_view("Önizleme açılamadı. Şifreli belgeyse şifresini girip yenileyin."); self.status.set(str(e))
    def draw(self):
        if not self.selected_path:return
        if self.doc:
            p=self.doc[self.page]
            try:
                width,height=p.get_size(); scale=min(self.zoom*max(.45,(max(340,self.view.winfo_width())-36)/width),3)
                bitmap=p.render(scale=scale)
                try:im=bitmap.to_pil().copy()
                finally:bitmap.close()
            finally:p.close()
            self.pageno.set(f"Sayfa {self.page+1} / {len(self.doc)}  ·  %{int(round(self.zoom*100))}")
        else:
            with Image.open(self.selected_path) as orig:im=ImageOps.exif_transpose(orig).convert("RGB")
            im.thumbnail((int(700*self.zoom),int(900*self.zoom))); self.pageno.set("Görsel")
        self.photo=ImageTk.PhotoImage(im); self.view.delete("all")
        x=max(14,(self.view.winfo_width()-im.width)//2); self.view.create_image(x,14,anchor="nw",image=self.photo); self.view.configure(scrollregion=(0,0,max(self.view.winfo_width(),im.width+28),im.height+28)); self.view.yview_moveto(0)
    def move(self,n):
        if self.doc and not self.busy:self.page=max(0,min(len(self.doc)-1,self.page+n)); self.draw()
    def zoom_by(self,n):
        if not self.busy:self.zoom=max(.4,min(2.5,self.zoom+n)); self.draw()
    def execute(self):
        if self.busy:return
        if not self.paths:messagebox.showwarning("ErvaPDF","Önce dosya ekleyin.");return
        op=self.op; srcs=list(self.paths); i=self.selected(); src=srcs[i if i is not None else 0]
        if op=="images":
            if any(p.suffix.lower()==".pdf" for p in srcs):messagebox.showwarning("ErvaPDF","Görsel dönüşümü için yalnızca görsel ekleyin.");return
        elif (op=="merge" and any(p.suffix.lower()!=".pdf" for p in srcs)) or src.suffix.lower()!=".pdf":
            messagebox.showwarning("ErvaPDF","Bu işlem PDF gerektirir.");return
        spec=self.pages.get(); password=self.password.get(); newpass=self.new_password.get(); mark=self.watermark.get(); rot=int(self.rotation.get()); dpi=int(self.dpi.get()); fmt=self.fmt.get()
        if op in ("remove","select") and not spec.strip():messagebox.showwarning("ErvaPDF","Sayfa numaralarını belirtin.");return
        if op in ("split","export"):dst=filedialog.askdirectory(title="Çıktı klasörü")
        else:
            ext=".txt" if op=="text" else ".pdf"; dst=filedialog.asksaveasfilename(title="Yeni dosyayı kaydet",defaultextension=ext,initialfile=src.stem+"_erva"+ext,filetypes=[("Metin" if ext==".txt" else "PDF","*"+ext)])
        if not dst:return
        def work():
            if op=="merge":return core.merge(srcs,dst,password)
            if op=="split":return core.split(src,dst,spec,password)
            if op=="select":return core.select_pages(src,dst,spec,password)
            if op=="remove":return core.select_pages(src,dst,spec,password,remove=True)
            if op=="rotate":return core.select_pages(src,dst,spec,password,rotation=rot)
            if op=="compress":return core.compress(src,dst,password)
            if op=="encrypt":return core.encrypt(src,dst,newpass,password)
            if op=="decrypt":return core.decrypt(src,dst,password)
            if op=="watermark":return core.stamp(src,dst,mark,password)
            if op=="number":return core.stamp(src,dst,password=password,number=True)
            if op=="images":return core.images_to_pdf(srcs,dst)
            if op=="export":return core.render_images(src,dst,spec,password,dpi,fmt)
            if op=="text":return core.extract_text(src,dst,spec,password)
            if op=="metadata":return core.metadata(src,dst,password)
        self.busy=True; self.status.set("İşlem sürüyor…"); self.progress.start(12)
        for b in self.controls:b.configure(state="disabled")
        def task():
            try:self.queue.put((work(),None))
            except Exception as e:self.queue.put((None,str(e)))
        threading.Thread(target=task,daemon=True).start()
    def poll(self):
        try:
            result,error=self.queue.get_nowait(); self.busy=False; self.progress.stop()
            for b in self.controls:b.configure(state="normal")
            if error:self.status.set("İşlem başarısız");messagebox.showerror("ErvaPDF",error)
            else:
                self.status.set("Tamamlandı · "+(f"{len(result)} dosya oluşturuldu" if isinstance(result,list) else Path(result).name))
                messagebox.showinfo("ErvaPDF",self.status.get())
        except Empty:pass
        self.after(80,self.poll)
    def close(self):
        if self.busy:messagebox.showwarning("ErvaPDF","İşlem bitmeden kapatmayın.");return
        self.release_preview(); self.destroy()

if __name__=="__main__":
    if "--smoke" in sys.argv:
        app=App();app.after(800,app.close);app.mainloop()
    else:run_app(App,"ErvaPDF",core.VERSION)
