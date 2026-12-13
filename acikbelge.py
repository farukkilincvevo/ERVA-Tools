"""AçıkBelge — offline Turkish XML / PDF viewer and converter."""
import base64
import html
import io
import re
import tempfile
import threading
import zipfile
from pathlib import Path
from queue import Queue, Empty
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from lxml import etree
from weasyprint import HTML, CSS, default_url_fetcher
import pypdfium2 as pdfium
from PIL import ImageTk

VERSION = '1.0.0'
LIMIT = 32 * 1024 * 1024
MAX_ITEMS = 250
XSL = 'http://www.w3.org/1999/XSL/Transform'
CSS_TEXT = '''@page {size:A4; margin:14mm} body{font-family:Arial,sans-serif;color:#172d3a;font-size:10pt} h1{font-size:21pt;color:#087e83} h2{font-size:13pt;margin-top:18pt} table{border-collapse:collapse;width:100%;table-layout:fixed} th,td{padding:5pt;border:1px solid #dce4e7;overflow-wrap:anywhere} th{background:#e8f5f3;text-align:left} tr{break-inside:avoid} .note{color:#546975;font-size:9pt} .label{width:36%;color:#455a64}'''

class DenyExternal(etree.Resolver):
    def resolve(self, url, public_id, context):
        raise ValueError('Harici XML kaynağı engellendi.')

def parse_xml(data):
    if len(data) > LIMIT: raise ValueError('XML 32 MB sınırını aşıyor.')
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False)
    parser.resolvers.add(DenyExternal())
    root = etree.fromstring(data, parser=parser)
    if root.getroottree().docinfo.doctype: raise ValueError('DTD içeren XML güvenlik nedeniyle engellendi.')
    return root

def local(node):
    return etree.QName(node).localname if isinstance(node.tag, str) else ''

def first(node, name):
    return next((str(x.text).strip() for x in node.iter() if local(x)==name and x.text and x.text.strip()), '')

def embedded_xslt(root):
    for node in root.iter():
        if local(node) != 'EmbeddedDocumentBinaryObject': continue
        name = (node.get('filename') or '').lower()
        mime = (node.get('mimeCode') or '').lower()
        if not (name.endswith(('.xslt','.xsl')) or 'xslt' in mime or mime in ('application/xml','text/xml')): continue
        if not node.text: continue
        try:
            raw = base64.b64decode(''.join(node.text.split()), validate=True)
            style = parse_xml(raw)
            if style.tag not in (f'{{{XSL}}}stylesheet', f'{{{XSL}}}transform'): continue
            if any(style.iter(f'{{{XSL}}}include')) or any(style.iter(f'{{{XSL}}}import')): continue
            transform = etree.XSLT(style, access_control=etree.XSLTAccessControl.DENY_ALL)
            return str(transform(root))
        except (ValueError, etree.Error): continue
    return None

