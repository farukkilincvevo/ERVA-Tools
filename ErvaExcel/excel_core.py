"""Local, tabular spreadsheet operations. Never edit an input workbook."""
from __future__ import annotations
import csv
import math
import re
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
import xlrd

MAX_ROWS = 200_000
MAX_COLS = 250
MAX_BYTES = 100 * 1024 * 1024
MAX_CELLS = 2_000_000
@dataclass
class Table:
    headers: list
    rows: list
    def __post_init__(self):
        if not self.headers or len(self.headers) > MAX_COLS or len(self.rows) > MAX_ROWS:
            raise ValueError("Tablo boyutu desteklenen sınırın dışında.")
        if len(self.headers) * len(self.rows) > MAX_CELLS:
            raise ValueError("Tablo 2 milyon hücre sınırını aşıyor.")
        if len(set(self.headers)) != len(self.headers):
            raise ValueError("Sütun başlıkları benzersiz olmalı.")
        if any(len(r) != len(self.headers) for r in self.rows):
            raise ValueError("Satır boyutu başlıklarla uyuşmuyor.")

def is_blank(v):
    return v is None or isinstance(v,str) and not v.strip()

def normalize(v):
    if isinstance(v, float):
        if not math.isfinite(v):return str(v)
        if v.is_integer():return int(v)
    if isinstance(v, (datetime, date)): return v.isoformat()
    return v

def table_from_rows(raw):
    it=iter(raw)
    first=next(it,None)
    if first is None: raise ValueError("Sayfa boş.")
    headers=[]; used=set()
    for i,v in enumerate(first):
        base=str(v).strip() if not is_blank(v) else f"Sütun {i+1}"
        name=base; n=2
        while name in used:
            name=f"{base} ({n})"; n+=1
        headers.append(name); used.add(name)
    rows=[]
    for r in it:
        if len(r)>len(headers): raise ValueError("Başlıktan daha geniş satır bulundu.")
        row=list(r)+[None]*(len(headers)-len(r))
        rows.append([normalize(v) for v in row])
        if len(rows)>MAX_ROWS or len(rows)*len(headers)>MAX_CELLS:
            raise ValueError("Tablo boyutu sınırı aşıldı.")
    return Table(headers, rows)

def check_file(path):
    p=Path(path)
    if p.stat().st_size>MAX_BYTES: raise ValueError("Dosya 100 MB sınırını aşıyor.")
    if p.suffix.lower() in (".xlsx",".xlsm"):
        with zipfile.ZipFile(p) as z:
            if sum(x.file_size for x in z.infolist())>500*1024*1024:
                raise ValueError("Açılmış çalışma kitabı boyutu 500 MB sınırını aşıyor.")
    return p

def sheet_names(path):
    p=check_file(path); ext=p.suffix.lower()
    if ext in (".xlsx",".xlsm"):
        w=load_workbook(p,read_only=True,data_only=True,keep_links=False)
        try:return w.sheetnames
        finally:w.close()
    if ext==".xls":
        w=xlrd.open_workbook(str(p),on_demand=True)
        try:return w.sheet_names()
        finally:w.release_resources()
    if ext==".csv":return ["CSV"]
    raise ValueError("Desteklenen biçimler: XLSX, XLSM, XLS, CSV.")

