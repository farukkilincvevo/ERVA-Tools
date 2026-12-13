import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import cleaner as c

class Tests(unittest.TestCase):
    def test_scan_and_clean(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve();old=root/"old.tmp";recent=root/"recent.tmp";doc=root/"private.pdf"
            old.write_bytes(b"123");recent.write_bytes(b"new");doc.write_bytes(b"keep")
            t=time.time()-100
            os.utime(old,(t,t));os.utime(doc,(t,t))
            rule=c.Spec("temp",root,0,r"\.tmp$")
            # Synthetic time allows newly created fixture ctime; recent file
            # is tested with an explicitly future modification timestamp.
            os.utime(recent,(time.time()+1000,time.time()+1000))
            now=time.time()+1
            p=c.scan(["temp"],_specs=[rule],now=now)
            self.assertEqual([x.path for x in p.files],[old]);self.assertTrue(old.exists())
            r=c.clean(p,["temp"],_specs=[rule],now=now)
            self.assertEqual(r["removed"],1);self.assertEqual(r["bytes"],3)
            self.assertFalse(old.exists());self.assertTrue(recent.exists());self.assertTrue(doc.exists())
    def test_changed_and_unapproved(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve();p=root/"cache";p.write_bytes(b"one")
            rule=c.Spec("browser",root,0);now=time.time()+5
            plan=c.scan(["browser"],_specs=[rule],now=now)
            self.assertEqual(len(plan.files),1)
            p.write_bytes(b"different")
            self.assertEqual(c.clean(plan,["browser"],_specs=[rule],now=now)["removed"],0);self.assertTrue(p.exists())
            self.assertEqual(c.clean(plan,["browser"],_specs=[],now=now)["removed"],0)
    def test_link_and_cancel(self):
        with TemporaryDirectory() as d,TemporaryDirectory() as outside:
            root=Path(d).resolve();p=Path(outside)/"secret";p.write_text("keep")
            try:(root/"link").symlink_to(p)
            except OSError:self.skipTest("No symbolic links")
            s=c.Spec("thumb",root,0)
            self.assertFalse(c.scan(["thumb"],_specs=[s],now=time.time()+5).files)
            self.assertTrue(c.scan(["thumb"],_specs=[s],cancel=lambda:True).partial)
            self.assertTrue(p.exists())
    def test_busy(self):
        with TemporaryDirectory() as d,patch.object(c,"process_names",return_value={"chrome"}):
            s=c.Spec("browser",Path(d).resolve(),0,busy=("chrome",))
            plan=c.scan(["browser"],_specs=[s]);self.assertEqual(plan.busy_categories,("browser",))
    def test_no_scan_means_no_delete(self):
        self.assertEqual(c.clean(c.Plan([]),["temp"])["removed"],0)
if __name__=="__main__":unittest.main()
