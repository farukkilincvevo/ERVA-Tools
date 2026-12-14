"""ErvaArsiv — offline, content-addressed document vault and SQLite catalog."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile, BadZipFile

VERSION = "1.0.0"
BRAND = "ERVA Software Tools - Faruk KILINÇ"
BLOCK = 1024 * 1024
MAX_FILE = 4 * 1024**3
MAX_IMPORT_COUNT = 20000
MAX_EXTRACT_TEXT = 2 * 1024**2
MAX_META_TEXT = 5000
HASH_RE = re.compile(r"^[0-9a-f]{64}$")

class ArchiveError(Exception):
    pass


def data_home():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData"/"Local")))
        return base/"ERVA Software Tools"/"ErvaArsiv"
    if sys.platform == "darwin":
        return Path.home()/"Library"/"Application Support"/"ERVA Software Tools"/"ErvaArsiv"
    return Path(os.environ.get("XDG_DATA_HOME",str(Path.home()/".local"/"share")))/"ERVA Software Tools"/"ErvaArsiv"


def hash_file(path, cancel=None):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(BLOCK):
            if cancel is not None and cancel.is_set():
                raise InterruptedError("İşlem durduruldu.")
            h.update(block)
    return h.hexdigest()


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise InterruptedError("İşlem durduruldu.")


def source_stat(path):
    path = Path(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or path.is_symlink():
        raise ArchiveError("Sadece normal dosyalar içe aktarılabilir.")
    if st.st_size > MAX_FILE:
        raise ArchiveError("Dosya 4 GiB sınırını aşıyor.")
    return st


def file_kind(name):
    ext = Path(name).suffix.casefold()
    return {
        ".pdf":"PDF", ".docx":"Word", ".doc":"Word", ".xlsx":"Excel", ".xls":"Excel",
        ".csv":"Tablo", ".xml":"XML", ".txt":"Metin", ".json":"Metin",
        ".png":"Görsel", ".jpg":"Görsel", ".jpeg":"Görsel", ".webp":"Görsel",
        ".tif":"Görsel", ".tiff":"Görsel", ".bmp":"Görsel"
    }.get(ext,"Diğer")


def safe_label(text, limit=160):
    if not isinstance(text,str) or "\x00" in text or len(text)>limit:
        raise ArchiveError("Geçersiz meta veri.")
    return text.strip()


def safe_folder(text):
    name = safe_label(text,240).replace("\\","/")
    parts = name.split("/") if name else []
    if any(x in (".","..","") or ":" in x or x.endswith(".") for x in parts):
        raise ArchiveError("Geçersiz sanal klasör.")
    return "/".join(parts)


def safe_export_name(filename):
    # Output path is always a generated id plus a filename, never user-controlled directories.
    base = Path(filename.replace("\\","/")).name
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",base).strip(" .")
    devices={"CON","PRN","AUX","NUL"} | {f"COM{i}" for i in range(1,10)} | {f"LPT{i}" for i in range(1,10)}
    if not base or base.upper().split(".")[0] in devices:
        base = "belge"
    return base[:130]


def extract_text(path, ext=None, max_chars=MAX_EXTRACT_TEXT):
    """Extract only bounded readable text, never execute macros or remote content."""
    path=Path(path)
    ext=ext or path.suffix.lower()
    if path.stat().st_size > 40 * 1024 * 1024:
        return ""
    try:
        if ext in (".txt",".csv",".json",".md"):
            return path.read_bytes()[:max_chars].decode("utf-8-sig",errors="replace")[:max_chars]
        if ext == ".xml":
            if path.stat().st_size > 4 * 1024 * 1024:
                return ""
            from defusedxml import ElementTree as ET
            root=ET.fromstring(path.read_bytes())
            return " ".join(v.strip() for v in root.itertext() if v.strip())[:max_chars]
        if ext == ".pdf":
            from pypdf import PdfReader
            reader=PdfReader(str(path),strict=False)
            if reader.is_encrypted:
                return ""
            pages=[]
            for page in reader.pages[:60]:
                pages.append(page.extract_text() or "")
                if sum(map(len,pages)) >= max_chars:
                    break
            return "\n".join(pages)[:max_chars]
        if ext == ".docx":
            from defusedxml import ElementTree as ET
            with ZipFile(path) as doc:
                entry=doc.getinfo("word/document.xml")
                if entry.file_size > 5 * 1024 * 1024:
                    return ""
                data=doc.read(entry)
            root=ET.fromstring(data)
            return " ".join(t.text for t in root.iter() if t.tag.endswith("}t") and t.text)[:max_chars]
        if ext == ".xlsx":
            if path.stat().st_size > 25 * 1024 * 1024:
                return ""
            with ZipFile(path) as z:
                if len(z.infolist()) > 3000 or sum(i.file_size for i in z.infolist()) > 80*1024*1024:
                    return ""
            from openpyxl import load_workbook
            # The immutable SHA-named blob has no .xlsx extension: pass binary file handle.
            with path.open("rb") as source:
                book=load_workbook(source,read_only=True,data_only=True,keep_links=False)
                parts=[]
                limit=10000
                try:
                    for sheet in book:
                        parts.append(sheet.title)
                        for row in sheet.iter_rows(max_row=1500,max_col=60,values_only=True):
                            for val in row:
                                if val is not None:
                                    parts.append(str(val)[:500])
                                    limit-=1
                                    if limit<=0:
                                        break
                            if limit<=0:
                                break
                        if limit<=0:
                            break
                finally:
                    book.close()
            return " ".join(parts)[:max_chars]
    except Exception:
        # Failed optional text extraction never loses the binary original.
        return ""
    return ""


@contextmanager
def connection(path):
    con=sqlite3.connect(path,timeout=20)
    con.row_factory=sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=20000")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


class Archive:
    def __init__(self,root=None):
        self.root=Path(root or data_home()).absolute()
        if self.root.is_symlink():
            raise ArchiveError("Arşiv konumu sembolik bağlantı olamaz.")
        self.root.mkdir(parents=True,exist_ok=True)
        self.objects=self.root/"objects"
        self.objects.mkdir(exist_ok=True)
        self.staging=self.root/"staging"
        self.staging.mkdir(exist_ok=True)
        self.database=self.root/"catalog.sqlite"
        self.import_lock=threading.RLock()
        with connection(self.database) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS documents(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sha256 TEXT NOT NULL UNIQUE,
                bytes INTEGER NOT NULL,
                original_name TEXT NOT NULL,
                title TEXT NOT NULL,
                ext TEXT NOT NULL,
                kind TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT '',
                doc_year INTEGER,
                doc_month INTEGER,
                folder TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                content_text TEXT NOT NULL DEFAULT '',
                added_at TEXT NOT NULL,
                deleted INTEGER NOT NULL DEFAULT 0 CHECK(deleted IN (0,1))
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_archive_company ON documents(company,doc_year,doc_month)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_archive_folder ON documents(folder,deleted)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_archive_added ON documents(added_at)")

    def object_path(self,digest):
        if not isinstance(digest,str) or not HASH_RE.fullmatch(digest):
            raise ArchiveError("Geçersiz içerik özeti.")
        return self.objects/digest[:2]/digest

    def get(self,id,include_deleted=False):
        with connection(self.database) as db:
            r=db.execute("SELECT * FROM documents WHERE id=? AND (? OR deleted=0)",(int(id),int(include_deleted))).fetchone()
            return dict(r) if r else None

    def search(self,query="",company="",kind="",year="",month="",folder="",show_deleted=False,limit=2000):
        query=safe_label(query,200).casefold()
        clauses=["deleted=?"]
        args=[int(bool(show_deleted))]
        for column,value in (("company",company),("kind",kind),("folder",folder)):
            if value:
                clauses.append(column+"=?")
                args.append(safe_label(value,240))
        for column,value in (("doc_year",year),("doc_month",month)):
            if str(value).strip():
                clauses.append(column+"=?")
                args.append(int(value))
        if query:
            clauses.append("(lower(title) LIKE ? ESCAPE '\\' OR lower(original_name) LIKE ? ESCAPE '\\' OR lower(company) LIKE ? ESCAPE '\\' OR lower(tags) LIKE ? ESCAPE '\\' OR lower(content_text) LIKE ? ESCAPE '\\')")
            q="%"+query.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
            args.extend([q]*5)
        args.append(min(max(int(limit),1),5000))
        with connection(self.database) as db:
            rows=db.execute("SELECT id,title,kind,company,doc_year,doc_month,folder,tags,bytes,added_at,deleted,original_name FROM documents WHERE "+" AND ".join(clauses)+" ORDER BY id DESC LIMIT ?",args).fetchall()
            return [dict(r) for r in rows]

    def facets(self):
        with connection(self.database) as db:
            return {
                "company":[r[0] for r in db.execute("SELECT DISTINCT company FROM documents WHERE deleted=0 AND company<>'' ORDER BY company")],
                "kind":[r[0] for r in db.execute("SELECT DISTINCT kind FROM documents WHERE deleted=0 ORDER BY kind")],
                "folder":[r[0] for r in db.execute("SELECT DISTINCT folder FROM documents WHERE deleted=0 AND folder<>'' ORDER BY folder")],
                "counts":dict(db.execute("SELECT deleted,COUNT(*) FROM documents GROUP BY deleted").fetchall())
            }

    def import_file(self,source,company="",folder="",title="",cancel=None,progress=None):
        source=Path(source).absolute()
        if source.resolve().is_relative_to(self.root.resolve()):
            raise ArchiveError("Arşivin kendi depolama alanı tekrar içe aktarılamaz.")
        st=source_stat(source)
        company=safe_label(company)
        folder=safe_folder(folder)
        title=safe_label(title or source.stem,240)
        year,month=datetime.fromtimestamp(st.st_mtime).year,datetime.fromtimestamp(st.st_mtime).month
        pending=None
        with self.import_lock:
            try:
                fd,tmp=tempfile.mkstemp(prefix="doc-",suffix=".partial",dir=self.staging)
                pending=Path(tmp)
                sha=hashlib.sha256()
                size=0
                with os.fdopen(fd,"wb") as dst, source.open("rb") as src:
                    while block:=src.read(BLOCK):
                        check_cancel(cancel)
                        size+=len(block)
                        if size>MAX_FILE:
                            raise ArchiveError("Dosya sınırı aşıldı.")
                        sha.update(block)
                        dst.write(block)
                        if progress:
                            progress(size,st.st_size,source.name)
                    dst.flush()
                    os.fsync(dst.fileno())
                after=source_stat(source)
                if after.st_size!=st.st_size or after.st_mtime_ns!=st.st_mtime_ns or after.st_ino!=st.st_ino or after.st_dev!=st.st_dev:
                    raise ArchiveError("Kaynak dosya okuma sırasında değişti.")
                digest=sha.hexdigest()
                with connection(self.database) as db:
                    old=db.execute("SELECT id,deleted FROM documents WHERE sha256=?",(digest,)).fetchone()
                    if old:
                        if old["deleted"]:
                            db.execute("UPDATE documents SET deleted=0 WHERE id=?",(old["id"],))
                            return {"status":"restored","id":old["id"],"bytes":size}
                        return {"status":"duplicate","id":old["id"],"bytes":size}
                    path=self.object_path(digest)
                    path.parent.mkdir(parents=True,exist_ok=True)
                    if path.exists():
                        if path.is_symlink() or not path.is_file() or hash_file(path,cancel)!=digest:
                            raise ArchiveError("Arşivde aynı özetli bozuk içerik bulundu.")
                    else:
                        os.replace(pending,path)
                        pending=None
                    # Index the immutable stored bytes, never re-read a changing source.
                    text=extract_text(path,source.suffix.lower()) if source.suffix.lower() in {".txt",".csv",".json",".md",".xml",".pdf",".docx",".xlsx"} else ""
                    cursor=db.execute("""INSERT INTO documents(
                        sha256,bytes,original_name,title,ext,kind,company,doc_year,doc_month,folder,tags,notes,content_text,added_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (digest,size,source.name,title,source.suffix.lower(),file_kind(source.name),company,year,month,folder,"","",text,datetime.now().astimezone().isoformat()))
                    return {"status":"imported","id":cursor.lastrowid,"bytes":size}
            finally:
                if pending is not None:
                    pending.unlink(missing_ok=True)

    def import_folder(self,folder,company="",virtual_folder="",cancel=None,progress=None):
        folder=Path(folder).absolute()
        if folder.is_symlink() or not folder.is_dir():
            raise ArchiveError("Geçersiz içe aktarma klasörü.")
        resolved=folder.resolve()
        if self.root.resolve().is_relative_to(resolved) or resolved.is_relative_to(self.root.resolve()):
            raise ArchiveError("Arşiv deposunun kendisini içeren klasörler içe aktarılamaz.")
        sources=[]
        for parent,dirs,names in os.walk(folder,followlinks=False):
            check_cancel(cancel)
            for name in dirs:
                if (Path(parent)/name).is_symlink():
                    raise ArchiveError("Sembolik bağlantılı alt klasör aktarılamaz.")
            for name in names:
                p=Path(parent)/name
                source_stat(p)
                sources.append(p)
                if len(sources)>MAX_IMPORT_COUNT:
                    raise ArchiveError("Bir kerede 20.000 dosya sınırı aşıldı.")
        results={"imported":0,"duplicate":0,"restored":0,"files":len(sources),"bytes":0}
        for i,p in enumerate(sources,1):
            check_cancel(cancel)
            relative=p.relative_to(folder).parent
            group=safe_folder("/".join(x for x in (virtual_folder,folder.name,relative.as_posix() if relative != Path(".") else "") if x))
            outcome=self.import_file(p,company=company,folder=group,cancel=cancel)
            results[outcome["status"]]+=1
            results["bytes"]+=outcome["bytes"]
            if progress:
                progress(i,len(sources),p.name)
        return results

    def edit(self,id,**changes):
        allowed={"title","company","folder","tags","notes","kind","doc_year","doc_month"}
        if not changes or set(changes)-allowed:
            raise ArchiveError("Geçersiz düzenleme.")
        data={}
        for key,value in changes.items():
            if key in ("doc_year","doc_month"):
                v=int(value) if str(value).strip() else None
                if v is not None and not (1900<=v<=2200 if key=="doc_year" else 1<=v<=12):
                    raise ArchiveError("Tarih alanı geçersiz.")
                data[key]=v
            elif key=="folder":
                data[key]=safe_folder(value)
            else:
                data[key]=safe_label(value,MAX_META_TEXT if key=="notes" else 400)
        with connection(self.database) as db:
            columns=",".join(k+"=?" for k in data)
            r=db.execute("UPDATE documents SET "+columns+" WHERE id=? AND deleted=0",(*data.values(),int(id)))
            if r.rowcount!=1:
                raise ArchiveError("Belge bulunamadı.")

    def trash(self,id,restore=False):
        with connection(self.database) as db:
            r=db.execute("UPDATE documents SET deleted=? WHERE id=? AND deleted=?",
                         (0 if restore else 1,int(id),1 if restore else 0))
            if r.rowcount!=1:
                raise ArchiveError("Belge durumu değiştirilemedi.")

    def verify(self,ids=None,cancel=None,progress=None):
        with connection(self.database) as db:
            if ids is None:
                rows=db.execute("SELECT id,sha256,bytes FROM documents").fetchall()
            else:
                keys=[int(i) for i in ids]
                if not keys:
                    return {"checked":0,"errors":[]}
                rows=db.execute("SELECT id,sha256,bytes FROM documents WHERE id IN ("+",".join("?" for _ in keys)+")",keys).fetchall()
        errors=[]
        for pos,row in enumerate(rows,1):
            check_cancel(cancel)
            try:
                p=self.object_path(row["sha256"])
                if p.is_symlink() or not p.is_file() or p.stat().st_size!=row["bytes"] or hash_file(p,cancel)!=row["sha256"]:
                    errors.append({"id":row["id"],"error":"Dosya eksik veya SHA-256 uyuşmuyor."})
            except (OSError,ArchiveError) as e:
                errors.append({"id":row["id"],"error":str(e)})
            if progress:
                progress(pos,len(rows),str(row["id"]))
        return {"checked":len(rows),"errors":errors}

    def export_file(self,id,destination,verify=True,cancel=None):
        doc=self.get(id)
        if not doc:
            raise ArchiveError("Belge bulunamadı.")
        dest=Path(destination).absolute()
        if dest.is_symlink() or not dest.is_dir():
            raise ArchiveError("Hedef klasör bulunamadı.")
        path=self.object_path(doc["sha256"])
        if path.is_symlink() or not path.is_file():
            raise ArchiveError("Orijinal dosya eksik.")
        if verify and hash_file(path,cancel)!=doc["sha256"]:
            raise ArchiveError("SHA-256 hatası; dışa aktarma durduruldu.")
        filename=safe_export_name(doc["original_name"])
        target=dest/filename
        i=2
        while target.exists():
            target=dest/(Path(filename).stem+f" ({i})"+Path(filename).suffix)
            i+=1
        fd,temp=tempfile.mkstemp(prefix=".erva-export-",dir=dest)
        try:
            with os.fdopen(fd,"wb") as output,path.open("rb") as src:
                while block:=src.read(BLOCK):
                    check_cancel(cancel)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
            if hash_file(temp,cancel)!=doc["sha256"]:
                raise ArchiveError("Kopyalanan dosyanın özeti uyuşmuyor.")
            os.replace(temp,target)
            return target
        finally:
            Path(temp).unlink(missing_ok=True)

    def export_backup(self,destination,cancel=None,progress=None):
        """Verified, non-destructive export in unique directory with JSON metadata."""
        destination=Path(destination).absolute()
        if not destination.is_dir() or destination.is_symlink():
            raise ArchiveError("Geçersiz yedek hedefi.")
        with connection(self.database) as db:
            docs=[dict(r) for r in db.execute("SELECT * FROM documents WHERE deleted=0 ORDER BY id")]
        stage=Path(tempfile.mkdtemp(prefix=".ErvaArsiv-backup-",dir=destination))
        final=destination/("ErvaArsiv-Yedek-"+datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+os.urandom(3).hex())
        try:
            output=stage/"files"
            output.mkdir()
            manifest={"format":"ErvaArsiv-backup-v1","version":VERSION,"documents":[]}
            for n,doc in enumerate(docs,1):
                check_cancel(cancel)
                src=self.object_path(doc["sha256"])
                if src.is_symlink() or not src.is_file() or hash_file(src,cancel)!=doc["sha256"]:
                    raise ArchiveError("Belge bozuk; yedek iptal edildi: "+doc["original_name"])
                safe=safe_export_name(doc["original_name"])
                filename=f"{doc['id']:08d}-{safe}"
                target=output/filename
                with src.open("rb") as inp,target.open("xb") as dst:
                    while block:=inp.read(BLOCK):
                        check_cancel(cancel)
                        dst.write(block)
                if hash_file(target,cancel)!=doc["sha256"]:
                    raise ArchiveError("Yedek hash doğrulaması başarısız.")
                manifest["documents"].append({k:v for k,v in doc.items() if k!="content_text"} | {"file":filename})
                if progress:
                    progress(n,len(docs),filename)
            (stage/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
            os.replace(stage,final)
            return {"path":str(final),"files":len(docs)}
        finally:
            if stage.exists():
                shutil.rmtree(stage)

    def restore_backup(self,folder,cancel=None,progress=None):
        folder=Path(folder).absolute()
        if not folder.is_dir() or folder.is_symlink():
            raise ArchiveError("Yedek klasörü geçersiz.")
        manifest=folder/"manifest.json"
        if manifest.is_symlink() or manifest.stat().st_size>20*1024*1024:
            raise ArchiveError("Yedek manifesti boyut sınırını aşıyor.")
        data=json.loads(manifest.read_text(encoding="utf-8"))
        if data.get("format")!="ErvaArsiv-backup-v1" or not isinstance(data.get("documents"),list) or len(data["documents"])>MAX_IMPORT_COUNT:
            raise ArchiveError("Yedek biçimi geçersiz.")
        # Verify all files first, so a damaged later entry cannot cause a partial restore.
        if (folder/"files").is_symlink() or not (folder/"files").is_dir():
            raise ArchiveError("Yedek dosya klasörü geçersiz.")
        verified=[]
        seen=set()
        for item in data["documents"]:
            check_cancel(cancel)
            if not isinstance(item,dict) or not isinstance(item.get("file"),str):
                raise ArchiveError("Geçersiz yedek girdisi.")
            name=item["file"]
            if name!=Path(name).name or name in ("",".","..") or "\\" in name or ":" in name or name.casefold() in seen:
                raise ArchiveError("Yedek içinde güvensiz/tekrarlanan dosya yolu.")
            seen.add(name.casefold())
            digest=item.get("sha256")
            if not isinstance(digest,str) or not HASH_RE.fullmatch(digest):
                raise ArchiveError("Geçersiz SHA-256.")
            path=folder/"files"/name
            if path.is_symlink() or not path.is_file() or type(item.get("bytes")) is not int or path.stat().st_size!=item["bytes"] or hash_file(path,cancel)!=digest:
                raise ArchiveError("Yedek doğrulaması başarısız: "+name)
            verified.append((item,path))
        restored=duplicate=0
        for idx,(item,path) in enumerate(verified,1):
            check_cancel(cancel)
            name=item["file"]
            outcome=self.import_file(path,cancel=cancel,title=item.get("title",""))
            if outcome["status"]=="imported":
                self.edit(outcome["id"],title=item.get("title",""),company=item.get("company",""),
                          folder=item.get("folder",""),kind=item.get("kind","Diğer"),
                          doc_year=item.get("doc_year") or "",doc_month=item.get("doc_month") or "",
                          tags=item.get("tags",""),notes=item.get("notes",""))
                # Restore original name for export and correct binary type.
                with connection(self.database) as db:
                    original=safe_export_name(item.get("original_name","belge"))
                    db.execute("UPDATE documents SET original_name=?,ext=? WHERE id=?",
                               (original,Path(original).suffix.lower(),outcome["id"]))
                restored+=1
            else:
                duplicate+=1
            if progress:
                progress(idx,len(data["documents"]),name)
        return {"imported":restored,"duplicate":duplicate}


def ocr_image(path,lang="tur+eng"):
    """Explicit opt-in OCR, requires installed Tesseract executable; no remote upload."""
    path=Path(path)
    if path.suffix.lower() not in (".png",".jpg",".jpeg",".tif",".tiff",".bmp",".webp"):
        raise ArchiveError("OCR yalnız görsel belgeler için destekleniyor.")
    exe=shutil.which("tesseract")
    if exe is None:
        raise ArchiveError("Tesseract OCR sistemde yüklü değil.")
    if path.stat().st_size>30*1024*1024:
        raise ArchiveError("OCR görüntüsü 30 MiB sınırını aşıyor.")
    try:
        r=subprocess.run([exe,str(path),"stdout","-l",lang],capture_output=True,timeout=90,check=False)
    except subprocess.TimeoutExpired as e:
        raise ArchiveError("OCR zaman aşımına uğradı.") from e
    if r.returncode!=0:
        raise ArchiveError("OCR dil paketi veya görüntü hatası. Tesseract tur/eng dilini denetleyin.")
    return r.stdout.decode("utf-8",errors="replace")[:MAX_EXTRACT_TEXT]


def update_ocr_text(archive,id,lang="tur+eng"):
    doc=archive.get(id)
    if not doc:
        raise ArchiveError("Belge yok.")
    path=archive.object_path(doc["sha256"])
    if hash_file(path)!=doc["sha256"]:
        raise ArchiveError("Belge bütünlüğü bozuk; OCR durduruldu.")
    # Encrypted/hash-only blob has no extension; Tesseract accepts input file by content.
    if doc["ext"] not in (".png",".jpg",".jpeg",".tif",".tiff",".bmp",".webp"):
        raise ArchiveError("OCR yalnız görseller için.")
    if shutil.which("tesseract") is None:
        raise ArchiveError("Tesseract kurulu değil.")
    try:
        result=subprocess.run(["tesseract",str(path),"stdout","-l",lang],capture_output=True,timeout=90,check=False)
    except subprocess.TimeoutExpired as e:
        raise ArchiveError("OCR zaman aşımına uğradı.") from e
    if result.returncode!=0:
        raise ArchiveError("OCR çalışmadı: Tesseract/dil paketi kontrolü gerekli.")
    text=result.stdout.decode("utf-8",errors="replace")[:MAX_EXTRACT_TEXT]
    with connection(archive.database) as db:
        db.execute("UPDATE documents SET content_text=? WHERE id=? AND deleted=0",(text,int(id)))
    return len(text)
