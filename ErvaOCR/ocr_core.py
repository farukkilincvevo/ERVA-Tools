"""Offline OCR engine, document rasterization and safe exports."""
from __future__ import annotations
import csv
import io
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median
from PIL import Image, ImageOps, ImageFilter
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from docx import Document

VERSION="1.0.3"
LANGS={"Türkçe":"tur","İngilizce":"eng","Almanca":"deu","Arapça":"ara"}
EXTS={".pdf",".png",".jpg",".jpeg",".tif",".tiff",".bmp",".webp"}
MAX_PAGES=300
MAX_PIXELS=24_000_000
MAX_FILE=200*1024*1024
Image.MAX_IMAGE_PIXELS=MAX_PIXELS

@dataclass
class Options:
    languages:str="tur+eng"
    dpi:int=300
    psm:int=3
    enhance:bool=True
    binary:bool=False
    deskew:bool=False
    rotation:int=0

@dataclass
class Page:
    text:str
    words:list
    pdf:Path
    image:Path
    confidence:float

@dataclass
class Result:
    source:Path
    pages:list
    @property
    def text(self):
        return "\n\n".join(p.text.rstrip() for p in self.pages)
    @property
    def confidence(self):
        v=[w["conf"] for p in self.pages for w in p.words]
        return mean(v) if v else 0.0

