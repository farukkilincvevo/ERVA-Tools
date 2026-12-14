import json
import secrets
import tempfile
import threading
import time
import unittest
from pathlib import Path

import transfer_core as core


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root/"source"
        self.dest = self.root/"received"
        self.source.mkdir()
        self.dest.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def start_receiver(self, allow=True, on_event=None):
        return core.Receiver(self.dest, lambda peer,offer: allow,
                             on_event=on_event, port=0)

    def test_pairing_code(self):
        a, b = core.secret_code(), core.secret_code()
        self.assertNotEqual(a,b)
        self.assertEqual(len(core.code_bytes(a)),20)
        for invalid in ("000000", "ABCD-EFGH", "", "A"*21):
            with self.assertRaises(core.TransferError):
                core.code_bytes(invalid)

    def test_private_network_only(self):
        for address in ("127.0.0.1","192.168.0.1","10.0.2.5","172.20.1.1"):
            self.assertTrue(core.local_peer(address))
        for address in ("8.8.8.8","1.1.1.1","unknown.local","169.99.0.1"):
            self.assertFalse(core.local_peer(address))

    def test_unsafe_paths(self):
        for name in ("../secret","/root/s","dir/../secret","C:/file","a\\b","CON.txt",
                     "folder/.", "folder//broken", "foo:bar","bad.", ""):
            with self.subTest(name=name):
                with self.assertRaises(core.TransferError):
                    core.valid_rel(name)
        self.assertEqual(core.valid_rel("Klasör/çalışma 1.txt").as_posix(),"Klasör/çalışma 1.txt")

    def test_manifest_bad_sizes_and_collision(self):
        a = {"type":"offer","files":[{"path":"abc/file","size":3}],
             "dirs":["abc"],"bytes":3}
        self.assertEqual(core.verify_offer(a),3)
        for item in ({**a,"bytes":2},
                     {**a,"files":[{"path":"../bad","size":3}]},
                     {**a,"files":[{"path":"abc","size":3}]},
                     {**a,"files":[{"path":"abc/file","size":-1}]}):
            with self.assertRaises(core.TransferError):
                core.verify_offer(item)

    def test_encrypted_file_and_nested_folder_round_trip(self):
        folder = self.source/"hello"
        (folder/"a").mkdir(parents=True)
        (folder/"empty").mkdir(parents=True)
        expected = secrets.token_bytes(500000)
        (folder/"a"/"file.bin").write_bytes(expected)
        (folder/"blank.txt").write_bytes(b"")
        events = []
        receiver = self.start_receiver(on_event=lambda typ,msg:events.append((typ,msg)))
        try:
            result = core.send("127.0.0.1",receiver.port,receiver.code,folder=folder)
            self.assertEqual(result["files"],2)
            self.assertEqual(result["bytes"],len(expected))
            for _ in range(40):
                if any(e[0]=="complete" for e in events):
                    break
                time.sleep(.05)
            self.assertTrue(any(e[0]=="complete" for e in events),events)
            output = next(self.dest.glob("ErvaTransfer-*/hello"))
            self.assertEqual((output/"a"/"file.bin").read_bytes(),expected)
            self.assertEqual((output/"blank.txt").read_bytes(),b"")
            self.assertTrue((output/"empty").is_dir())
            self.assertFalse(list(self.dest.glob("*.partial")))
        finally:
            receiver.stop()

    def test_multiple_files_and_sender_receipt(self):
        p = self.source/"a.txt"
        q = self.source/"b.txt"
        p.write_bytes(b"ABC")
        q.write_bytes(b"XYZ")
        receiver = self.start_receiver()
        try:
            result = core.send("127.0.0.1",receiver.port,receiver.code,files=[p,q])
            self.assertEqual(result,{"bytes":6,"files":2})
            output = next(self.dest.glob("ErvaTransfer-*/Dosyalar"))
            self.assertEqual((output/"a.txt").read_bytes(),b"ABC")
            self.assertEqual((output/"b.txt").read_bytes(),b"XYZ")
        finally:
            receiver.stop()

    def test_rejection_does_not_create_folder(self):
        p = self.source/"data.txt"
        p.write_text("never")
        receiver = self.start_receiver(allow=False)
        try:
            with self.assertRaises(core.TransferError):
                core.send("127.0.0.1",receiver.port,receiver.code,files=[p])
            self.assertFalse(list(self.dest.iterdir()))
        finally:
            receiver.stop()

    def test_wrong_code_does_not_create_folder(self):
        p = self.source/"data.txt"
        p.write_text("never")
        receiver = self.start_receiver()
        wrong = core.secret_code()
        try:
            with self.assertRaises(core.TransferError):
                core.send("127.0.0.1",receiver.port,wrong,files=[p])
            self.assertFalse(list(self.dest.iterdir()))
        finally:
            receiver.stop()

    def test_cancel_before_first_byte(self):
        p = self.source/"big.dat"
        p.write_bytes(b"1"*65536)
        cancel = threading.Event()
        cancel.set()
        receiver = self.start_receiver()
        try:
            with self.assertRaises(InterruptedError):
                core.send("127.0.0.1",receiver.port,receiver.code,files=[p],cancel=cancel)
            self.assertFalse(list(self.dest.iterdir()))
        finally:
            receiver.stop()

    def test_duplicate_files_rejected(self):
        p = self.source/"a.txt"
        p.write_text("hi")
        with self.assertRaises(core.TransferError):
            core.inventory(files=[p,p])

    def test_symlink_source_denied(self):
        p = self.source/"real.txt"
        p.write_text("secret")
        link = self.source/"link.txt"
        try:
            link.symlink_to(p)
        except (OSError,NotImplementedError):
            self.skipTest("No symlink permission")
        with self.assertRaises(core.TransferError):
            core.inventory(files=[link])

    def test_discover_local_receiver(self):
        receiver = self.start_receiver()
        try:
            time.sleep(.12)
            results = core.discover(seconds=.6)
            self.assertTrue(any(x["port"] == receiver.port for x in results),results)
        finally:
            receiver.stop()


if __name__ == "__main__":
    unittest.main()
