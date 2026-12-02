import importlib.util
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_lib


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class OctoBBToolsTests(unittest.TestCase):
    def test_catalog_covers_seven_items_and_bundling(self):
        catalog, blobs = package_lib.catalog_items()
        self.assertEqual(catalog["schema"], 2)
        self.assertEqual(
            [item["id"] for item in catalog["items"]],
            ["weather", "map", "voice", "email", "recorder", "volte", "browser"],
        )
        by_id = dict((item["id"], item) for item in catalog["items"])
        self.assertEqual(by_id["weather"]["section"], "system")
        self.assertEqual(by_id["map"]["section"], "system")
        self.assertEqual(by_id["voice"]["section"], "system")
        self.assertEqual(by_id["email"]["section"], "system")
        self.assertEqual(by_id["email"]["kind"], "tool")
        self.assertEqual(by_id["recorder"]["section"], "app")
        self.assertEqual(by_id["volte"]["section"], "app")
        self.assertEqual(by_id["browser"]["section"], "app")
        # 5 small items bundled (~1.1 MB total), 63 MB browser external
        for item_id in ("weather", "map", "voice", "recorder", "volte"):
            self.assertTrue(by_id[item_id]["bundled"])
        self.assertFalse(by_id["browser"]["bundled"])
        self.assertEqual(by_id["browser"]["external_filename"], "bb10-browser.bar")
        bundled_bytes = sum(len(blobs[k]) for k in ("weather", "map", "voice", "recorder", "volte"))
        self.assertLess(bundled_bytes, 1_500_000)

        self.assertEqual(by_id["recorder"]["package_name"], "com.octoooo.bb10recorder")
        self.assertEqual(by_id["recorder"]["invoke_target"], "com.octoooo.bb10recorder.open")
        self.assertEqual(by_id["volte"]["package_name"], "com.octoooo.bb10volte")
        self.assertEqual(by_id["volte"]["invoke_target"], "com.octoooo.bb10volte.open")
        self.assertEqual(by_id["browser"]["title"], "BB-Chromium")
        self.assertEqual(by_id["browser"]["package_name"], "com.octoooo.bb10browser")
        self.assertEqual(by_id["browser"]["invoke_target"], "com.octoooo.bb10browser.open")
        for app_id, key in (
            ("recorder", b"Invoke-Target-Key: com.octoooo.bb10recorder.open"),
            ("volte", b"Invoke-Target-Key: com.octoooo.bb10volte.open"),
            ("browser", b"Invoke-Target-Key: com.octoooo.bb10browser.open"),
        ):
            with zipfile.ZipFile(io.BytesIO(blobs[app_id])) as archive:
                manifest = archive.read("META-INF/MANIFEST.MF")
            self.assertIn(key, manifest)
            self.assertEqual(manifest.count(key), 1)
            self.assertIn(("Package-Name: " + by_id[app_id]["package_name"]).encode("utf-8"), manifest)
            self.assertIn(b"Entry-Point-Key: e1", manifest)
        # Ensure bb10-browser.bar is byte-identical to catalog hash so website download matches!
        browser_src = Path(r"C:\LifeSpace\bb10-browser-repair\dist\bb10-browser.bar")
        if browser_src.is_file():
            self.assertEqual(by_id["browser"]["sha256"], package_lib.sha256(browser_src.read_bytes()))

        for item in catalog["items"]:
            if item["kind"] == "tool":
                self.assertEqual(item["size"], 0)
                self.assertEqual(item["sha256"], "")
            else:
                self.assertEqual(len(item["sha256"]), 64)
                self.assertEqual(item["size"], len(blobs[item["id"]]))
        encoded = json.dumps(catalog, ensure_ascii=True)
        self.assertNotIn("pppp", encoded)
        self.assertNotIn("OCTO_END", encoded)

    def test_app_zip_is_a_regular_file_pair(self):
        bar = b"PK\x03\x04bar-bytes"
        packed = package_lib.installer_zip("octobbtools-self", "octobbtools", "1.0.0", bar)
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            self.assertEqual(archive.namelist(), ["MANIFEST", "pkg.bar"])
            self.assertIn(b"Package-Id: octobbtools-self", archive.read("MANIFEST"))
            self.assertEqual(archive.read("pkg.bar"), bar)
            for info in archive.infolist():
                self.assertEqual(info.create_system, 3)
                self.assertEqual(info.external_attr >> 16, 0o100600)

    def test_weather_map_voice_patch_zips(self):
        _catalog, blobs = package_lib.catalog_items()
        with zipfile.ZipFile(io.BytesIO(blobs["weather"])) as archive:
            self.assertEqual(archive.namelist(), list(package_lib.WEATHER_FILES))
            script = archive.read("install.sh")
            self.assertEqual(script.count(b"bb10-weather-boot2"), 2)
            self.assertIn(b'grep -q "bb10-weather-boot2"', script)
            self.assertNotIn(b"/radio/", script)

        with zipfile.ZipFile(io.BytesIO(blobs["map"])) as archive:
            self.assertEqual(archive.namelist(), list(package_lib.MAP_FILES))
            script = archive.read("install.sh")
            self.assertIn(b"# bb10-map-boot-start", script)
            self.assertIn(b"# bb10-map-boot-end", script)
            self.assertNotIn(b"\r\n", script)
            self.assertNotIn(b"/radio/", script)

        with zipfile.ZipFile(io.BytesIO(blobs["voice"])) as archive:
            self.assertEqual(archive.namelist(), list(package_lib.VOICE_FILES))
            script = archive.read("install.sh")
            self.assertIn(b"# bb10-voice-boot-start", script)
            self.assertIn(b"# bb10-voice-boot-end", script)
            self.assertNotIn(b"\r\n", script)
            self.assertNotIn(b"/radio/", script)

    def test_bar_descriptor_uses_octoooo_domain_prefix(self):
        xml = (ROOT / "app" / "native" / "bar-descriptor.xml").read_text(encoding="utf-8")
        self.assertIn("<id>com.octoooo.octobbtools</id>", xml)
        self.assertIn('id="com.octoooo.octobbtools.open"', xml)
        self.assertIn("<mime-type>application/vnd.octoooo.bbtools</mime-type>", xml)
        self.assertNotIn("com.octolab.octobbtools", xml)
        self.assertTrue((ROOT / "app" / "native" / "assets" / "icon.png").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "brand-mark.png").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "AboutPage.qml").is_file())
        for qr in (
            "alipay-custom.png", "alipay-9_90.png", "alipay-19_90.png", "alipay-29_90.png",
            "wechat-custom.png", "wechat-9_90.png", "wechat-19_90.png", "wechat-29_90.png",
        ):
            self.assertTrue((ROOT / "app" / "native" / "assets" / "support" / qr).is_file())

    def test_agent_and_remote_scripts_compile_and_honor_markers(self):
        agent_path = ROOT / "app" / "native" / "assets" / "agent.py"
        source = agent_path.read_text(encoding="utf-8")
        self.assertNotIn("OCTO_END", source)
        self.assertIn("com.octoooo.octobbtools.", source)
        self.assertNotIn("com.octolab.octobbtools.", source)
        self.assertLess(len(source.encode("utf-8")), 180000)
        compile(source, str(agent_path), "exec")

        for script in sorted((ROOT / "tools" / "remote").glob("*.py")):
            code = script.read_text(encoding="utf-8")
            compile(code, str(script), "exec")

    def test_agent_email_preset_and_redaction(self):
        agent = load_module("octobb_agent", ROOT / "app" / "native" / "assets" / "agent.py")
        cfg = agent.resolve_email_config({
            "preset": "auto",
            "protocol": "imap",
            "email": "User@QQ.COM",
            "password": "top-secret-auth-code",
            "your_name": "Tester",
        })
        self.assertEqual(cfg["provider"], "imapemail")
        self.assertEqual(cfg["email"], "User@qq.com")
        self.assertEqual(cfg["incoming_server"], "imap.qq.com")
        self.assertEqual(cfg["smtp_server"], "smtp.qq.com")
        self.assertEqual(cfg["description"], "QQ")

        redacted = agent.email_redact(
            {"password": "top-secret-auth-code", "msg": "failed top-secret-auth-code here"},
            "top-secret-auth-code",
        )
        self.assertIs(redacted["password"], True)
        self.assertNotIn("top-secret-auth-code", redacted["msg"])
        self.assertIn("(secret)", redacted["msg"])


if __name__ == "__main__":
    unittest.main()
