import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import pc_core as c

class Tests(unittest.TestCase):
    def test_snapshot(self):
        s=c.snapshot();self.assertGreater(s["ram_total"],0);self.assertGreater(s["logical_cores"],0);self.assertGreaterEqual(s["uptime_seconds"],0)
    def test_inventory(self):
        self.assertIsInstance(c.disks(),list);self.assertIsInstance(c.network(),list);self.assertTrue(c.processes())
    def test_scan(self):
        with TemporaryDirectory() as d:
            p=Path(d);(p/"a").mkdir();(p/"a"/"f").write_bytes(b"12345");(p/"b").write_bytes(b"123")
            r=c.scan_folder(p);self.assertEqual(r["files"],2);self.assertEqual(r["bytes"],8);self.assertEqual(r["largest"][0]["bytes"],5)
            self.assertEqual((p/"b").read_bytes(),b"123")
            self.assertTrue(c.scan_folder(p,limit=1)["partial"])
            self.assertTrue(c.scan_folder(p,cancel=lambda:True)["partial"])
    def test_link(self):
        with TemporaryDirectory() as d,TemporaryDirectory() as other:
            p=Path(d);target=Path(other)/"outside";target.write_text("secret")
            try:(p/"link").symlink_to(target)
            except OSError:self.skipTest("Symbolic links unavailable")
            r=c.scan_folder(p);self.assertEqual(r["files"],0);self.assertEqual(r["skipped"],1)
    def test_report(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"report.json";c.report(p,c.snapshot(),[],[],[])
            self.assertIn("generator",json.loads(p.read_text(encoding="utf-8")))
    def test_human(self):
        self.assertEqual(c.human(1024),"1.0 KiB");self.assertEqual(c.human(None),"—")
if __name__=="__main__":unittest.main()
