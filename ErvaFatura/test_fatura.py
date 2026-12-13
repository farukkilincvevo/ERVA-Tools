import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile
from openpyxl import load_workbook
import fatura_core as c

def sample(number="DEMO2026000000001",uuid="demo-uuid-001",currency="TRY",name="Örnek hizmet"):
    from xml.sax.saxutils import escape
    return f'''<?xml version="1.0" encoding="utf-8"?>
<Invoice xmlns="{c.INVOICE}" xmlns:cbc="{c.CBC}" xmlns:cac="{c.CAC}">
<cbc:ID>{number}</cbc:ID><cbc:UUID>{uuid}</cbc:UUID><cbc:IssueDate>2026-12-01</cbc:IssueDate><cbc:ProfileID>TEMELFATURA</cbc:ProfileID><cbc:InvoiceTypeCode>SATIS</cbc:InvoiceTypeCode><cbc:DocumentCurrencyCode>{currency}</cbc:DocumentCurrencyCode>
<cac:AccountingSupplierParty><cac:Party><cac:PartyIdentification><cbc:ID schemeID="VKN">1234567890</cbc:ID></cac:PartyIdentification><cac:PartyName><cbc:Name>Örnek AŞ</cbc:Name></cac:PartyName></cac:Party></cac:AccountingSupplierParty>
<cac:AccountingCustomerParty><cac:Party><cac:PartyIdentification><cbc:ID schemeID="VKN">9876543210</cbc:ID></cac:PartyIdentification><cac:PartyName><cbc:Name>Demo Ltd</cbc:Name></cac:PartyName></cac:Party></cac:AccountingCustomerParty>
<cac:TaxTotal><cbc:TaxAmount currencyID="{currency}">20.00</cbc:TaxAmount><cac:TaxSubtotal><cbc:TaxableAmount>100</cbc:TaxableAmount><cbc:TaxAmount currencyID="{currency}">20</cbc:TaxAmount><cbc:Percent>20</cbc:Percent><cac:TaxCategory><cac:TaxScheme><cbc:Name>KDV</cbc:Name><cbc:TaxTypeCode>0015</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>
<cac:LegalMonetaryTotal><cbc:LineExtensionAmount>100</cbc:LineExtensionAmount><cbc:TaxExclusiveAmount>100</cbc:TaxExclusiveAmount><cbc:TaxInclusiveAmount>120</cbc:TaxInclusiveAmount><cbc:PayableAmount>120</cbc:PayableAmount></cac:LegalMonetaryTotal>
<cac:InvoiceLine><cbc:ID>1</cbc:ID><cbc:InvoicedQuantity unitCode="C62">2</cbc:InvoicedQuantity><cbc:LineExtensionAmount>100</cbc:LineExtensionAmount><cac:Item><cbc:Name>{escape(name)}</cbc:Name></cac:Item><cac:Price><cbc:PriceAmount>50</cbc:PriceAmount></cac:Price></cac:InvoiceLine></Invoice>'''.encode()

class Tests(unittest.TestCase):
    def test_parse(self):
        i=c.parse_invoice(sample());self.assertEqual(i.payable,Decimal("120"));self.assertEqual(i.lines[0].qty,2);self.assertEqual(i.taxes[0].code,"0015");self.assertEqual(i.direction("1234567890"),"Satış");self.assertEqual(i.direction("9876543210"),"Alış");self.assertFalse(i.warnings)
    def test_duplicates_zip(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"in.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("a.xml",sample());z.writestr("b.xml",sample());z.writestr("c.xml",sample(name="Changed"));z.writestr("bad.xml","<x/>")
            items,errors=c.load([p]);self.assertEqual(len(items),1);self.assertEqual(len(errors),3);self.assertIn("Mükerrer",errors[0][1])
    def test_security(self):
        with self.assertRaises(ValueError):c.parse_invoice(b'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>')
        with self.assertRaises(ValueError):c.parse_invoice(b"<Invoice/>")
        for v in ("NaN","Infinity","abc"):
            with self.assertRaises(ValueError):c.decimal(v)
    def test_filter_summary(self):
        a=c.parse_invoice(sample());b=c.parse_invoice(sample(uuid="b",currency="USD"))
        self.assertEqual(len(c.summary([a,b],"1234567890")),2)
        self.assertEqual(c.filter_invoices([a,b],query="örnek"),[a,b]);self.assertEqual(c.filter_invoices([a],start="2026-12-02"),[])
    def test_missing_amount(self):
        i=c.parse_invoice(sample().replace(b"<cbc:PayableAmount>120</cbc:PayableAmount>",b""))
        self.assertIsNone(i.payable);self.assertIn("Ödenecek tutar eksik",i.warnings)
    def test_export(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"out.xlsx";i=c.parse_invoice(sample(name="=1+1"));c.write_report(p,[i],"1234567890")
            w=load_workbook(p);self.assertEqual(w["Faturalar"]["U2"].value,120);self.assertEqual(w["Kalemler"]["F2"].data_type,"s");self.assertEqual(w["Kalemler"]["F2"].value,"=1+1");self.assertEqual(len(w.sheetnames),7);w.close()
if __name__=="__main__":unittest.main()
