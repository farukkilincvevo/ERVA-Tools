import tempfile, unittest
from pathlib import Path
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from PIL import Image
import pdf_core as c

class TestPDF(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.d=Path(self.t.name); self.a=self.d/"a.pdf"
        w=canvas.Canvas(str(self.a))
        for i in range(3):w.drawString(50,700,f"Test page {i+1}"); w.showPage()
        w.save()
        self.b=self.d/"out.pdf"
    def tearDown(self):self.t.cleanup()
    def count(self,p):return len(PdfReader(p).pages)
    def test_ranges(self):
        self.assertEqual(c.indices("3-1,2",3),[2,1,0,1])
        for spec in ["0","4","1-x","1,"]:
            with self.assertRaises(ValueError):c.indices(spec,3)
    def test_merge(self):
        c.merge([self.a,self.a],self.b);self.assertEqual(self.count(self.b),6)
    def test_select(self):
        c.select_pages(self.a,self.b,"3,1");r=PdfReader(self.b);self.assertEqual(len(r.pages),2);self.assertIn("Test page 3",r.pages[0].extract_text())
    def test_remove(self):
        c.select_pages(self.a,self.b,"2",remove=True);self.assertEqual(self.count(self.b),2)
        with self.assertRaises(ValueError):c.select_pages(self.a,self.b,"1-3",remove=True)
    def test_rotate(self):
        c.select_pages(self.a,self.b,"2",rotation=90);r=PdfReader(self.b);self.assertEqual(r.pages[1].rotation,90);self.assertEqual(r.pages[0].rotation,0)
    def test_split(self):
        out=c.split(self.a,self.d,"1,3");self.assertEqual(len(out),2);self.assertTrue(all(self.count(p)==1 for p in out))
    def test_compress(self):
        c.compress(self.a,self.b);self.assertLessEqual(self.b.stat().st_size,self.a.stat().st_size);self.assertEqual(self.count(self.b),3)
    def test_encrypt_decrypt(self):
        c.encrypt(self.a,self.b,"secure-test");self.assertTrue(PdfReader(self.b).is_encrypted)
        with self.assertRaises(ValueError):c.reader(self.b,"wrong")
        dst=self.d/"clear.pdf";c.decrypt(self.b,dst,"secure-test");self.assertFalse(PdfReader(dst).is_encrypted);self.assertEqual(self.count(dst),3)
    def test_stamp(self):
        c.stamp(self.a,self.b,"TEST");self.assertIn("TEST",PdfReader(self.b).pages[0].extract_text())
        c.stamp(self.a,self.b,number=True);self.assertIn("1 / 3",PdfReader(self.b).pages[0].extract_text())
    def test_images(self):
        im=self.d/"im.png";Image.new("RGBA",(80,60),(255,0,0,128)).save(im)
        c.images_to_pdf([im,im],self.b);self.assertEqual(self.count(self.b),2)
        out=c.render_images(self.a,self.d,"1",dpi=72);self.assertEqual(len(out),1)
        with Image.open(out[0]) as p:self.assertGreater(p.width,100)
    def test_text_metadata(self):
        dst=self.d/"text.txt";c.extract_text(self.a,dst,"2");self.assertIn("Test page 2",dst.read_text(encoding="utf-8"))
        c.metadata(self.a,self.b);self.assertEqual(self.count(self.b),3)
    def test_original_safe(self):
        original=self.a.read_bytes()
        with self.assertRaises(ValueError):c.merge([self.a],self.a)
        self.assertEqual(self.a.read_bytes(),original)
if __name__=="__main__":unittest.main()
