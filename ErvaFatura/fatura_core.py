"""ERVA Software Tools - Faruk KILINÇ. Local UBL-TR invoice analysis."""
from __future__ import annotations
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from datetime import date
from collections import defaultdict
import csv
import hashlib
import io
import zipfile
import tempfile
from lxml import etree
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

VERSION="1.0.2"
MAX_FILE=32*1024*1024
MAX_ZIP=256*1024*1024
MAX_DOCS=2000
MAX_LINES=200000
CBC="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CAC="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
INVOICE="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
CREDIT="urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
NS={"b":CBC,"a":CAC}
TOL=Decimal("0.02")

def node(root,path):
    return root.find(path,NS) if root is not None else None
def nodes(root,path):
    return root.findall(path,NS) if root is not None else []
def text(root,path):
    x=node(root,path)
    return x.text.strip() if x is not None and x.text else ""
def decimal(value):
    if value is None or value=="":return None
    try:
        d=Decimal(value)
        if not d.is_finite() or abs(d)>Decimal("1e18"):raise ValueError("Tutar sınır dışı.")
        return d
    except InvalidOperation:raise ValueError("Geçersiz sayısal XML alanı: "+str(value)[:80])
def amount(root,path):
    return decimal(text(root,path))
def party(root):
    ids=[]
    for x in nodes(root,"a:PartyIdentification/b:ID"):
        ids.append((x.get("schemeID","").upper(),(x.text or "").strip()))
    taxid=next((v for k,v in ids if k in ("VKN","TCKN")), "")
    name=text(root,"a:PartyName/b:Name") or text(root,"a:PartyLegalEntity/b:RegistrationName")
    if not name:name=" ".join(filter(None,[text(root,"a:Person/b:FirstName"),text(root,"a:Person/b:FamilyName")]))
    return taxid,name
@dataclass
class Tax:
    scope:str
    code:str
    name:str
    rate:Decimal|None
    base:Decimal|None
    value:Decimal|None
    currency:str
@dataclass
class Line:
    no:str
    name:str
    code:str
    qty:Decimal|None
    unit:str
    price:Decimal|None
    base_qty:Decimal|None
    net:Decimal|None
    allowance:Decimal|None
    charge:Decimal|None
    taxes:list[Tax]=field(default_factory=list)
@dataclass
class Invoice:
    source:str
    sha:str
    uuid:str
    number:str
    day:str
    profile:str
    kind:str
    currency:str
    seller_id:str
    seller:str
    buyer_id:str
    buyer:str
    net:Decimal|None
    exclusive:Decimal|None
    inclusive:Decimal|None
    payable:Decimal|None
    allowance:Decimal|None
    charge:Decimal|None
    prepaid:Decimal|None
    rounding:Decimal|None
    tax_total:Decimal|None
    withholding:Decimal|None
    taxes:list[Tax]
    lines:list[Line]
    warnings:list[str]
    def direction(self,own):
        own=own.strip()
        if not own:return "Belirtilmedi"
        if self.seller_id==own and self.buyer_id==own:return "Aynı taraf"
        if self.seller_id==own:return "Satış"
        if self.buyer_id==own:return "Alış"
        return "Diğer"
    def identity(self):
        return self.uuid.lower() or (self.seller_id+"|"+self.number if self.seller_id and self.number else self.sha)

def taxes(root,default,scope="Normal"):
    out=[]
    for total in nodes(root,"a:TaxTotal" if scope=="Normal" else "a:WithholdingTaxTotal"):
        for sub in nodes(total,"a:TaxSubtotal"):
            cat=node(sub,"a:TaxCategory");scheme=node(cat,"a:TaxScheme");value=node(sub,"b:TaxAmount")
            out.append(Tax(scope,text(scheme,"b:TaxTypeCode"),text(scheme,"b:Name"),decimal(text(sub,"b:Percent") or text(cat,"b:Percent")),amount(sub,"b:TaxableAmount"),amount(sub,"b:TaxAmount"),value.get("currencyID",default) if value is not None else default))
    return out
