import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from pypdf import PdfReader
from openpyxl import load_workbook
from docx import Document
import ocr_core as c
from ervaocr import demo_image

class Tests(unittest.TestCase):
    def test_languages(self):
        self.assertTrue({"eng","tur","deu","ara"} <= c.available_languages())
    def test_recognize_and_export(self):
        with TemporaryDirectory() as d:
            root=Path(d);src=root/"demo.png";demo_image(src)
            r=c.recognize(src,c.Options(languages="eng",psm=6),root/"ocr")
            self.assertIn("HELLO WORLD",r.text.upper());self.assertGreater(r.confidence,30)
            for kind in ("txt","pdf","docx","xlsx"):
                out=root/("out."+kind);c.save_result(r,out,kind);self.assertGreater(out.stat().st_size,0)
            self.assertIn("HELLO",PdfReader(root/"out.pdf").pages[0].extract_text().upper())
            self.assertIn("HELLO"," ".join(p.text for p in Document(root/"out.docx").paragraphs).upper())
            w=load_workbook(root/"out.xlsx");self.assertGreater(w.active.max_row,1);w.close()
            with self.assertRaises(ValueError):c.save_result(r,src,"txt")
    def test_multipage(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"two.pdf";Image.new("RGB",(400,300),"white").save(p,save_all=True,append_images=[Image.new("RGB",(400,300),"white")])
            self.assertEqual(len(list(c.iter_images(p,150))),2)
    def test_unique(self):
        with TemporaryDirectory() as d:
            (Path(d)/"a.pdf").touch();self.assertEqual(c.unique_path(d,"a.png","pdf").name,"a_2.pdf")
    def test_table_estimate(self):
        words=[{"left":10,"top":20,"width":20,"height":10,"text":"A"},{"left":70,"top":21,"width":10,"height":10,"text":"B"},{"left":10,"top":45,"width":15,"height":10,"text":"C"}]
        self.assertEqual(c.estimated_rows(words),[["A","B"],["C"]])
    def test_cancel(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"demo.png";demo_image(p)
            with self.assertRaises(InterruptedError):c.recognize(p,c.Options(languages="eng"),Path(d)/"out",cancel=lambda:True)

if __name__=="__main__":unittest.main()
