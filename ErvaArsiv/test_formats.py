"""Real document format indexing and PDF preview smoke dependencies."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from defusedxml import ElementTree
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

import arsiv_core as core


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.vault=core.Archive(self.root/"vault")

    def tearDown(self):
        self.tmp.cleanup()

    def test_pdf_real_text_extract_and_verify(self):
        p=self.root/"metin.pdf"
        writer=PdfWriter()
        page=writer.add_blank_page(width=280,height=200)
        font=writer._add_object(DictionaryObject({
            NameObject("/Type"):NameObject("/Font"),
            NameObject("/Subtype"):NameObject("/Type1"),
            NameObject("/BaseFont"):NameObject("/Helvetica")
        }))
        page[NameObject("/Resources")]=DictionaryObject({
            NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})
        })
        stream=DecodedStreamObject()
        stream.set_data(b"BT /F1 16 Tf 15 100 Td (Archive PDF Test) Tj ET")
        page[NameObject("/Contents")]=writer._add_object(stream)
        with p.open("wb") as out:
            writer.write(out)
        id=self.vault.import_file(p)["id"]
        self.assertIn("Archive PDF Test",self.vault.get(id)["content_text"])
        self.assertEqual(len(self.vault.search("PDF Test")),1)
        self.assertEqual(self.vault.verify()["errors"],[])
        import pypdfium2 as pdfium
        pdf=pdfium.PdfDocument(str(self.vault.object_path(self.vault.get(id)["sha256"])))
        try:
            self.assertEqual(len(pdf),1)
            page=pdf.get_page(0)
            try:
                self.assertGreater(page.render(scale=.5).to_pil().width,0)
            finally:
                page.close()
        finally:
            pdf.close()

    def test_xlsx_cells_searchable(self):
        p=self.root/"stok.xlsx"
        wb=Workbook()
        sheet=wb.active
        sheet["A1"]="Ürün"
        sheet["B1"]="Vergi Kodu"
        sheet["A2"]="Elektronik"
        sheet["B2"]="90210"
        wb.save(p)
        id=self.vault.import_file(p)["id"]
        self.assertIn("Elektronik",self.vault.get(id)["content_text"])
        self.assertEqual(len(self.vault.search("Vergi Kodu")),1)
        self.assertEqual(self.vault.verify()["errors"],[])

    def test_docx_text_searchable(self):
        p=self.root/"resmi.docx"
        xml=(
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>ERVA Belge Arsivi</w:t></w:r></w:p></w:body></w:document>'
        )
        with ZipFile(p,"w") as z:
            z.writestr("word/document.xml",xml)
        id=self.vault.import_file(p)["id"]
        self.assertIn("ERVA Belge Arsivi",self.vault.get(id)["content_text"])
        self.assertEqual(len(self.vault.search("Belge Arsivi")),1)

    def test_xml_dtd_stored_but_never_resolved(self):
        xml=b'<!DOCTYPE root [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>'
        p=self.root/"unsafe.xml"
        p.write_bytes(xml)
        id=self.vault.import_file(p)["id"]
        self.assertEqual(self.vault.get(id)["content_text"],"")
        self.assertEqual(self.vault.verify()["errors"],[])


if __name__=="__main__":
    unittest.main()