def total_tax(root,path,currency):
    amounts=[]
    for t in nodes(root,path+"/b:TaxAmount"):
        if t.get("currencyID",currency)==currency and t.text:
            amounts.append(decimal(t.text.strip()))
    return sum(amounts,Decimal(0)) if amounts else None
def adjustment(root,charge):
    result=[]
    for a in nodes(root,"a:AllowanceCharge"):
        flag=text(a,"b:ChargeIndicator").lower()
        if flag in ("true","1") and charge or flag in ("false","0") and not charge:
            v=amount(a,"b:Amount")
            if v is not None:result.append(v)
    return sum(result,Decimal(0)) if result else None

def parse_invoice(raw,source="XML"):
    if len(raw)>MAX_FILE:raise ValueError("XML 32 MB sınırını aşıyor.")
    parser=etree.XMLParser(resolve_entities=False,load_dtd=False,no_network=True,huge_tree=False,recover=False)
    root=etree.fromstring(raw,parser)
    if root.getroottree().docinfo.doctype:raise ValueError("DTD içeren XML reddedildi.")
    q=etree.QName(root)
    if (q.namespace,q.localname) not in ((INVOICE,"Invoice"),(CREDIT,"CreditNote")):raise ValueError("UBL fatura/alacak belgesi değil.")
    currency=text(root,"b:DocumentCurrencyCode")
    seller_id,seller=party(node(root,"a:AccountingSupplierParty/a:Party"))
    buyer_id,buyer=party(node(root,"a:AccountingCustomerParty/a:Party"))
    money=node(root,"a:LegalMonetaryTotal")
    warnings=[]
    if money is None:warnings.append("Parasal toplamlar eksik")
    day=text(root,"b:IssueDate")
    try:date.fromisoformat(day)
    except ValueError:warnings.append("Fatura tarihi eksik veya geçersiz")
    if not currency:warnings.append("Para birimi eksik")
    if not seller_id:warnings.append("Satıcı VKN/TCKN eksik")
    if not buyer_id:warnings.append("Alıcı VKN/TCKN eksik")
    if not text(root,"b:ID"):warnings.append("Fatura numarası eksik")
    if not text(root,"b:UUID"):warnings.append("ETTN/UUID eksik")
    lines=[]
    linepath="a:InvoiceLine" if q.localname=="Invoice" else "a:CreditNoteLine"
    for n in nodes(root,linepath):
        if len(lines)>=MAX_LINES:raise ValueError("Kalem sınırı aşıldı.")
        qty=node(n,"b:InvoicedQuantity" if q.localname=="Invoice" else "b:CreditedQuantity")
        item=node(n,"a:Item")
        lines.append(Line(text(n,"b:ID"),text(item,"b:Name") or text(item,"b:Description"),text(item,"a:SellersItemIdentification/b:ID") or text(item,"a:StandardItemIdentification/b:ID"),decimal(qty.text.strip()) if qty is not None and qty.text else None,qty.get("unitCode","") if qty is not None else "",amount(n,"a:Price/b:PriceAmount"),amount(n,"a:Price/b:BaseQuantity"),amount(n,"b:LineExtensionAmount"),adjustment(n,False),adjustment(n,True),taxes(n,currency)+taxes(n,currency,"Tevkifat")))
    invoice=Invoice(source,hashlib.sha256(raw).hexdigest(),text(root,"b:UUID"),text(root,"b:ID"),day,text(root,"b:ProfileID"),text(root,"b:InvoiceTypeCode") or text(root,"b:CreditNoteTypeCode") or q.localname,currency,seller_id,seller,buyer_id,buyer,amount(money,"b:LineExtensionAmount"),amount(money,"b:TaxExclusiveAmount"),amount(money,"b:TaxInclusiveAmount"),amount(money,"b:PayableAmount"),amount(money,"b:AllowanceTotalAmount"),amount(money,"b:ChargeTotalAmount"),amount(money,"b:PrepaidAmount"),amount(money,"b:PayableRoundingAmount"),total_tax(root,"a:TaxTotal",currency),total_tax(root,"a:WithholdingTaxTotal",currency),taxes(root,currency)+taxes(root,currency,"Tevkifat"),lines,warnings)
    if not lines:warnings.append("Fatura kalemi bulunamadı")
    if invoice.payable is None:warnings.append("Ödenecek tutar eksik")
    if invoice.net is not None and lines and all(l.net is not None for l in lines):
        if abs(sum((l.net for l in lines),Decimal(0))-invoice.net)>TOL:warnings.append("Kalem toplamı ile belge satır toplamı farklı")
    if invoice.exclusive is not None and invoice.inclusive is not None and invoice.tax_total is not None:
        if abs(invoice.exclusive+invoice.tax_total-invoice.inclusive)>TOL:warnings.append("Vergi dahil toplam kontrol farkı")
    for t in invoice.taxes:
        if t.currency!=currency:warnings.append("Farklı para birimli vergi alanı");break
    return invoice