def read_table(path,sheet=None):
    p=check_file(path); ext=p.suffix.lower()
    if ext in (".xlsx",".xlsm"):
        w=load_workbook(p,read_only=True,data_only=True,keep_links=False)
        try:
            s=w[sheet or w.sheetnames[0]]
            if (s.max_column or 0)>MAX_COLS or (s.max_row or 0)>MAX_ROWS+1:
                raise ValueError("Sayfa boyutu sınırı aşıldı.")
            return table_from_rows(s.iter_rows(values_only=True))
        finally:w.close()
    if ext==".xls":
        w=xlrd.open_workbook(str(p),on_demand=True)
        try:
            s=w.sheet_by_name(sheet or w.sheet_names()[0])
            if s.nrows>MAX_ROWS+1 or s.ncols>MAX_COLS:raise ValueError("Sayfa boyutu sınırı aşıldı.")
            def row(i):
                out=[]
                for c in s.row(i):
                    if c.ctype==xlrd.XL_CELL_DATE: out.append(xlrd.xldate_as_datetime(c.value,w.datemode))
                    elif c.ctype==xlrd.XL_CELL_BOOLEAN:out.append(bool(c.value))
                    else:out.append(c.value)
                return out
            return table_from_rows(row(i) for i in range(s.nrows))
        finally:w.release_resources()
    if ext==".csv":
        for enc in ("utf-8-sig","cp1254","cp1252"):
            try:
                with p.open(encoding=enc,newline="") as f:
                    sample=f.read(8192);f.seek(0)
                    try: dialect=csv.Sniffer().sniff(sample,delimiters=",;\t|")
                    except csv.Error:dialect=csv.excel
                    return table_from_rows(csv.reader(f,dialect))
            except UnicodeDecodeError:continue
        raise ValueError("CSV kodlaması okunamadı.")
    raise ValueError("Desteklenmeyen dosya.")

def indices(t,cols):
    if not cols:return list(range(len(t.headers)))
    try:return [t.headers.index(c) for c in cols]
    except ValueError as e:raise ValueError("Seçilen sütun tabloda bulunamadı.") from e

def key(row,ix):
    return tuple((type(row[i]).__name__,row[i]) for i in ix)

def select(t,cols):
    ix=indices(t,cols)
    return Table([t.headers[i] for i in ix],[[r[i] for i in ix] for r in t.rows])

def merge(tables):
    heads=list(dict.fromkeys(h for t in tables for h in t.headers))
    rows=[]
    for t in tables:
        pos={h:i for i,h in enumerate(t.headers)}
        rows.extend([[r[pos[h]] if h in pos else None for h in heads] for r in t.rows])
        if len(rows)>MAX_ROWS or len(rows)*len(heads)>MAX_CELLS:raise ValueError("Birleşik tablo sınırı aşıldı.")
    return Table(heads,rows)

def duplicates(t,cols=None,remove=False):
    ix=indices(t,cols); counts=Counter(key(r,ix) for r in t.rows)
    seen=set(); rows=[]
    for r in t.rows:
        k=key(r,ix)
        if (remove and k not in seen) or (not remove and counts[k]>1):rows.append(r)
        seen.add(k)
    return Table(t.headers,rows)

def compare(a,b,cols):
    if not cols:raise ValueError("Karşılaştırma için en az bir ortak anahtar sütun seçin.")
    ia,ib=indices(a,cols),indices(b,cols)
    aa=defaultdict(list);bb=defaultdict(list)
    for i,r in enumerate(a.rows,2):aa[key(r,ia)].append((i,r))
    for i,r in enumerate(b.rows,2):bb[key(r,ib)].append((i,r))
    common=[h for h in a.headers if h in b.headers and h not in cols]
    out=[]
    for k in dict.fromkeys([*aa,*bb]):
        x,y=aa[k],bb[k]; raw=[v for _,v in k]
        if any(is_blank(v) for v in raw):status="Boş anahtar"
        elif len(x)>1 or len(y)>1:status="Mükerrer anahtar"
        elif not x:status="Yalnız ikinci"
        elif not y:status="Yalnız birinci"
        else:
            diffs=[h for h in common if x[0][1][a.headers.index(h)]!=y[0][1][b.headers.index(h)]]
            status="Farklı" if diffs else "Eşit"
        base=raw+[status,", ".join(str(i) for i,_ in x),", ".join(str(i) for i,_ in y)]
        if status=="Farklı":
            for h in diffs:out.append(base+[h,x[0][1][a.headers.index(h)],y[0][1][b.headers.index(h)]])
        else:out.append(base+[None,None,None])
    reserved=set(cols); extra=[]
    for h in ["Durum","1. satır","2. satır","Farklı sütun","1. değer","2. değer"]:
        while h in reserved:h="_"+h
        extra.append(h);reserved.add(h)
    return Table(cols+extra,out)

