"""Release integrity, installed discovery and non-destructive package tests."""
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import manager_core as core


def release(app="ErvaPDF", ver="1.2.3", os_suffix="Windows-Setup.exe", payload=b"hello"):
    name=f"{app}-{ver}-{os_suffix}"
    return {"tag_name":f"{app}-v{ver}","draft":False,"prerelease":False,
            "assets":[{"name":name,"browser_download_url":
                f"https://github.com/{core.REPO}/releases/download/{app}-v{ver}/{name}",
                "size":len(payload),"digest":"sha256:"+hashlib.sha256(payload).hexdigest(),"state":"uploaded"}]}


class Reader(io.BytesIO):
    def __init__(self,buffer,url):
        super().__init__(buffer)
        self.url=url
    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self,response):
        self.response=response
    def open(self,request,timeout=10):
        return self.response


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_app_catalog_contains_all_twelve(self):
        self.assertEqual(len(core.APPS),12)
        self.assertEqual(len(set(core.APPS)),12)

    def test_latest_stable_per_app(self):
        candidates=[release(ver="1.2.3"),release(ver="2.0.0"),release(ver="1.9.9")]
        self.assertEqual(core.app_release(candidates,"ErvaPDF")["tag_name"],"ErvaPDF-v2.0.0")
        candidates[1]["draft"]=True
        self.assertEqual(core.app_release(candidates,"ErvaPDF")["tag_name"],"ErvaPDF-v1.9.9")
        self.assertIsNone(core.app_release([], "ErvaPDF"))

    def test_choose_asset_platform(self):
        for system,machine,suffix in [("Windows","AMD64","Windows-Setup.exe"),
                                      ("Linux","x86_64","Linux-Setup.run"),
                                      ("Darwin","arm64","macOS.dmg")]:
            asset=core.choose_asset(release(os_suffix=suffix),"ErvaPDF",system,machine)
            self.assertEqual(asset["name"],"ErvaPDF-1.2.3-"+suffix)
        with self.assertRaises(core.ManagerError):
            core.choose_asset(release(),"ErvaPDF","Darwin","x86_64")

    def test_linux_deb_option(self):
        asset=core.choose_asset(release(os_suffix="Linux-amd64.deb"),
                                "ErvaPDF","Linux","x86_64",prefer_deb=True)
        self.assertTrue(asset["name"].endswith(".deb"))

    def test_asset_absent_or_digest_missing_rejected(self):
        r=release()
        r["assets"][0]["digest"]=None
        with self.assertRaises(core.ManagerError):
            core.choose_asset(r,"ErvaPDF","Windows","amd64")
        r=release()
        r["assets"][0]["browser_download_url"]="https://attacker.example/bad"
        with self.assertRaises(core.ManagerError):
            core.choose_asset(r,"ErvaPDF","Windows","amd64")

    def test_download_happy_path_and_cache(self):
        data=b"safe installer bytes"
        r=release(payload=data)
        asset=core.choose_asset(r,"ErvaPDF","Windows","amd64")
        dest=self.home/"downloads"
        opener=FakeOpener(Reader(data,asset["url"]))
        path=core.download_installer(asset,dest,opener=opener)
        self.assertEqual(path.read_bytes(),data)
        self.assertEqual(core.download_installer(asset,dest,opener=None),path)
        self.assertFalse(list(dest.glob("*.part")))

    def test_download_wrong_hash_does_not_publish_file(self):
        r=release(payload=b"good")
        asset=core.choose_asset(r,"ErvaPDF","Windows","amd64")
        with self.assertRaises(core.ManagerError):
            core.download_installer(asset,self.home,FakeOpener(Reader(b"evil",asset["url"])))
        self.assertFalse((self.home/asset["name"]).exists())

    def test_download_size_overrun_is_rejected(self):
        r=release(payload=b"abc")
        asset=core.choose_asset(r,"ErvaPDF","Windows","amd64")
        with self.assertRaises(core.ManagerError):
            core.download_installer(asset,self.home,FakeOpener(Reader(b"ABCD",asset["url"])))

    def test_redirect_host_rejected(self):
        for url in ["http://github.com/unsafe",
                    "https://evil.example/installer",
                    "https://github.com.evil.example/x",
                    "https://bob:pass@github.com/x"]:
            with self.subTest(url=url),self.assertRaises(core.ManagerError):
                core._allowed_url(url)

    def test_release_api_decode(self):
        response=Reader(json.dumps([release()]).encode(),core.API)
        rows=core.fetch_releases(opener=FakeOpener(response))
        self.assertEqual(rows[0]["tag_name"],"ErvaPDF-v1.2.3")

    def test_installed_root_only_official_marker(self):
        root=core.installation_root("ErvaPDF",self.home,"Linux")
        root.mkdir(parents=True)
        (root/"ErvaPDF").write_text("binary")
        marker=core.marker_file(root,"Linux")
        marker.write_text(json.dumps({"app":"ErvaPDF","version":"1.2.3","managed":[]}))
        self.assertEqual(core.installed("ErvaPDF",self.home,"Linux")["version"],"1.2.3")
        marker.write_text(json.dumps({"app":"Other","version":"1.2.3"}))
        self.assertIsNone(core.installed("ErvaPDF",self.home,"Linux"))

    def test_symlinked_root_ignored(self):
        root=core.installation_root("ErvaPDF",self.home,"Linux")
        root.parent.mkdir(parents=True)
        destination=self.home/"actual"
        destination.mkdir()
        try:
            root.symlink_to(destination,target_is_directory=True)
        except (OSError,NotImplementedError):
            self.skipTest("Symlink unavailable")
        self.assertIsNone(core.installed("ErvaPDF",self.home,"Linux"))

    def test_confirmed_windows_uninstall_only_native(self):
        fake_home=self.home
        with patch.dict("os.environ",{"LOCALAPPDATA":str(fake_home)},clear=False):
            root=core.installation_root("ErvaPDF",fake_home,"Windows")
            root.mkdir(parents=True,exist_ok=True)
            (root/"ErvaPDF.exe").write_bytes(b"app")
            (root/"Uninstall.exe").write_bytes(b"uninstall")
            (root/".erva-install.json").write_text(json.dumps({"app":"ErvaPDF","version":"1.2.3"}))
            calls=[]
            core.uninstall("ErvaPDF",fake_home,"Windows",launcher=lambda args:calls.append(args))
            self.assertEqual(calls,[[str(root/"Uninstall.exe")]])
            with self.assertRaises(core.ManagerError):
                core.uninstall("ErvaTools-Manager",fake_home,"Windows",launcher=lambda args:None)

    def test_os_x64_and_invalid_versions(self):
        self.assertEqual(core.compare_versions("1.0.0","1.2.0"),"Güncelleme var")
        self.assertEqual(core.compare_versions("1.2.0","1.2.0"),"Güncel")
        self.assertEqual(core.compare_versions(None,"1.2.0"),"Kurulu değil")
        with self.assertRaises(core.ManagerError):
            core.semver("1.0.0; rm -rf /")

    def test_installer_execution_only_after_rehash(self):
        data=b"original"
        asset=core.choose_asset(release(payload=data),"ErvaPDF","Windows","amd64")
        path=self.home/asset["name"]
        path.write_bytes(data)
        calls=[]
        core.open_installer(asset,path,launcher=lambda command:calls.append(command))
        self.assertEqual(calls,[[str(path.absolute())]])
        path.write_bytes(b"tampered")
        with self.assertRaises(core.ManagerError):
            core.open_installer(asset,path,launcher=lambda command:calls.append(command))
        self.assertEqual(len(calls),1)


if __name__=="__main__":
    unittest.main()
