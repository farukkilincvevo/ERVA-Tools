import json,tempfile,unittest,zipfile,tarfile
from pathlib import Path
from erva_update import system,arch,marker_path,app_exe,helper_path,hash_file,setup_install,marker
class Tests(unittest.TestCase):
    def test_fresh_repair_and_upgrade(self):
        with tempfile.TemporaryDirectory(prefix="ERVA Kılınç ") as t:
            t=Path(t);root=t/("ErvaPDF.app" if system()=="macOS" else "ErvaPDF")
            root.mkdir();exe=app_exe(root,"ErvaPDF");exe.parent.mkdir(parents=True,exist_ok=True);exe.write_text("test")
            helper_path(root).write_text("helper");p=marker_path(root);p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(json.dumps({"app":"ErvaPDF","version":"1.0.9","system":system(),"arch":arch(),"managed":[x.name for x in root.iterdir()]}))
            archive=t/("payload.zip" if system()=="Windows" else "payload.tar.gz")
            if system()=="Windows":
                with zipfile.ZipFile(archive,"w") as z:
                    for f in root.rglob("*"):
                        if f.is_file():z.write(f,f.relative_to(t))
            else:
                with tarfile.open(archive,"w:gz") as z:z.add(root,arcname=root.name)
            dest=t/"installed"/root.name;dest.mkdir(parents=True)
            def install():return setup_install(dest,archive,hash_file(archive),"ErvaPDF","1.0.9")
            self.assertEqual(install()["version"],"1.0.9")
            self.assertEqual(install()["version"],"1.0.9")
            (dest/"personal.txt").write_text("preserve")
            marker_path(dest).unlink()
            self.assertEqual(install()["version"],"1.0.9")
            backups=list(dest.parent.glob(dest.name+".erva-recovery-*"))
            self.assertTrue(any((x/"personal.txt").is_file() for x in backups))
            if system()!="macOS":self.assertEqual((dest/"personal.txt").read_text(),"preserve")
            self.assertTrue(app_exe(dest,"ErvaPDF").is_file())