def fallback_html(root):
    esc = lambda x: html.escape(str(x))
    kind = local(root)
    is_invoice = kind in ('Invoice','CreditNote','DespatchAdvice')
    is_ledger = any(local(n).lower() in ('accountingentries','accountingentry','entryheader','entrydetail','ledger','berat','documentinfo','entityinformation') for n in root.iter())
    title = 'e-Fatura / e-Arşiv' if kind=='Invoice' else ('e-Defter / Berat' if is_ledger else kind or 'XML Belgesi')
    fields = [('Belge türü', kind), ('Belge no',first(root,'ID')), ('UUID',first(root,'UUID')), ('Tarih',first(root,'IssueDate')), ('Profil',first(root,'ProfileID'))]
    parts = [f'<!doctype html><html lang="tr"><meta charset="utf-8"><body><h1>{esc(title)}</h1><p class="note">AçıkBelge • XML verilerinden oluşturulan okunabilir görünüm; resmi belge tasarımı veya imza doğrulaması değildir.</p>']
    def table(rows):
        return '<table><tbody>'+''.join(f'<tr><td class="label">{esc(a)}</td><td>{esc(b)}</td></tr>' for a,b in rows if b)+'</tbody></table>'
    parts.append(table(fields))
    if is_invoice:
        for tag,label in [('AccountingSupplierParty','Satıcı'),('AccountingCustomerParty','Alıcı')]:
            party=next((n for n in root.iter() if local(n)==tag),None)
            if party is not None: parts.extend([f'<h2>{label}</h2>',table([('Unvan / Ad',first(party,'RegistrationName') or first(party,'Name')),('VKN / TCKN',first(party,'ID')),('Adres',first(party,'StreetName')),('İl',first(party,'CityName'))])])
        lines=[n for n in root.iter() if local(n) in ('InvoiceLine','CreditNoteLine','DespatchLine')]
        if lines:
            parts.append('<h2>Kalemler</h2><table><thead><tr><th>Ürün / Hizmet</th><th>Miktar</th><th>Tutar</th></tr></thead><tbody>')
            for n in lines:
                parts.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (first(n,'Name'),first(n,'InvoicedQuantity') or first(n,'CreditedQuantity') or first(n,'DeliveredQuantity'),first(n,'LineExtensionAmount')) )+'</tr>')
            parts.append('</tbody></table>')
        total=next((n for n in root.iter() if local(n) in ('LegalMonetaryTotal','RequestedMonetaryTotal')),None)
        if total is not None: parts.extend(['<h2>Toplamlar</h2>',table([(local(n),n.text) for n in total if n.text])])
    parts.append('<h2>XML alanları</h2>')
    def rows(node,path=''):
        name=local(node)
        if not name or name in ('EmbeddedDocumentBinaryObject','Signature','SignatureValue','X509Certificate'): return
        path=f'{path}/{name}' if path else name
        for key,value in node.attrib.items(): yield (path+'/@'+etree.QName(key).localname,value)
        if node.text and node.text.strip(): yield (path,node.text.strip()[:10000])
        for child in node: yield from rows(child,path)
    parts.append(table(rows(root)))
    return ''.join(parts)+'</body></html>'

def render_xml(data):
    root=parse_xml(data)
    template=embedded_xslt(root)
    if template: return template,'Gömülü XSLT'
    return fallback_html(root),'Okunabilir XML'

def offline_fetch(url, *args, **kwargs):
    if re.match(r'^data:image/(png|jpeg|gif|webp);base64,',url,re.I) and len(url)<LIMIT:
        return default_url_fetcher(url,*args,**kwargs)
    raise ValueError('Harici kaynak engellendi.')

def xml_pdf(data):
    markup,mode=render_xml(data)
    styles=[CSS(string=CSS_TEXT)] if mode=='Okunabilir XML' else []
    return HTML(string=markup,url_fetcher=offline_fetch).write_pdf(stylesheets=styles),markup,mode

def read_documents(paths):
    for path in map(Path,paths):
        suffix=path.suffix.lower()
        if suffix=='.zip':
            with zipfile.ZipFile(path) as z:
                members=[m for m in z.infolist() if not m.is_dir() and Path(m.filename).suffix.lower() in ('.xml','.pdf')]
                if len(members)>MAX_ITEMS or sum(m.file_size for m in members)>128*1024*1024: raise ValueError('ZIP belge sayısı veya boyutu sınırı aşıyor.')
                for m in members:
                    if m.file_size>LIMIT: raise ValueError('ZIP içindeki belge 32 MB sınırını aşıyor.')
                    yield f'{path.name} / {Path(m.filename).name}',Path(m.filename).suffix.lower(),z.read(m)
        elif suffix in ('.xml','.pdf'):
            if path.stat().st_size>LIMIT: raise ValueError('Belge 32 MB sınırını aşıyor.')
            yield path.name,suffix,path.read_bytes()

