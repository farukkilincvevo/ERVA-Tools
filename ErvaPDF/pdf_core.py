"""Local PDF operations; no network or original-file mutation."""
from pathlib import Path
from io import BytesIO
import os, re, tempfile
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

VERSION = "1.0.2"

def reader(path, password=""):
    r=PdfReader(path, strict=False)
    if r.is_encrypted and not r.decrypt(password):
        raise ValueError("PDF şifresi yanlış veya eksik.")
    return r

def indices(spec, count):
    """One-based ordered list/ranges, including descending ranges."""
    if count < 1: raise ValueError("Belge boş.")
    if not spec.strip(): return list(range(count))
    result=[]
    for part in spec.split(","):
        part=part.strip()
        if not re.fullmatch(r"\d+(?:\s*-\s*\d+)?",part):
            raise ValueError("Sayfa biçimi: 1,3-5,8 veya 5-1")
        values=[int(x.strip()) for x in part.split("-")]
        a,b=values[0],values[-1]
        if not (1<=a<=count and 1<=b<=count): raise ValueError(f"Sayfa 1–{count} arasında olmalı.")
        result.extend(i-1 for i in range(a,b+(1 if b>=a else -1),1 if b>=a else -1))
    if not result: raise ValueError("En az bir sayfa seçin.")
    return result

def safe_destination(dst, sources=()):
    dst=Path(dst)
    if any(dst.resolve()==Path(s).resolve() for s in sources):
        raise ValueError("Orijinal dosyanın üzerine yazılamaz.")
    return dst

def atomic_bytes(dst, content, sources=()):
    dst=safe_destination(dst,sources)
    if not dst.parent.is_dir(): raise ValueError("Hedef klasör bulunamadı.")
    fd,temp=tempfile.mkstemp(dir=dst.parent,prefix=".ervapdf-")
    try:
        with os.fdopen(fd,"wb") as f: f.write(content)
        os.replace(temp,dst)
    finally:
        if os.path.exists(temp): os.unlink(temp)
    return dst

def writer_bytes(w):
    b=BytesIO(); w.write(b); return b.getvalue()

def save(w,dst,sources=()):
    return atomic_bytes(dst,writer_bytes(w),sources)

def unique(folder, name):
    p=Path(folder)/name; i=2
    while p.exists():
        p=Path(folder)/(Path(name).stem+f"_{i}"+Path(name).suffix); i+=1
    return p

def merge(paths,dst,password=""):
    if not paths: raise ValueError("PDF ekleyin.")
    w=PdfWriter()
    for p in paths:
        w.append(reader(p,password),import_outline=True)
    return save(w,dst,paths)

def select_pages(src,dst,spec,password="",remove=False,rotation=0):
    r=reader(src,password); selected=indices(spec,len(r.pages))
    if remove:
        chosen=set(selected); selected=[i for i in range(len(r.pages)) if i not in chosen]
    if not selected: raise ValueError("Tüm sayfalar silinemez.")
    w=PdfWriter()
    if rotation:
        w.clone_document_from_reader(r)
        for i in set(selected): w.pages[i].rotate(rotation)
    else:
        for i in selected: w.add_page(r.pages[i])
    return save(w,dst,[src])

def split(src,folder,spec="",password=""):
    r=reader(src,password); outputs=[]
    for i in indices(spec,len(r.pages)):
        w=PdfWriter(); w.add_page(r.pages[i])
        outputs.append(save(w,unique(folder,f"{Path(src).stem}_{i+1:03d}.pdf"),[src]))
    return outputs

def compress(src,dst,password=""):
    r=reader(src,password); w=PdfWriter(clone_from=r)
    for p in w.pages:
        if p.get_contents() is not None: p.compress_content_streams()
    w.compress_identical_objects(remove_identicals=True,remove_orphans=True)
    data=writer_bytes(w); original=Path(src).read_bytes()
    # Preserve original if lossless rewriting is not smaller (unencrypted only).
    if not r.is_encrypted and len(data)>=len(original): data=original
    return atomic_bytes(dst,data,[src])

def encrypt(src,dst,new_password,password=""):
    if not new_password: raise ValueError("Yeni şifre boş olamaz.")
    w=PdfWriter(clone_from=reader(src,password))
    w.encrypt(new_password,algorithm="AES-256")
    return save(w,dst,[src])

