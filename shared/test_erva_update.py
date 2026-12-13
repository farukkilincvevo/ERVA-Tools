import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import erva_update as u

class Tests(unittest.TestCase):
    def test_release(self):
        tag="ErvaPDF-v1.0.5";name="ErvaPDF-1.0.5-Windows.zip"
        a={"name":name,"browser_download_url":f"https://github.com/{u.REPO}/releases/download/{tag}/{name}","state":"uploaded","digest":"sha256:"+"a"*64,"size":100}
        r={"tag_name":tag,"assets":[a]}
        self.assertEqual(u.release_asset([r],"ErvaPDF","1.0.4","Windows")["version"],"1.0.5")
        self.assertIsNone(u.release_asset([r],"ErvaPDF","1.0.5","Windows"))
        self.assertIsNone(u.release_asset([{**r,"prerelease":True}],"ErvaPDF","1.0.4","Windows"))
        self.assertIsNone(u.release_asset([{"tag_name":tag,"assets":[{**a,"digest":None}]}],"ErvaPDF","1.0.4","Windows"))
        self.assertIsNone(u.release_asset([{"tag_name":tag,"assets":[{**a,"browser_download_url":"https://evil.invalid/x"}]}],"ErvaPDF","1.0.4","Windows"))
    def test_path(self):
        for p in ("../evil","/tmp/evil","C:/bad","app\\evil","app/../../evil"):
            with self.assertRaises(ValueError):u.safe_member(p)
    def test_install_and_preserve(self):
        with tempfile.TemporaryDirectory() as d,patch.object(u,"system",return_value="Linux"),patch.object(u,"arch",return_value="x86_64"):
            root=Path(d)/"ErvaPDF";root.mkdir()
            exe=u.app_exe(root,"ErvaPDF").name;helper=u.helper_path(root).name
            def m(v):return json.dumps({"app":"ErvaPDF","version":v,"system":"Linux","arch":"x86_64","managed":[exe,helper,u.MARKER]})
            (root/exe).write_text("old");(root/helper).write_text("helper");(root/u.MARKER).write_text(m("1.0.0"));(root/"document.txt").write_text("user data")
            arc=Path(d)/"new.zip"
            with zipfile.ZipFile(arc,"w") as z:
                for n,v in [(exe,"new"),(helper,"new helper"),(u.MARKER,m("1.0.1"))]:z.writestr("ErvaPDF/"+n,v)
            digest=u.hash_file(arc)
            with self.assertRaises(ValueError):u.apply_update(root,arc,"0"*64,"1.0.1")
            self.assertEqual((root/exe).read_text(),"old")
            u.apply_update(root,arc,digest,"1.0.1")
            self.assertEqual((root/exe).read_text(),"new")
            self.assertEqual((root/"document.txt").read_text(),"user data")
            self.assertEqual((Path(d)/"ErvaPDF.erva-backup-1.0.0"/exe).read_text(),"old")
    def test_zip_escape(self):
        with tempfile.TemporaryDirectory() as d,patch.object(u,"system",return_value="Linux"):
            root=Path(d);arc=root/"bad.zip";out=root/"out";out.mkdir()
            with zipfile.ZipFile(arc,"w") as z:z.writestr("../escape","bad")
            with self.assertRaises(ValueError):u.extract(arc,out,"ErvaPDF")
            self.assertFalse((root/"escape").exists())

if __name__=="__main__":unittest.main()