def engine():
    root=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
    exe=root/"engine"/("tesseract.exe" if os.name=="nt" else "tesseract")
    data=root/"engine"/"tessdata"
    if exe.is_file():return str(exe),str(data)
    exe=os.environ.get("ERVAOCR_TESSERACT") or shutil.which("tesseract")
    if not exe and os.name=="nt":
        for path in [Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Tesseract-OCR"/"tesseract.exe"]:
            if path.is_file():exe=str(path);break
    if not exe:raise RuntimeError("Tesseract bulunamadı. README'deki işletim sistemi kurulumunu uygulayın.")
    return exe,os.environ.get("ERVAOCR_TESSDATA") or None

def run_engine(args,timeout=180):
    exe,data=engine()
    cmd=[exe]
    if data:cmd.extend(["--tessdata-dir",data])
    cmd.extend(args)
    env=os.environ.copy()
    if getattr(sys,"frozen",False) and os.name!="nt":
        for k in ("LD_LIBRARY_PATH","DYLD_LIBRARY_PATH"):
            original=env.get(k+"_ORIG")
            if original is None:env.pop(k,None)
            else:env[k]=original
    kw={"stdout":subprocess.PIPE,"stderr":subprocess.PIPE,"timeout":timeout,"env":env}
    if os.name=="nt":kw["creationflags"]=subprocess.CREATE_NO_WINDOW
    # A frozen Windows application changes DLL search path. Clear it for
    # the separately bundled native executable, and restore after launch.
    if os.name=="nt" and getattr(sys,"frozen",False):
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:p=subprocess.run(cmd,**kw)
        finally:ctypes.windll.kernel32.SetDllDirectoryW(str(sys._MEIPASS))
    else:p=subprocess.run(cmd,**kw)
    if p.returncode:raise RuntimeError(p.stderr.decode("utf-8","replace")[-1800:])
    return p.stdout.decode("utf-8","replace")

def available_languages():
    return set(run_engine(["--list-langs"],30).splitlines()[1:])

def limit_image(im):
    if im.width*im.height>MAX_PIXELS:
        raise ValueError("Görüntü 24 milyon piksel sınırını aşıyor.")
    im=ImageOps.exif_transpose(im)
    if im.mode in ("RGBA","LA") or "transparency" in im.info:
        rgba=im.convert("RGBA");bg=Image.new("RGBA",rgba.size,"white");bg.alpha_composite(rgba);return bg.convert("RGB")
    return im.convert("RGB")

def iter_images(path,dpi=300):
    path=Path(path)
    if path.stat().st_size>MAX_FILE:raise ValueError("Dosya 200 MB sınırını aşıyor.")
    if path.suffix.lower()==".pdf":
        doc=pdfium.PdfDocument(path)
        try:
            if len(doc)>MAX_PAGES:raise ValueError("En fazla 300 sayfa desteklenir.")
            for i in range(len(doc)):
                p=doc[i]
                try:
                    w,h=p.get_size();scale=min(dpi/72,(MAX_PIXELS/max(1,w*h))**.5*.99)
                    bm=p.render(scale=scale)
                    try:yield limit_image(bm.to_pil().copy()),round(scale*72)
                    finally:bm.close()
                finally:p.close()
        finally:doc.close()
    else:
        with Image.open(path) as f:
            if getattr(f,"n_frames",1)>MAX_PAGES:raise ValueError("En fazla 300 sayfa desteklenir.")
            for i in range(getattr(f,"n_frames",1)):
                f.seek(i);yield limit_image(f.copy()),dpi

def auto_deskew(im):
    # Small-angle correction using horizontal projection variance.
    sample=ImageOps.grayscale(im.copy());sample.thumbnail((900,900))
    sample=sample.point(lambda x:255 if x<155 else 0)
    best=0;score=-1
    for a in range(-5,6):
        test=sample.rotate(a,expand=False,fillcolor=0)
        w,h=test.size;hist=[]
        raw=test.tobytes()
        for y in range(h):hist.append(sum(raw[y*w:(y+1)*w])/255)
        avg=mean(hist);v=sum((x-avg)**2 for x in hist)
        if v>score:best=a;score=v
    return im.rotate(best,expand=True,fillcolor="white",resample=Image.Resampling.BICUBIC) if best else im

def preprocess(im,opt):
    im=limit_image(im)
    if opt.rotation:im=im.rotate(opt.rotation,expand=True,fillcolor="white")
    if opt.deskew:im=auto_deskew(im)
    if opt.enhance:im=ImageOps.autocontrast(ImageOps.grayscale(im)).filter(ImageFilter.SHARPEN)
    if opt.binary:im=ImageOps.grayscale(im).point(lambda x:0 if x<170 else 255)
    return im

def parse_words(path):
    words=[]
    with Path(path).open(encoding="utf-8",newline="") as f:
        for r in csv.DictReader(f,delimiter="\t",quoting=csv.QUOTE_NONE):
            if r.get("level")!="5" or not (r.get("text") or "").strip():continue
            try:
                words.append({**{k:int(r[k]) for k in ("block_num","par_num","line_num","left","top","width","height")},"conf":float(r["conf"]),"text":r["text"]})
            except (ValueError,KeyError):continue
    return words

def recognize(path,options,work,progress=lambda _:None,cancel=lambda:False):
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    missing=set(options.languages.split("+"))-available_languages()
    if missing:raise ValueError("Eksik OCR dil dosyası: "+", ".join(sorted(missing)))
    pages=[]
    for i,(image,dpi) in enumerate(iter_images(path,options.dpi),1):
        if cancel():raise InterruptedError("İşlem iptal edildi.")
        progress(f"{Path(path).name} • sayfa {i}")
        image=preprocess(image,options)
        target=work/f"page-{i:04d}";png=target.with_suffix(".png")
        image.save(png,dpi=(dpi,dpi))
        # Options precede output configs; explicit tessdata handled in engine.
        run_engine([str(png),str(target),"-l",options.languages,"--dpi",str(dpi),"--psm",str(options.psm),"txt","pdf","tsv"])
        words=parse_words(target.with_suffix(".tsv"))
        pages.append(Page(target.with_suffix(".txt").read_text(encoding="utf-8"),words,target.with_suffix(".pdf"),png,mean(w["conf"] for w in words) if words else 0.0))
    if not pages:raise ValueError("Okunabilir sayfa bulunamadı.")
    return Result(Path(path),pages)

def estimated_rows(words):
    # Align words by vertical center then split at unusually wide horizontal gaps.
    # This is a heuristic, not a semantic or merged-cell table detector.
    if not words:return []
    h=max(1,median(w["height"] for w in words));groups=[]
    for w in sorted(words,key=lambda x:(x["top"]+x["height"]/2,x["left"])):
        y=w["top"]+w["height"]/2
        if not groups or abs(y-groups[-1][0])>h*.65:groups.append([y,[w]])
        else:groups[-1][1].append(w)
    out=[]
    for _,group in groups:
        group.sort(key=lambda w:w["left"]);row=[];last=None
        for w in group:
            if last is None or w["left"]-last>h*1.45:row.append(w["text"])
            else:row[-1]+=" "+w["text"]
            last=w["left"]+w["width"]
        out.append(row)
    return out

def save_result(result,dest,kind,text_override=None):
    dest=Path(dest);text=result.text if text_override is None else text_override
    if dest.resolve()==result.source.resolve():raise ValueError("Kaynak dosyanın üzerine yazılamaz.")
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=dest.suffix,delete=False) as tmp:f=Path(tmp.name)
    try:
        if kind=="txt":f.write_text(text,encoding="utf-8")
        elif kind=="docx":
            d=Document()
            for line in text.splitlines():d.add_paragraph(line)
            d.save(f)
        elif kind=="pdf":
            writer=PdfWriter()
            for p in result.pages:writer.append(str(p.pdf))
            try:
                with f.open("wb") as stream:writer.write(stream)
            finally:writer.close()
        elif kind=="xlsx":
            wb=Workbook();ws=wb.active;ws.title="OCR kelimeleri"
            ws.append(["Sayfa","Metin","Güven (%)","X","Y","Genişlik","Yükseklik"])
            for n,p in enumerate(result.pages,1):
                for w in p.words:
                    ws.append([n,w["text"],w["conf"],w["left"],w["top"],w["width"],w["height"]])
                s=wb.create_sheet(f"Tahmini tablo {n}")
                for row in estimated_rows(p.words):s.append(row)
            for s in wb:
                for row in s.iter_rows():
                    for cell in row:
                        if isinstance(cell.value,str):cell.data_type="s"
                s.freeze_panes="A2"
            for c in ws[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="087E83")
            ws.column_dimensions["B"].width=36;ws.auto_filter.ref=ws.dimensions
            wb.save(f);wb.close()
        else:raise ValueError("Desteklenmeyen çıktı.")
        f.replace(dest)
    finally:f.unlink(missing_ok=True)

def unique_path(folder,name,ext):
    base=Path(name).stem;p=Path(folder)/(base+"."+ext);n=2
    while p.exists():p=Path(folder)/(f"{base}_{n}."+ext);n+=1
    return p