def decrypt(src,dst,password=""):
    return save(PdfWriter(clone_from=reader(src,password)),dst,[src])

def font_name(text):
    if "ErvaUnicode" in pdfmetrics.getRegisteredFontNames(): return "ErvaUnicode"
    candidates=[
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf")
    ]
    for p in candidates:
        if Path(p).is_file():
            pdfmetrics.registerFont(TTFont("ErvaUnicode",p)); return "ErvaUnicode"
    if not text.isascii(): raise ValueError("Türkçe filigran için sistemde Arial veya DejaVu Sans gerekli.")
    return "Helvetica"

def stamp(src,dst,text="",password="",number=False):
    if not text.strip() and not number: raise ValueError("Filigran metni girin.")
    w=PdfWriter(clone_from=reader(src,password))
    for i,p in enumerate(w.pages):
        p.transfer_rotation_to_content()
        width,height=float(p.mediabox.width),float(p.mediabox.height)
        b=BytesIO(); c=canvas.Canvas(b,pagesize=(width,height))
        if number:
            c.setFillColorRGB(.25,.32,.36); c.setFont("Helvetica",10)
            c.drawCentredString(width/2,18,f"{i+1} / {len(w.pages)}")
        else:
            c.translate(width/2,height/2); c.rotate(32)
            c.setFillColorRGB(.10,.38,.43); c.setFillAlpha(.20)
            font=font_name(text)
            size=min(58,max(8,(width*.78)/max(1,pdfmetrics.stringWidth(text,font,1))))
            c.setFont(font,size); c.drawCentredString(0,0,text)
        c.save(); b.seek(0)
        overlay=PdfReader(b).pages[0]
        # Account for pages with nonzero media-box origins.
        p.merge_translated_page(overlay,float(p.mediabox.left),float(p.mediabox.bottom),over=True)
    return save(w,dst,[src])

def images_to_pdf(paths,dst):
    if not paths: raise ValueError("Görsel ekleyin.")
    images=[]
    try:
        for p in paths:
            with Image.open(p) as im:
                im=ImageOps.exif_transpose(im).convert("RGBA")
                white=Image.new("RGB",im.size,"white"); white.paste(im,mask=im.getchannel("A"))
                images.append(white)
        b=BytesIO(); images[0].save(b,format="PDF",save_all=True,append_images=images[1:],resolution=150)
        return atomic_bytes(dst,b.getvalue(),paths)
    finally:
        for im in images: im.close()

def render_images(src,folder,spec="",password="",dpi=150,fmt="PNG"):
    if not 72<=dpi<=300: raise ValueError("DPI 72–300 arasında olmalı.")
    if fmt not in ("PNG","JPEG"): raise ValueError("PNG veya JPEG seçin.")
    doc=pdfium.PdfDocument(str(src),password=password or None)
    outputs=[]
    try:
        for i in indices(spec,len(doc)):
            page=doc[i]
            try:
                width,height=page.get_size()
                scale=dpi/72
                if width*height*scale**2>40_000_000: raise ValueError("Görsel boyutu çok büyük; DPI azaltın.")
                bitmap=page.render(scale=scale)
                try:
                    im=bitmap.to_pil().convert("RGB")
                    b=BytesIO(); im.save(b,format=fmt); im.close()
                    out=unique(folder,f"{Path(src).stem}_{i+1:03d}."+("png" if fmt=="PNG" else "jpg"))
                    outputs.append(atomic_bytes(out,b.getvalue(),[src]))
                finally: bitmap.close()
            finally: page.close()
    finally: doc.close()
    return outputs

def extract_text(src,dst,spec="",password=""):
    r=reader(src,password); chunks=[]
    for i in indices(spec,len(r.pages)):
        chunks.append(f"--- Sayfa {i+1} ---\n"+(r.pages[i].extract_text() or ""))
    return atomic_bytes(dst,"\n\n".join(chunks).encode("utf-8"),[src])

def metadata(src,dst,password=""):
    w=PdfWriter(clone_from=reader(src,password))
    w.metadata=None
    # Remove document-level XMP; this is NOT comprehensive anonymization.
    w.root_object.pop("/Metadata",None)
    return save(w,dst,[src])
