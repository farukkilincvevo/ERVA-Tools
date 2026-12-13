import unittest, base64, tempfile, zipfile
from pathlib import Path
from ervabelge import parse_xml, render_xml, xml_pdf, offline_fetch, read_documents, unique_path
import pypdfium2 as pdfium

class Tests(unittest.TestCase):
    def test_fallback(self):
        data='<Invoice><ID>TEST-123</ID><IssueDate>2026-12-13</IssueDate><InvoiceLine><Name>Örnek Ürün</Name></InvoiceLine></Invoice>'.encode()
        pdf,markup,mode=xml_pdf(data)
        self.assertIn('TEST-123',markup); self.assertEqual(mode,'Okunabilir XML'); self.assertTrue(pdf.startswith(b'%PDF')); doc=pdfium.PdfDocument(pdf); self.assertGreater(len(doc),0); doc.close()
    def test_embedded(self):
        style=b'<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"><xsl:template match="/"><html><body><h1><xsl:value-of select="Invoice/ID"/></h1></body></html></xsl:template></xsl:stylesheet>'
        data=b'<Invoice><ID>TEST-456</ID><EmbeddedDocumentBinaryObject filename="test.xslt">'+base64.b64encode(style)+b'</EmbeddedDocumentBinaryObject></Invoice>'
        pdf,markup,mode=xml_pdf(data); self.assertIn('TEST-456',markup); self.assertEqual(mode,'Gömülü XSLT'); self.assertTrue(pdf.startswith(b'%PDF'))
    def test_berat(self):
        markup,mode=render_xml(b'<berat><entityInformation><identifier>123</identifier></entityInformation></berat>'); self.assertIn('e-Defter / Berat',markup); self.assertIn('123',markup)
    def test_security(self):
        with self.assertRaises(ValueError):parse_xml(b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><a>&x;</a>')
        with self.assertRaises(ValueError):offline_fetch('https://example.com/a.png')
        with self.assertRaises(ValueError):offline_fetch('file:///etc/passwd')
    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('folder/a.xml','<a/>'); z.writestr('ignore.txt','x')
            self.assertEqual(list(read_documents([p]))[0][2],b'<a/>'); (Path(d)/'a.pdf').touch(); self.assertEqual(unique_path(d,'a.xml').name,'a_2.pdf')
if __name__=='__main__':unittest.main()