def clean(t,trim=False,empty=False,fill=None,replace=None,case=None):
    rows=[]
    for r in t.rows:
        if empty and all(is_blank(v) for v in r):continue
        nr=[]
        for v in r:
            if is_blank(v) and fill is not None:v=fill
            if isinstance(v,str):
                if trim:v=v.strip()
                if replace:v=v.replace(*replace)
                if case=="upper":v=v.upper()
                if case=="lower":v=v.lower()
            nr.append(v)
        rows.append(nr)
    return Table(t.headers,rows)

def filter_rows(t,col,query):
    i=indices(t,[col])[0]
    return Table(t.headers,[r for r in t.rows if query.casefold() in str(r[i] if r[i] is not None else "").casefold()])

def sort_rows(t,col,reverse=False):
    i=indices(t,[col])[0]
    def k(r):
        v=r[i]
        if isinstance(v,(int,float)) and not isinstance(v,bool):return (0,v)
        return (1,str(v).casefold())
    nonblank=[r for r in t.rows if not is_blank(r[i])]
    return Table(t.headers,sorted(nonblank,key=k,reverse=reverse)+[r for r in t.rows if is_blank(r[i])])

def summarize(t,col):
    i=indices(t,[col])[0]; groups={}
    for r in t.rows:
        v=r[i]; k=key(r,[i]);groups[k]=groups.get(k,0)+1
    return Table([col,"Adet" if col!="Adet" else "Kayıt sayısı"],[[k[0][1],n] for k,n in groups.items()])

def split(t,col):
    i=indices(t,[col])[0];groups={}
    for r in t.rows:
        k=key(r,[i]);groups.setdefault(k,[]).append(r)
    if not groups:return {"Sonuç":t}
    if len(groups)>200:raise ValueError("En fazla 200 çıktı sayfası oluşturulabilir.")
    out={}
    for k,rows in groups.items():
        v=k[0][1];base=str(v) if not is_blank(v) else "Boş";name=base;n=2
        while name in out:name=f"{base} ({n})";n+=1
        out[name]=Table(t.headers,rows)
    return out

def safe_sheet(name,used):
    base=re.sub(r"[\[\]:*?/\\]","_",str(name)).strip("'")[:31] or "Sayfa"
    n=base;i=2
    while n.casefold() in used:
        suffix=f"_{i}"; n=base[:31-len(suffix)]+suffix;i+=1
    used.add(n.casefold());return n

def safe_text(v):
    return ILLEGAL_CHARACTERS_RE.sub("",v) if isinstance(v,str) else v

def write_xlsx(path,tables):
    w=Workbook();w.remove(w.active);used=set()
    for name,t in tables.items():
        s=w.create_sheet(safe_sheet(name,used));s.append(t.headers)
        for r in t.rows:s.append([safe_text(v) for v in r])
        # Force text cells to remain text; never execute imported formulas.
        for row in s.iter_rows():
            for c in row:
                if isinstance(c.value,str):c.data_type="s"
        for c in s[1]:
            c.fill=PatternFill("solid",fgColor="087E83");c.font=Font(color="FFFFFF",bold=True)
            c.alignment=Alignment(vertical="center")
        s.freeze_panes="A2";s.auto_filter.ref=s.dimensions;s.row_dimensions[1].height=24
        for j,h in enumerate(t.headers,1):
            width=max([len(h)]+[len(str(r[j-1] or "")) for r in t.rows[:100]])
            s.column_dimensions[get_column_letter(j)].width=min(55,max(12,width+3))
    if not w.worksheets:raise ValueError("Çıktı sayfası yok.")
    w.save(path);w.close()

def write_csv(path,t):
    def cell(v):
        # CSV has no types. Neutralize formula-like text for spreadsheet apps.
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):return "'"+v
        return v
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";");w.writerow([cell(h) for h in t.headers])
        w.writerows([cell(v) for v in r] for r in t.rows)
