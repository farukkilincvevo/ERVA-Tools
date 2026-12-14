import io,json,struct,unittest,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from bridge import Bridge
import native_host as host
import browser_integration as integration

class Tests(unittest.TestCase):
    def test_frame(self):
        s=io.BytesIO();host.respond(s,{"action":"ping"});s.seek(0);self.assertEqual(host.receive(s),{"action":"ping"})
        with self.assertRaises(ValueError):host.receive(io.BytesIO(struct.pack("<I",99999)))
    def test_registration(self):
        p=Path("/tmp/host")
        self.assertEqual(integration.manifest(False,p)["allowed_origins"],["chrome-extension://"+integration.CHROMIUM_ID+"/"])
        self.assertEqual(integration.manifest(True,p)["allowed_extensions"],[integration.FIREFOX_ID])
    def test_native_validation(self):
        with self.assertRaises(ValueError):host.handle({"action":"execute"})
        with self.assertRaises(ValueError):host.handle({"action":"download","url":"file:///tmp/x"})
        with patch.object(host,"command",return_value={"ok":True}) as command:
            self.assertTrue(host.handle({"action":"download","url":"https://example.com/x"})["ok"])
            command.assert_called_once_with("download","https://example.com/x")
    def test_auto_launch(self):
        with patch.object(host,"command",side_effect=[FileNotFoundError(),{"ok":True}]),patch.object(host,"launch") as launch,patch.object(host.time,"sleep"):
            self.assertTrue(host.handle({"action":"show"})["ok"]);launch.assert_called_once()
