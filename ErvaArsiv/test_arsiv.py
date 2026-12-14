"""Non-destructive regression tests for the offline ErvaArsiv vault."""
import hashlib
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import arsiv_core as core


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.source=self.base/"source"
        self.source.mkdir()
        self.store=core.Archive(self.base/"vault")
        self.export=self.base/"export"
        self.export.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self,name,content=b"Hello ERVA Tools"):
        path=self.source/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content)
        return path

    def test_import_hash_persists_and_detects_duplicate(self):
        p=self.make("belge.txt",b"merhaba faruk")
        first=self.store.import_file(p,company="Firma A",folder="2026/Faturalar")
        again=self.store.import_file(p)
        self.assertEqual(first["status"],"imported")
        self.assertEqual(again["status"],"duplicate")
        self.assertEqual(first["id"],again["id"])
        doc=self.store.get(first["id"])
        self.assertEqual(doc["original_name"],"belge.txt")
        self.assertEqual(doc["company"],"Firma A")
        self.assertEqual(doc["folder"],"2026/Faturalar")
        self.assertIn("merhaba",doc["content_text"])
        self.assertEqual(self.store.verify()["errors"],[])

    def test_no_source_modification_after_import(self):
        p=self.make("receipt.txt",b"original")
        self.store.import_file(p)
        p.write_bytes(b"changed")
        self.assertTrue(self.store.search("original"))
        self.assertEqual(self.store.verify()["errors"],[])
        self.assertEqual(p.read_bytes(),b"changed")

    def test_duplicates_by_content_regardless_of_name(self):
        a=self.make("first.txt",b"same content")
        b=self.make("second.txt",b"same content")
        x=self.store.import_file(a)
        y=self.store.import_file(b)
        self.assertEqual(y["status"],"duplicate")
        self.assertEqual(len(self.store.search()),1)
        self.assertEqual(x["id"],y["id"])

    def test_search_filters_and_literal_wildcards(self):
        a=self.make("ilk.txt","fatura özel data".encode())
        b=self.make("son.txt",b"other file")
        self.store.import_file(a,company="Şirket A",folder="2026/Alış")
        self.store.import_file(b,company="Şirket B",folder="2026/Satış")
        self.assertEqual(len(self.store.search("özel")),1)
        self.assertEqual(len(self.store.search(company="Şirket A")),1)
        self.assertEqual(len(self.store.search(folder="2026/Satış")),1)
        self.assertEqual(len(self.store.search("%")),0)
        self.assertEqual(len(self.store.search("_")),0)
        self.assertEqual(len(self.store.search("' OR 1=1 --")),0)

    def test_edit_metadata_and_validations(self):
        id=self.store.import_file(self.make("x.txt"))["id"]
        self.store.edit(id,company="Yeni Şirket",doc_year=2026,doc_month=12,
                        title="Yeni belge",folder="A/B",tags="vergi,2026",notes="Önemli")
        doc=self.store.get(id)
        self.assertEqual(doc["title"],"Yeni belge")
        self.assertEqual(doc["doc_month"],12)
        self.assertEqual(doc["tags"],"vergi,2026")
        for kwargs in ({"doc_year":1800},{"doc_month":17},{"folder":"../secret"},{"bad_column":"x"}):
            with self.assertRaises(core.ArchiveError):
                self.store.edit(id,**kwargs)

    def test_trash_restore_keeps_bytes(self):
        id=self.store.import_file(self.make("image.txt",b"protected"))["id"]
        p=self.store.object_path(self.store.get(id)["sha256"])
        self.store.trash(id)
        self.assertIsNone(self.store.get(id))
        self.assertEqual(len(self.store.search(show_deleted=True)),1)
        self.assertTrue(p.is_file())
        self.store.trash(id,restore=True)
        self.assertEqual(len(self.store.search()),1)
        self.assertEqual(p.read_bytes(),b"protected")

    def test_export_no_overwrite_and_hash_verification(self):
        id=self.store.import_file(self.make("note.txt",b"expected"))["id"]
        (self.export/"note.txt").write_bytes(b"never overwrite")
        result=self.store.export_file(id,self.export)
        self.assertEqual(result.name,"note (2).txt")
        self.assertEqual(result.read_bytes(),b"expected")
        self.assertEqual((self.export/"note.txt").read_bytes(),b"never overwrite")
        self.assertEqual(self.store.verify()["checked"],1)

    def test_cancel_export_leaves_no_partial_file(self):
        identifier=self.store.import_file(self.make("report.txt",b"archive"))["id"]
        event=threading.Event()
        event.set()
        with self.assertRaises(InterruptedError):
            self.store.export_file(identifier,self.export,cancel=event)
        self.assertFalse(list(self.export.iterdir()))

    def test_corrupt_object_detected_and_export_blocked(self):
        id=self.store.import_file(self.make("tamper.txt",b"intact"))["id"]
        p=self.store.object_path(self.store.get(id)["sha256"])
        p.write_bytes(b"tampered")
        self.assertEqual(len(self.store.verify()["errors"]),1)
        with self.assertRaises(core.ArchiveError):
            self.store.export_file(id,self.export)
        with self.assertRaises(core.ArchiveError):
            self.store.export_backup(self.export)

    def test_backup_and_restore_with_metadata(self):
        id=self.store.import_file(self.make("a.txt","yedeğin aslı".encode()),company="Orijinal",folder="2026/Mayıs")["id"]
        self.store.edit(id,doc_month=5,notes="fatura",tags="önemli")
        backup=self.store.export_backup(self.export)
        self.assertEqual(backup["files"],1)
        target=Path(backup["path"])
        self.assertEqual(json.loads((target/"manifest.json").read_text())["format"],"ErvaArsiv-backup-v1")
        restored=core.Archive(self.base/"restored")
        outcome=restored.restore_backup(target)
        self.assertEqual(outcome,{"imported":1,"duplicate":0})
        doc=restored.search()[0]
        obj=restored.get(doc["id"])
        self.assertEqual(obj["notes"],"fatura")
        self.assertEqual(obj["company"],"Orijinal")
        self.assertEqual(obj["doc_month"],5)
        self.assertEqual(obj["original_name"],"a.txt")
        self.assertEqual(restored.verify()["errors"],[])
        self.assertEqual(restored.restore_backup(target)["duplicate"],1)

    def test_backup_bad_hash_rejected(self):
        self.store.import_file(self.make("value.txt",b"safe"))
        target=Path(self.store.export_backup(self.export)["path"])
        next((target/"files").iterdir()).write_bytes(b"evil")
        restored=core.Archive(self.base/"fresh")
        with self.assertRaises(core.ArchiveError):
            restored.restore_backup(target)
        self.assertFalse(restored.search())

    def test_backup_verifies_all_documents_before_importing(self):
        self.store.import_file(self.make("first.txt",b"first"))
        self.store.import_file(self.make("second.txt",b"second"))
        target=Path(self.store.export_backup(self.export)["path"])
        docs=list((target/"files").iterdir())
        self.assertEqual(len(docs),2)
        docs[1].write_bytes(b"bad")
        restored=core.Archive(self.base/"another-vault")
        with self.assertRaises(core.ArchiveError):
            restored.restore_backup(target)
        self.assertEqual(restored.search(),[])

    def test_backup_path_traversal_rejected(self):
        self.store.import_file(self.make("value.txt"))
        target=Path(self.store.export_backup(self.export)["path"])
        m=target/"manifest.json"
        data=json.loads(m.read_text())
        data["documents"][0]["file"]="../../private.txt"
        m.write_text(json.dumps(data))
        with self.assertRaises(core.ArchiveError):
            self.store.restore_backup(target)

    def test_import_of_deleted_document_restores_it(self):
        p=self.make("again.txt",b"not deleted")
        id=self.store.import_file(p)["id"]
        self.store.trash(id)
        self.assertIsNone(self.store.get(id))
        result=self.store.import_file(p)
        self.assertEqual(result["status"],"restored")
        self.assertIsNotNone(self.store.get(id))

    def test_archive_folder_cannot_be_imported_recursively(self):
        with self.assertRaises(core.ArchiveError):
            self.store.import_folder(self.base)
        with self.assertRaises(core.ArchiveError):
            self.store.import_file(self.store.database)

    def test_import_nested_folder(self):
        folder=self.source/"2026"
        self.make("2026/january/a.txt",b"A")
        self.make("2026/february/b.txt",b"B")
        outcome=self.store.import_folder(folder,company="A Şirketi",virtual_folder="Arşiv")
        self.assertEqual(outcome["imported"],2)
        self.assertEqual(self.store.search(folder="Arşiv/2026/january")[0]["title"],"a")
        self.assertEqual(self.store.search(folder="Arşiv/2026/february")[0]["title"],"b")

    def test_symlinks_rejected(self):
        p=self.make("data.txt")
        link=self.source/"link.txt"
        try:
            link.symlink_to(p)
        except (OSError,NotImplementedError):
            self.skipTest("Symlink capability unavailable")
        with self.assertRaises(core.ArchiveError):
            self.store.import_file(link)
        folder=self.source/"nested"
        folder.mkdir()
        (folder/"outside").symlink_to(self.source,target_is_directory=True)
        with self.assertRaises(core.ArchiveError):
            self.store.import_folder(folder)

    def test_cancel_no_incomplete_db_entry(self):
        p=self.make("large.bin",b"x"*262144)
        cancel=threading.Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            self.store.import_file(p,cancel=cancel)
        self.assertEqual(len(self.store.search()),0)
        self.assertFalse(list(self.store.staging.iterdir()))

    def test_preview_text_opaque_pdf_safe(self):
        id=self.store.import_file(self.make("opaque.pdf",b"not-a-real-pdf"))["id"]
        self.assertEqual(self.store.get(id)["kind"],"PDF")
        self.assertEqual(self.store.verify()["errors"],[])

    def test_xml_entity_rejected_without_erasing_file(self):
        xml=b'<!DOCTYPE root [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><root>&xxe;</root>'
        id=self.store.import_file(self.make("evil.xml",xml))["id"]
        self.assertEqual(self.store.get(id)["content_text"],"")
        self.assertEqual(self.store.verify()["errors"],[])

    def test_ocr_is_explicit_optional(self):
        id=self.store.import_file(self.make("a.png",b"test"))["id"]
        with patch("arsiv_core.shutil.which",return_value=None):
            with self.assertRaises(core.ArchiveError):
                core.update_ocr_text(self.store,id)

    def test_safe_export_name_cannot_escape(self):
        self.assertEqual(core.safe_export_name("../../foo.txt"),"foo.txt")
        self.assertNotIn(":",core.safe_export_name("C:/secret/name.txt"))
        for bad in ("a/../","../","a\\..\\b"):
            with self.assertRaises(core.ArchiveError):
                core.safe_folder(bad)

    def test_metadata_unchanged_if_import_missing(self):
        with self.assertRaises((OSError,core.ArchiveError)):
            self.store.import_file(self.source/"none.pdf")
        self.assertFalse(self.store.search())


if __name__=="__main__":
    unittest.main()
