import ast
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import tokenize
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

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
    def test_catalog_covers_nine_items_and_bundling(self):
        catalog, blobs = package_lib.catalog_items()
        self.assertEqual(catalog["schema"], 2)
        self.assertEqual(
            [item["id"] for item in catalog["items"]],
            ["weather", "map", "voice", "email", "font", "bar", "recorder", "volte", "auth", "browser"],
        )
        by_id = dict((item["id"], item) for item in catalog["items"])
        self.assertEqual(by_id["weather"]["section"], "system")
        self.assertEqual(by_id["map"]["section"], "system")
        self.assertEqual(by_id["voice"]["section"], "system")
        self.assertEqual(by_id["email"]["section"], "system")
        self.assertEqual(by_id["email"]["kind"], "tool")
        self.assertEqual(by_id["font"]["section"], "system")
        self.assertEqual(by_id["font"]["kind"], "tool")
        self.assertEqual(by_id["recorder"]["section"], "app")
        self.assertEqual(by_id["volte"]["section"], "app")
        self.assertEqual(by_id["auth"]["section"], "app")
        self.assertEqual(by_id["browser"]["section"], "app")
        # 6 small items bundled (~1.3 MB total), 63 MB browser external
        for item_id in ("weather", "map", "voice", "recorder", "volte", "auth"):
            self.assertTrue(by_id[item_id]["bundled"])
        self.assertFalse(by_id["browser"]["bundled"])
        self.assertEqual(by_id["browser"]["external_filename"], "bb10-browser.bar")
        bundled_bytes = sum(len(blobs[k]) for k in ("weather", "map", "voice", "recorder", "volte", "auth"))
        self.assertLess(bundled_bytes, 1_800_000)

        self.assertEqual(by_id["recorder"]["package_name"], "com.octoooo.bb10recorder")
        self.assertEqual(by_id["weather"]["invoke_target"], "sys.weather.app")
        self.assertEqual(by_id["recorder"]["invoke_target"], "com.octoooo.bb10recorder.open")
        self.assertEqual(by_id["volte"]["package_name"], "com.octoooo.bb10volte")
        self.assertEqual(by_id["volte"]["invoke_target"], "com.octoooo.bb10volte.open")
        self.assertEqual(by_id["auth"]["title"], "BB10 验证器")
        self.assertEqual(by_id["auth"]["package_name"], "com.octoooo.bb10auth")
        self.assertEqual(by_id["auth"]["invoke_target"], "com.octoooo.bb10auth.open")
        self.assertEqual(by_id["auth"]["version"], "1.0.0.3")
        self.assertEqual(by_id["browser"]["title"], "BB-Chromium")
        self.assertEqual(by_id["browser"]["package_name"], "com.octoooo.bb10browser")
        self.assertEqual(by_id["browser"]["invoke_target"], "com.octoooo.bb10browser.open")
        for app_id, key in (
            ("recorder", b"Invoke-Target-Key: com.octoooo.bb10recorder.open"),
            ("volte", b"Invoke-Target-Key: com.octoooo.bb10volte.open"),
            ("auth", b"Invoke-Target-Key: com.octoooo.bb10auth.open"),
            ("browser", b"Invoke-Target-Key: com.octoooo.bb10browser.open"),
        ):
            with zipfile.ZipFile(io.BytesIO(blobs[app_id])) as archive:
                manifest = archive.read("META-INF/MANIFEST.MF")
            self.assertIn(key, manifest)
            self.assertEqual(manifest.count(key), 1)
            self.assertIn(("Package-Name: " + by_id[app_id]["package_name"]).encode("utf-8"), manifest)
            self.assertIn(b"Entry-Point-Key: e1", manifest)
        # Verify the catalog identifies the matching browser release.
        self.assertEqual(by_id["browser"]["version"], "2.2.0.5")
        browser_source = next(item for item in package_lib.SOURCES if item["id"] == "browser")
        self.assertEqual(package_lib.sha256(blobs["browser"]), browser_source["pinned_sha256"])
        self.assertEqual(by_id["browser"]["package_name"], "com.octoooo.bb10browser")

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

    def _assert_py32_compatible(self, source_text, filename):
        tree = ast.parse(source_text, filename=filename)
        pep3151 = {
            "FileNotFoundError", "FileExistsError", "PermissionError", "TimeoutError",
            "ConnectionError", "ConnectionResetError", "ConnectionRefusedError",
            "BrokenPipeError", "IsADirectoryError", "NotADirectoryError",
        }
        for node in ast.walk(tree):
            if hasattr(ast, "JoinedStr") and isinstance(node, ast.JoinedStr):
                self.fail("f-string (Python 3.6+) forbidden on BB10 Python 3.2 in %s:%s" % (filename, node.lineno))
            if hasattr(ast, "YieldFrom") and isinstance(node, ast.YieldFrom):
                self.fail("yield from (Python 3.3+) forbidden on BB10 Python 3.2 in %s:%s" % (filename, node.lineno))
            if isinstance(node, ast.Attribute) and node.attr == "replace":
                if isinstance(node.value, ast.Name) and node.value.id == "os":
                    self.fail("os.replace (Python 3.3+) forbidden on BB10 Python 3.2 in %s:%s" % (filename, node.lineno))
            if isinstance(node, ast.Name) and node.id in pep3151:
                self.fail("PEP 3151 exception %s (Python 3.3+) forbidden on BB10 Python 3.2 in %s:%s" % (node.id, filename, node.lineno))
        for tok in tokenize.generate_tokens(io.StringIO(source_text).readline):
            if tok.type == tokenize.STRING:
                prefix = tok.string.split('"', 1)[0].split("'", 1)[0].lower()
                if "u" in prefix:
                    self.fail("u'' literal (Python 3.3+) forbidden on BB10 Python 3.2 in %s:%s" % (filename, tok.start[0]))

    def test_startup_restores_only_current_weather_with_failed_health(self):
        agent = load_module("weather_restore", ROOT / "app/native/assets/agent.py")
        for current, healthy, expected in ((False, False, 0), (True, True, 0), (True, False, 1)):
            with mock.patch.object(agent, "weather_files_current", return_value=current), \
                    mock.patch.object(agent, "weather_health", return_value=healthy), \
                    mock.patch.object(agent, "_ensure_patch_runtime") as start, \
                    mock.patch.object(agent, "wait_for_weather") as wait:
                agent.resume_enabled_weather(b"bundled archive")
                self.assertEqual(start.call_count, expected)
                self.assertEqual(wait.call_count, expected)

    def test_forecast_falls_back_before_plain_http_and_caches_result(self):
        weather = load_module("weather_forecast", package_lib.WEATHER / "device/weather_shim.py")
        data = {"current": {"temperature_2m": 17}}
        with mock.patch.object(weather, "fetch_json", side_effect=IOError("TLS timeout")) as primary, \
                mock.patch.object(weather, "_fetch_met_no_as_openmeteo", return_value=data) as backup, \
                mock.patch.object(weather, "log"):
            self.assertEqual(weather._fetch_forecast_cached(32.06, 118.79, "zh"), data)
            self.assertEqual(weather._fetch_forecast_cached(32.06, 118.79, "zh"), data)
            primary.assert_called_once_with(weather.forecast_url(32.06, 118.79, "zh"),
                                            timeout=3.5, retries=1)
            backup.assert_called_once_with(32.06, 118.79)

    def test_weather_search_returns_native_citylist_attributes(self):
        weather = load_module("weather_search", package_lib.WEATHER / "device/weather_shim.py")
        shanghai = dict(id="sh", name="上海", admin1="上海市", country="中国", country_code="CN",
                        latitude=31.23, longitude=121.47)
        us = dict(shanghai, id="us", name='A & "B"', country_code="US")
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(weather, "CITY_ID_PATH", str(Path(directory) / "cities")), \
                mock.patch.object(weather, "_geocode_cities", return_value=[shanghai, us]):
            result = ET.fromstring(weather.search_cities("上海", "zh")).find("{*}citylist")
            self.assertEqual(result.attrib, {"us": "1", "intl": "1"})
            self.assertEqual(len(result), 2)
            self.assertEqual(result[0].attrib, {"city": "上海", "adminArea": "上海市",
                             "country": "中国", "countryCode": "CN", "location": "cityId:sh"})
            self.assertEqual(result[1].get("city"), us["name"])
            self.assertEqual(weather.resolve_location(result[0].get("location"), "zh"), (31.23, 121.47))
        with mock.patch.object(weather, "_geocode_cities", return_value=[]):
            result = ET.fromstring(weather.search_cities("missing", "en")).find("{*}citylist")
            self.assertEqual(result.attrib, {"us": "0", "intl": "0"})
            self.assertEqual(len(result), 0)

    def test_weather_map_voice_patch_zips(self):
        _catalog, blobs = package_lib.catalog_items()
        with zipfile.ZipFile(io.BytesIO(blobs["weather"])) as archive:
            self.assertEqual(
                [n for n in archive.namelist() if not n.startswith("device/i18n/")],
                list(package_lib.WEATHER_FILES),
            )
            self.assertIn("device/i18n/en.json", archive.namelist())
            self.assertIn("device/i18n/zh.json", archive.namelist())
            script = archive.read("install.sh")
            self.assertIn(b"/var/addons/bb10-weather/init/start.sh", script)
            self.assertNotIn(b"__root", script)
            self.assertNotIn(b"u_root", script)
            self.assertNotIn(b'cat >> "$tmp_hook"', script)
            self.assertIn(b"umask 022", script)
            self.assertIn(b"chmod 755", script)
            self.assertIn(b'pathtrust "!$APP/native/lib/libweatherlib.so.1"', script)
            self.assertNotIn(b"\r\n", script)
            self.assertNotIn(b"/radio/", script)
            for member in package_lib.WEATHER_FILES:
                raw = archive.read(member)
                self.assertNotIn(b"\r\n", raw, msg="CRLF found in weather/" + member)
                if member.endswith(".py"):
                    self._assert_py32_compatible(raw.decode("utf-8"), "weather/" + member)
            self.assertIn(b'urlsplit', archive.read("device/weather_shim.py"))
            w_start = archive.read("device/start.sh")
            self.assertNotIn(b'pidin -p "$holder" >/dev/null', w_start)
            self.assertIn(b'grep -q "[b]b10_weather/device/start.sh"', w_start)

        with zipfile.ZipFile(io.BytesIO(blobs["map"])) as archive:
            self.assertEqual(
                [n for n in archive.namelist() if not n.startswith("i18n/")],
                list(package_lib.MAP_FILES),
            )
            self.assertIn("i18n/en.json", archive.namelist())
            self.assertIn("i18n/zh.json", archive.namelist())
            script = archive.read("install.sh")
            self.assertIn(b"/var/addons/bb10-map/init/start.sh", script)
            self.assertNotIn(b"__root", script)
            self.assertNotIn(b"u_root", script)
            self.assertNotIn(b'cat >> "$tmp_hook"', script)
            self.assertNotIn(b"python3.2 -c", script)
            self.assertIn(b"umask 022", script)
            self.assertIn(b"chmod 755", script)
            self.assertNotIn(b"\r\n", script)
            self.assertNotIn(b"/radio/", script)
            for member in package_lib.MAP_FILES:
                raw = archive.read(member)
                self.assertNotIn(b"\r\n", raw, msg="CRLF found in map/" + member)
                if member.endswith(".py"):
                    self._assert_py32_compatible(raw.decode("utf-8"), "map/" + member)
            self.assertIn(b'urlsplit', archive.read("device/map_shim.py"))
            m_start = archive.read("device/start.sh")
            self.assertNotIn(b'pidin -p "$holder" >/dev/null', m_start)
            self.assertIn(b'grep -q "[b]b10_map/device/start.sh"', m_start)
            m_uninst = archive.read("uninstall.sh")
            self.assertIn(b"umask 022", m_uninst)
            self.assertIn(b'[ -s "$tmp_hook" ]', m_uninst)
            self.assertNotIn(b"printf ", m_uninst)

        with zipfile.ZipFile(io.BytesIO(blobs["voice"])) as archive:
            self.assertEqual(
                [n for n in archive.namelist() if not n.startswith("phone/i18n/")],
                list(package_lib.VOICE_FILES),
            )
            self.assertIn("phone/i18n/en.json", archive.namelist())
            self.assertIn("phone/i18n/zh.json", archive.namelist())
            script = archive.read("install.sh")
            self.assertIn(b"/var/addons/bb10-voice-input/init/start.sh", script)
            self.assertNotIn(b"__root", script)
            self.assertNotIn(b"u_root", script)
            self.assertNotIn(b'cat >> "$tmp_hook"', script)
            self.assertIn(b"umask 022", script)
            self.assertIn(b"chmod 755", script)
            self.assertNotIn(b"/base/bin/mount", script)
            self.assertNotIn(b"\r\n", script)
            self.assertNotIn(b"/radio/", script)
            for member in package_lib.VOICE_FILES:
                raw = archive.read(member)
                self.assertNotIn(b"\r\n", raw, msg="CRLF found in voice/" + member)
                if member.endswith(".py"):
                    self._assert_py32_compatible(raw.decode("utf-8"), "voice/" + member)
            v_start = archive.read("phone/start_local.sh")
            self.assertIn(b'grep -q "[s]tart_local.sh"', v_start)

    def test_bar_descriptor_uses_octoooo_domain_prefix(self):
        xml = (ROOT / "app" / "native" / "bar-descriptor.xml").read_text(encoding="utf-8")
        self.assertIn("<id>com.octoooo.octobbtools</id>", xml)
        self.assertIn('id="com.octoooo.octobbtools.open"', xml)
        self.assertIn("<mime-type>application/vnd.octoooo.bbtools</mime-type>", xml)
        self.assertNotIn("com.octolab.octobbtools", xml)
        self.assertTrue((ROOT / "app" / "native" / "assets" / "icon.png").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "brand-mark.png").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "AboutPage.qml").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "FontPage.qml").is_file())
        self.assertTrue((ROOT / "app" / "native" / "assets" / "icons" / "ic_font.png").is_file())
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
        self._assert_py32_compatible(source, str(agent_path))
        compile(source, str(agent_path), "exec")

        for script in sorted((ROOT / "tools" / "remote").glob("*.py")):
            code = script.read_text(encoding="utf-8")
            self._assert_py32_compatible(code, str(script))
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

    def test_agent_font_ttf_validation_and_alignment(self):
        agent = load_module("octobb_agent_font", ROOT / "app" / "native" / "assets" / "agent.py")
        with self.assertRaises(agent.AgentError) as cm_ttc:
            agent.align_ttf_bytes(b"ttcf" + b"\x00" * 2048, "regular")
        self.assertIn(".ttc", str(cm_ttc.exception))

        with self.assertRaises(agent.AgentError) as cm_otf:
            agent.align_ttf_bytes(b"OTTO" + b"\x00" * 2048, "regular")
        self.assertIn(".otf", str(cm_otf.exception))

        with self.assertRaises(agent.AgentError):
            agent.align_ttf_bytes(b"not-a-font" * 200, "regular")

        with self.assertRaises(agent.AgentError):
            agent.align_ttf_bytes(b"\x00\x01\x00\x00" + b"\x00" * 100, "regular")

        simkai = Path(r"C:\Windows\Fonts\simkai.ttf")
        if simkai.is_file():
            probed = agent.probe_ttf_file(str(simkai))
            self.assertEqual(probed["size"], simkai.stat().st_size)
            self.assertTrue(probed["family"])
            self.assertGreaterEqual(probed["units_per_em"], 16)

            raw = simkai.read_bytes()
            reg_bytes, reg_info = agent.align_ttf_bytes(raw, "regular")
            self.assertEqual(agent.sfnt_checksum(reg_bytes), 0xB1B0AFBA)
            _sfnt, reg_tables = agent.parse_ttf_header(reg_bytes[:4108], len(reg_bytes))
            self.assertNotIn("DSIG", reg_tables)
            _cs, noff, nlen = reg_tables["name"]
            reg_name_raw = reg_bytes[noff:noff + nlen]
            self.assertIn(b"MHeiMediumGB18030", reg_name_raw)
            self.assertEqual(agent.extract_ttf_family(reg_name_raw), "Monotype Hei GB18030")
            self.assertTrue(reg_info["family"])

            bold_bytes, _bold_info = agent.align_ttf_bytes(raw, "bold")
            self.assertEqual(agent.sfnt_checksum(bold_bytes), 0xB1B0AFBA)
            _sfnt, bold_tables = agent.parse_ttf_header(bold_bytes[:4108], len(bold_bytes))
            _cs, bnoff, bnlen = bold_tables["name"]
            self.assertIn(b"MHeiBoldGB18030", bold_bytes[bnoff:bnoff + bnlen])

    def test_agent_font_boot_hook_and_path_guard(self):
        agent = load_module("octobb_agent_font2", ROOT / "app" / "native" / "assets" / "agent.py")
        existing = (
            "#!/bin/sh\n"
            "readonly ANDROID_PLAYER=\"sys.android.test\"\n"
            "log \"SUCCESS: All operations completed.\"\n\n"
            "# bb10-voice-boot-start\n/base/bin/__root << 'ENDHOOK'\necho voice\nENDHOOK\n# bb10-voice-boot-end\n\n"
            "# bb10-weather-boot2\n/base/bin/__root << 'ENDHOOK'\necho weather\nENDHOOK\n\n"
            "# bb10-map-boot-start\n/base/bin/__root << 'ENDHOOK'\necho map\nENDHOOK\n# bb10-map-boot-end\n\n"
            "# bb10-font-boot-start\n/base/bin/__root << 'ENDHOOK'\necho font\nENDHOOK\n# bb10-font-boot-end\n"
        )
        cleaned = agent.strip_legacy_boot_hooks(existing)
        self.assertIn("ANDROID_PLAYER", cleaned)
        self.assertIn("SUCCESS: All operations completed.", cleaned)
        self.assertNotIn("__root", cleaned)
        self.assertNotIn("bb10-weather-boot", cleaned)
        self.assertNotIn("bb10-map-boot-start", cleaned)
        self.assertNotIn("bb10-voice-boot-start", cleaned)
        self.assertNotIn(agent.FONT_BOOT_START, cleaned)
        self.assertTrue(agent._is_valid_autoroot_install_sh(cleaned))
        self.assertFalse(agent._is_valid_autoroot_install_sh("#!/bin/sh\n"))

        addon_script = agent.build_font_addon_script()
        self.assertIn(b"/proc/boot/pathtrust", addon_script)
        self.assertIn(agent.FONT_BOOT_SCRIPT.encode("ascii"), addon_script)
        self.assertNotIn(b"__root", addon_script)
        self.assertNotIn(b"u_root", addon_script)

        # Verify heal_rootdata_install_sh atomically cleans legacy hooks & migrates font boot to /var/addons/bb10-font/init/start.sh
        with tempfile.TemporaryDirectory() as tmp:
            fake_install = Path(tmp) / "install.sh"
            fake_install.write_text(existing, encoding="utf-8", newline="\n")
            fake_addon_dir = Path(tmp) / "addons" / "bb10-font"
            fake_addon_init = fake_addon_dir / "init"
            fake_addon_script = fake_addon_init / "start.sh"
            fake_font_boot = Path(tmp) / "apply_boot.sh"
            fake_font_reg = Path(tmp) / "custom_regular.ttf"
            fake_font_boot.write_text("#!/bin/sh\n", encoding="utf-8")
            fake_font_reg.write_bytes(b"\x00" * 64)
            with mock.patch.object(agent, "FONT_ADDON_DIR", str(fake_addon_dir)), \
                 mock.patch.object(agent, "FONT_ADDON_INIT_DIR", str(fake_addon_init)), \
                 mock.patch.object(agent, "FONT_ADDON_SCRIPT", str(fake_addon_script)), \
                 mock.patch.object(agent, "FONT_BOOT_SCRIPT", str(fake_font_boot)), \
                 mock.patch.object(agent, "FONT_REGULAR_FILE", str(fake_font_reg)), \
                 mock.patch.object(agent.subprocess, "call", return_value=0):
                repaired = agent.heal_rootdata_install_sh(target=str(fake_install))
                self.assertTrue(repaired)
                self.assertFalse(agent.heal_rootdata_install_sh(target=str(fake_install)))
            after = fake_install.read_text(encoding="utf-8")
            self.assertNotIn("__root", after)
            self.assertIn("ANDROID_PLAYER", after)
            self.assertTrue(fake_addon_script.is_file())
            self.assertNotIn(b"__root", fake_addon_script.read_bytes())

            # Must refuse to overwrite a corrupted/non-AutoRoot file
            bad_install = Path(tmp) / "bad.sh"
            bad_install.write_text("# bb10-map-boot-start\necho x\n# bb10-map-boot-end\n", encoding="utf-8")
            self.assertFalse(agent.heal_rootdata_install_sh(target=str(bad_install)))
            self.assertIn("bb10-map-boot-start", bad_install.read_text(encoding="utf-8"))

        # Verify ToolsController gates early-boot u_root/__root exec before AutoRoot trusts them
        cpp = (ROOT / "app" / "native" / "src" / "toolscontroller.cpp").read_text(encoding="utf-8")
        self.assertIn("isAutoRootBinaryTrustedForExec", cpp)
        self.assertIn("/tmp/root.done", cpp)
        self.assertIn("'/base/bin/__root': trusted", cpp)
        self.assertIn("'/base/bin/u_root': trusted", cpp)

        script = agent.build_font_boot_script()
        self.assertNotIn(b"/radio/", script)
        self.assertNotIn(b"navigator", script)
        self.assertNotIn(b"*bin/cascades", script)
        self.assertIn(b"/bin/cascades /dev/cascades", script)
        self.assertIn(b"sleep 1", script)
        self.assertIn(b"list_has", script)

    def test_zygote_reload_waits_for_a_new_pid(self):
        agent = load_module("octobb_agent_zygote", ROOT / "app" / "native" / "assets" / "agent.py")
        text = "\n".join([
            "10 /bin/cascades /dev/cascades",
            "11 /apps/sys.settings/native/libsettings",
            "12 /bin/cascades",
            "18 /bin/cascades /dev/cascades /apps/sys.settings/native/libsettings",
            "  ",
            "not-a-pid /bin/cascades /dev/cascades",
        ])
        self.assertEqual(agent.parse_cascades_zygote_pids(text), [10])
        snapshots = {"n": 0}

        def read_text():
            snapshots["n"] += 1
            if snapshots["n"] < 3:
                return "10 /bin/cascades /dev/cascades\n"
            return "99 /bin/cascades /dev/cascades\n"

        killed = []
        pauses = []
        state = agent.reload_cascades_zygote(
            read_text=read_text,
            kill_pid=lambda pid: killed.append(pid),
            pause=lambda seconds: pauses.append(seconds),
            timeout=5,
        )
        self.assertEqual(state, "respawned")
        self.assertEqual(killed, [10])
        self.assertEqual(pauses, [1])

        def still_old():
            return "10 /bin/cascades /dev/cascades\n"

        state = agent.reload_cascades_zygote(
            read_text=still_old,
            kill_pid=lambda pid: None,
            pause=lambda seconds: None,
            timeout=2,
        )
        self.assertEqual(state, "unchanged")

        gone = {"n": 0}

        def disappeared():
            gone["n"] += 1
            if gone["n"] == 1:
                return "10 /bin/cascades /dev/cascades\n"
            return ""

        state = agent.reload_cascades_zygote(
            read_text=disappeared,
            kill_pid=lambda pid: None,
            pause=lambda seconds: None,
            timeout=1,
        )
        self.assertEqual(state, "missing")
        self.assertEqual(agent.reload_cascades_zygote(read_text=lambda: "", kill_pid=lambda pid: None, pause=lambda seconds: None), "absent")

        for bad in ("", "relative.ttf", "/etc/passwd", "/base/usr/fonts/x.ttf", "/var/octobbtools/agent.py"):
            with self.assertRaises(agent.AgentError):
                agent.validate_user_font_path(bad)

    def test_open_source_license_and_copy_alignment(self):
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("PolyForm Noncommercial License 1.0.0", license_text)
        self.assertIn("octoooo@octoooo.com", license_text)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("PolyForm Noncommercial License 1.0.0", readme)
        self.assertIn("https://github.com/Octo-o-o-o/OctoBBTools", readme)
        self.assertIn("https://github.com/Octo-o-o-o/BB-Chromium", readme)

        for rel in (
            "app/native/assets/AboutPage.qml",
            "website/src/index.html",
            "website/src/app.js",
            "DESIGN.md",
            "README.md",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            lower = text.lower()
            self.assertNotIn("暂不开源", text, msg=f"closed-source text still in {rel}")
            self.assertNotIn("closed_source", lower, msg=f"closed_source still in {rel}")
            self.assertNotIn("closed-source", lower, msg=f"closed-source still in {rel}")
            self.assertNotIn("source closed", lower, msg=f"source closed still in {rel}")

    def test_agent_permissions_upgrade_detection_and_trust_recursive(self):
        agent = load_module("octobb_agent_perm", ROOT / "app" / "native" / "assets" / "agent.py")
        _catalog, blobs = package_lib.catalog_items()

        # 1. Verify weather_current returns False when native/lib lacks o+rx, while weather_files_present is True -> upgrade
        with mock.patch.object(agent, "find_dir", return_value="/apps/sys.weather.test"), \
             mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent, "_file_world_rx", return_value=True), \
             mock.patch.object(agent, "_dir_world_rx", return_value=False), \
             mock.patch.object(agent, "_file_world_r", return_value=True), \
             mock.patch.object(agent, "read_file", return_value=agent.WEATHER_URL * 3):
            self.assertFalse(agent.weather_current(blobs["weather"]))
            self.assertTrue(agent.weather_files_present())
            row = agent.describe(
                {"id": "weather", "title": "系统天气", "section": "system", "kind": "patch", "bundled": True},
                blobs["weather"],
            )
            self.assertEqual(row["state"], "upgrade")

        # 2. Verify map_current returns False when /var/bb10_map lacks o+rx, while map_files_present is True -> upgrade
        with mock.patch.object(agent, "find_dir", return_value="/apps/com.tcs.maps.test"), \
             mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent, "_file_world_rx", return_value=True), \
             mock.patch.object(agent, "_dir_world_rx", return_value=False), \
             mock.patch.object(agent, "_file_world_r", return_value=True), \
             mock.patch.object(agent, "map_binary_patched_file", return_value=True):
            self.assertFalse(agent.map_current(blobs["map"]))
            self.assertTrue(agent.map_files_present())
            row = agent.describe(
                {"id": "map", "title": "系统地图", "section": "system", "kind": "patch", "bundled": True},
                blobs["map"],
            )
            self.assertEqual(row["state"], "upgrade")

        # 3. Verify voice_current returns False when prompts-*.cfg lacks o+r, while voice_files_present is True -> upgrade
        with mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent, "_file_world_rx", return_value=True), \
             mock.patch.object(agent, "_dir_world_rx", return_value=True), \
             mock.patch.object(agent.os, "listdir", return_value=["prompts-zh-CN.cfg"]), \
             mock.patch.object(agent, "_file_world_r", return_value=False):
            self.assertFalse(agent.voice_current(blobs["voice"]))
            self.assertTrue(agent.voice_files_present())
            row = agent.describe(
                {"id": "voice", "title": "语音输入", "section": "system", "kind": "patch", "bundled": True},
                blobs["voice"],
            )
            self.assertEqual(row["state"], "upgrade")

        # 4. Verify trust_installed walks nested ELF files (like BB-Chromium engine/lib*.so)
        with tempfile.TemporaryDirectory() as tmp:
            native = Path(tmp) / "native"
            nested = native / "engine"
            nested.mkdir(parents=True)
            exe = native / "bb10browser"
            so = nested / "libblink.so"
            txt = native / "readme.txt"
            exe.write_bytes(b"\x7fELF\x01\x01\x01\x00")
            so.write_bytes(b"\x7fELF\x01\x01\x01\x00")
            txt.write_text("hello", encoding="utf-8")
            trusted = []

            def fake_call(cmd, **_kwargs):
                trusted.append(cmd[1].replace("\\", "/"))
                return 0

            with mock.patch.object(agent, "find_dir", return_value=tmp), \
                 mock.patch.object(agent.subprocess, "call", side_effect=fake_call):
                agent.trust_installed("com.octoooo.bb10browser")
            self.assertEqual(len(trusted), 2)
            self.assertTrue(any(p.endswith("/native/bb10browser") for p in trusted))
            self.assertTrue(any(p.endswith("/native/engine/libblink.so") for p in trusted))

    def test_agent_email_ssl_and_install_all_isolation(self):
        agent = load_module("octobb_agent_misc", ROOT / "app" / "native" / "assets" / "agent.py")
        # Email SSL coercion preserves schema types & BB10 uppercase choices
        bb_choices = ["OFF", "TLS", "SSL", "TLSOPTIONAL"]
        self.assertTrue(agent._ssl_is_disabled(False))
        self.assertTrue(agent._ssl_is_disabled("off"))
        self.assertFalse(agent._ssl_is_disabled(True))
        self.assertFalse(agent._ssl_is_disabled("ssl"))
        self.assertIs(agent._coerce_ssl_on(False), True)
        self.assertEqual(agent._coerce_ssl_on(0), 1)
        self.assertEqual(agent._coerce_ssl_on("false"), "true")
        self.assertEqual(agent._coerce_ssl_on("off"), "SSL")
        self.assertEqual(agent._coerce_ssl_on("OFF", choices=bb_choices), "SSL")
        self.assertEqual(agent._coerce_ssl_mode("SSL", "TLS", choices=bb_choices), "TLS")
        self.assertEqual(agent._coerce_ssl_mode("OFF", "TLSOPTIONAL", choices=bb_choices), "TLSOPTIONAL")
        self.assertIs(agent._coerce_ssl_mode(True, "OFF"), False)
        self.assertIs(agent._coerce_ssl_mode(False, "SSL"), True)
        self.assertIs(agent._coerce_ssl_mode(False, "TLS"), False)
        self.assertEqual(agent._coerce_port(110, 995), 995)
        self.assertEqual(agent._coerce_port("110", 995), "995")

        # Browser upgrade without external_ready shows guide label instead of blind install
        browser_item = {
            "id": "browser", "title": "BB-Chromium", "section": "app", "kind": "app",
            "bundled": False, "external_filename": "bb10-browser.bar",
            "package_name": "com.octoooo.bb10browser", "version": "2.0.0.6", "invoke_target": "com.octoooo.bb10browser.open",
        }
        with mock.patch.object(agent, "installed_version", return_value="2.0.0.5"), \
             mock.patch.object(agent, "find_dir", return_value="/apps/com.octoooo.bb10browser.123"):
            row = agent.describe(browser_item, None)
            self.assertEqual(row["state"], "upgrade")
            self.assertFalse(row["external_ready"])
            self.assertEqual(row["action_label"], "Guide")
            self.assertEqual(row["action_code"], "act_guide")

        # install-all error isolation: one failing item does not abort remaining items, skips unstaged browser
        fake_rows = [
            {"id": "weather", "title": "系统天气", "kind": "patch", "state": "absent", "bundled": True, "external_ready": True},
            {"id": "map", "title": "系统地图", "kind": "patch", "state": "absent", "bundled": True, "external_ready": True},
            {"id": "browser", "title": "BB-Chromium", "kind": "app", "state": "absent", "bundled": False, "external_ready": False},
        ]
        attempted = []

        def fake_install_one(_items, item_id, force=False, do_snapshot=True):
            attempted.append(item_id)
            if item_id == "weather":
                raise agent.AgentError("weather_boom")
            return (None, None, None)

        captured = {}

        def fake_emit(payload):
            captured.update(payload)
            return 0 if payload.get("ok") else 1

        with mock.patch.object(agent.os, "geteuid", return_value=0, create=True), \
             mock.patch.object(agent, "mkdir"), \
             mock.patch.object(agent, "load_catalog", return_value=[]), \
             mock.patch.object(agent, "snapshot", return_value=fake_rows), \
             mock.patch.object(agent, "install_one", side_effect=fake_install_one), \
             mock.patch.object(agent, "snapshot_full", return_value=(fake_rows, [], {"active": False})), \
             mock.patch.object(agent, "emit", side_effect=fake_emit), \
             mock.patch.object(agent.sys, "argv", ["agent.py", "install-all"]):
            rc = agent.main()
        self.assertEqual(rc, 1)
        self.assertEqual(attempted, ["weather", "map"])
        self.assertEqual(captured["installed_count"], 1)
        self.assertEqual(len(captured["failed_items"]), 1)
        self.assertEqual(captured["failed_items"][0]["id"], "weather")
        self.assertIn("email_accounts", captured)
        self.assertIn("font_summary", captured)

    def test_native_controller_qml_and_headers_guards(self):
        xml = (ROOT / "app" / "native" / "bar-descriptor.xml").read_text(encoding="utf-8")
        hdr = (ROOT / "app" / "native" / "src" / "toolscontroller.h").read_text(encoding="utf-8")
        cpp = (ROOT / "app" / "native" / "src" / "toolscontroller.cpp").read_text(encoding="utf-8")
        main_qml = (ROOT / "app" / "native" / "assets" / "main.qml").read_text(encoding="utf-8")
        about_qml = (ROOT / "app" / "native" / "assets" / "AboutPage.qml").read_text(encoding="utf-8")
        font_qml = (ROOT / "app" / "native" / "assets" / "FontPage.qml").read_text(encoding="utf-8")
        headers = (ROOT / "website" / "src" / "_headers").read_text(encoding="utf-8")

        descriptor = ET.fromstring(xml)
        version = descriptor.findtext("{*}versionNumber") + "." + descriptor.findtext("{*}buildId")
        self.assertIn('"%s"' % version, hdr)
        self.assertIn("canInstallAll", hdr)
        self.assertIn("fontCanRestore", hdr)
        self.assertIn("clearEmailNotice", hdr)
        self.assertNotIn("size() != 8", cpp)
        self.assertNotIn('name + " · " + email', cpp)
        self.assertNotIn('zh("', cpp)
        self.assertIn("m_i18n->tr", cpp)
        self.assertIn('name + " - " + email', cpp)
        self.assertIn('state == "newer_on_phone"', cpp)
        self.assertIn("umask 022\\n/usr/bin/python3.2", cpp)
        self.assertIn("fi\\n\"\n                       \"/proc/boot/pathtrust !/var/octobbtools/agent.py", cpp)
        self.assertIn("InvokeTargetReply", cpp)
        self.assertIn("tools.canInstallAll", main_qml)
        self.assertIn('ListItemData.state !== "newer_on_phone"', main_qml)
        self.assertIn("ui.du(", about_qml)
        self.assertIn("ScalingMethod.AspectFit", about_qml)
        self.assertIn("tools.fontCanRestore", font_qml)
        self.assertIn('filename="bb10-authenticator.bar"', headers)
        self.assertIn('filename="octobbtools.bar"', headers)
        self.assertIn("/downloads/release.json", headers)
        self.assertIn("/downloads/SHA256SUMS.txt", headers)
        for remote_py in sorted((ROOT / "tools" / "remote").glob("*.py")):
            self._assert_py32_compatible(remote_py.read_text(encoding="utf-8"), "tools/remote/" + remote_py.name)
        vtt = (ROOT / "docs" / "recordings" / "octobbtools-showcase-web" / "subtitles.vtt").read_text(encoding="utf-8")
        self.assertNotIn("暂不开源", vtt)
        index_html = (ROOT / "website" / "src" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-tab="auth"', index_html)
        self.assertIn('data-pane="auth"', index_html)
        self.assertIn("__AUTH_SHA256__", index_html)
        self.assertIn("<th>Passport</th>", index_html)

    def test_agent_email_all_presets_overrides_and_edge_cases(self):
        agent = load_module("octobb_agent_email_full", ROOT / "app" / "native" / "assets" / "agent.py")
        # 1. Auto-detect all personal domains + overrides
        cases = [
            ("u@qq.com", "imap", "imap.qq.com", 993, "SSL", "smtp.qq.com", 465, "SSL", False, "QQ"),
            ("u@vip.qq.com", "pop", "pop.qq.com", 995, "SSL", "smtp.qq.com", 465, "SSL", False, "QQ"),
            ("u@foxmail.com", "imap", "imap.qq.com", 993, "SSL", "smtp.qq.com", 465, "SSL", False, "QQ"),
            ("u@163.com", "imap", "imap.163.com", 993, "SSL", "smtp.163.com", 465, "SSL", False, "163"),
            ("u@vip.163.com", "imap", "imap.vip.163.com", 993, "SSL", "smtp.vip.163.com", 465, "SSL", False, "VIP 163"),
            ("u@188.com", "imap", "imap.188.com", 993, "SSL", "smtp.188.com", 465, "SSL", False, "188"),
            ("u@126.com", "imap", "imap.126.com", 993, "SSL", "smtp.126.com", 465, "SSL", False, "126"),
            ("u@vip.126.com", "pop", "pop.vip.126.com", 995, "SSL", "smtp.vip.126.com", 465, "SSL", False, "VIP 126"),
            ("u@yeah.net", "imap", "imap.yeah.net", 993, "SSL", "smtp.yeah.net", 465, "SSL", False, "Yeah"),
            ("u@sina.com", "imap", "imap.sina.com", 993, "SSL", "smtp.sina.com", 465, "SSL", False, "Sina"),
            ("u@sina.com.cn", "imap", "imap.sina.com", 993, "SSL", "smtp.sina.com", 465, "SSL", False, "Sina"),
            ("u@sina.cn", "imap", "imap.sina.cn", 993, "SSL", "smtp.sina.cn", 465, "SSL", False, "Sina"),
            ("u@vip.sina.com", "imap", "imap.vip.sina.com", 993, "SSL", "smtp.vip.sina.com", 465, "SSL", False, "VIP Sina"),
            ("u@vip.sina.com.cn", "imap", "imap.vip.sina.com", 993, "SSL", "smtp.vip.sina.com", 465, "SSL", False, "VIP Sina"),
            ("u@aliyun.com", "pop", "pop3.aliyun.com", 995, "SSL", "smtp.aliyun.com", 465, "SSL", False, "Aliyun"),
            ("u@139.com", "imap", "imap.139.com", 993, "SSL", "smtp.139.com", 465, "SSL", False, "139"),
            ("u@189.cn", "imap", "imap.189.cn", 993, "SSL", "smtp.189.cn", 465, "SSL", False, "189"),
            ("u@sohu.com", "pop", "pop3.sohu.com", 995, "SSL", "smtp.sohu.com", 465, "SSL", True, "Sohu"),
            ("u@icloud.com", "imap", "imap.mail.me.com", 993, "SSL", "smtp.mail.me.com", 587, "TLS", True, "iCloud"),
            ("u@me.com", "imap", "imap.mail.me.com", 993, "SSL", "smtp.mail.me.com", 587, "TLS", True, "iCloud"),
            ("u@mac.com", "imap", "imap.mail.me.com", 993, "SSL", "smtp.mail.me.com", 587, "TLS", True, "iCloud"),
            ("u@gmail.com", "imap", "imap.gmail.com", 993, "SSL", "smtp.gmail.com", 465, "SSL", False, "Gmail"),
            ("u@googlemail.com", "imap", "imap.gmail.com", 993, "SSL", "smtp.gmail.com", 465, "SSL", False, "Gmail"),
        ]
        for email, proto, inc, inc_p, inc_ssl, smtp, smtp_p, smtp_ssl, append_sent, label in cases:
            cfg = agent.resolve_email_config({
                "preset": "auto", "protocol": proto, "email": email, "password": "secret-auth-code",
            })
            self.assertEqual(cfg["incoming_server"], inc, msg=email)
            self.assertEqual(cfg["incoming_port"], inc_p, msg=email)
            self.assertEqual(cfg["incoming_ssl"], inc_ssl, msg=email)
            self.assertEqual(cfg["smtp_server"], smtp, msg=email)
            self.assertEqual(cfg["smtp_port"], smtp_p, msg=email)
            self.assertEqual(cfg["smtp_ssl"], smtp_ssl, msg=email)
            self.assertIs(cfg["append_to_sent_folder"], append_sent, msg=email)
            self.assertEqual(cfg["description"], label, msg=email)

        # 2. Explicit preset still honors domain_overrides (e.g. sina -> sina.cn, 163 -> vip.163.com)
        cfg_sina_cn = agent.resolve_email_config({
            "preset": "sina", "protocol": "imap", "email": "alice@sina.cn", "password": "pw",
        })
        self.assertEqual(cfg_sina_cn["incoming_server"], "imap.sina.cn")
        self.assertEqual(cfg_sina_cn["smtp_server"], "smtp.sina.cn")
        cfg_vip163 = agent.resolve_email_config({
            "preset": "163", "protocol": "imap", "email": "alice@vip.163.com", "password": "pw",
        })
        self.assertEqual(cfg_vip163["incoming_server"], "imap.vip.163.com")
        self.assertEqual(cfg_vip163["description"], "VIP 163")

        # 3. Enterprise presets for custom domains
        for pid, inc, pop, smtp in (
            ("exmail_qq", "imap.exmail.qq.com", "pop.exmail.qq.com", "smtp.exmail.qq.com"),
            ("qiye_aliyun", "imap.qiye.aliyun.com", "pop.qiye.aliyun.com", "smtp.qiye.aliyun.com"),
            ("qiye_163", "imap.qiye.163.com", "pop.qiye.163.com", "smtp.qiye.163.com"),
        ):
            cfg_i = agent.resolve_email_config({"preset": pid, "protocol": "imap", "email": "ceo@corp.cn", "password": "pw"})
            self.assertEqual(cfg_i["incoming_server"], inc)
            self.assertEqual(cfg_i["smtp_server"], smtp)
            self.assertIs(cfg_i["append_to_sent_folder"], False)
            cfg_p = agent.resolve_email_config({"preset": pid, "protocol": "pop", "email": "ceo@corp.cn", "password": "pw"})
            self.assertEqual(cfg_p["incoming_server"], pop)

        # 4. iCloud rejects POP clearly
        with self.assertRaises(agent.AgentError) as cm_icloud_pop:
            agent.resolve_email_config({"preset": "auto", "protocol": "pop", "email": "u@icloud.com", "password": "pw"})
        self.assertIn("IMAP", str(cm_icloud_pop.exception))

        # 5. Gmail strips 4x4 spaced App Password
        cfg_gm = agent.resolve_email_config({
            "preset": "auto", "protocol": "imap", "email": "u@gmail.com", "password": "abcd efgh ijkl mnop",
        })
        self.assertEqual(cfg_gm["password"], "abcdefghijklmnop")

        # 6. Outlook/Hotmail/Live blocked in auto with clear OAuth2 explanation, allowed in custom
        for ms_addr in ("u@outlook.com", "u@hotmail.com", "u@live.cn", "u@msn.com", "u@outlook.jp"):
            with self.assertRaises(agent.AgentError) as cm_ms:
                agent.resolve_email_config({"preset": "auto", "protocol": "imap", "email": ms_addr, "password": "pw"})
            self.assertIn("OAuth2", str(cm_ms.exception))
        cfg_ms_custom = agent.resolve_email_config({
            "preset": "custom", "protocol": "imap", "email": "u@outlook.com", "password": "pw",
            "incoming_server": "127.0.0.1:1143", "smtp_server": "127.0.0.1:1025",
        })
        self.assertEqual(cfg_ms_custom["incoming_server"], "127.0.0.1")
        self.assertEqual(cfg_ms_custom["incoming_port"], 1143)

        # 7. Fullwidth @ / :, scheme prefixes, host:port, and validation
        cfg_fw = agent.resolve_email_config({
            "preset": "custom", "protocol": "imap", "email": "Alice\uff20MyCorp.COM", "password": "pw",
            "incoming_server": "imaps://IMAP.MYCORP.COM/",
            "smtp_server": "smtp.mycorp.com\uff1a587",
        })
        self.assertEqual(cfg_fw["email"], "Alice@mycorp.com")
        self.assertEqual(cfg_fw["incoming_server"], "imap.mycorp.com")
        self.assertEqual(cfg_fw["incoming_port"], 993)
        self.assertEqual(cfg_fw["incoming_ssl"], "SSL")
        self.assertEqual(cfg_fw["smtp_server"], "smtp.mycorp.com")
        self.assertEqual(cfg_fw["smtp_port"], 587)
        self.assertEqual(cfg_fw["smtp_ssl"], "TLS")
        self.assertIs(cfg_fw["append_to_sent_folder"], True)

        for bad_email in ("no-at", "a@.com", "a@b.", "a@b..c", "a b@c.com"):
            with self.assertRaises(agent.AgentError):
                agent.normalize_email_address(bad_email)
        for bad_srv in ("bad:0", "bad:70000", "bad:abc", "bad:1:2", "imap.中文.com", "imap.a.com/path"):
            with self.assertRaises(agent.AgentError):
                agent._parse_server_endpoint(bad_srv, "imap")

        # 8. Real Q10 PIM error formatting + secret redaction + Python 3 bytes-repr cleanup + structured i18n parts
        err_auth = agent.format_pim_error({
            "exc_type": "pim.exception.network.ServerAuthenticationError",
            "exc_value": "Auth failed with MYSECRET999",
            "exc_kwds": {"server": "imap.163.com", "port": 993, "service": "imap", "errstr": "b'Login fail MYSECRET999'"},
        }, "", "MYSECRET999")
        self.assertIn("authentication failed", err_auth)
        self.assertIn("imap.163.com:993", err_auth)
        self.assertNotIn("MYSECRET999", err_auth)
        self.assertNotIn("b'Login", err_auth)
        self.assertIn("[Login fail (secret)]", err_auth)
        p_msg, p_code, p_args = agent.format_pim_error_parts({
            "exc_type": "pim.exception.network.ServerAuthenticationError",
            "exc_value": "Auth failed",
            "exc_kwds": {"server": "imap.163.com", "port": 993, "service": "imap", "errstr": "Login fail"},
        }, "", "")
        self.assertEqual(p_code, "agent_pim_auth_failed")
        self.assertIn("authentication failed", p_msg)
        self.assertEqual(p_args[0], "IMAP")

        err_dns = agent.format_pim_error({
            "exc_type": "pim.exception.network.NoAddressForHostError",
            "exc_value": "DNS failed",
            "exc_kwds": {"host": "imap.invalid", "port": 993, "service": "imap"},
        }, "", "")
        self.assertIn("unable to resolve host", err_dns)
        self.assertIn("imap.invalid:993", err_dns)

        err_eof = agent.format_pim_error({
            "exc_type": "pim.exception.network.ServerCommunicationError",
            "exc_value": "无法连接服务器",
            "exc_kwds": {"server": "smtp.qq.com", "port": 465, "errstr": "Connection unexpectedly closed (EOF)"},
        }, "", "")
        self.assertIn("connection closed by server", err_eof)
        self.assertIn("smtp.qq.com:465", err_eof)
        self.assertIn("auth code", err_eof)

        err_pop = agent.format_pim_error({
            "exc_type": "pim.exception.network.ServerAuthenticationError",
            "exc_value": "Auth failed",
            "exc_kwds": {"server": "pop.163.com", "port": 995, "service": "pop", "errstr": "-ERR Unable to log on"},
        }, "", "")
        self.assertIn("POP authentication failed", err_pop)
        self.assertIn("POP/SMTP", err_pop)

    def test_agent_email_add_action_payloads_and_preset_parity(self):
        agent = load_module("octobb_agent_email_act", ROOT / "app" / "native" / "assets" / "agent.py")
        imap_schema = {
            "settings": {
                "port": {"value": 993},
                "smtp_port": {"value": 465},
                "use_ssl": {"value": "SSL", "choices": ["OFF", "TLS", "SSL", "TLSOPTIONAL"]},
                "smtp_use_ssl": {"value": "SSL", "choices": ["OFF", "TLS", "SSL", "TLSOPTIONAL"]},
                "append_to_sent_folder": {"value": True},
            }
        }
        pop_schema = {
            "settings": {
                "port": {"value": 110},
                "smtp_port": {"value": 25},
                "use_ssl": {"value": False},
                "smtp_use_ssl": {"value": "OFF", "choices": ["OFF", "TLS", "SSL", "TLSOPTIONAL"]},
            }
        }

        def run_add(req_obj, post_code=201, post_resp=None):
            posted = []
            emitted = {}

            class DummyClient:
                def close(self):
                    pass

            def fake_pim_call(_token, method, path, payload=None, timeout=60):
                if method == "GET" and path == "/accounts/providers/imapemail":
                    return 200, json.dumps(imap_schema).encode("utf-8")
                if method == "GET" and path == "/accounts/providers/popemail":
                    return 200, json.dumps(pop_schema).encode("utf-8")
                if method == "GET" and path == "/accounts":
                    return 200, b"[]"
                if method == "POST" and path == "/accounts":
                    posted.append(payload)
                    body = json.dumps(post_resp if post_resp is not None else {"id": 42}).encode("utf-8")
                    return post_code, body
                raise AssertionError("unexpected call: %s %s" % (method, path))

            with tempfile.TemporaryDirectory() as tmp:
                req_file = os.path.join(tmp, "email.req")
                with open(req_file, "wb") as handle:
                    handle.write(json.dumps(req_obj).encode("utf-8"))
                with mock.patch.object(agent, "EMAIL_REQ_PRIVATE", req_file), \
                     mock.patch.object(agent, "EMAIL_REQ_SHARED", os.path.join(tmp, "shared.req")), \
                     mock.patch.object(agent, "pim_open_session", return_value=(DummyClient(), "tok")), \
                     mock.patch.object(agent, "pim_call", side_effect=fake_pim_call), \
                     mock.patch.object(agent, "email_list_safe", return_value=[]), \
                     mock.patch.object(agent, "emit", side_effect=lambda p: emitted.update(p) or 0):
                    agent.email_add_action()
                self.assertFalse(os.path.exists(req_file))
            return emitted, posted

        # 163 IMAP: SSL 993/465 + append_to_sent_folder=False
        out_163, posted_163 = run_add({"preset": "auto", "protocol": "imap", "email": "a@163.com", "password": "secret163"})
        self.assertTrue(out_163["ok"])
        s163 = posted_163[0]["settings"]
        self.assertEqual(s163["use_ssl"], "SSL")
        self.assertEqual(s163["port"], 993)
        self.assertEqual(s163["smtp_use_ssl"], "SSL")
        self.assertEqual(s163["smtp_port"], 465)
        self.assertIs(s163["append_to_sent_folder"], False)

        # 163 POP: bool use_ssl=True + uppercase smtp_use_ssl="SSL" + ports 995/465
        out_pop, posted_pop = run_add({"preset": "auto", "protocol": "pop", "email": "a@163.com", "password": "secret163"})
        self.assertTrue(out_pop["ok"])
        spop = posted_pop[0]["settings"]
        self.assertIs(spop["use_ssl"], True)
        self.assertEqual(spop["port"], 995)
        self.assertEqual(spop["smtp_use_ssl"], "SSL")
        self.assertEqual(spop["smtp_port"], 465)
        self.assertNotIn("append_to_sent_folder", spop)

        # iCloud IMAP: 993/SSL + 587/TLS + does NOT disable append_to_sent_folder
        out_ic, posted_ic = run_add({"preset": "auto", "protocol": "imap", "email": "a@icloud.com", "password": "xxxx-xxxx-xxxx-xxxx"})
        self.assertTrue(out_ic["ok"])
        sic = posted_ic[0]["settings"]
        self.assertEqual(sic["use_ssl"], "SSL")
        self.assertEqual(sic["port"], 993)
        self.assertEqual(sic["smtp_use_ssl"], "TLS")
        self.assertEqual(sic["smtp_port"], 587)
        self.assertNotIn("append_to_sent_folder", sic)

        # HTTP 500 error from BB10 PIM produces friendly Chinese error & redacts password
        out_err, _ = run_add(
            {"preset": "auto", "protocol": "imap", "email": "a@163.com", "password": "SUPER_SECRET_PW"},
            post_code=500,
            post_resp={
                "exc_type": "pim.exception.network.ServerAuthenticationError",
                "exc_value": "bad SUPER_SECRET_PW",
                "exc_kwds": {"server": "imap.163.com", "port": 993, "service": "imap", "errstr": "Login fail"},
            },
        )
        self.assertFalse(out_err["ok"])
        self.assertIn("authentication failed", out_err["error"])
        self.assertEqual(out_err["msg_code"], "agent_pim_auth_failed")
        self.assertNotIn("SUPER_SECRET_PW", out_err["error"])

        # Strict 1:1 parity across EmailPage.qml, toolscontroller.cpp, and agent.py
        qml_text = (ROOT / "app" / "native" / "assets" / "EmailPage.qml").read_text(encoding="utf-8")
        cpp_text = (ROOT / "app" / "native" / "src" / "toolscontroller.cpp").read_text(encoding="utf-8")
        self.assertNotIn("selectedIndex === 7", qml_text)
        self.assertNotIn("selectedIndex !== 7", qml_text)
        self.assertNotIn("pIdx > 7", cpp_text)

        m_box = re.search(r"function rebuildPresets\(\)(.*?)\n    \}", qml_text, re.S)
        self.assertIsNotNone(m_box)
        zh_list_match = re.search(r'\?\s*\[([^\]]+)\]', m_box.group(1))
        intl_list_match = re.search(r':\s*\[([^\]]+)\]', m_box.group(1))
        self.assertIsNotNone(zh_list_match)
        self.assertIsNotNone(intl_list_match)
        qml_zh_presets = re.findall(r'"([^"]+)"', zh_list_match.group(1))
        qml_intl_presets = re.findall(r'"([^"]+)"', intl_list_match.group(1))

        m_cpp = re.search(r"kEmailPresets\[\]\s*=\s*\{(.*?)\};", cpp_text, re.S)
        self.assertIsNotNone(m_cpp)
        cpp_presets = re.findall(r'"([^"]+)"', m_cpp.group(1))

        agent_presets = ["auto"] + [p["id"] for p in agent.EMAIL_PRESETS] + ["custom"]
        self.assertEqual(qml_zh_presets, agent_presets)
        self.assertEqual(set(qml_intl_presets), set(agent_presets))
        self.assertEqual(qml_intl_presets[:4], ["auto", "gmail", "icloud", "custom"])
        self.assertEqual(cpp_presets, agent_presets)

    def test_v16_email_voice_weather_map_regressions(self):
        agent = load_module("octobb_agent_v16", ROOT / "app" / "native" / "assets" / "agent.py")
        # H1: bare custom POP & preset + bare host override must use secure defaults / preset port+SSL
        cfg_pop_bare = agent.resolve_email_config({
            "preset": "custom", "protocol": "pop", "email": "u@corp.example", "password": "pw",
            "incoming_server": "pop.corp.example", "smtp_server": "smtp.corp.example",
        })
        self.assertEqual(cfg_pop_bare["incoming_port"], 995)
        self.assertEqual(cfg_pop_bare["incoming_ssl"], "SSL")
        self.assertEqual(cfg_pop_bare["smtp_port"], 465)
        self.assertEqual(cfg_pop_bare["smtp_ssl"], "SSL")

        cfg_icloud_override = agent.resolve_email_config({
            "preset": "icloud", "protocol": "imap", "email": "u@icloud.com", "password": "pw",
            "incoming_server": "imap.mail.me.com", "smtp_server": "smtp.mail.me.com",
        })
        self.assertEqual(cfg_icloud_override["smtp_port"], 587)
        self.assertEqual(cfg_icloud_override["smtp_ssl"], "TLS")

        # H2: POP3 rejects starttls:// and boolean schema only maps SSL -> True
        with self.assertRaises(agent.AgentError):
            agent.resolve_email_config({
                "preset": "custom", "protocol": "pop", "email": "u@corp.example", "password": "pw",
                "incoming_server": "starttls://pop.corp.example", "smtp_server": "smtp.corp.example",
            })
        self.assertIs(agent._coerce_ssl_mode(False, "SSL"), True)
        self.assertIs(agent._coerce_ssl_mode(True, "TLS"), False)
        self.assertIs(agent._coerce_ssl_mode(True, "OFF"), False)

        # M2: plain:// and none:// explicitly disable SSL; unsupported schemes rejected
        cfg_plain = agent.resolve_email_config({
            "preset": "custom", "protocol": "imap", "email": "u@outlook.com", "password": "pw",
            "incoming_server": "plain://127.0.0.1:1143", "smtp_server": "none://127.0.0.1:1025",
        })
        self.assertEqual(cfg_plain["incoming_ssl"], "OFF")
        self.assertEqual(cfg_plain["smtp_ssl"], "OFF")
        with self.assertRaises(agent.AgentError):
            agent._parse_server_endpoint("http://imap.example.com", "imap")

        # M4 + vip.sina.cn + Gmail multi-space password
        cfg_vs = agent.resolve_email_config({"preset": "auto", "protocol": "imap", "email": "u@vip.sina.cn", "password": "pw"})
        self.assertEqual(cfg_vs["incoming_server"], "imap.vip.sina.com")
        self.assertIs(cfg_vs["append_to_sent_folder"], False)
        cfg_gm_sp = agent.resolve_email_config({"preset": "auto", "protocol": "imap", "email": "u@gmail.com", "password": "abcd  efgh\tijkl mnop"})
        self.assertEqual(cfg_gm_sp["password"], "abcdefghijklmnop")
        cfg_custom_ali = agent.resolve_email_config({
            "preset": "custom", "protocol": "imap", "email": "u@biz.cn", "password": "pw",
            "incoming_server": "imap.mxhichina.com", "smtp_server": "smtp.mxhichina.com",
        })
        self.assertIs(cfg_custom_ali["append_to_sent_folder"], False)

        # M3: format_pim_error checks low_err for connection reset / timeout / ssl / refused & strips newlines
        err_rst = agent.format_pim_error({
            "exc_type": "pim.exception.network.ServerCommunicationError",
            "exc_value": "error",
            "exc_kwds": {"server": "imap.163.com", "port": 993, "errstr": "Connection reset by peer\nline2"},
        }, "", "")
        self.assertIn("connection closed by server", err_rst)
        self.assertNotIn("\n", err_rst)

        # M1: pre-session validation failure must NOT emit "accounts": []
        emitted = {}
        with tempfile.TemporaryDirectory() as tmp:
            req_file = os.path.join(tmp, "email.req")
            with open(req_file, "wb") as handle:
                handle.write(json.dumps({"preset": "auto", "protocol": "imap", "email": "bad-email", "password": "pw"}).encode("utf-8"))
            with mock.patch.object(agent, "EMAIL_REQ_PRIVATE", req_file), \
                 mock.patch.object(agent, "EMAIL_REQ_SHARED", os.path.join(tmp, "shared.req")), \
                 mock.patch.object(agent, "email_list_safe", side_effect=AssertionError("should not query PIM")), \
                 mock.patch.object(agent, "emit", side_effect=lambda p: emitted.update(p) or 0):
                agent.email_add_action()
        self.assertFalse(emitted["ok"])
        self.assertNotIn("accounts", emitted)

        # Voice Azure bare region expansion + no plaintext speech logged
        gw = load_module("bb10_voice_gw_v16", Path(r"C:\LifeSpace\bb10-voice-input\phone\local_gateway.py"))
        self.assertEqual(
            gw.normalize_azure_endpoint("eastasia"),
            "https://eastasia.stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1",
        )
        self.assertEqual(
            gw.normalize_azure_endpoint("https://custom.example/stt"),
            "https://custom.example/stt",
        )
        gw_src = Path(r"C:\LifeSpace\bb10-voice-input\phone\local_gateway.py").read_text(encoding="utf-8")
        self.assertNotIn("text=%s", gw_src)
        self.assertIn("PROTOCOL_TLSv1_2", gw_src)

        # Weather install.sh relies on /var/addons and only strips legacy /var/rootdata/install.sh hooks
        w_inst = Path(r"C:\LifeSpace\bb10-weather-repair\install.sh").read_text(encoding="utf-8")
        self.assertIn("/var/addons/bb10-weather/init/start.sh", w_inst)
        self.assertNotIn("__root", w_inst)
        self.assertNotIn('cat >> "$tmp_hook"', w_inst)

    def test_weather_map_china_direct_liveness_and_diagnostics(self):
        agent = load_module("octobb_agent_live", ROOT / "app" / "native" / "assets" / "agent.py")
        _catalog, blobs = package_lib.catalog_items()

        # 1. Missing stock com.tcs.maps (AutoRoot V4 default patch.txt) reports unavailable instead of absent
        with mock.patch.object(agent, "find_dir", return_value=""):
            row_map = agent.describe(
                {"id": "map", "title": "系统地图", "section": "system", "kind": "patch", "bundled": True},
                blobs["map"],
            )
            self.assertEqual(row_map["state"], "unavailable")
            self.assertIn("AutoRoot V4", row_map["detail"])

        # 2. Dead shim daemon (port closed) makes weather_current/map_current return False and CTA show "Start"
        with mock.patch.object(agent, "find_dir", return_value="/apps/sys.weather.test"), \
             mock.patch.object(agent, "_addon_boot_ok", return_value=True), \
             mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent, "_file_world_rx", return_value=True), \
             mock.patch.object(agent, "_dir_world_rx", return_value=True), \
             mock.patch.object(agent, "_file_world_r", return_value=True), \
             mock.patch.object(agent, "_port_open", return_value=False), \
             mock.patch.object(agent, "read_file", side_effect=lambda p, _m=0: (
                 agent.WEATHER_URL * 3 if p.endswith("libweatherlib.so.1")
                 else zipfile.ZipFile(io.BytesIO(blobs["weather"])).read(
                     p[len("/var/bb10_weather/"):] if p.startswith("/var/bb10_weather/")
                     else "device/" + p.rsplit("/", 1)[-1]
                 )
             )):
            self.assertFalse(agent.weather_current(blobs["weather"]))
            self.assertTrue(agent.weather_files_present())
            row_w = agent.describe(
                {"id": "weather", "title": "系统天气", "section": "system", "kind": "patch", "bundled": True},
                blobs["weather"],
            )
            self.assertEqual(row_w["state"], "upgrade")
            self.assertEqual(row_w["action_label"], "Start")
            self.assertEqual(row_w["action_code"], "act_start")

        # 3. Unpatched QNX proxy / geoloc bytes in libweatherlib.so.1 force upgrade even when URLs are patched
        with mock.patch.object(agent, "find_dir", return_value="/apps/sys.weather.test"), \
             mock.patch.object(agent, "_addon_boot_ok", return_value=True), \
             mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent, "_file_world_rx", return_value=True), \
             mock.patch.object(agent, "_dir_world_rx", return_value=True), \
             mock.patch.object(agent, "_file_world_r", return_value=True), \
             mock.patch.object(agent, "_port_open", return_value=True), \
             mock.patch.object(agent, "read_file", side_effect=lambda p, _m=0: (
                 (agent.WEATHER_URL * 3 + agent.WEATHER_PROXY_UNPATCHED) if p.endswith("libweatherlib.so.1")
                 else zipfile.ZipFile(io.BytesIO(blobs["weather"])).read(
                     p[len("/var/bb10_weather/"):] if p.startswith("/var/bb10_weather/")
                     else "device/" + p.rsplit("/", 1)[-1]
                 )
             )):
            self.assertFalse(agent.weather_current(blobs["weather"]))

        # 4. run_checked surfaces real error line from apply.log instead of bare installer_exit_1
        with tempfile.TemporaryDirectory() as tmp:
            log_file = os.path.join(tmp, "apply.log")
            with mock.patch.object(agent, "STD_ENV", os.environ.copy()):
                with self.assertRaises(agent.AgentError) as ctx:
                    agent.run_checked([sys.executable, "-c", "print('missing stock com.tcs.maps'); raise SystemExit(1)"], log_file, 10)
            self.assertIn("missing stock com.tcs.maps", str(ctx.exception))

        # 5. Verify China-direct endpoints & IPv4-first helpers in weather_shim.py and map_shim.py
        ws_src = Path(r"C:\LifeSpace\bb10-weather-repair\device\weather_shim.py").read_text(encoding="utf-8")
        ms_src = Path(r"C:\LifeSpace\bb10-map-repair\device\map_shim.py").read_text(encoding="utf-8")
        self.assertIn("https://cn.bing.com/api/v6/Places/AutoSuggest", ws_src)
        self.assertIn("https://ditu.amap.com/service/regeo", ws_src)
        self.assertIn("https://api.met.no/weatherapi/locationforecast/2.0/compact", ws_src)
        self.assertIn("https://api.live.bilibili.com/xlive/web-room/v1/index/getIpInfo", ws_src)
        self.assertIn("_connect_ipv4_first", ws_src)
        self.assertIn("https://cn.bing.com/api/v6/Places/AutoSuggest", ms_src)
        self.assertIn("https://ditu.amap.com/service/regeo", ms_src)
        self.assertIn("https://api.live.bilibili.com/xlive/web-room/v1/index/getIpInfo", ms_src)
        self.assertIn("_connect_ipv4_first", ms_src)
        self.assertIn("z >= 3", ms_src)

        # 6. Verify destructive awk guard + zero early __root injection in both install.sh scripts
        for p in (Path(r"C:\LifeSpace\bb10-weather-repair\install.sh"), Path(r"C:\LifeSpace\bb10-map-repair\install.sh")):
            txt = p.read_text(encoding="utf-8")
            self.assertIn('&& [ -s "$tmp_hook" ]', txt)
            self.assertIn("ANDROID_PLAYER|start-android-core", txt)
            self.assertNotIn("__root", txt)
            self.assertNotIn("u_root", txt)

        # 7. Verify cache-busting on website downloads
        headers = (ROOT / "website" / "src" / "_headers").read_text(encoding="utf-8")
        idx_html = (ROOT / "website" / "src" / "index.html").read_text(encoding="utf-8")
        self.assertIn("/downloads/release.json\n  Cache-Control: no-cache", headers)
        self.assertIn("/downloads/octobbtools.bar", headers)
        self.assertIn("/downloads/octobbtools.bar?v=__VERSION__", idx_html)
        self.assertIn("/downloads/bb10-authenticator.bar?v=__AUTH_VER__", idx_html)

    def _user_bar(self, package_name, version, application_name="", entry_name=""):
        lines = [
            "Package-Name: %s" % package_name,
            "Package-Version: %s" % version,
        ]
        if application_name:
            lines.append("Application-Name: %s" % application_name)
        if entry_name:
            lines.append("Entry-Point-Name: %s" % entry_name)
        raw = ("\n".join(lines) + "\n").encode("utf-8")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", raw)
        return buffer.getvalue()

    def test_bar_install_validates_the_bytes_passed_to_installer(self):
        agent = load_module("agent_bar_snapshot", ROOT / "app/native/assets/agent.py")
        payload = self._user_bar("sys.browser", "1.0.0.0")
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "candidate.bar")
            Path(path).write_bytes(self._user_bar("com.example.demo", "1.0.0.0"))
            with mock.patch.object(agent, "consume_bar_request", return_value=path), \
                 mock.patch.object(agent, "validate_user_bar_path", return_value=path), \
                 mock.patch.object(agent, "read_file", return_value=payload), \
                 mock.patch.object(agent, "install_user_bar") as install, \
                 mock.patch.object(agent, "emit", side_effect=lambda result: result):
                result = agent.bar_install_action()
            self.assertFalse(result["ok"])
            install.assert_not_called()

    def test_local_bar_install(self):
        catalog, _blobs = package_lib.catalog_items()
        self.assertEqual(
            [item["id"] for item in catalog["items"]],
            ["weather", "map", "voice", "email", "font", "bar", "recorder", "volte", "auth", "browser"],
        )
        bar_item = [item for item in catalog["items"] if item["id"] == "bar"][0]
        self.assertEqual(bar_item["section"], "system")
        self.assertEqual(bar_item["kind"], "tool")
        self.assertEqual(bar_item["sha256"], "")
        self.assertEqual(bar_item["size"], 0)
        self.assertTrue(bar_item["bundled"])

        agent = load_module("octobb_agent_bar", ROOT / "app" / "native" / "assets" / "agent.py")
        self.assertEqual(agent.ALLOWED_ORDER[5], "bar")
        described = agent.describe(
            {"id": "bar", "title": "安装 BAR", "section": "system", "kind": "tool", "bundled": True, "invoke_target": ""},
            None,
        )
        self.assertEqual(described["state"], "ready")
        self.assertEqual(described["action_label"], "Install")
        self.assertEqual(described["action_code"], "act_install")
        self.assertIn(".bar", described["detail"])

        self.assertFalse(agent.bar_package_name_ok(""))
        self.assertFalse(agent.bar_package_name_ok("../etc"))
        self.assertFalse(agent.bar_package_name_ok(".."))
        self.assertFalse(agent.bar_package_name_ok("com.foo/bar"))
        self.assertFalse(agent.bar_package_name_ok("com..foo"))
        self.assertTrue(agent.bar_package_name_ok("com.octoooo.octobbtools"))

        def identity(path):
            return path

        with mock.patch.object(agent.os.path, "realpath", side_effect=identity), \
             mock.patch.object(agent.os.path, "isfile", return_value=True), \
             mock.patch.object(agent.os.path, "islink", return_value=False):
            for bad in ("", "relative.bar", "/etc/passwd", "/base/apps/x.bar", "/var/octobbtools/a.bar"):
                with self.assertRaises(agent.AgentError) as caught:
                    agent.validate_user_bar_path(bad)
                self.assertIn("shared storage or SD card", str(caught.exception))
                self.assertEqual(caught.exception.code, "agent_err_bar_root")
            chosen = agent.validate_user_bar_path("file:///accounts/1000/shared/downloads/Demo.BAR")
            self.assertEqual(chosen, "/accounts/1000/shared/downloads/Demo.BAR")

        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, "good.bar")
            with open(good, "wb") as handle:
                handle.write(self._user_bar("com.example.demo", "1.2.0.0", application_name="演示"))
            missing_version = os.path.join(tmp, "missing.bar")
            with open(missing_version, "wb") as handle:
                handle.write(self._user_bar("com.example.demo", ""))
            broken = os.path.join(tmp, "broken.bar")
            with open(broken, "wb") as handle:
                handle.write(b"this is not a zip")
            entry_only = os.path.join(tmp, "entry.bar")
            with open(entry_only, "wb") as handle:
                handle.write(self._user_bar("com.example.entry", "1.0.0.0", entry_name="入口名"))
            filename_only = os.path.join(tmp, "plain.bar")
            with open(filename_only, "wb") as handle:
                handle.write(self._user_bar("com.example.plain", "3.0.0.0"))

            with mock.patch.object(agent, "installed_version", return_value=""), \
                 mock.patch.object(agent, "bar_system_reason", return_value=""):
                shown = agent.describe_bar_file(good)
                self.assertEqual(shown["name"], "演示")
                self.assertEqual(shown["status"], "absent")
                self.assertEqual(shown["package_name"], "com.example.demo")
                self.assertEqual(shown["version"], "1.2.0.0")
                self.assertEqual(shown["reason"], "")
                self.assertEqual(agent.describe_bar_file(entry_only)["name"], "入口名")
                self.assertEqual(agent.describe_bar_file(filename_only)["name"], "plain.bar")
                invalid = agent.describe_bar_file(missing_version)
                self.assertEqual(invalid["status"], "invalid")
                self.assertIn("missing package name", invalid["reason"])
                self.assertEqual(invalid["reason_code"], "agent_bar_reason_manifest")
                self.assertEqual(agent.describe_bar_file(broken)["status"], "invalid")
                self.assertIn("Not a valid BAR", agent.describe_bar_file(broken)["reason"])
                self.assertEqual(agent.describe_bar_file(broken)["reason_code"], "agent_bar_reason_invalid")

            real_zip = zipfile.ZipFile
            with mock.patch.object(agent.os.path, "getsize", return_value=agent.BAR_MAX_BYTES + 1), \
                 mock.patch.object(agent.zipfile, "ZipFile", side_effect=AssertionError("opened")):
                huge = agent.describe_bar_file(good)
            self.assertEqual(huge["status"], "invalid")
            self.assertIn("256 MB", huge["reason"])
            with mock.patch.object(agent.os.path, "getsize", return_value=agent.BAR_MAX_BYTES), \
                 mock.patch.object(agent, "installed_version", return_value=""), \
                 mock.patch.object(agent, "bar_system_reason", return_value=""):
                exact = agent.describe_bar_file(good)
            self.assertEqual(exact["status"], "absent")
            self.assertIs(real_zip, zipfile.ZipFile)

            for current in ("", "1.0.0.0", "1.2.0.0", "9.0.0.0"):
                with mock.patch.object(agent, "installed_version", return_value=current), \
                     mock.patch.object(agent, "bar_system_reason", return_value=""):
                    record = agent.describe_bar_file(good)
                self.assertIn(record["status"], ("absent", "installed"))
                self.assertEqual(record["installed_version"], current)
                self.assertTrue(agent.bar_install_allowed(record))

        self.assertEqual(agent.bar_system_reason("sys.browser"), "agent_bar_reason_system")
        self.assertEqual(agent.bar_system_reason("com.tcs.maps"), "agent_bar_reason_system")
        self.assertEqual(agent.bar_system_reason("com.example.demo"), "")
        with mock.patch.object(agent, "find_dir", return_value="/apps/com.example.demo.1"), \
             mock.patch.object(agent.os.path, "realpath", return_value="/base/apps/com.example.demo.1"):
            self.assertEqual(agent.bar_system_reason("com.example.demo"), "agent_bar_reason_system")
        with mock.patch.object(agent, "find_dir", return_value="/apps/com.example.demo.1"), \
             mock.patch.object(agent.os.path, "realpath", return_value="/apps/com.example.demo.1"), \
             mock.patch.object(agent.os, "stat", side_effect=OSError("stat failed")):
            self.assertEqual(agent.bar_system_reason("com.example.demo"), "agent_bar_reason_unverified")

        stat_calls = {}

        class Dev(object):
            def __init__(self, dev):
                self.st_dev = dev

        def fake_stat(path):
            stat_calls[path] = stat_calls.get(path, 0) + 1
            if path == "/base":
                return Dev(4)
            if path == "/radio":
                raise OSError("absent")
            return Dev(4)

        with mock.patch.object(agent, "find_dir", return_value="/apps/com.example.demo.1"), \
             mock.patch.object(agent.os.path, "realpath", return_value="/apps/com.example.demo.1"), \
             mock.patch.object(agent.os, "stat", side_effect=fake_stat):
            self.assertEqual(agent.bar_system_reason("com.example.demo"), "agent_bar_reason_system")

        with tempfile.TemporaryDirectory() as tmp:
            downloads = os.path.join(tmp, "downloads")
            nested = os.path.join(downloads, "sub", "deep")
            os.makedirs(nested)
            os.makedirs(os.path.join(tmp, "misc"))
            kept = []
            for name in ("visible.bar", ".hidden.bar", "link.bar"):
                path = os.path.join(downloads, name)
                with open(path, "wb") as handle:
                    handle.write(self._user_bar("com.example." + name.split(".")[0], "1.0.0.0", application_name=name))
                kept.append(path)
            deep = os.path.join(nested, "too-deep.bar")
            with open(deep, "wb") as handle:
                handle.write(self._user_bar("com.example.deep", "1.0.0.0"))
            child = os.path.join(downloads, "sub", "child.bar")
            with open(child, "wb") as handle:
                handle.write(self._user_bar("com.example.child", "1.0.0.0", application_name="子层"))
            misc_bar = os.path.join(tmp, "misc", "skip-child")
            os.makedirs(misc_bar)
            with open(os.path.join(misc_bar, "nested.bar"), "wb") as handle:
                handle.write(self._user_bar("com.example.misc", "1.0.0.0"))
            with open(os.path.join(tmp, "misc", "flat.bar"), "wb") as handle:
                handle.write(self._user_bar("com.example.flat", "1.0.0.0", application_name="平层"))

            many = os.path.join(tmp, "many")
            os.makedirs(many)
            opened = []
            real_zip = zipfile.ZipFile

            def tracking(path, *args, **kwargs):
                opened.append(os.path.basename(path))
                return real_zip(path, *args, **kwargs)

            for index in range(41):
                with open(os.path.join(many, "b%02d.bar" % index), "wb") as handle:
                    handle.write(self._user_bar("com.example.b%02d" % index, "1.0.0.0"))
            extra = os.path.join(tmp, "picked.bar")
            with open(extra, "wb") as handle:
                handle.write(self._user_bar("com.example.picked", "2.0.0.0", application_name="另选"))

            orig_islink = agent.os.path.islink

            def fake_islink(path):
                return path.endswith("link.bar") or orig_islink(path)

            def fake_validate(path):
                if path == "/etc/passwd":
                    raise agent.AgentError("Path is not in shared storage or SD card.", "agent_err_bar_root")
                return path

            with mock.patch.object(agent.os.path, "islink", side_effect=fake_islink), \
                 mock.patch.object(agent, "installed_version", return_value=""), \
                 mock.patch.object(agent, "bar_system_reason", return_value=""), \
                 mock.patch.object(agent, "validate_user_bar_path", side_effect=fake_validate), \
                 mock.patch.object(agent.zipfile, "ZipFile", side_effect=tracking):
                found = agent.scan_bar_candidates(
                    [(downloads, 2), (os.path.join(tmp, "misc"), 1)],
                    extra_path="",
                )
                self.assertFalse(found["truncated"])
                names = [item["filename"] for item in found["candidates"]]
                self.assertIn("visible.bar", names)
                self.assertIn("child.bar", names)
                self.assertIn("flat.bar", names)
                self.assertNotIn(".hidden.bar", names)
                self.assertNotIn("link.bar", names)
                self.assertNotIn("too-deep.bar", names)
                self.assertNotIn("nested.bar", names)

                opened[:] = []
                capped = agent.scan_bar_candidates([(many, 1)], extra_path=extra)
                self.assertTrue(capped["truncated"])
                self.assertEqual(len(capped["candidates"]), 41)
                self.assertEqual(capped["candidates"][-1]["package_name"], "com.example.picked")
                self.assertNotIn("b40.bar", opened)
                duplicate = agent.scan_bar_candidates([(many, 1)], extra_path=os.path.join(many, "b00.bar"))
                paths = [item["path"] for item in duplicate["candidates"]]
                self.assertEqual(len(paths), 40)
                self.assertEqual(paths.count(os.path.join(many, "b00.bar")), 1)
                rejected = agent.scan_bar_candidates([(downloads, 1)], extra_path="/etc/passwd")
                self.assertTrue(rejected["candidates"])
                self.assertIn("shared storage or SD card", rejected["message"])
                self.assertEqual(rejected["msg_code"], "agent_err_bar_root")

        with tempfile.TemporaryDirectory() as tmp:
            req = os.path.join(tmp, "bar.req")
            with open(req, "wb") as handle:
                handle.write(" /accounts/1000/shared/downloads/a.bar \nignored\n".encode("utf-8"))
            with mock.patch.object(agent, "BAR_REQ", req):
                self.assertEqual(agent.consume_bar_request(), "/accounts/1000/shared/downloads/a.bar")
            self.assertFalse(os.path.exists(req))
            with open(req, "wb") as handle:
                handle.write(b"/accounts/1000/shared/downloads/a.bar\n")
            with mock.patch.object(agent, "BAR_REQ", req), \
                 mock.patch.object(agent, "read_file", side_effect=agent.AgentError("boom")):
                with self.assertRaises(agent.AgentError):
                    agent.consume_bar_request()
            self.assertFalse(os.path.exists(req))

        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "user.bar")
            payload = self._user_bar("com.example.demo", "1.2.0.0", application_name="演示")
            with open(target, "wb") as handle:
                handle.write(payload)
            req = os.path.join(tmp, "bar.req")
            with open(req, "wb") as handle:
                handle.write((target + "\n").encode("utf-8"))
            installed = []

            def fake_install(data, package_name, version):
                installed.append((package_name, version, data))

            with mock.patch.object(agent, "BAR_REQ", req), \
                 mock.patch.object(agent, "validate_user_bar_path", return_value=target), \
                 mock.patch.object(agent, "installed_version", return_value="9.0.0.0"), \
                 mock.patch.object(agent, "bar_system_reason", return_value=""), \
                 mock.patch.object(agent, "install_user_bar", side_effect=fake_install), \
                 mock.patch.object(agent, "emit", return_value=0) as emitted_ok:
                self.assertEqual(agent.bar_install_action(), 0)
            self.assertTrue(emitted_ok.call_args[0][0]["ok"])
            self.assertFalse(os.path.exists(req))
            self.assertEqual(installed[0][0], "com.example.demo")
            self.assertEqual(installed[0][1], "1.2.0.0")
            self.assertEqual(installed[0][2], payload)

            system_bar = os.path.join(tmp, "system.bar")
            with open(system_bar, "wb") as handle:
                handle.write(self._user_bar("sys.browser", "1.0.0.0"))
            with open(req, "wb") as handle:
                handle.write((system_bar + "\n").encode("utf-8"))
            with mock.patch.object(agent, "BAR_REQ", req), \
                 mock.patch.object(agent, "validate_user_bar_path", return_value=system_bar), \
                 mock.patch.object(agent, "install_user_bar", side_effect=AssertionError("installed")) as installer, \
                 mock.patch.object(agent, "emit", return_value=1) as emitted:
                self.assertEqual(agent.bar_install_action(), 1)
            self.assertFalse(os.path.exists(req))
            installer.assert_not_called()
            self.assertIn("System app", emitted.call_args[0][0]["error"])

        with mock.patch.object(agent, "find_dir", return_value=""), \
             mock.patch.object(agent, "emit", return_value=1) as emitted:
            self.assertEqual(agent.bar_open_action("com.example.demo"), 1)
        self.assertIn("not installed", emitted.call_args[0][0]["error"])
        with mock.patch.object(agent, "emit", return_value=1) as emitted:
            self.assertEqual(agent.bar_open_action("com..foo"), 1)
        self.assertIn("invalid characters", emitted.call_args[0][0]["error"])
        with mock.patch.object(agent, "emit", return_value=1) as emitted:
            self.assertEqual(agent.bar_open_action("sys.browser"), 1)
        self.assertIn("System app", emitted.call_args[0][0]["error"])

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
        self.assertIn("安装 BAR", readme)
        self.assertIn("安装 BAR", design)
        main_qml = (ROOT / "app" / "native" / "assets" / "main.qml").read_text(encoding="utf-8")
        bar_qml = (ROOT / "app" / "native" / "assets" / "BarPage.qml").read_text(encoding="utf-8")
        cpp = (ROOT / "app" / "native" / "src" / "toolscontroller.cpp").read_text(encoding="utf-8")
        header = (ROOT / "app" / "native" / "src" / "toolscontroller.h").read_text(encoding="utf-8")
        self.assertIn('Shortcut { key: "B" }', main_qml)
        self.assertIn("BarPage.qml", main_qml)
        self.assertIn("openBarPage", header)
        self.assertIn("bar-install", cpp)
        self.assertIn("360000", cpp)
        self.assertIn("bar_self_reinstall_warn", bar_qml)
        self.assertIn("id == \"bar\"", cpp)
        self.assertIn("id == \"email\" || id == \"font\" || id == \"bar\"", cpp)

    def test_i18n_community_extensibility_and_payloads(self):
        i18n_dir = ROOT / "app" / "native" / "assets" / "i18n"
        en_pack = json.loads((i18n_dir / "en.json").read_text(encoding="utf-8"))
        zh_pack = json.loads((i18n_dir / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(set(en_pack["strings"].keys()), set(zh_pack["strings"].keys()))
        self.assertEqual(en_pack["_meta"]["default_asr_language"], "en-US")
        self.assertEqual(zh_pack["_meta"]["default_asr_language"], "zh-CN")

        # Bundled payloads pack i18n JSON packs dynamically
        for loader, prefix in (
            (package_lib.weather_payload, "device/i18n/"),
            (package_lib.map_payload, "i18n/"),
            (package_lib.voice_payload, "phone/i18n/"),
        ):
            blob = loader()
            with zipfile.ZipFile(io.BytesIO(blob)) as zf:
                names = set(zf.namelist())
            self.assertIn(prefix + "en.json", names)
            self.assertIn(prefix + "zh.json", names)

        # install_patch_archive allows safe community i18n/*.json and blocks traversal or non-json
        agent = load_module("octobb_agent_i18n_zip", ROOT / "app" / "native" / "assets" / "agent.py")
        good_buf = io.BytesIO()
        with zipfile.ZipFile(good_buf, "w") as zf:
            zf.writestr("install.sh", "#!/bin/sh\nexit 0\n")
            zf.writestr("i18n/en.json", '{"_meta":{"code":"en"},"strings":{"ok":"OK"}}')
            zf.writestr("i18n/vi.json", '{"_meta":{"code":"vi"},"strings":{"ok":"Duoc"}}')
        with tempfile.TemporaryDirectory() as tmp:
            wrote = {}
            def fake_write(path, data, _mode):
                wrote[path] = data
            with mock.patch.object(agent, "BASE", tmp), \
                 mock.patch.object(agent, "write_file", side_effect=fake_write), \
                 mock.patch.object(agent, "mkdir"), \
                 mock.patch.object(agent, "invalidate_caches"), \
                 mock.patch.object(agent, "run_checked"):
                agent.install_patch_archive(
                    "map",
                    good_buf.getvalue(),
                    {"install.sh"},
                    (),
                    lambda _d: True,
                    i18n_prefix="i18n/",
                )
            self.assertIn(tmp + "/map-src/i18n/en.json", wrote)
            self.assertIn(tmp + "/map-src/i18n/vi.json", wrote)

            for bad_member, bad_body in (
                ("i18n/evil.sh", "#!/bin/sh\necho pwn\n"),
                ("i18n/../escape.json", '{"bad":true}'),
            ):
                bad_buf = io.BytesIO()
                with zipfile.ZipFile(bad_buf, "w") as zf:
                    zf.writestr("install.sh", "#!/bin/sh\nexit 0\n")
                    zf.writestr("i18n/en.json", '{"_meta":{"code":"en"},"strings":{"ok":"OK"}}')
                    zf.writestr(bad_member, bad_body)
                with mock.patch.object(agent, "BASE", tmp), \
                     mock.patch.object(agent, "write_file"), \
                     mock.patch.object(agent, "mkdir"):
                    with self.assertRaises(agent.AgentError):
                        agent.install_patch_archive(
                            "map",
                            bad_buf.getvalue(),
                            {"install.sh"},
                            (),
                            lambda _d: True,
                            i18n_prefix="i18n/",
                        )