def xml_items(paths):
    count=0
    for path in map(Path,paths):
        if path.is_symlink():yield str(path),None,"Sembolik bağlantı atlandı";continue
        try:
            if path.suffix.lower()==".zip":
                with zipfile.ZipFile(path) as z:
                    infos=[i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(".xml")]
                    if len(infos)>MAX_DOCS or sum(i.file_size for i in infos)>MAX_ZIP:raise ValueError("ZIP sınırı aşıldı.")
                    for i in infos:
                        count+=1
                        if count>MAX_DOCS:raise ValueError("Bir aktarımda en fazla 2000 XML.")
                        name=path.name+"/"+i.filename
                        try:
                            if i.file_size>MAX_FILE:raise ValueError("XML boyutu sınırı.")
                            with z.open(i) as f:raw=f.read(MAX_FILE+1)
                            yield name,raw,None
                        except Exception as e:yield name,None,str(e)
            elif path.suffix.lower()==".xml":
                count+=1
                if count>MAX_DOCS:raise ValueError("Belge sayısı sınırı.")
                with path.open("rb") as f:raw=f.read(MAX_FILE+1)
                yield path.name,raw,None
            else:yield path.name,None,"Desteklenmeyen dosya"
        except Exception as e:yield str(path),None,str(e)

def load(paths,existing=(),cancel=lambda:False,progress=lambda _:None):
    seen={i.identity():i.sha for i in existing};out=[];errors=[]
    lines=sum(len(i.lines) for i in existing)
    for source,raw,error in xml_items(paths):
        if cancel():break
        progress(source)
        if error:errors.append((source,error));continue
        try:
            i=parse_invoice(raw,source)
            if i.identity() in seen:
                errors.append((source,"Mükerrer belge" if seen[i.identity()]==i.sha else "Aynı kimlik, farklı XML: inceleyin"));continue
            if len(existing)+len(out)>=MAX_DOCS or lines+len(i.lines)>MAX_LINES:raise ValueError("Çalışma alanı belge/kalem sınırı.")
            seen[i.identity()]=i.sha;out.append(i);lines+=len(i.lines)
        except Exception as e:errors.append((source,str(e)[:500]))
    return out,errors

def filter_invoices(invoices,own="",direction="",start="",end="",query=""):
    for v in (start,end):
        if v:date.fromisoformat(v)
    if start and end and start>end:raise ValueError("Başlangıç tarihi bitişten büyük.")
    q=query.casefold().strip()
    return [i for i in invoices if (not direction or i.direction(own)==direction) and (not start or i.day>=start) and (not end or i.day<=end) and (not q or q in " ".join((i.number,i.uuid,i.seller,i.buyer,i.seller_id,i.buyer_id,i.kind)).casefold())]

def summary(invoices,own):
    groups={}
    for i in invoices:
        k=(i.direction(own),i.currency or "Belirsiz",i.day[:7] or "Belirsiz",i.kind)
        r=groups.setdefault(k,[0,Decimal(0),Decimal(0),Decimal(0),0])
        r[0]+=1
        for pos,value in enumerate((i.exclusive,i.tax_total,i.payable),1):
            if value is not None:r[pos]+=value
        if None in (i.exclusive,i.tax_total,i.payable):r[4]+=1
    return [list(k)+v for k,v in sorted(groups.items())]

