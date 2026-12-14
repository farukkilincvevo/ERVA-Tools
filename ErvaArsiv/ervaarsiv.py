"""ERVA Software Tools - Faruk KILINÇ: ErvaArsiv desktop workspace."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from queue import Queue,Empty
from tkinter import filedialog,messagebox,ttk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer,run_app
import arsiv_core as core

BG="#f2f8f8"
INK="#18383d"
ACCENT="#098e95"
DARK="#096a71"
MUTED="#54777c"
LIGHT="#def1ef"
WHITE="#ffffff"


def size_label(value):
    x=float(value or 0)
    for unit in ("B","KB","MB","GB","TB"):
        if x<1024 or unit=="TB":
            return f"{x:.1f} {unit}"
        x/=1024


class App(tk.Tk):
    def __init__(self,smoke=False):
        super().__init__()
        self.title("ErvaArsiv | Belge ve Arşiv Merkezi")
        self.geometry("1240x770")
        self.minsize(1060,700)
        self.configure(bg=BG)
        self.smoke=smoke
        self.store=core.Archive(root=(Path(os.environ["ERVA_ARSIV_SMOKE_ROOT"]) if smoke and os.environ.get("ERVA_ARSIV_SMOKE_ROOT") else None))
        self.queue=Queue()
        self.cancel=threading.Event()
        self.busy=False
        self.selected=None
        self.preview_photo=None
        self.query=tk.StringVar()
        self.filter_company=tk.StringVar()
        self.filter_kind=tk.StringVar()
        self.filter_year=tk.StringVar()
        self.filter_folder=tk.StringVar()
        self.show_trash=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value="Belgeler bilgisayarınızda saklanır; bulut bağlantısı kullanılmaz.")
        self.progress_text=tk.StringVar(value="Hazır")
        self.summary=tk.StringVar(value="ARŞİV")
        self.import_company=tk.StringVar()
        self.import_folder=tk.StringVar()
        self.field_title=tk.StringVar()
        self.field_company=tk.StringVar()
        self.field_kind=tk.StringVar()
        self.field_year=tk.StringVar()
        self.field_month=tk.StringVar()
        self.field_folder=tk.StringVar()
        self.field_tags=tk.StringVar()
        self._style()
        attach_footer(self,core.VERSION)

        header=tk.Frame(self,bg=DARK,height=83)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header,text="ERVA",fg="white",bg=DARK,font=("Arial",26,"bold")).pack(side="left",padx=(22,7))
        tk.Label(header,text="Arşiv",fg="#b5f2eb",bg=DARK,font=("Arial",26)).pack(side="left")
        tk.Label(header,text="ÇEVRİMDIŞI BELGE MERKEZİ   •   v"+core.VERSION,
                 bg=DARK,fg="#e9ffff",font=("Arial",10,"bold")).pack(side="right",padx=25)

        top=tk.Frame(self,bg=BG)
        top.pack(fill="x",padx=22,pady=(16,8))
        tk.Label(top,text="Tüm belgeleriniz. Tek bir güvenli çalışma alanı.",font=("Arial",17,"bold"),bg=BG,fg=INK).pack(anchor="w")
        tk.Label(top,text="Yerel arşiv • SHA-256 mükerrer tespiti • Firma ve klasör etiketleri • OCR isteğe bağlı",
                 font=("Arial",10),bg=BG,fg=MUTED).pack(anchor="w",pady=(3,0))

        toolbar=tk.Frame(self,bg=BG)
        toolbar.pack(fill="x",padx=22,pady=(6,12))
        self.buttons=[]
        self.make_button(toolbar,"+ Dosya ekle",self.add_files,primary=True)
        self.make_button(toolbar,"+ Klasör ekle",self.add_folder)
        self.make_button(toolbar,"Bütünlüğü doğrula",self.verify_all)
        self.make_button(toolbar,"Arşiv yedeği al",self.backup)
        self.make_button(toolbar,"Yedek geri yükle",self.restore_backup)
        self.make_button(toolbar,"Önizle / Düzenle",self.show_details)
        self.cancel_btn=ttk.Button(toolbar,text="İptal",command=self.cancel.set,state="disabled")
        self.cancel_btn.pack(side="left")
        tk.Label(toolbar,textvariable=self.summary,bg=BG,fg=ACCENT,font=("Arial",10,"bold")).pack(side="right",padx=8)

        body=ttk.Panedwindow(self,orient="horizontal")
        body.pack(fill="both",expand=True,padx=20,pady=(0,8))
        left=ttk.Frame(body,padding=8)
        center=ttk.Frame(body,padding=12)
        body.add(left,weight=0)
        body.add(center,weight=1)
        self._filters(self._scroll_panel(left,255))
        self._catalog(center)
        # Only create a second native window on user request. This avoids
        # hidden Cocoa/Tk windows during macOS frozen-app startup.
        self.detail_window=None

        bottom=tk.Frame(self,bg=BG)
        bottom.pack(fill="x",padx=24,pady=(0,8))
        self.bar=ttk.Progressbar(bottom,maximum=100,mode="determinate")
        self.bar.pack(fill="x",pady=(0,4))
        tk.Label(bottom,textvariable=self.progress_text,bg=BG,fg=INK).pack(anchor="w")
        tk.Label(bottom,textvariable=self.status,bg=BG,fg=MUTED,wraplength=1300).pack(anchor="w",pady=3)
        self.protocol("WM_DELETE_WINDOW",self.close)
        if not smoke:
            self.refresh()
        self.after(100,self.poll)

    def _scroll_panel(self,container,width):
        """Keep filter and metadata actions accessible on smaller laptop screens."""
        canvas=tk.Canvas(container,bg=BG,highlightthickness=0,borderwidth=0,width=width)
        scroll=ttk.Scrollbar(container,orient="vertical",command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        canvas.pack(side="left",fill="both",expand=True)
        inner=ttk.Frame(canvas,padding=(6,3,10,10))
        win=canvas.create_window((0,0),window=inner,anchor="nw")
        inner.bind("<Configure>",lambda event:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda event:canvas.itemconfigure(win,width=max(160,event.width-2)))
        return inner

    def _style(self):
        st=ttk.Style(self)
        st.theme_use("clam")
        st.configure(".",font=("Arial",10),background=BG,foreground=INK)
        st.configure("TButton",padding=(11,8))
        st.configure("Primary.TButton",background=ACCENT,foreground="white",font=("Arial",10,"bold"))
        st.map("Primary.TButton",background=[("active",DARK)])
        st.configure("Treeview",background=WHITE,fieldbackground=WHITE,rowheight=30)
        st.configure("Treeview.Heading",background=LIGHT,foreground=INK,font=("Arial",10,"bold"))
        st.configure("TEntry",padding=5)
        st.configure("TCombobox",padding=4)
        st.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor=LIGHT)

    def make_button(self,parent,label,callback,primary=False):
        b=ttk.Button(parent,text=label,command=callback,style="Primary.TButton" if primary else "TButton")
        b.pack(side="left",padx=(0,7))
        self.buttons.append(b)
        return b

    def group_title(self,parent,title,sub=""):
        ttk.Label(parent,text=title,font=("Arial",12,"bold")).pack(anchor="w",pady=(6,5))
        if sub:
            ttk.Label(parent,text=sub,wraplength=265).pack(anchor="w",pady=(0,9))

    def field(self,parent,label,var,width=26):
        ttk.Label(parent,text=label,font=("Arial",9,"bold")).pack(anchor="w",pady=(9,3))
        widget=ttk.Entry(parent,textvariable=var,width=width)
        widget.pack(fill="x")
        return widget

    def combobox(self,parent,label,var,values):
        ttk.Label(parent,text=label,font=("Arial",9,"bold")).pack(anchor="w",pady=(10,3))
        combo=ttk.Combobox(parent,textvariable=var,values=values,width=24)
        combo.pack(fill="x")
        combo.bind("<<ComboboxSelected>>",lambda _e:self.refresh())
        return combo

    def _filters(self,parent):
        parent.configure(width=245)
        self.group_title(parent,"ARA VE FİLTRELE","Belge adı, içerik metni, etiket veya firma ile arayın.")
        box=ttk.Entry(parent,textvariable=self.query,width=27)
        box.pack(fill="x")
        box.bind("<Return>",lambda _e:self.refresh())
        ttk.Button(parent,text="Ara",command=self.refresh,style="Primary.TButton").pack(fill="x",pady=(7,10))
        self.company_choices=self.combobox(parent,"Firma",self.filter_company,[""])
        self.type_choices=self.combobox(parent,"Belge türü",self.filter_kind,[""])
        self.field(parent,"Yıl",self.filter_year)
        self.field(parent,"Ay (1-12)",self.filter_month if hasattr(self,"filter_month") else self._new_month_var())
        self.folder_choices=self.combobox(parent,"Sanal klasör",self.filter_folder,[""])
        ttk.Checkbutton(parent,text="Çöp kutusunu göster",variable=self.show_trash,
                        command=self.refresh).pack(anchor="w",pady=(15,8))
        ttk.Button(parent,text="Filtreleri temizle",command=self.clear_filters).pack(fill="x")

        ttk.Separator(parent,orient="horizontal").pack(fill="x",pady=18)
        self.group_title(parent,"İÇE AKTARMA","Yeni belgeler için varsayılan firma ve klasör.")
        self.field(parent,"Firma adı",self.import_company)
        self.field(parent,"Sanal klasör adı",self.import_folder)
        ttk.Label(parent,text="Örnek: Şirket A / 2026 / Faturalar",wraplength=230).pack(anchor="w",pady=7)

    def _new_month_var(self):
        self.filter_month=tk.StringVar()
        return self.filter_month

    def _catalog(self,parent):
        self.group_title(parent,"BELGE LİSTESİ","Bir belge seçerek önizleme ve düzenleme seçeneklerine ulaşın.")
        columns=("title","kind","company","date","folder","bytes")
        self.table=ttk.Treeview(parent,columns=columns,show="headings",selectmode="browse")
        for col,title,width in [
            ("title","BELGE",260),("kind","TÜR",76),("company","FİRMA",150),
            ("date","TARİH",85),("folder","KLASÖR",160),("bytes","BOYUT",82)]:
            self.table.heading(col,text=title)
            self.table.column(col,width=width,minwidth=55,stretch=(col in ("title","folder","company")))
        v=ttk.Scrollbar(parent,orient="vertical",command=self.table.yview)
        h=ttk.Scrollbar(parent,orient="horizontal",command=self.table.xview)
        self.table.configure(yscrollcommand=v.set,xscrollcommand=h.set)
        v.pack(side="right",fill="y")
        h.pack(side="bottom",fill="x")
        self.table.pack(side="left",fill="both",expand=True)
        self.table.bind("<<TreeviewSelect>>",self.select_item)
        self.table.bind("<Double-1>",lambda event:self.show_details())

    def _details(self,parent):
        self.group_title(parent,"BELGE ÖNİZLEME","Seçili belgenin içerik özeti ve bilgileri.")
        preview=tk.Frame(parent,bg=WHITE,highlightbackground=LIGHT,highlightthickness=1,height=190)
        preview.pack(fill="x",pady=(0,9))
        preview.pack_propagate(False)
        self.preview_label=tk.Label(preview,bg=WHITE,fg=MUTED,text="Önizlemek için belge seçin.",
                                    justify="center",wraplength=290)
        self.preview_label.pack(fill="both",expand=True,padx=8,pady=8)
        self.group_title(parent,"BELGE BİLGİLERİ")
        entry_frame=ttk.Frame(parent)
        entry_frame.pack(fill="x")
        self.field(entry_frame,"Belge adı",self.field_title,36)
        two=tk.Frame(entry_frame,bg=BG)
        two.pack(fill="x")
        a,b=ttk.Frame(two),ttk.Frame(two)
        a.pack(side="left",expand=True,fill="x",padx=(0,7))
        b.pack(side="left",expand=True,fill="x")
        self.field(a,"Firma",self.field_company,18)
        self.field(b,"Tür",self.field_kind,18)
        two2=tk.Frame(entry_frame,bg=BG)
        two2.pack(fill="x")
        c,d=ttk.Frame(two2),ttk.Frame(two2)
        c.pack(side="left",expand=True,fill="x",padx=(0,7))
        d.pack(side="left",expand=True,fill="x")
        self.field(c,"Yıl",self.field_year,15)
        self.field(d,"Ay",self.field_month,15)
        self.field(entry_frame,"Sanal klasör",self.field_folder)
        self.field(entry_frame,"Etiketler (virgülle ayırın)",self.field_tags)
        ttk.Label(entry_frame,text="Notlar",font=("Arial",9,"bold")).pack(anchor="w",pady=(9,3))
        self.notes=tk.Text(entry_frame,height=3,wrap="word",font=("Arial",10))
        self.notes.pack(fill="x")
        actions=ttk.Frame(parent)
        actions.pack(fill="x",pady=(12,5))
        self.save_btn=ttk.Button(actions,text="Kaydet",style="Primary.TButton",command=self.save_item)
        self.save_btn.pack(side="left",padx=(0,6))
        ttk.Button(actions,text="Dışa aktar",command=self.export_item).pack(side="left")
        secondary=ttk.Frame(parent)
        secondary.pack(fill="x")
        ttk.Button(secondary,text="Aç",command=self.open_item).pack(side="left",padx=(0,6))
        ttk.Button(secondary,text="OCR",command=self.ocr_item).pack(side="left",padx=(0,6))
        ttk.Button(secondary,text="Çöpe taşı / Geri al",command=self.toggle_trash).pack(side="left")

    def show_details(self):
        if not self.selected:
            messagebox.showinfo("ErvaArsiv","Önce listeden bir belge seçin.")
            return
        if self.detail_window is None:
            self.detail_window=tk.Toplevel(self)
            self.detail_window.title("ErvaArsiv | Önizleme ve Belge Bilgileri")
            self.detail_window.geometry("620x780")
            self.detail_window.minsize(540,590)
            self._details(self._scroll_panel(self.detail_window,590))
            self.detail_window.protocol("WM_DELETE_WINDOW",self.detail_window.withdraw)
        self.detail_window.deiconify()
        self.detail_window.lift()
        self.detail_window.focus_set()
        self.select_item()

    def clear_filters(self):
        for var in (self.query,self.filter_company,self.filter_kind,self.filter_year,self.filter_month,self.filter_folder):
            var.set("")
        self.show_trash.set(False)
        self.refresh()

    def refresh(self):
        try:
            results=self.store.search(self.query.get(),self.filter_company.get(),
                self.filter_kind.get(),self.filter_year.get(),self.filter_month.get(),
                self.filter_folder.get(),self.show_trash.get())
            facets=self.store.facets()
        except Exception as e:
            self.status.set("Liste oluşturulamadı: "+str(e))
            return
        self.table.delete(*self.table.get_children())
        for doc in results:
            date=(str(doc["doc_year"] or "")+"-"+str(doc["doc_month"] or "").zfill(2)) if doc["doc_year"] else "—"
            self.table.insert("","end",iid=str(doc["id"]),values=(
                doc["title"],doc["kind"],doc["company"] or "—",date,
                doc["folder"] or "—",size_label(doc["bytes"])))
        self.company_choices["values"]=[""]+facets["company"]
        self.type_choices["values"]=[""]+facets["kind"]
        self.folder_choices["values"]=[""]+facets["folder"]
        self.summary.set(f"{facets['counts'].get(0,0):,} belge · {facets['counts'].get(1,0):,} çöp · {len(results):,} sonuç")
        if self.selected and self.table.exists(str(self.selected)):
            self.table.selection_set(str(self.selected))

    def select_item(self,_event=None):
        ids=self.table.selection()
        if not ids:
            return
        id=int(ids[0])
        doc=self.store.get(id,include_deleted=True)
        if not doc:
            return
        self.selected=id
        for key,var in (("title",self.field_title),("company",self.field_company),
                        ("kind",self.field_kind),("doc_year",self.field_year),
                        ("doc_month",self.field_month),("folder",self.field_folder),
                        ("tags",self.field_tags)):
            var.set(str(doc.get(key) or ""))
        if self.detail_window is not None:
            self.notes.delete("1.0","end")
            self.notes.insert("1.0",doc.get("notes") or "")
            self._preview(doc)

    def _preview(self,doc):
        self.preview_photo=None
        self.preview_label.configure(image="",text="",compound="center")
        path=self.store.object_path(doc["sha256"])
        try:
            if path.is_symlink() or not path.is_file():
                raise core.ArchiveError("Orijinal dosya eksik.")
            if doc["kind"]=="Görsel":
                from PIL import Image,ImageTk
                with Image.open(path) as im:
                    im.thumbnail((365,170))
                    photo=ImageTk.PhotoImage(im.convert("RGB"))
                self.preview_photo=photo
                self.preview_label.configure(image=photo,text="")
                return
            if doc["kind"]=="PDF":
                import pypdfium2 as pdfium
                pdf=pdfium.PdfDocument(str(path))
                if len(pdf):
                    page=pdf.get_page(0)
                    try:
                        w,h=page.get_size()
                        factor=min(1.25,365/max(w,1),170/max(h,1))
                        img=page.render(scale=factor).to_pil()
                        from PIL import ImageTk
                        self.preview_photo=ImageTk.PhotoImage(img)
                        self.preview_label.configure(image=self.preview_photo,text="")
                    finally:
                        page.close()
                        pdf.close()
                    return
                pdf.close()
        except Exception:
            pass
        snippet=(doc.get("content_text") or "").replace("\r"," ").strip()
        if snippet:
            self.preview_label.configure(text=snippet[:600],font=("Arial",10),anchor="nw",justify="left",wraplength=335)
        else:
            self.preview_label.configure(text=f"{doc['kind']} belgesi\n{doc['original_name']}\n{size_label(doc['bytes'])}\nMetin önizlemesi yok.",
                                         font=("Arial",11),justify="center",wraplength=330)

    def job(self,title,fn):
        if self.busy:
            messagebox.showinfo("ErvaArsiv","Önce açık işlem bitsin veya iptal edin.")
            return
        self.busy=True
        self.cancel.clear()
        self.bar["value"]=0
        self.progress_text.set(title)
        self.status.set("İşlem başlatıldı…")
        for b in self.buttons:
            b.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        def run():
            try:
                result=fn()
                self.queue.put(("done",(title,result)))
            except InterruptedError:
                self.queue.put(("error","İşlem iptal edildi."))
            except Exception as e:
                self.queue.put(("error",str(e)))
            finally:
                self.queue.put(("idle",None))
        threading.Thread(target=run,daemon=True).start()

    def update_progress(self,n,total,filename):
        self.queue.put(("progress",(n,total,str(filename))))

    def add_files(self):
        files=filedialog.askopenfilenames(title="Arşivlenecek belgeleri seçin")
        if not files:
            return
        company,folder=self.import_company.get(),self.import_folder.get()
        def task():
            imported=dup=restored=0
            for i,f in enumerate(files,1):
                core.check_cancel(self.cancel)
                result=self.store.import_file(f,company=company,folder=folder,cancel=self.cancel)
                imported+=result["status"]=="imported"
                dup+=result["status"]=="duplicate"
                restored+=result["status"]=="restored"
                self.update_progress(i,len(files),Path(f).name)
            return f"{imported} yeni belge • {restored} çöp kutusundan geri alındı • {dup} mükerrer atlandı."
        self.job("Dosyalar içe aktarılıyor",task)

    def add_folder(self):
        folder=filedialog.askdirectory(title="Arşivlenecek klasörü seçin")
        if not folder:
            return
        company,virtual=self.import_company.get(),self.import_folder.get()
        self.job("Klasör içe aktarılıyor",lambda:self.store.import_folder(folder,company,virtual,
                 cancel=self.cancel,progress=self.update_progress))

    def save_item(self):
        if not self.selected or self.busy:
            return
        try:
            self.store.edit(self.selected,title=self.field_title.get(),company=self.field_company.get(),
                            kind=self.field_kind.get(),doc_year=self.field_year.get(),
                            doc_month=self.field_month.get(),folder=self.field_folder.get(),
                            tags=self.field_tags.get(),notes=self.notes.get("1.0","end-1c"))
        except Exception as e:
            messagebox.showerror("ErvaArsiv",str(e))
            return
        self.status.set("Belge bilgileri kaydedildi.")
        self.refresh()

    def export_item(self):
        if not self.selected or self.busy:
            return
        dest=filedialog.askdirectory(title="Belgeyi nereye kopyalayalım?")
        if not dest:
            return
        self.job("Belge doğrulanıyor ve dışa aktarılıyor",lambda:str(self.store.export_file(self.selected,dest,cancel=self.cancel)))

    def open_item(self):
        if not self.selected or self.busy:
            return
        if not messagebox.askyesno("ErvaArsiv","Belge, sistemin dosya görüntüleyicisinde açılabilmesi için uygulama verileri içinde ayrı bir kopyaya çıkarılacaktır. Devam edilsin mi?"):
            return
        dest=self.store.root/"open-cache"
        dest.mkdir(exist_ok=True)
        try:
            out=self.store.export_file(self.selected,dest)
            if os.name=="nt":
                os.startfile(str(out))
            elif sys.platform=="darwin":
                subprocess.Popen(["open",str(out)])
            else:
                subprocess.Popen(["xdg-open",str(out)])
            self.status.set("Belge kopyası görüntüleyicide açıldı: "+str(out))
        except Exception as e:
            messagebox.showerror("ErvaArsiv",str(e))

    def ocr_item(self):
        if not self.selected or self.busy:
            return
        doc=self.store.get(self.selected)
        if not doc:
            return
        if doc["kind"]!="Görsel":
            messagebox.showinfo("ErvaArsiv","OCR şu sürümde yalnız görseller için etkin.")
            return
        if not messagebox.askyesno("OCR","Yerel Tesseract kuruluysa seçili görseli Türkçe/İngilizce okuyup aranabilir metin olarak ekle. Devam edilsin mi?"):
            return
        target=self.selected
        self.job("Görsel OCR",lambda:f"OCR bitti: {core.update_ocr_text(self.store,target)} karakter.")

    def toggle_trash(self):
        if not self.selected or self.busy:
            return
        doc=self.store.get(self.selected,include_deleted=True)
        if not doc:
            return
        restore=bool(doc["deleted"])
        action="geri almak" if restore else "çöp kutusuna taşımak"
        if not messagebox.askyesno("ErvaArsiv",f"'{doc['title']}' belgesini {action} istiyor musunuz? Dosyanın aslı silinmez."):
            return
        try:
            self.store.trash(self.selected,restore)
            self.selected=None
            self.refresh()
            self.status.set("İşlem tamamlandı. Orijinal içerik korunuyor.")
        except Exception as e:
            messagebox.showerror("ErvaArsiv",str(e))

    def verify_all(self):
        self.job("Arşiv bütünlüğü doğrulanıyor",lambda:self.store.verify(
            cancel=self.cancel,progress=self.update_progress))

    def backup(self):
        dest=filedialog.askdirectory(title="Yedek kaydedilecek klasörü seçin")
        if not dest:
            return
        self.job("Doğrulanmış arşiv yedeği hazırlanıyor",lambda:self.store.export_backup(
            dest,cancel=self.cancel,progress=self.update_progress))

    def restore_backup(self):
        source=filedialog.askdirectory(title="ErvaArsiv-Yedek klasörünü seçin")
        if not source:
            return
        if not messagebox.askyesno("ErvaArsiv","Yedek içindeki SHA-256 değerleri doğrulanacak ve mükerrer olmayan belgeler mevcut arşive eklenecek. Mevcut belgeler değiştirilmeyecek. Devam edilsin mi?"):
            return
        self.job("Yedekten belgeler içe aktarılıyor",lambda:self.store.restore_backup(
            source,cancel=self.cancel,progress=self.update_progress))

    def poll(self):
        try:
            while True:
                typ,value=self.queue.get_nowait()
                if typ=="progress":
                    now,total,name=value
                    self.bar["value"]=min(100,100*now/max(total,1))
                    self.progress_text.set(f"{now:,} / {total:,} • {name[:95]}")
                elif typ=="done":
                    title,result=value
                    self.bar["value"]=100
                    if isinstance(result,dict) and "errors" in result:
                        if result["errors"]:
                            self.status.set(f"{result['checked']} belge denetlendi, {len(result['errors'])} hata! "+str(result["errors"][:3]))
                        else:
                            self.status.set(f"{result['checked']} belge SHA-256 kontrolünden geçti.")
                    else:
                        self.status.set(title+" — "+str(result))
                    self.progress_text.set("Son işlem tamamlandı.")
                    self.refresh()
                elif typ=="error":
                    self.status.set("İşlem tamamlanmadı: "+str(value))
                    self.progress_text.set("Hata / iptal")
                elif typ=="idle":
                    self.busy=False
                    self.cancel_btn.configure(state="disabled")
                    for b in self.buttons:
                        b.configure(state="normal")
        except Empty:
            pass
        self.after(100,self.poll)

    def close(self):
        if self.busy:
            if not messagebox.askyesno("ErvaArsiv","İşlem sürüyor. İşlemi iptal edip uygulamayı kapatmak istiyor musunuz?"):
                return
            self.cancel.set()
            # Keep GUI alive until worker exits, so no half-written database operation.
            self.status.set("İptal isteği gönderildi; güvenli kapanış hazırlanıyor.")
            self.after(250,self._close_when_idle)
        else:
            self.destroy()

    def _close_when_idle(self):
        if self.busy:
            self.after(250,self._close_when_idle)
        else:
            self.destroy()


def main():
    if "--smoke" in sys.argv or "--smoke-details" in sys.argv:
        # The smoke test must NEVER create user data under the real archive home.
        with tempfile.TemporaryDirectory(prefix="ervaarsiv-smoke-") as temporary:
            old=os.environ.get("ERVA_ARSIV_SMOKE_ROOT")
            os.environ["ERVA_ARSIV_SMOKE_ROOT"]=str(Path(temporary)/"vault")
            try:
                app=App(smoke=True)
                if "--smoke-details" in sys.argv:
                    fixture=Path(temporary)/"sample.txt"
                    fixture.write_text("ERVA arşiv testi",encoding="utf-8")
                    identifier=app.store.import_file(fixture)["id"]
                    app.refresh()
                    app.table.selection_set(str(identifier))
                    app.select_item()
                    app.update_idletasks()
                    app.update()
                    app.show_details()
                    app.update()
                    app.field_title.set("Arşiv GUI testi")
                    app.save_item()
                    if app.store.get(identifier)["title"]!="Arşiv GUI testi":
                        raise RuntimeError("GUI metadata save smoke test failed")
                    app.detail_window.withdraw()
                app.update_idletasks()
                app.update()
                if "--screenshot" in sys.argv:
                    out=Path(sys.argv[sys.argv.index("--screenshot")+1])
                    out.parent.mkdir(parents=True,exist_ok=True)
                    from PIL import ImageGrab
                    ImageGrab.grab(bbox=(app.winfo_rootx(),app.winfo_rooty(),
                            app.winfo_rootx()+app.winfo_width(),app.winfo_rooty()+app.winfo_height())).save(out)
                app.destroy()
            finally:
                if old is None:
                    os.environ.pop("ERVA_ARSIV_SMOKE_ROOT",None)
                else:
                    os.environ["ERVA_ARSIV_SMOKE_ROOT"]=old
        return
    run_app(App,"ErvaArsiv",core.VERSION)

if __name__=="__main__":
    main()
