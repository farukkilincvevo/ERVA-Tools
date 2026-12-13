import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from openpyxl import load_workbook
import excel_core as c

class Tests(unittest.TestCase):
    def setUp(self):
        self.a=c.Table(["No","Ad","Tutar"],[[1," Ada ",20],[2,"Bora",10],[1," Ada ",20],[3,None,0],[None,None,None]])
        self.b=c.Table(["No","Ad","Tutar"],[[2,"Bora",11],[4,"Deniz",12]])
    def test_duplicates(self):
        self.assertEqual(len(c.duplicates(self.a,["No"]).rows),2)
        self.assertEqual(len(c.duplicates(self.a,["No"],True).rows),4)
    def test_compare(self):
        out=c.compare(self.a,self.b,["No"])
        self.assertEqual({r[1] for r in out.rows},{"Mükerrer anahtar","Farklı","Yalnız birinci","Yalnız ikinci","Boş anahtar"})
        self.assertIn([2,"Farklı","3","2","Tutar",10,11],out.rows)
    def test_merge(self):
        b=c.Table(["Ad","Yeni"],[["X",4]])
        r=c.merge([self.a,b]);self.assertEqual(r.headers,["No","Ad","Tutar","Yeni"]);self.assertEqual(r.rows[-1],[None,"X",None,4])
    def test_clean(self):
        r=c.clean(self.a,trim=True,empty=True,fill="-");self.assertEqual(len(r.rows),4);self.assertEqual(r.rows[0][1],"Ada");self.assertEqual(r.rows[3][1],"-")
    def test_select_filter_sort(self):
        self.assertEqual(c.select(self.a,["Ad","No"]).headers,["Ad","No"])
        self.assertEqual(len(c.filter_rows(self.a,"Ad","ada").rows),2)
        self.assertEqual(c.sort_rows(self.a,"Tutar").rows[0][2],0)
    def test_group(self):
        self.assertEqual(c.summarize(self.a,"No").rows[0],[1,2])
        self.assertEqual(len(c.split(self.a,"No")),4)
    def test_excel_roundtrip(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"x.xlsx";t=c.Table(["No","Metin"],[[1,"=1+1"],[2,"Çağrı"]]);c.write_xlsx(p,{"Test":t})
            self.assertEqual(c.read_table(p).rows,t.rows)
            w=load_workbook(p);self.assertEqual(w.active["B2"].data_type,"s");w.close()
    def test_csv(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"a.csv";c.write_csv(p,c.Table(["A","B"],[["Çağrı","=1+1"]]))
            self.assertEqual(c.read_table(p).rows,[["Çağrı","'=1+1"]])
    def test_headers(self):
        self.assertEqual(c.table_from_rows([["A","A",None],[1,2,3]]).headers,["A","A (2)","Sütun 3"])
    def test_split_sheet_safety(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"x.xlsx";c.write_xlsx(p,{"a/b":self.a,"a:b":self.a});self.assertEqual(c.sheet_names(p),["a_b","a_b_2"])

if __name__=="__main__":unittest.main()