def invoice_row(i,own):
    return [i.number,i.uuid,i.day,i.direction(own),i.profile,i.kind,i.currency,i.seller_id,i.seller,i.buyer_id,i.buyer,i.net,i.exclusive,i.allowance,i.charge,i.tax_total,i.withholding,i.inclusive,i.prepaid,i.rounding,i.payable,len(i.lines),"; ".join(i.warnings),i.source]
INVOICE_HEADERS=["Fatura no","ETTN","Tarih","Yön","Profil","Tür","Para birimi","Satıcı VKN/TCKN","Satıcı","Alıcı VKN/TCKN","Alıcı","Satır toplamı","Matrah / vergi hariç","İskonto","Masraf","Vergi toplamı","Tevkifat","Vergi dahil","Ön ödeme","Yuvarlama","Ödenecek","Kalem sayısı","Kontrol notu","Kaynak"]

def write_report(path,invoices,own="",errors=()):
    path=Path(path)
    if path.suffix.lower()!=".xlsx":raise ValueError("Rapor XLSX olmalıdır.")
    wb=Workbook();wb.remove(wb.active)
    def sheet(name,headers,rows):
        s=wb.create_sheet(name);s.append(headers)
        for row in rows:
            # Never interpret imported invoice text as spreadsheet formulas.
            s.append([ILLEGAL_CHARACTERS_RE.sub("",v)[:32767] if isinstance(v,str) else v for v in row])
            for c in s[s.max_row]:
                if isinstance(c.value,str):c.data_type="s"
                if isinstance(c.value,(int,float,Decimal)) and not isinstance(c.value,bool):c.number_format="#,##0.00######"
        for c in s[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="087E83");c.alignment=Alignment(wrap_text=True)
        s.row_dimensions[1].height=30;s.freeze_panes="A2";s.auto_filter.ref=s.dimensions
        for j,h in enumerate(headers,1):s.column_dimensions[get_column_letter(j)].width=min(38,max(15,len(h)+3))
    sheet("Faturalar",INVOICE_HEADERS,(invoice_row(i,own) for i in invoices))
    sheet("Kalemler",["Fatura no","ETTN","Tarih","Para birimi","Kalem no","Ürün/hizmet","Kod","Miktar","Birim","Birim fiyat","Fiyat baz miktarı","Satır tutarı","İskonto","Masraf"],([i.number,i.uuid,i.day,i.currency,l.no,l.name,l.code,l.qty,l.unit,l.price,l.base_qty,l.net,l.allowance,l.charge] for i in invoices for l in i.lines))
    sheet("Vergiler",["Fatura no","ETTN","Seviye","Kalem no","Vergi türü","Kod","Ad","Oran %","Matrah","Tutar","Para birimi"],([i.number,i.uuid,level,num,t.scope,t.code,t.name,t.rate,t.base,t.value,t.currency] for i in invoices for level,num,ts in [("Belge","",i.taxes)]+[("Kalem",l.no,l.taxes) for l in i.lines] for t in ts))
    sheet("Aylık özet",["Yön","Para birimi","Ay","Fatura türü","Adet","Vergi hariç (bilinen)","Vergi (bilinen)","Ödenecek (bilinen)","Eksik tutarlı belge"],summary(invoices,own))
    sheet("Kontroller",["Kaynak","Fatura no","Uyarı"],([i.source,i.number,w] for i in invoices for w in i.warnings))
    sheet("Aktarım sorunları",["Kaynak","Açıklama"],errors)
    sheet("Bilgi",["Alan","Açıklama"],[["Geliştirici","ERVA Software Tools - Faruk KILINÇ"],["Yöntem","XML içindeki beyan edilen değerler; muhasebe kaydı ve mali mühür doğrulaması değildir."],["Özet","Fatura türleri ve para birimleri ayrı. İade tutarları otomatik negatif yapılmaz."],["Vergiler","Belge ve kalem seviyelerini birlikte toplamayın."],["Eksik değer","Boş tutarlar sıfır varsayılmaz; özet yalnız bilinenleri içerir."]])
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix=".xlsx",delete=False) as f:tmp=Path(f.name)
    try:wb.save(tmp);tmp.replace(path)
    finally:wb.close();tmp.unlink(missing_ok=True)
