import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import backup_core as c

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);p=Path(self.tmp.name).resolve()
        self.s=p/"source";self.d=p/"backup";self.t=p/"restore"
        for x in (self.s,self.d,self.t):x.mkdir()
        (self.s/"folder").mkdir();(self.s/"folder"/"file.txt").write_bytes(b"first");(self.s/"empty").mkdir()
    def test_roundtrip_and_versions(self):
        a=c.create_backup(self.s,self.d);(self.s/"folder"/"file.txt").write_bytes(b"second");b=c.create_backup(self.s,self.d)
        self.assertNotEqual(a["id"],b["id"]);self.assertEqual(len(c.snapshots(self.d)),2)
        c.verify(self.d,a["id"]);r=c.restore(self.d,a["id"],self.t)
        self.assertEqual((r/"folder"/"file.txt").read_bytes(),b"first");self.assertTrue((r/"empty").is_dir())
        with self.assertRaises(FileExistsError):c.restore(self.d,a["id"],self.t)
        self.assertEqual((self.s/"folder"/"file.txt").read_bytes(),b"second")
    def test_corruption(self):
        m=c.create_backup(self.s,self.d);p=c.get_snapshot(self.d,m["id"])/"data"/"folder"/"file.txt";p.write_bytes(b"wrong")
        with self.assertRaises(ValueError):c.verify(self.d,m["id"])
        with self.assertRaises(ValueError):c.restore(self.d,m["id"],self.t)
        self.assertEqual(list(self.t.iterdir()),[])
    def test_cancel(self):
        with self.assertRaises(InterruptedError):c.create_backup(self.s,self.d,cancel=lambda:True)
        self.assertEqual(c.snapshots(self.d),[])
    def test_nested(self):
        with self.assertRaises(ValueError):c.create_backup(self.s,self.s/"folder")
    def test_link(self):
        try:(self.s/"link").symlink_to(self.t,target_is_directory=True)
        except OSError:self.skipTest("Symlink unavailable")
        with self.assertRaises(ValueError):c.create_backup(self.s,self.d)
        self.assertEqual(c.snapshots(self.d),[])
    def test_paths(self):
        for p in ("../bad","/bad","C:/bad","a/../b","a\\b",""):
            with self.assertRaises(ValueError):c.relative(p)
    def test_schedule(self):
        self.assertTrue(c.due({"source":"a","destination":"b","hours":1,"last_success":0},3600))
        self.assertFalse(c.due({"source":"a","destination":"b","hours":0},3600))
if __name__=="__main__":unittest.main()