def unique_path(folder,name):
    stem=Path(name.split(' / ')[-1]).stem
    p=Path(folder)/(stem+'.pdf'); i=2
    while p.exists(): p=Path(folder)/(f'{stem}_{i}.pdf'); i+=1
    return p

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('AçıkBelge  •  XML & PDF'); self.geometry('1120x760'); self.minsize(850,550); self.configure(bg='#eaf1f3')
        self.docs=[]; self.current=None; self.pdf=None; self.page=0; self.zoom=1.0; self.busy=False; self.jobs=Queue()
        style=ttk.Style(self); style.theme_use('clam'); style.configure('TButton',font=('TkDefaultFont',10),padding=(12,8)); style.configure('Accent.TButton',background='#087e83',foreground='white'); style.map('Accent.TButton',background=[('active','#05656b')]); style.configure('Treeview',rowheight=32,font=('TkDefaultFont',10)); style.configure('Treeview.Heading',padding=6)
        head=tk.Frame(self,bg='#102c3a',padx=20,pady=15); head.pack(fill='x'); tk.Label(head,text='AçıkBelge',font=('TkDefaultFont',21,'bold'),bg='#102c3a',fg='white').pack(side='left'); tk.Label(head,text='XML / PDF BELGE MERKEZİ   •   ÇEVRİMDIŞI',font=('TkDefaultFont',10),bg='#102c3a',fg='#a9dcd9').pack(side='right')
        toolbar=tk.Frame(self,bg='#eaf1f3',padx=12,pady=8); toolbar.pack(fill='x'); self.buttons=[]
        for text,cmd,accent in [('＋ Belge aç',self.open_files,True),('PDF kaydet',self.save_pdf,False),('HTML kaydet',self.save_html,False),('Toplu PDF',self.batch,False),('Listeyi temizle',self.clear,False)]:
            b=ttk.Button(toolbar,text=text,command=cmd,style='Accent.TButton' if accent else 'TButton'); b.pack(side='left',padx=3); self.buttons.append(b)
        pane=ttk.Panedwindow(self,orient='horizontal'); pane.pack(fill='both',expand=True,padx=15,pady=(0,8)); left=tk.Frame(pane,bg='white',padx=10,pady=10); right=tk.Frame(pane,bg='#dbe4e7'); pane.add(left,weight=1); pane.add(right,weight=3)
        tk.Label(left,text='BELGELER',bg='white',fg='#385362',font=('TkDefaultFont',11,'bold')).pack(anchor='w',pady=(0,8)); self.tree=ttk.Treeview(left,columns=('name','type'),show='headings',selectmode='browse'); self.tree.heading('name',text='Dosya'); self.tree.heading('type',text='Tür'); self.tree.column('name',width=200); self.tree.column('type',width=55,stretch=False); self.tree.pack(fill='both',expand=True); self.tree.bind('<<TreeviewSelect>>',self.select)
        nav=tk.Frame(right,bg='white',padx=8,pady=6); nav.pack(fill='x'); self.page_label=tk.StringVar(value='Belge yok'); ttk.Button(nav,text='‹',command=lambda:self.move(-1)).pack(side='left'); tk.Label(nav,textvariable=self.page_label,bg='white').pack(side='left',padx=10); ttk.Button(nav,text='›',command=lambda:self.move(1)).pack(side='left'); ttk.Button(nav,text='−',command=lambda:self.scale(-.2)).pack(side='right'); ttk.Button(nav,text='+',command=lambda:self.scale(.2)).pack(side='right')
        scroll=ttk.Frame(right); scroll.pack(fill='both',expand=True); self.canvas=tk.Canvas(scroll,bg='#dbe4e7',highlightthickness=0); sy=ttk.Scrollbar(scroll,orient='vertical',command=self.canvas.yview); sx=ttk.Scrollbar(scroll,orient='horizontal',command=self.canvas.xview); self.canvas.configure(yscrollcommand=sy.set,xscrollcommand=sx.set); sy.pack(side='right',fill='y'); sx.pack(side='bottom',fill='x'); self.canvas.pack(fill='both',expand=True); self.canvas.bind('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units')); self.canvas.create_text(250,110,text='Başlamak için XML, PDF veya ZIP açın',fill='#496572',font=('TkDefaultFont',14)); self.status=tk.StringVar(value='Hazır  •  Dosyalar cihazınızda kalır'); tk.Label(self,textvariable=self.status,anchor='w',bg='#eaf1f3',fg='#385362',padx=16,pady=6).pack(fill='x'); self.after(80,self.poll); self.protocol('WM_DELETE_WINDOW',self.destroy)
    def run_job(self,fn,done):
        if self.busy:return
        self.busy=True; self.status.set('İşleniyor…'); [b.configure(state='disabled') for b in self.buttons]
        def work():
            try:self.jobs.put((done,fn(),None))
            except Exception as e:self.jobs.put((done,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            done,value,error=self.jobs.get_nowait(); self.busy=False; [b.configure(state='normal') for b in self.buttons]
            if error:self.status.set('İşlem başarısız'); messagebox.showerror('AçıkBelge',error)
            else:
                try:done(value)
                except Exception as e:self.status.set('İşlem başarısız'); messagebox.showerror('AçıkBelge',str(e))
        except Empty:pass
        self.after(80,self.poll)
    def open_files(self):
        paths=filedialog.askopenfilenames(filetypes=[('Belgeler','*.xml *.pdf *.zip'),('Tümü','*')]);
        if paths:self.run_job(lambda:list(read_documents(paths)),self.add)
    def add(self,docs):
        for name,kind,data in docs:
            i=len(self.docs); self.docs.append((name,kind,data)); self.tree.insert('', 'end',iid=str(i),values=(name,kind[1:].upper()))
        self.status.set(f'{len(self.docs)} belge');
        if docs:self.tree.selection_set(str(len(self.docs)-len(docs)))
    def select(self,event=None):
        if self.busy or not self.tree.selection():return
        i=int(self.tree.selection()[0]); name,kind,data=self.docs[i]; self.current=None
        self.run_job(lambda:xml_pdf(data) if kind=='.xml' else (data,None,'PDF'),lambda r:self.show(i,r))
    def show(self,i,result):
        data,markup,mode=result; new=pdfium.PdfDocument(data)
        if self.pdf:self.pdf.close()
        self.pdf=new; self.current=(i,data,markup); self.page=0; self.zoom=1; self.draw(); self.status.set(f'{self.docs[i][0]}  •  {mode}')
        sel=self.tree.selection();
        if sel and int(sel[0])!=i:self.select()
    def draw(self):
        if not self.pdf or not len(self.pdf):return
        page=self.pdf[self.page]; bitmap=page.render(scale=self.zoom); image=bitmap.to_pil().copy(); bitmap.close(); page.close(); self.photo=ImageTk.PhotoImage(image); self.canvas.delete('all'); self.canvas.create_image(15,15,anchor='nw',image=self.photo); self.canvas.configure(scrollregion=(0,0,image.width+30,image.height+30)); self.canvas.yview_moveto(0); self.page_label.set(f'{self.page+1} / {len(self.pdf)}  •  %{round(self.zoom*100)}')
    def move(self,n):
        if self.pdf:self.page=max(0,min(len(self.pdf)-1,self.page+n)); self.draw()
    def scale(self,n):
        if self.pdf:self.zoom=max(.4,min(2.4,self.zoom+n)); self.draw()
    def save_pdf(self):
        if not self.current:return
        p=filedialog.asksaveasfilename(defaultextension='.pdf',filetypes=[('PDF','*.pdf')]);
        if p:Path(p).write_bytes(self.current[1]); self.status.set('PDF kaydedildi')
    def save_html(self):
        if not self.current or self.current[2] is None:return
        p=filedialog.asksaveasfilename(defaultextension='.html',filetypes=[('HTML','*.html')]);
        if p:Path(p).write_text(self.current[2],encoding='utf-8'); self.status.set('HTML kaydedildi • tarayıcıda açarken güvenilmeyen şablonlara dikkat edin')
    def batch(self):
        docs=[d for d in self.docs if d[1]=='.xml']; folder=filedialog.askdirectory() if docs else ''
        if not folder:return
        def work():
            good=0; errors=[]
            for name,_,data in docs:
                try:unique_path(folder,name).write_bytes(xml_pdf(data)[0]); good+=1
                except Exception as e:errors.append(f'{name}: {e}')
            return good,errors
        def done(result):
            good,errors=result; self.status.set(f'{good} PDF kaydedildi • {len(errors)} hata'); messagebox.showinfo('Toplu sonuç',self.status.get()+('\n'+'\n'.join(errors[:10]) if errors else ''))
        self.run_job(work,done)
    def clear(self):
        if self.pdf:self.pdf.close()
        self.docs.clear(); self.current=self.pdf=None; self.tree.delete(*self.tree.get_children()); self.canvas.delete('all'); self.page_label.set('Belge yok'); self.status.set('Hazır')

if __name__=='__main__':
    App().mainloop()
