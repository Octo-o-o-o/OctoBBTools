# -*- coding: utf-8 -*-
"""On-phone OctoBBTools agent. Python 3.2 on BlackBerry 10. One JSON line on stdout."""
from __future__ import print_function

import array
import hashlib
from http.client import HTTPConnection, HTTPException
import io
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile

BASE = "/var/octobbtools"
PACKAGES = BASE + "/packages"
SHARED = "/accounts/1000/shared/misc/octobbtools"
DOWNLOADS = "/accounts/1000/shared/downloads"
EMAIL_REQ_PRIVATE = BASE + "/email.req"
EMAIL_REQ_SHARED = SHARED + "/email.req"
FONT_STORE = "/var/octobbtools_fonts"
FONT_REGULAR_FILE = FONT_STORE + "/custom_regular.ttf"
FONT_BOLD_FILE = FONT_STORE + "/custom_bold.ttf"
FONT_STATE_FILE = FONT_STORE + "/state.json"
FONT_BOOT_SCRIPT = FONT_STORE + "/apply_boot.sh"
FONT_REQ_PRIVATE = BASE + "/font.req"
FONT_TARGET_MHEIM = "/base/usr/fonts/font_repository/monotype/MHeiM.GB18030_200910.ttf"
FONT_TARGET_MHEIB = "/base/usr/fonts/font_repository/monotype/MHeiB.GB18030_200910.ttf"
FONT_USR_MHEIM = "/usr/fonts/font_repository/monotype/MHeiM.GB18030_200910.ttf"
FONT_USR_MHEIB = "/usr/fonts/font_repository/monotype/MHeiB.GB18030_200910.ttf"
FONT_MIN_BYTES = 1024
FONT_MAX_BYTES = 64 * 1024 * 1024
FONT_BOOT_START = "# bb10-font-boot-start"
FONT_BOOT_END = "# bb10-font-boot-end"
FONT_ADDON_DIR = "/var/addons/bb10-font"
FONT_ADDON_INIT_DIR = FONT_ADDON_DIR + "/init"
FONT_ADDON_SCRIPT = FONT_ADDON_INIT_DIR + "/start.sh"
ROOTDATA_INSTALL_SH = "/var/rootdata/install.sh"
ROOT_DONE_FLAG = "/tmp/root.done"
FONT_REQUIRED_TABLES = ("head", "hhea", "maxp", "hmtx", "cmap", "loca", "glyf", "name", "OS/2", "post")
FONT_SCAN_DIRS = (
    ("/accounts/1000/shared/downloads", 2),
    ("/accounts/1000/shared/documents", 2),
    ("/accounts/1000/shared/misc/fonts", 2),
    ("/accounts/1000/shared/misc/octobbtools/fonts", 2),
    ("/accounts/1000/shared/misc", 1),
    ("/accounts/1000/removable/sdcard/downloads", 2),
    ("/accounts/1000/removable/sdcard/fonts", 2),
    ("/accounts/1000/removable/sdcard", 1),
)
PPS = "/pps/system/installer/upd/current"
INSTALLER = "/var/rootdata/installer"
LIB_PATH = "/base/usr/lib:/base/lib:/base/lib/dll:/radio/lib:/radio/lib/dll:/radio/usr/lib:/proc/boot"
STD_ENV = {
    "PATH": "/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:/base/usr/bin",
    "LD_LIBRARY_PATH": LIB_PATH,
    "PYTHONHOME": "/usr",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONPATH": "/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload",
}

WEATHER_URL = b"http://127.0.0.1:8765/xxxxxxxxxxwidget/rimbb10/"
WEATHER_PROXY_UNPATCHED = b"\x01\x22\x03\x98\x42\xf2\x10\x71"
WEATHER_GEOLOC_UNPATCHED = b"\x06\x46\x60\xb9\x97\xed\x02\x7b"
MAP_HOST_MARKER = b"704b5c4f7e7d666d74\x00\x00"
ALLOWED_ORDER = ["weather", "map", "voice", "email", "font", "bar", "recorder", "volte", "auth", "browser"]
BAR_REQ = BASE + "/bar.req"
BAR_MAX_BYTES = 256 * 1024 * 1024
BAR_SCAN_LIMIT = 40
BAR_SCAN_DIRS = (
    ("/accounts/1000/shared/downloads", 2),
    ("/accounts/1000/shared/documents", 2),
    ("/accounts/1000/shared/misc", 1),
    ("/accounts/1000/removable/sdcard/downloads", 2),
    ("/accounts/1000/removable/sdcard", 1),
)
_BAR_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,127}$")
PATCH_APP_PREFIX = {
    "weather": "sys.weather.",
    "map": "com.tcs.maps.",
}

EMAIL_PRESETS = (
    {
        "id": "qq",
        "label": "QQ",
        "domains": ("qq.com", "vip.qq.com", "foxmail.com"),
        "imap_server": "imap.qq.com",
        "pop_server": "pop.qq.com",
        "smtp_server": "smtp.qq.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "163",
        "label": "163",
        "domains": ("163.com", "vip.163.com", "188.com"),
        "imap_server": "imap.163.com",
        "pop_server": "pop.163.com",
        "smtp_server": "smtp.163.com",
        "domain_overrides": {
            "vip.163.com": {
                "label": "VIP 163",
                "imap_server": "imap.vip.163.com",
                "pop_server": "pop.vip.163.com",
                "smtp_server": "smtp.vip.163.com",
            },
            "188.com": {
                "label": "188",
                "imap_server": "imap.188.com",
                "pop_server": "pop.188.com",
                "smtp_server": "smtp.188.com",
            },
        },
        "append_to_sent_folder": False,
    },
    {
        "id": "126",
        "label": "126",
        "domains": ("126.com", "vip.126.com"),
        "imap_server": "imap.126.com",
        "pop_server": "pop.126.com",
        "smtp_server": "smtp.126.com",
        "domain_overrides": {
            "vip.126.com": {
                "label": "VIP 126",
                "imap_server": "imap.vip.126.com",
                "pop_server": "pop.vip.126.com",
                "smtp_server": "smtp.vip.126.com",
            },
        },
        "append_to_sent_folder": False,
    },
    {
        "id": "yeah",
        "label": "Yeah",
        "domains": ("yeah.net",),
        "imap_server": "imap.yeah.net",
        "pop_server": "pop.yeah.net",
        "smtp_server": "smtp.yeah.net",
        "append_to_sent_folder": False,
    },
    {
        "id": "sina",
        "label": "Sina",
        "domains": ("sina.com", "sina.com.cn", "sina.cn", "vip.sina.com", "vip.sina.com.cn", "vip.sina.cn"),
        "imap_server": "imap.sina.com",
        "pop_server": "pop.sina.com",
        "smtp_server": "smtp.sina.com",
        "domain_overrides": {
            "sina.cn": {
                "imap_server": "imap.sina.cn",
                "pop_server": "pop.sina.cn",
                "smtp_server": "smtp.sina.cn",
            },
            "vip.sina.com": {
                "label": "VIP Sina",
                "imap_server": "imap.vip.sina.com",
                "pop_server": "pop.vip.sina.com",
                "smtp_server": "smtp.vip.sina.com",
            },
            "vip.sina.com.cn": {
                "label": "VIP Sina",
                "imap_server": "imap.vip.sina.com",
                "pop_server": "pop.vip.sina.com",
                "smtp_server": "smtp.vip.sina.com",
            },
            "vip.sina.cn": {
                "label": "VIP Sina",
                "imap_server": "imap.vip.sina.com",
                "pop_server": "pop.vip.sina.com",
                "smtp_server": "smtp.vip.sina.com",
            },
        },
        "append_to_sent_folder": False,
    },
    {
        "id": "aliyun",
        "label": "Aliyun",
        "domains": ("aliyun.com",),
        "imap_server": "imap.aliyun.com",
        "pop_server": "pop3.aliyun.com",
        "smtp_server": "smtp.aliyun.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "139",
        "label": "139",
        "domains": ("139.com",),
        "imap_server": "imap.139.com",
        "pop_server": "pop.139.com",
        "smtp_server": "smtp.139.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "189",
        "label": "189",
        "domains": ("189.cn",),
        "imap_server": "imap.189.cn",
        "pop_server": "pop.189.cn",
        "smtp_server": "smtp.189.cn",
        "append_to_sent_folder": False,
    },
    {
        "id": "sohu",
        "label": "Sohu",
        "domains": ("sohu.com",),
        "imap_server": "imap.sohu.com",
        "pop_server": "pop3.sohu.com",
        "smtp_server": "smtp.sohu.com",
        "append_to_sent_folder": True,
    },
    {
        "id": "icloud",
        "label": "iCloud",
        "domains": ("icloud.com", "me.com", "mac.com"),
        "imap_server": "imap.mail.me.com",
        "pop_server": "",
        "smtp_server": "smtp.mail.me.com",
        "smtp_port": 587,
        "smtp_ssl": "TLS",
        "append_to_sent_folder": True,
    },
    {
        "id": "gmail",
        "label": "Gmail",
        "domains": ("gmail.com", "googlemail.com"),
        "imap_server": "imap.gmail.com",
        "pop_server": "pop.gmail.com",
        "smtp_server": "smtp.gmail.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "exmail_qq",
        "label": "\u817e\u8baf\u4f01\u4e1a\u90ae",
        "domains": (),
        "imap_server": "imap.exmail.qq.com",
        "pop_server": "pop.exmail.qq.com",
        "smtp_server": "smtp.exmail.qq.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "qiye_aliyun",
        "label": "\u963f\u91cc\u4f01\u4e1a\u90ae",
        "domains": (),
        "imap_server": "imap.qiye.aliyun.com",
        "pop_server": "pop.qiye.aliyun.com",
        "smtp_server": "smtp.qiye.aliyun.com",
        "append_to_sent_folder": False,
    },
    {
        "id": "qiye_163",
        "label": "\u7f51\u6613\u4f01\u4e1a\u90ae",
        "domains": (),
        "imap_server": "imap.qiye.163.com",
        "pop_server": "pop.qiye.163.com",
        "smtp_server": "smtp.qiye.163.com",
        "append_to_sent_folder": False,
    },
)

UNSUPPORTED_BASIC_AUTH_DOMAINS = (
    "outlook.com", "hotmail.com", "live.com", "live.cn", "msn.com",
)
AUTO_SENT_DOMAINS = (
    "qq.com", "vip.qq.com", "foxmail.com",
    "163.com", "vip.163.com", "188.com", "126.com", "vip.126.com", "yeah.net",
    "sina.com", "sina.com.cn", "sina.cn", "vip.sina.com", "vip.sina.com.cn", "vip.sina.cn",
    "aliyun.com", "139.com", "189.cn", "gmail.com", "googlemail.com",
)


class AgentError(Exception):
    pass


def emit(payload):
    print("OCTO_JSON " + json.dumps(payload, ensure_ascii=True, sort_keys=True))
    return 0 if payload.get("ok") else 1


def result(ok, items, error="", email_accounts=None, font_summary=None, extra=None):
    payload = {"ok": True if ok else False, "error": error, "items": items}
    if email_accounts is not None:
        payload["email_accounts"] = email_accounts
    if font_summary is not None:
        payload["font_summary"] = font_summary
    if isinstance(extra, dict):
        for key, value in extra.items():
            payload[key] = value
    return emit(payload)


def read_file(path, limit):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        chunks = []
        total = 0
        while True:
            chunk = os.read(descriptor, min(1048576, limit + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > limit:
                raise AgentError("file_too_large")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def write_file(path, data, mode):
    temporary = path + ".tmp"
    if os.path.exists(temporary):
        os.unlink(temporary)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        view = data
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.chmod(temporary, mode)
    os.rename(temporary, path)


def mkdir(path):
    if not os.path.isdir(path):
        os.mkdir(path, 0o700)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def version_key(value):
    parts = str(value).split(".")
    if not parts or any(not part.isdigit() or len(part) > 5 for part in parts):
        raise AgentError("bad_version")
    numbers = [int(part) for part in parts]
    while len(numbers) < 4:
        numbers.append(0)
    return tuple(numbers[:4])


def headers(raw):
    values = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        if ": " not in line or line.startswith(" "):
            continue
        key, value = line.split(": ", 1)
        if key.startswith(("Package-", "Application-")) and key not in values:
            values[key] = value.strip()
    return values


_APPS_CACHE = None
_HOOK_CACHE = None


def invalidate_caches():
    global _APPS_CACHE, _HOOK_CACHE
    _APPS_CACHE = None
    _HOOK_CACHE = None


def list_apps():
    global _APPS_CACHE
    if _APPS_CACHE is None:
        try:
            _APPS_CACHE = os.listdir("/apps")
        except OSError:
            _APPS_CACHE = []
    return _APPS_CACHE


def read_boot_hook():
    global _HOOK_CACHE
    if _HOOK_CACHE is None:
        try:
            _HOOK_CACHE = read_file("/var/rootdata/install.sh", 200000)
        except (OSError, IOError, AgentError):
            _HOOK_CACHE = b""
    return _HOOK_CACHE


def find_dir(prefix):
    matches = [name for name in list_apps() if name.startswith(prefix)]
    if len(matches) != 1:
        return ""
    path = "/apps/" + matches[0]
    if os.path.isdir(path):
        return path
    return ""


def installed_version(package_name):
    folder = find_dir(package_name + ".")
    if not folder:
        return ""
    try:
        info = headers(read_file(folder + "/META-INF/MANIFEST.MF", 131072))
    except (OSError, IOError, AgentError):
        return ""
    if info.get("Package-Name") != package_name:
        return ""
    return info.get("Package-Version", "")


def bundled_package_path(item_id):
    folder = find_dir("com.octoooo.octobbtools.")
    if not folder:
        return ""
    path = folder + "/native/assets/packages/" + item_id
    if os.path.isfile(path):
        return path
    return ""


def package_candidates(item):
    paths = [PACKAGES + "/" + item["id"]]
    bundled = bundled_package_path(item["id"])
    if bundled:
        paths.append(bundled)
    paths.append(SHARED + "/packages/" + item["id"])
    ext = item.get("external_filename", "")
    if ext:
        paths.append(SHARED + "/" + ext)
        paths.append(DOWNLOADS + "/" + ext)
        paths.append("/accounts/1000/removable/sdcard/downloads/" + ext)
    return paths


def find_verified_package(item, strict=False):
    expected_size = int(item.get("size") or 0)
    expected_hash = item.get("sha256") or ""
    saw_mismatch = False
    for path in package_candidates(item):
        if not path or not os.path.isfile(path):
            continue
        try:
            if os.path.getsize(path) != expected_size:
                saw_mismatch = True
                continue
            data = read_file(path, expected_size + 1)
        except (OSError, IOError, AgentError):
            saw_mismatch = True
            continue
        if len(data) == expected_size and sha256(data) == expected_hash:
            return data
        saw_mismatch = True
    if strict:
        raise AgentError("package_hash_mismatch" if saw_mismatch else "package_not_staged")
    return None


def _dir_world_rx(path):
    try:
        return os.path.isdir(path) and ((os.stat(path).st_mode & 0o005) == 0o005)
    except OSError:
        return False


def _file_world_r(path):
    try:
        return os.path.isfile(path) and ((os.stat(path).st_mode & 0o004) == 0o004)
    except OSError:
        return False


def _file_world_rx(path):
    try:
        return os.path.isfile(path) and ((os.stat(path).st_mode & 0o005) == 0o005)
    except OSError:
        return False


def _port_open(port, timeout=0.35):
    try:
        sock = socket.create_connection(("127.0.0.1", int(port)), timeout)
        sock.close()
        return True
    except Exception:
        return False


def _addon_boot_ok(addon_path):
    return _file_world_rx(addon_path)


def weather_files_current(data):
    folder = find_dir("sys.weather.")
    if not folder:
        return False
    lib_dir = folder + "/native/lib"
    library = lib_dir + "/libweatherlib.so.1"
    addon = "/var/addons/bb10-weather/init/start.sh"
    if not _addon_boot_ok(addon):
        return False
    if not _dir_world_rx(lib_dir) or not _file_world_r(library):
        return False
    if not _dir_world_rx("/var/bb10_weather") or not _dir_world_rx("/var/bb10_weather/device"):
        return False
    checks = (
        ("device/weather_shim.py", "/var/bb10_weather/device/weather_shim.py"),
        ("device/start.sh", "/var/bb10_weather/device/start.sh"),
        ("device/patch_lib.py", "/var/bb10_weather/device/patch_lib.py"),
        ("device/boot_hook.sh", "/var/bb10_weather/device/boot_hook.sh"),
    )
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        for member, target in checks:
            expected = archive.read(member)
            live = read_file(target, len(expected) + 1)
            if live != expected:
                return False
        library_bytes = read_file(library, 4000000)
    except (OSError, IOError, KeyError, zipfile.BadZipfile, AgentError):
        return False
    if library_bytes.count(WEATHER_URL) != 3:
        return False
    if WEATHER_PROXY_UNPATCHED in library_bytes or WEATHER_GEOLOC_UNPATCHED in library_bytes:
        return False
    return True


def weather_health():
    conn = HTTPConnection("127.0.0.1", 8765, timeout=1)
    try:
        conn.request("GET", "/health")
        reply = conn.getresponse()
        return reply.status == 200 and reply.read(32) == b"bb10-weather-ready"
    except (IOError, OSError, HTTPException):
        return False
    finally:
        conn.close()


def weather_current(data):
    return weather_files_current(data) and weather_health()


def wait_for_weather():
    deadline = time.time() + 40
    while not weather_health():
        if time.time() >= deadline:
            raise AgentError("天气组件已写入，但本机天气服务未就绪。请查看 /var/bb10_weather/service.log")
        time.sleep(0.5)


def resume_enabled_weather(data):
    if data is None or not weather_files_current(data) or weather_health():
        return
    _ensure_patch_runtime("weather")
    wait_for_weather()


def weather_files_present():
    folder = find_dir("sys.weather.")
    if not folder:
        return False
    if not os.path.isfile("/var/bb10_weather/device/weather_shim.py") or not os.path.isfile("/var/addons/bb10-weather/init/start.sh"):
        return False
    library = folder + "/native/lib/libweatherlib.so.1"
    try:
        library_bytes = read_file(library, 4000000)
    except (OSError, IOError, AgentError):
        return False
    return library_bytes.count(WEATHER_URL) == 3


def map_binary_patched_file(path):
    checks = (
        (0x0ACE3C, b"\x02\x20"),
        (0x13E2D6, b"\x42\xf2\x40\x27"),
        (0x13F01A, b"\x42\xf2\x40\x27"),
        (0x0F6D32, b"\x73\xb9"),
        (0x0F6DE2, b"\x73\xb9"),
        (0x1CC8B5, MAP_HOST_MARKER),
    )
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False
    matched_exact = True
    try:
        for offset, expected in checks:
            os.lseek(fd, offset, os.SEEK_SET)
            if os.read(fd, len(expected)) != expected:
                matched_exact = False
                break
    except OSError:
        matched_exact = False
    finally:
        os.close(fd)
    if matched_exact:
        return True
    # Fallback for shifted OS builds patched via context/literal search
    try:
        raw = read_file(path, 8 * 1024 * 1024)
        return MAP_HOST_MARKER in raw
    except (OSError, IOError, AgentError):
        return False


def map_current(data):
    folder = find_dir("com.tcs.maps.")
    if not folder:
        return False
    library = folder + "/native/libmaps.so.1.0.0"
    backup = "/var/bb10_map/libmaps.so.1.0.0.orig"
    addon = "/var/addons/bb10-map/init/start.sh"
    if not os.path.isfile(backup) or not _addon_boot_ok(addon):
        return False
    if not _dir_world_rx("/var/bb10_map") or not _dir_world_rx("/var/bb10_map/device") or not _file_world_r(library):
        return False
    if not map_binary_patched_file(library):
        return False
    if os.path.isfile("/base/usr/lib/liblocalsearchservice.so"):
        if not _file_world_r("/var/bb10_map/liblocalsearchservice.so"):
            return False
    if os.path.isfile("/base/usr/lib/qt4/plugins/mapview-renderengine/libRenderEngine3d.so"):
        re_dir = folder + "/native/lib/mapview-renderengine"
        re_lib = re_dir + "/libRenderEngine3d.so"
        if not _dir_world_rx(folder + "/native/lib") or not _dir_world_rx(re_dir) or not _file_world_r(re_lib):
            return False
    checks = (
        ("device/map_shim.py", "/var/bb10_map/device/map_shim.py"),
        ("device/patch_host.py", "/var/bb10_map/device/patch_host.py"),
        ("device/set_prefs.py", "/var/bb10_map/device/set_prefs.py"),
        ("device/start.sh", "/var/bb10_map/device/start.sh"),
        ("uninstall.sh", "/var/bb10_map/uninstall.sh"),
    )
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        for member, target in checks:
            expected = archive.read(member)
            live = read_file(target, len(expected) + 1)
            if live != expected:
                return False
    except (OSError, IOError, KeyError, zipfile.BadZipfile, AgentError):
        return False
    return _port_open(8768)


def map_files_present():
    folder = find_dir("com.tcs.maps.")
    if not folder:
        return False
    if (
        not os.path.isfile("/var/bb10_map/device/map_shim.py")
        or not os.path.isfile("/var/addons/bb10-map/init/start.sh")
    ):
        return False
    return map_binary_patched_file(folder + "/native/libmaps.so.1.0.0")


def voice_current(data):
    addon = "/var/addons/bb10-voice-input/init/start.sh"
    if not _addon_boot_ok(addon):
        return False
    asr_dir = "/accounts/1000/sysdata/asr"
    if not _dir_world_rx(asr_dir):
        return False
    try:
        for entry in os.listdir(asr_dir):
            if entry.startswith("prompts-") and entry.endswith(".cfg"):
                if not _file_world_r(asr_dir + "/" + entry):
                    return False
    except OSError:
        return False
    checks = (
        ("phone/local_gateway.py", "/accounts/1000/sysdata/asr/local_gateway.py"),
        ("phone/edge_client.py", "/accounts/1000/sysdata/asr/edge_client.py"),
        ("phone/point_dragon.py", "/accounts/1000/sysdata/asr/point_dragon.py"),
        ("phone/start_local.sh", "/accounts/1000/sysdata/asr/start_local.sh"),
        ("phone/addon-start.sh", addon),
    )
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        for member, target in checks:
            expected = archive.read(member)
            live = read_file(target, len(expected) + 1)
            if live != expected:
                return False
    except (OSError, IOError, KeyError, zipfile.BadZipfile, AgentError):
        return False
    return True


def voice_files_present():
    return (
        os.path.isfile("/accounts/1000/sysdata/asr/local_gateway.py")
        and os.path.isfile("/accounts/1000/sysdata/asr/edge_client.py")
        and os.path.isfile("/accounts/1000/sysdata/asr/point_dragon.py")
        and os.path.isfile("/accounts/1000/sysdata/asr/start_local.sh")
        and os.path.isfile("/var/addons/bb10-voice-input/init/start.sh")
    )


def email_redact(obj, secret=""):
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            if key in ("password", "smtp_password"):
                out[key] = bool(value)
            else:
                out[key] = email_redact(value, secret)
        return out
    if isinstance(obj, list):
        return [email_redact(item, secret) for item in obj]
    if isinstance(obj, str) and secret and len(secret) >= 4:
        text = obj
        if secret in text:
            text = text.replace(secret, "(secret)")
        escaped = repr(secret)[1:-1]
        if escaped and escaped != secret and escaped in text:
            text = text.replace(escaped, "(secret)")
        return text
    return obj


def pim_call(token, method, path, payload=None, timeout=60):
    data = None
    hdrs = {"Pim-Session": token, "API-Version": "1.0"}
    if payload is not None:
        data = urllib.parse.urlencode({"json": json.dumps(payload)}).encode("utf-8")
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request("http://127.0.0.1:8888" + path, data=data, headers=hdrs)
    req.get_method = lambda: method
    try:
        response = urllib.request.urlopen(req, timeout=timeout)
        body = response.read()
        code = getattr(response, "status", None)
        if code is None:
            code = response.code
    except Exception as exc:
        if not hasattr(exc, "read"):
            raise
        body = exc.read()
        code = getattr(exc, "code", 0)
    return code, body


def pim_load_json(body):
    text = body.decode("utf-8", "replace")
    try:
        return json.loads(text), text
    except Exception:
        return None, text


def pim_provider_id(account):
    provider = account.get("provider")
    if isinstance(provider, dict):
        return provider.get("id") or ""
    return provider or ""


def pim_setting(account, name):
    item = (account.get("settings") or {}).get(name)
    if isinstance(item, dict) and "value" in item:
        return item.get("value")
    return item


def pim_summary(account):
    return {
        "id": account.get("id"),
        "name": account.get("name") or "",
        "provider": pim_provider_id(account),
        "email_address": pim_setting(account, "email_address") or "",
        "user": pim_setting(account, "user") or "",
        "server": pim_setting(account, "server") or "",
        "port": pim_setting(account, "port"),
        "use_ssl": pim_setting(account, "use_ssl"),
        "smtp_server": pim_setting(account, "smtp_server") or "",
        "smtp_port": pim_setting(account, "smtp_port"),
        "smtp_use_ssl": pim_setting(account, "smtp_use_ssl"),
        "auth_type": pim_setting(account, "auth_type") or "",
    }


def pim_open_session():
    from qnx.pps import PpsClient, PpsServerCommand
    client = PpsClient("/pps/services/pim/session")
    client.write(PpsServerCommand("session_request", "octobbtools"))
    token = client.read()["dat"]["session"]
    return client, token


def pim_list_mail_accounts(token, timeout=60):
    code, body = pim_call(token, "GET", "/accounts", timeout=timeout)
    parsed, text = pim_load_json(body)
    if not isinstance(parsed, list):
        raise AgentError("pim_accounts_%s" % code)
    accounts = []
    for account in parsed:
        if pim_provider_id(account) in ("imapemail", "popemail", "activesync"):
            accounts.append(pim_summary(account))
    return accounts


def email_list_safe():
    client = None
    try:
        client, token = pim_open_session()
        return pim_list_mail_accounts(token, timeout=8)
    except Exception:
        return None
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def normalize_email_address(email):
    email = str(email or "").replace("\uff20", "@").strip()
    if email.count("@") != 1 or any(ch.isspace() for ch in email):
        raise AgentError("\u90ae\u7bb1\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
    local, domain = email.split("@")
    domain = domain.lower()
    if (
        not local
        or not domain
        or "." not in domain
        or domain.startswith(".")
        or domain.endswith(".")
        or ".." in domain
    ):
        raise AgentError("\u90ae\u7bb1\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
    return local + "@" + domain


def _is_valid_host(host):
    if not host or any(ch.isspace() for ch in host):
        return False
    if "/" in host or "@" in host or ":" in host:
        return False
    if host.startswith(".") or host.endswith(".") or ".." in host:
        return False
    if host.startswith("-") or host.endswith("-"):
        return False
    for ch in host:
        if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in ".-"):
            return False
    return True


def _parse_server_endpoint(raw, kind):
    text = str(raw or "").replace("\uff1a", ":").strip()
    if not text:
        return "", None, None
    low = text.lower()
    scheme_ssl = None
    default_scheme_port = None
    for prefix, mode, def_ports in (
        ("imaps://", "SSL", {"imap": 993, "pop": 995, "smtp": 465}),
        ("pop3s://", "SSL", {"imap": 993, "pop": 995, "smtp": 465}),
        ("pops://", "SSL", {"imap": 993, "pop": 995, "smtp": 465}),
        ("smtps://", "SSL", {"imap": 993, "pop": 995, "smtp": 465}),
        ("ssl://", "SSL", {"imap": 993, "pop": 995, "smtp": 465}),
        ("starttls://", "TLS", {"imap": 143, "pop": 110, "smtp": 587}),
        ("tls://", "TLS", {"imap": 143, "pop": 110, "smtp": 587}),
        ("plain://", "OFF", {"imap": 143, "pop": 110, "smtp": 25}),
        ("none://", "OFF", {"imap": 143, "pop": 110, "smtp": 25}),
        ("imap://", None, None),
        ("pop3://", None, None),
        ("pop://", None, None),
        ("smtp://", None, None),
    ):
        if low.startswith(prefix):
            text = text[len(prefix):]
            scheme_ssl = mode
            if def_ports:
                default_scheme_port = def_ports.get(kind)
            break
    if "://" in text:
        raise AgentError("\u4e0d\u652f\u6301\u7684\u670d\u52a1\u5668\u534f\u8bae\u524d\u7f00")
    if kind == "pop" and scheme_ssl == "TLS":
        raise AgentError("POP3 \u6682\u4e0d\u652f\u6301 STARTTLS\uff0c\u8bf7\u4f7f\u7528 SSL (995) \u6216\u6539\u7528 IMAP")
    text = text.rstrip("/")
    port = None
    if ":" in text:
        if text.count(":") > 1:
            raise AgentError("\u670d\u52a1\u5668\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
        host, port_s = text.split(":", 1)
        host = host.strip().lower()
        port_s = port_s.strip()
        if not port_s or not all("0" <= ch <= "9" for ch in port_s):
            raise AgentError("\u670d\u52a1\u5668\u7aef\u53e3\u683c\u5f0f\u4e0d\u6b63\u786e\uff08\u5e94\u4e3a 1-65535\uff09")
        port = int(port_s)
        if port < 1 or port > 65535:
            raise AgentError("\u670d\u52a1\u5668\u7aef\u53e3\u683c\u5f0f\u4e0d\u6b63\u786e\uff08\u5e94\u4e3a 1-65535\uff09")
    else:
        host = text.strip().lower()
    if not _is_valid_host(host):
        raise AgentError("\u670d\u52a1\u5668\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
    if port is None and default_scheme_port is not None:
        port = default_scheme_port
    ssl_mode = scheme_ssl
    if ssl_mode is None and port is not None:
        if port in (993, 995, 465):
            ssl_mode = "SSL"
        elif port == 587:
            ssl_mode = "TLS"
        elif port in (143, 25):
            ssl_mode = "TLSOPTIONAL"
        elif port == 110:
            ssl_mode = "OFF"
    return host, port, ssl_mode


def _apply_preset_domain_override(preset, domain):
    merged = dict(preset)
    overrides = preset.get("domain_overrides") or {}
    if domain in overrides:
        merged.update(overrides[domain])
    return merged


def _is_unsupported_basic_auth_domain(domain):
    if domain in UNSUPPORTED_BASIC_AUTH_DOMAINS:
        return True
    if domain.startswith("outlook.") or domain.startswith("hotmail."):
        return True
    return False


def email_preset_lookup(preset_id, email):
    domain = email.rsplit("@", 1)[-1].lower()
    if preset_id and preset_id != "auto" and preset_id != "custom":
        for preset in EMAIL_PRESETS:
            if preset["id"] == preset_id:
                return _apply_preset_domain_override(preset, domain)
        return None
    if preset_id == "custom":
        return None
    for preset in EMAIL_PRESETS:
        if domain in preset["domains"]:
            return _apply_preset_domain_override(preset, domain)
    return None


def resolve_email_config(req):
    email = normalize_email_address(req.get("email"))
    domain = email.rsplit("@", 1)[-1].lower()
    protocol = str(req.get("protocol") or "imap").strip().lower()
    if protocol not in ("imap", "pop"):
        raise AgentError("bad_protocol")
    preset_id = str(req.get("preset") or "auto").strip().lower()
    preset = email_preset_lookup(preset_id, email)
    incoming, incoming_port, incoming_ssl = _parse_server_endpoint(req.get("incoming_server"), protocol)
    smtp, smtp_port, smtp_ssl = _parse_server_endpoint(req.get("smtp_server"), "smtp")
    if (
        preset is None
        and preset_id != "custom"
        and _is_unsupported_basic_auth_domain(domain)
        and not incoming
        and not smtp
    ):
        raise AgentError(
            "Outlook / Hotmail / Live \u7b49\u5fae\u8f6f\u4e2a\u4eba\u90ae\u7bb1\u5df2\u505c\u7528\u666e\u901a\u5bc6\u7801\u4e0e\u6388\u6743\u7801\u767b\u5f55\uff08\u4ec5\u652f\u6301 OAuth2\uff09\uff0cBB10 \u539f\u751f Hub \u6682\u65e0\u6cd5\u76f4\u63a5\u6dfb\u52a0"
        )
    if not incoming and preset:
        if protocol == "pop" and not preset.get("pop_server"):
            raise AgentError(
                "%s \u90ae\u7bb1\u4ec5\u652f\u6301 IMAP \u534f\u8bae\uff0c\u8bf7\u5c06\u6536\u4fe1\u534f\u8bae\u5207\u6362\u4e3a IMAP" % preset["label"]
            )
        incoming = preset["imap_server"] if protocol == "imap" else preset["pop_server"]
    if not smtp and preset:
        smtp = preset["smtp_server"]
    if not incoming or not smtp:
        if preset_id == "auto" and preset is None:
            raise AgentError("\u672a\u81ea\u52a8\u8bc6\u522b\u8be5\u90ae\u7bb1\u57df\u540d\uff0c\u8bf7\u5207\u6362\u90ae\u7bb1\u7c7b\u578b\uff08\u5982\u4f01\u4e1a\u90ae\u6216\u81ea\u5b9a\u4e49\uff09\u5e76\u586b\u5199\u6536\u53d1\u670d\u52a1\u5668")
        raise AgentError("\u8bf7\u586b\u5199\u6536\u4fe1\u670d\u52a1\u5668\u548c SMTP \u670d\u52a1\u5668")
    # Apply secure defaults (inheriting preset overrides when present) for bare hostnames
    if preset:
        port_key = "imap_port" if protocol == "imap" else "pop_port"
        ssl_key = "imap_ssl" if protocol == "imap" else "pop_ssl"
        if incoming_port is None:
            incoming_port = preset.get(port_key) or (993 if protocol == "imap" else 995)
        if incoming_ssl is None:
            incoming_ssl = preset.get(ssl_key) or "SSL"
        if smtp_port is None:
            smtp_port = preset.get("smtp_port") or 465
        if smtp_ssl is None:
            smtp_ssl = preset.get("smtp_ssl") or "SSL"
    else:
        if incoming_port is None:
            incoming_port = 993 if protocol == "imap" else 995
        if incoming_ssl is None:
            incoming_ssl = "SSL"
        if smtp_port is None:
            smtp_port = 465
        if smtp_ssl is None:
            smtp_ssl = "SSL"
    password = str(req.get("password") or "").strip()
    if not password:
        raise AgentError("\u8bf7\u586b\u5199\u90ae\u7bb1\u6388\u6743\u7801\u6216\u5bc6\u7801")
    if preset and preset["id"] == "gmail":
        parts = password.split()
        if len(parts) == 4 and all(
            len(part) == 4 and all("a" <= ch.lower() <= "z" for ch in part)
            for part in parts
        ):
            password = "".join(parts)
    user = str(req.get("user") or "").strip() or email
    description = str(req.get("description") or "").strip()
    if not description and preset:
        description = preset["label"]
    your_name = str(req.get("your_name") or "").strip()
    if preset is not None and "append_to_sent_folder" in preset:
        append_to_sent = bool(preset["append_to_sent_folder"])
    elif domain in AUTO_SENT_DOMAINS or smtp in (
        "smtp.exmail.qq.com",
        "smtp.qiye.aliyun.com",
        "smtp.mxhichina.com",
        "smtp.qiye.163.com",
        "smtp.ym.163.com",
        "smtphz.qiye.163.com",
        "smtp.gmail.com",
    ):
        append_to_sent = False
    else:
        append_to_sent = True
    return {
        "provider": "imapemail" if protocol == "imap" else "popemail",
        "preset_id": preset["id"] if preset else "",
        "email": email,
        "user": user,
        "smtp_user": user,
        "password": password,
        "description": description or email,
        "your_name": your_name,
        "incoming_server": incoming,
        "incoming_port": incoming_port,
        "incoming_ssl": incoming_ssl,
        "smtp_server": smtp,
        "smtp_port": smtp_port,
        "smtp_ssl": smtp_ssl,
        "append_to_sent_folder": append_to_sent,
    }


def _ssl_is_disabled(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value == 0
    low = str(value or "").strip().lower()
    return low in ("", "0", "false", "off", "none", "no")


def _coerce_ssl_mode(cur_value, target_mode="SSL", choices=None):
    want = str(target_mode or "SSL").strip().upper()
    if want not in ("OFF", "SSL", "TLS", "TLSOPTIONAL"):
        want = "SSL"
    if isinstance(cur_value, bool):
        return want == "SSL"
    if isinstance(cur_value, int):
        return 1 if want == "SSL" else 0
    if choices:
        lower_map = {}
        for item in choices:
            lower_map[str(item).strip().lower()] = item
        if want.lower() in lower_map:
            return lower_map[want.lower()]
        if want == "TLS":
            for alt in ("tlsoptional", "ssl"):
                if alt in lower_map:
                    return lower_map[alt]
        elif want == "TLSOPTIONAL":
            for alt in ("tls", "ssl"):
                if alt in lower_map:
                    return lower_map[alt]
    low = str(cur_value or "").strip().lower()
    if low in ("true", "false"):
        return "true" if want == "SSL" else "false"
    if low in ("0", "1"):
        return "1" if want == "SSL" else "0"
    return want


def _coerce_ssl_on(cur_value, choices=None):
    return _coerce_ssl_mode(cur_value, "SSL", choices=choices)


def _coerce_port(cur_value, target_port):
    if isinstance(cur_value, str):
        return str(target_port)
    return int(target_port)


def _schema_choices(schema, key):
    entry = schema.get(key) or {}
    if isinstance(entry, dict):
        return entry.get("choices")
    return None


def format_pim_error(created, text, secret=""):
    if isinstance(created, dict):
        exc_type = str(created.get("exc_type") or "")
        exc_val = str(created.get("exc_value") or created.get("exception") or "").strip()
        kwds = created.get("exc_kwds") if isinstance(created.get("exc_kwds"), dict) else {}
        svc_raw = str(kwds.get("service") or "").strip().lower()
        svc_label = ""
        if svc_raw == "smtp":
            svc_label = "\u53d1\u4fe1(SMTP) "
        elif svc_raw == "imap":
            svc_label = "\u6536\u4fe1(IMAP) "
        elif svc_raw in ("pop", "pop3"):
            svc_label = "\u6536\u4fe1(POP) "
        host = str(kwds.get("server") or kwds.get("host") or "").strip()
        port = kwds.get("port")
        endpoint = (host + ":" + str(port)) if (host and port) else host
        errstr = str(kwds.get("errstr") or "").replace("\r", " ").replace("\n", " ").strip()
        if len(errstr) >= 3 and errstr[0] in ("b", "B") and errstr[1] in ("'", '"') and errstr[-1] == errstr[1]:
            errstr = errstr[2:-1].strip()
        low_type = exc_type.lower()
        low_val = exc_val.lower()
        low_err = errstr.lower()
        if (
            "authentication" in low_type
            or "autherror" in low_type
            or "login" in low_type
        ):
            proto_hint = "POP/SMTP" if svc_raw in ("pop", "pop3") else "IMAP/SMTP"
            msg = (
                svc_label
                + "\u8ba4\u8bc1\u5931\u8d25"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\uff1a\u8bf7\u786e\u8ba4\u5df2\u5728\u7f51\u9875\u90ae\u7bb1\u5f00\u542f "
                + proto_hint
                + " \u670d\u52a1\uff0c\u5e76\u586b\u5199\u201c\u6388\u6743\u7801/\u5e94\u7528\u4e13\u7528\u5bc6\u7801\u201d\uff08\u975e\u767b\u5f55\u5bc6\u7801\uff09\u3002"
            )
            if errstr and len(errstr) <= 120:
                msg += " [" + errstr + "]"
            return email_redact(msg, secret)
        if (
            "communication" in low_type
            and (
                "unexpectedly closed" in low_err
                or "eof" in low_err
                or "connection reset" in low_err
                or "broken pipe" in low_err
            )
        ):
            msg = (
                svc_label
                + "\u8fde\u63a5\u88ab\u670d\u52a1\u5668\u4e2d\u65ad"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\uff1a\u5e38\u89c1\u539f\u56e0\u4e3a\u6388\u6743\u7801\u9519\u8bef\u3001\u7f51\u9875\u7aef\u672a\u5f00\u542f IMAP/SMTP \u670d\u52a1\uff0c\u6216\u7aef\u53e3/\u52a0\u5bc6\u65b9\u5f0f\u4e0d\u5339\u914d\uff0c\u8bf7\u6838\u5bf9\u540e\u91cd\u8bd5\u3002"
            )
            return email_redact(msg, secret)
        if "noaddressforhost" in low_type or "hostnotfound" in low_type or "dns" in low_type:
            msg = (
                svc_label
                + "\u65e0\u6cd5\u89e3\u6790\u670d\u52a1\u5668\u5730\u5740"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\uff0c\u8bf7\u68c0\u67e5\u7f51\u7edc\u8fde\u63a5\u6216\u670d\u52a1\u5668\u57df\u540d\u3002"
            )
            return email_redact(msg, secret)
        if "timeout" in low_type or "timed out" in low_val or "timed out" in low_err or "timeout" in low_err:
            msg = (
                svc_label
                + "\u8fde\u63a5\u670d\u52a1\u5668\u8d85\u65f6"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\uff0c\u8bf7\u68c0\u67e5\u7f51\u7edc\u3001\u7aef\u53e3\u6216\u4ee3\u7406\u8bbe\u7f6e\u3002"
            )
            return email_redact(msg, secret)
        if (
            "certificate" in low_type or "ssl" in low_type or "tls" in low_type
            or "certificate" in low_err or "ssl" in low_err or "tls" in low_err
        ):
            msg = (
                svc_label
                + "\u670d\u52a1\u5668 SSL/TLS \u63e1\u624b\u6216\u8bc1\u4e66\u6821\u9a8c\u5931\u8d25"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\u3002"
            )
            return email_redact(msg, secret)
        if "connect" in low_type or "socket" in low_type or "refused" in low_type or "refused" in low_err:
            msg = (
                svc_label
                + "\u65e0\u6cd5\u8fde\u63a5\u670d\u52a1\u5668"
                + ((" (" + endpoint + ")") if endpoint else "")
                + "\uff0c\u8bf7\u68c0\u67e5\u7aef\u53e3\u4e0e\u52a0\u5bc6\u65b9\u5f0f\u8bbe\u7f6e\u3002"
            )
            return email_redact(msg, secret)
        if "alreadyexists" in low_type or "duplicate" in low_type:
            return "\u8be5\u90ae\u7bb1\u8d26\u6237\u5df2\u5b58\u5728\u4e8e\u7cfb\u7edf\u4e2d\u3002"
        if exc_val:
            detail = exc_val.replace("\r", " ").replace("\n", " ").strip()[:200]
            if endpoint and endpoint not in detail:
                detail = svc_label + detail + " (" + endpoint + ")"
            elif svc_label:
                detail = svc_label + detail
            return email_redact(detail, secret)
        if exc_type:
            short_type = exc_type.rsplit(".", 1)[-1]
            return email_redact(
                svc_label + "\u7cfb\u7edf\u90ae\u7bb1\u670d\u52a1\u8fd4\u56de\u9519\u8bef (" + short_type + ")",
                secret,
            )
    fallback = str(text or "").replace("\r", " ").replace("\n", " ").strip()[:240]
    return email_redact(fallback or "\u6dfb\u52a0\u90ae\u7bb1\u5931\u8d25\uff0c\u8bf7\u91cd\u8bd5", secret)


def email_status_action():
    client = None
    try:
        client, token = pim_open_session()
        accounts = pim_list_mail_accounts(token)
        return emit({"ok": True, "error": "", "accounts": accounts})
    except Exception as exc:
        return emit({"ok": False, "error": str(exc), "accounts": []})
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def email_add_action():
    secret = ""
    client = None
    session_opened = False
    req_path = EMAIL_REQ_PRIVATE if os.path.isfile(EMAIL_REQ_PRIVATE) else EMAIL_REQ_SHARED
    try:
        if not os.path.isfile(req_path):
            raise AgentError("missing_email_request")
        raw = read_file(req_path, 65536)
        for p in (EMAIL_REQ_PRIVATE, EMAIL_REQ_SHARED):
            if os.path.isfile(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass
        req = json.loads(raw.decode("utf-8"))
        secret = str(req.get("password") or "")
        cfg = resolve_email_config(req)
        secret = cfg["password"]
        client, token = pim_open_session()
        session_opened = True
        code, body = pim_call(token, "GET", "/accounts/providers/" + cfg["provider"])
        parsed, text = pim_load_json(body)
        if code != 200 or not isinstance(parsed, dict):
            raise AgentError("provider_lookup_%s" % code)
        schema = parsed.get("settings") or {}
        accounts = pim_list_mail_accounts(token)
        wanted = cfg["email"].lower()
        for existing in accounts:
            if existing.get("provider") == cfg["provider"] and (existing.get("email_address") or "").lower() == wanted:
                return emit({
                    "ok": True,
                    "created": False,
                    "already_exists": True,
                    "error": "",
                    "message": "\u8be5\u90ae\u7bb1\u5df2\u5728\u7cfb\u7edf\u8d26\u6237\u4e2d\uff0c\u672a\u8986\u76d6\u3002\u5982\u9700\u66f4\u6362\u6388\u6743\u7801\uff0c\u8bf7\u5230\u7cfb\u7edf\u8bbe\u7f6e \u2192 \u8d26\u6237\u4fee\u6539\u3002",
                    "accounts": accounts,
                })
        settings = {
            "user": cfg["user"],
            "email_address": cfg["email"],
            "password": cfg["password"],
            "server": cfg["incoming_server"],
            "smtp_server": cfg["smtp_server"],
            "smtp_user": cfg["smtp_user"],
            "smtp_password": cfg["password"],
            "auth_type": "password",
            "display_name": cfg["description"],
        }
        if cfg["your_name"]:
            settings["email_display_name"] = cfg["your_name"]
        for name in ("port", "smtp_port", "use_ssl", "smtp_use_ssl"):
            entry = schema.get(name) or {}
            value = entry.get("value") if isinstance(entry, dict) else None
            if value is None or value == "":
                raise AgentError("missing_default_" + name)
            settings[name] = value
        if cfg.get("incoming_ssl"):
            settings["use_ssl"] = _coerce_ssl_mode(
                settings.get("use_ssl"),
                cfg["incoming_ssl"],
                choices=_schema_choices(schema, "use_ssl"),
            )
        if cfg.get("incoming_port"):
            settings["port"] = _coerce_port(settings.get("port"), cfg["incoming_port"])
        if cfg.get("smtp_ssl"):
            settings["smtp_use_ssl"] = _coerce_ssl_mode(
                settings.get("smtp_use_ssl"),
                cfg["smtp_ssl"],
                choices=_schema_choices(schema, "smtp_use_ssl"),
            )
        if cfg.get("smtp_port"):
            settings["smtp_port"] = _coerce_port(settings.get("smtp_port"), cfg["smtp_port"])
        if cfg["provider"] == "imapemail" and cfg.get("append_to_sent_folder") is False:
            settings["append_to_sent_folder"] = False
        payload = {
            "provider": cfg["provider"],
            "name": cfg["description"],
            "settings": settings,
        }
        code, body = pim_call(token, "POST", "/accounts", payload)
        created, text = pim_load_json(body)
        if (
            code < 200
            or code >= 300
            or not isinstance(created, dict)
            or created.get("exception")
            or created.get("exc_type")
        ):
            raise AgentError(format_pim_error(created, text, secret))
        accounts = pim_list_mail_accounts(token)
        return emit({
            "ok": True,
            "created": True,
            "already_exists": False,
            "error": "",
            "message": "\u5df2\u6dfb\u52a0\u5230\u7cfb\u7edf\u90ae\u7bb1\uff0c\u8bf7\u6253\u5f00 BlackBerry Hub \u6536\u53d1\u90ae\u4ef6\u3002",
            "accounts": accounts,
        })
    except Exception as exc:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
            client = None
        err_msg = str(exc)
        if not isinstance(exc, AgentError) and "timed out" in err_msg.lower():
            err_msg = "\u8fde\u63a5\u7cfb\u7edf\u90ae\u7bb1\u670d\u52a1\u6216\u90ae\u4ef6\u670d\u52a1\u5668\u8d85\u65f6\uff0c\u8bf7\u68c0\u67e5\u7f51\u7edc\u540e\u91cd\u8bd5"
        result = {
            "ok": False,
            "created": False,
            "already_exists": False,
            "error": email_redact(err_msg, secret),
        }
        if session_opened:
            latest = email_list_safe()
            if isinstance(latest, list):
                result["accounts"] = latest
        return emit(result)
    finally:
        for p in (EMAIL_REQ_PRIVATE, EMAIL_REQ_SHARED):
            if os.path.isfile(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def _array_u32_type():
    return "I" if array.array("I").itemsize == 4 else "L"


def sfnt_checksum(data):
    code = _array_u32_type()
    need_swap = (sys.byteorder == "little")
    total = 0
    length = len(data)
    pos = 0
    chunk_size = 262144
    while pos < length:
        chunk = data[pos:pos + chunk_size]
        pos += chunk_size
        rem = len(chunk) & 3
        if rem:
            chunk = chunk + (b"\x00" * (4 - rem))
        arr = array.array(code)
        if hasattr(arr, "frombytes"):
            arr.frombytes(chunk)
        else:
            arr.fromstring(chunk)
        if need_swap:
            arr.byteswap()
        total = (total + sum(arr)) & 0xFFFFFFFF
    return total


def parse_ttf_header(header_bytes, total_size):
    if len(header_bytes) < 12:
        raise AgentError("\u4e0d\u662f\u6709\u6548\u7684 TrueType (.ttf) \u5b57\u4f53\u6587\u4ef6")
    sfnt = header_bytes[:4]
    if sfnt == b"ttcf":
        raise AgentError("\u6682\u4e0d\u652f\u6301\u5b57\u4f53\u5408\u96c6 (.ttc)\uff0c\u8bf7\u5148\u63d0\u53d6\u4e3a\u5355\u4e2a .ttf \u6587\u4ef6")
    if sfnt == b"OTTO":
        raise AgentError("\u6682\u4e0d\u652f\u6301 CFF \u683c\u5f0f (.otf)\uff0c\u8bf7\u9009\u62e9 TrueType (.ttf) \u5b57\u4f53")
    if sfnt not in (b"\x00\x01\x00\x00", b"true"):
        raise AgentError("\u4e0d\u662f\u6709\u6548\u7684 TrueType (.ttf) \u5b57\u4f53\u6587\u4ef6")
    num_tables = struct.unpack(">H", header_bytes[4:6])[0]
    if num_tables < 10 or num_tables > 256:
        raise AgentError("\u5b57\u4f53\u8868\u76ee\u5f55\u5f02\u5e38\uff0c\u6587\u4ef6\u53ef\u80fd\u5df2\u635f\u574f")
    dir_end = 12 + num_tables * 16
    if len(header_bytes) < dir_end:
        raise AgentError("\u5b57\u4f53\u6587\u4ef6\u4e0d\u5b8c\u6574\uff0c\u65e0\u6cd5\u89e3\u6790\u8868\u76ee\u5f55")
    tables = {}
    for idx in range(num_tables):
        rec_off = 12 + idx * 16
        tag_bytes, csum, offset, length = struct.unpack(">4sIII", header_bytes[rec_off:rec_off + 16])
        try:
            tag = tag_bytes.decode("ascii")
        except UnicodeDecodeError:
            raise AgentError("\u5b57\u4f53\u8868\u6807\u7b7e\u975e\u6cd5")
        if offset < dir_end or offset + length > total_size:
            raise AgentError("\u5b57\u4f53\u6570\u636e\u8868\u8d8a\u754c\uff0c\u6587\u4ef6\u53ef\u80fd\u5df2\u635f\u574f")
        tables[tag] = (csum, offset, length)
    missing = [req for req in FONT_REQUIRED_TABLES if req not in tables]
    if missing:
        raise AgentError("\u5b57\u4f53\u7f3a\u5c11\u5fc5\u8981\u6570\u636e\u8868 (%s)\uff0c\u65e0\u6cd5\u4f5c\u4e3a\u7cfb\u7edf\u5b57\u4f53" % ", ".join(missing))
    return sfnt, tables


def validate_head_table(head_bytes):
    if len(head_bytes) < 54:
        raise AgentError("\u5b57\u4f53 head \u8868\u957f\u5ea6\u5f02\u5e38")
    magic, _flags, upem = struct.unpack(">IHH", head_bytes[12:20])
    if magic != 0x5F0F3CF5 or upem < 16 or upem > 16384:
        raise AgentError("\u5b57\u4f53 head \u8868\u6821\u9a8c\u5931\u8d25\uff0c\u6587\u4ef6\u53ef\u80fd\u5df2\u635f\u574f")
    return upem


def extract_ttf_family(name_bytes):
    if len(name_bytes) < 6:
        return ""
    _fmt, count, str_off = struct.unpack(">HHH", name_bytes[:6])
    if 6 + count * 12 > len(name_bytes) or str_off > len(name_bytes):
        return ""
    best = None
    best_rank = 99
    for idx in range(count):
        off = 6 + idx * 12
        plat, enc, lang, nid, slen, soff = struct.unpack(">HHHHHH", name_bytes[off:off + 12])
        if nid not in (1, 4):
            continue
        start = str_off + soff
        end = start + slen
        if end > len(name_bytes) or slen <= 0:
            continue
        raw = name_bytes[start:end]
        text = ""
        rank = 99
        if plat == 3 and enc in (1, 10):
            try:
                text = raw.decode("utf-16-be", "ignore")
            except Exception:
                continue
            if lang == 0x0804 and nid == 1:
                rank = 1
            elif lang == 0x0409 and nid == 1:
                rank = 2
            elif lang == 0x0804 and nid == 4:
                rank = 3
            elif lang == 0x0409 and nid == 4:
                rank = 4
            elif nid == 1:
                rank = 5
            else:
                rank = 6
        elif plat == 1 and enc == 0:
            text = raw.decode("latin-1", "ignore")
            rank = 7 if nid == 1 else 8
        else:
            continue
        text = text.replace("\x00", "").strip()
        if text and rank < best_rank:
            best = text
            best_rank = rank
    return (best or "")[:64]


def build_aligned_name_table(role):
    if role == "bold":
        subfamily = "Bold"
        unique_id = "Monotype Hei GB18030 Bold 20091015"
        full_name = "Monotype Hei GB18030 Bold"
        ps_name = "MHeiBoldGB18030"
    else:
        subfamily = "Medium"
        unique_id = "Monotype Hei GB18030 Medium 20091015"
        full_name = "Monotype Hei GB18030 Medium"
        ps_name = "MHeiMediumGB18030"
    entries = (
        (1, "Monotype Hei GB18030"),
        (2, subfamily),
        (3, unique_id),
        (4, full_name),
        (5, "Version 3.20"),
        (6, ps_name),
    )
    records = []
    storage = bytearray()
    for nid, text in entries:
        raw = text.encode("ascii")
        records.append((1, 0, 0, nid, len(raw), len(storage)))
        storage.extend(raw)
    for nid, text in entries:
        raw = text.encode("utf-16-be")
        records.append((3, 1, 0x0409, nid, len(raw), len(storage)))
        storage.extend(raw)
    records.sort()
    str_offset = 6 + len(records) * 12
    out = bytearray(struct.pack(">HHH", 0, len(records), str_offset))
    for rec in records:
        out.extend(struct.pack(">HHHHHH", *rec))
    out.extend(storage)
    return bytes(out)


def probe_ttf_file(path):
    try:
        st = os.stat(path)
    except OSError:
        raise AgentError("\u65e0\u6cd5\u8bfb\u53d6\u5b57\u4f53\u6587\u4ef6")
    size = int(st.st_size)
    if size < FONT_MIN_BYTES:
        raise AgentError("\u5b57\u4f53\u6587\u4ef6\u8fc7\u5c0f\uff0c\u4e0d\u662f\u6709\u6548\u7684 .ttf \u5b57\u4f53")
    if size > FONT_MAX_BYTES:
        raise AgentError("\u5b57\u4f53\u6587\u4ef6\u8d85\u8fc7 64 MB \u4e0a\u9650")
    fp = open(path, "rb")
    try:
        prefix = fp.read(4108)
        sfnt, tables = parse_ttf_header(prefix, size)
        _cs, head_off, head_len = tables["head"]
        fp.seek(head_off)
        upem = validate_head_table(fp.read(min(head_len, 64)))
        _cs, name_off, name_len = tables["name"]
        family = ""
        if name_len <= 1048576:
            fp.seek(name_off)
            family = extract_ttf_family(fp.read(name_len))
    finally:
        fp.close()
    if not family:
        base = os.path.basename(path)
        family = base[:-4] if base.lower().endswith(".ttf") else base
    return {
        "path": path,
        "size": size,
        "units_per_em": upem,
        "family": family,
        "num_tables": len(tables),
        "sfnt": "true" if sfnt == b"true" else "ttf",
    }


def align_ttf_bytes(raw_bytes, role="regular"):
    size = len(raw_bytes)
    if size < FONT_MIN_BYTES:
        raise AgentError("\u5b57\u4f53\u6587\u4ef6\u8fc7\u5c0f\uff0c\u4e0d\u662f\u6709\u6548\u7684 .ttf \u5b57\u4f53")
    if size > FONT_MAX_BYTES:
        raise AgentError("\u5b57\u4f53\u6587\u4ef6\u8d85\u8fc7 64 MB \u4e0a\u9650")
    sfnt, tables = parse_ttf_header(raw_bytes[:4108], size)
    _cs, head_off, head_len = tables["head"]
    head_bytes = raw_bytes[head_off:head_off + head_len]
    upem = validate_head_table(head_bytes)
    _cs, name_off, name_len = tables["name"]
    orig_family = extract_ttf_family(raw_bytes[name_off:name_off + name_len])
    aligned_name = build_aligned_name_table(role)
    head_zero = head_bytes[:8] + b"\x00\x00\x00\x00" + head_bytes[12:]
    out_tags = sorted(tag for tag in tables.keys() if tag != "DSIG")
    n = len(out_tags)
    entry_selector = 0
    max_pow2 = 1
    while max_pow2 * 2 <= n:
        max_pow2 *= 2
        entry_selector += 1
    search_range = max_pow2 * 16
    range_shift = n * 16 - search_range
    offset_table = struct.pack(">4sHHHH", sfnt, n, search_range, entry_selector, range_shift)
    cur_offset = 12 + n * 16
    dir_entries = []
    chunks = []
    head_chunk_idx = -1
    sum_tables = 0
    for tag in out_tags:
        if tag == "name":
            tdata = aligned_name
        elif tag == "head":
            tdata = head_zero
            head_chunk_idx = len(chunks)
        else:
            _cs, off, length = tables[tag]
            tdata = raw_bytes[off:off + length]
        tlen = len(tdata)
        tcsum = sfnt_checksum(tdata)
        sum_tables = (sum_tables + tcsum) & 0xFFFFFFFF
        pad_len = (4 - (tlen & 3)) & 3
        dir_entries.append(struct.pack(">4sIII", tag.encode("ascii"), tcsum, cur_offset, tlen))
        chunks.append(tdata if not pad_len else (tdata + (b"\x00" * pad_len)))
        cur_offset += tlen + pad_len
    header_and_dir = offset_table + b"".join(dir_entries)
    full_csum = (sfnt_checksum(header_and_dir) + sum_tables) & 0xFFFFFFFF
    adj = (0xB1B0AFBA - full_csum) & 0xFFFFFFFF
    hchunk = chunks[head_chunk_idx]
    chunks[head_chunk_idx] = hchunk[:8] + struct.pack(">I", adj) + hchunk[12:]
    out_bytes = header_and_dir + b"".join(chunks)
    info = {
        "family": orig_family,
        "units_per_em": upem,
        "size": len(out_bytes),
        "role": role,
    }
    return out_bytes, info


def format_size_mb(num_bytes):
    if num_bytes >= 1024 * 1024:
        return "%.1f MB" % (float(num_bytes) / (1024.0 * 1024.0))
    return "%d KB" % max(1, int(num_bytes // 1024))


def validate_user_font_path(path):
    raw_path = str(path or "").strip()
    if not raw_path or "\x00" in raw_path:
        raise AgentError("\u8bf7\u5148\u9009\u62e9 TrueType (.ttf) \u5b57\u4f53\u6587\u4ef6")
    if raw_path.startswith("file://"):
        raw_path = urllib.parse.unquote(raw_path[7:])
    if not raw_path.startswith("/"):
        raise AgentError("\u5b57\u4f53\u8def\u5f84\u65e0\u6548")
    real = os.path.realpath(raw_path)
    allowed_roots = (
        "/accounts/1000/shared/",
        "/accounts/1000/removable/",
        FONT_STORE + "/",
    )
    if not any(real.startswith(root) for root in allowed_roots):
        raise AgentError("\u4ec5\u5141\u8bb8\u4ece\u624b\u673a\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u9009\u62e9 .ttf \u5b57\u4f53")
    if not os.path.isfile(real):
        raise AgentError("\u627e\u4e0d\u5230\u6240\u9009\u5b57\u4f53\u6587\u4ef6")
    return real


def ensure_font_store():
    if not os.path.isdir(FONT_STORE):
        os.mkdir(FONT_STORE, 0o755)
    os.chmod(FONT_STORE, 0o755)
    try:
        os.chown(FONT_STORE, 0, 0)
    except (OSError, AttributeError):
        pass


def write_public_file(path, data, mode):
    temporary = path + ".tmp"
    if os.path.lexists(temporary):
        os.unlink(temporary)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        view = data
        while view:
            written = os.write(descriptor, view)
            view = view[written:]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.chmod(temporary, mode)
    try:
        os.chown(temporary, 0, 0)
    except (OSError, AttributeError):
        pass
    os.rename(temporary, path)


def read_font_state():
    if not os.path.isfile(FONT_STATE_FILE):
        return {}
    try:
        raw = read_file(FONT_STATE_FILE, 65536)
        parsed = json.loads(raw.decode("utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def strip_font_boot_block(text):
    out_lines = []
    skip = False
    for line in text.splitlines():
        if line.strip() == FONT_BOOT_START:
            skip = True
            continue
        if line.strip() == FONT_BOOT_END:
            skip = False
            continue
        if not skip:
            out_lines.append(line)
    while out_lines and not out_lines[-1].strip():
        out_lines.pop()
    return ("\n".join(out_lines) + "\n") if out_lines else ""


def build_font_boot_script():
    return (
        "#!/bin/sh\n"
        "export PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:/base/usr/bin\n"
        "export LD_LIBRARY_PATH=/base/usr/lib:/base/lib:/base/lib/dll:/proc/boot\n"
        "REG=\"" + FONT_REGULAR_FILE + "\"\n"
        "BOLD=\"" + FONT_BOLD_FILE + "\"\n"
        "TGT_M=\"" + FONT_TARGET_MHEIM + "\"\n"
        "TGT_B=\"" + FONT_TARGET_MHEIB + "\"\n"
        "MARKER=\"" + CASCADES_ZYGOTE + "\"\n"
        "zygote_pids() {\n"
        "    pidin -F \"%a %A\" 2>/dev/null | while read pid args; do\n"
        "        case \"$args\" in\n"
        "            \"$MARKER\") echo \"$pid\" ;;\n"
        "        esac\n"
        "    done\n"
        "}\n"
        "list_has() {\n"
        "    for item in $2; do\n"
        "        if [ \"$item\" = \"$1\" ]; then\n"
        "            return 0\n"
        "        fi\n"
        "    done\n"
        "    return 1\n"
        "}\n"
        "if [ -f \"$REG\" ]; then\n"
        "    ln -sPf \"$REG\" \"$TGT_M\" >/dev/null 2>&1 || exit 0\n"
        "    if [ -f \"$BOLD\" ]; then\n"
        "        ln -sPf \"$BOLD\" \"$TGT_B\" >/dev/null 2>&1 || exit 0\n"
        "    else\n"
        "        ln -sPf \"$REG\" \"$TGT_B\" >/dev/null 2>&1 || exit 0\n"
        "    fi\n"
        "    OLD=$(zygote_pids)\n"
        "    if [ -n \"$OLD\" ]; then\n"
        "        for pid in $OLD; do\n"
        "            kill \"$pid\" >/dev/null 2>&1\n"
        "        done\n"
        "        i=0\n"
        "        while [ \"$i\" -lt 20 ]; do\n"
        "            NEW=$(zygote_pids)\n"
        "            if [ -n \"$NEW\" ]; then\n"
        "                old_left=0\n"
        "                for pid in $OLD; do\n"
        "                    list_has \"$pid\" \"$NEW\" && old_left=1\n"
        "                done\n"
        "                if [ \"$old_left\" = 0 ]; then\n"
        "                    exit 0\n"
        "                fi\n"
        "            fi\n"
        "            i=$((i + 1))\n"
        "            sleep 1\n"
        "        done\n"
        "    fi\n"
        "fi\n"
        "exit 0\n"
    ).encode("ascii")


def strip_legacy_boot_hooks(text):
    """Strip legacy OctoBBTools/weather/map/voice/font hooks from /var/rootdata/install.sh.

    Those hooks previously invoked /base/bin/__root at the end of install.sh BEFORE
    btool had trusted __root, causing QNX procnto to cache OB_UNTRUSTED (0x800000)
    on __root's OBJECT_MEM_FD and breaking old/new VoLTE and Call Recorder with EPERM.
    """
    out_lines = []
    skip_end = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r")
        stripped = line.strip()
        if skip_end is not None:
            if stripped == skip_end:
                skip_end = None
            continue
        if stripped == "# bb10-map-boot-start":
            skip_end = "# bb10-map-boot-end"
            continue
        if stripped == "# bb10-voice-boot-start":
            skip_end = "# bb10-voice-boot-end"
            continue
        if stripped == FONT_BOOT_START:
            skip_end = FONT_BOOT_END
            continue
        if stripped == "# octobbtools-boot-start":
            skip_end = "# octobbtools-boot-end"
            continue
        if stripped.startswith("# bb10-weather-boot"):
            skip_end = "ENDHOOK"
            continue
        if stripped.startswith("# octoinstaller-boot"):
            skip_end = "ENDHOOK"
            continue
        out_lines.append(line)
    while out_lines and not out_lines[-1].strip():
        out_lines.pop()
    return ("\n".join(out_lines) + "\n") if out_lines else ""


def _is_valid_autoroot_install_sh(text):
    if not text or not text.strip():
        return False
    return (
        ("ANDROID_PLAYER" in text)
        or ("start-android-core.sh" in text)
        or ("/var/android/" in text)
    )


def build_font_addon_script():
    return (
        "#!/bin/sh\n"
        "PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin\n"
        "export PATH\n"
        "umask 022\n"
        "SCRIPT=\"" + FONT_BOOT_SCRIPT + "\"\n"
        "REG=\"" + FONT_REGULAR_FILE + "\"\n"
        "[ -f \"$SCRIPT\" ] && [ -f \"$REG\" ] || exit 0\n"
        "attempt=0\n"
        "while [ \"$attempt\" -lt 45 ]; do\n"
        "    if /proc/boot/pathtrust \"!$SCRIPT\" >/dev/null 2>&1; then\n"
        "        break\n"
        "    fi\n"
        "    attempt=$((attempt + 1))\n"
        "    sleep 2\n"
        "done\n"
        "/proc/boot/pathtrust \"!$SCRIPT\" || exit 1\n"
        "exec /bin/sh \"$SCRIPT\" </dev/null >/dev/null 2>&1\n"
    ).encode("ascii")


def _ensure_font_addon_script():
    addons_root = os.path.dirname(FONT_ADDON_DIR)
    for path in (addons_root, FONT_ADDON_DIR, FONT_ADDON_INIT_DIR):
        if path and not os.path.isdir(path):
            os.mkdir(path, 0o755)
        if path:
            try:
                os.chmod(path, 0o755)
            except OSError:
                pass
    write_public_file(FONT_ADDON_SCRIPT, build_font_addon_script(), 0o755)
    if os.path.exists("/proc/boot/pathtrust"):
        if subprocess.call(["/proc/boot/pathtrust", "!" + FONT_ADDON_SCRIPT], env=STD_ENV) != 0:
            raise AgentError("font_pathtrust_failed")


def _remove_font_addon_script():
    if os.path.lexists(FONT_ADDON_SCRIPT):
        try:
            os.unlink(FONT_ADDON_SCRIPT)
        except OSError:
            pass
    for path in (FONT_ADDON_INIT_DIR, FONT_ADDON_DIR):
        try:
            os.rmdir(path)
        except OSError:
            pass


def _write_rootdata_install_sh(content_bytes, target=None):
    if target is None:
        target = ROOTDATA_INSTALL_SH
    st = os.stat(target)
    mode = st.st_mode & 0o7777
    temporary = target + ".octo.tmp"
    if os.path.lexists(temporary):
        os.unlink(temporary)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        view = content_bytes
        while view:
            written = os.write(fd, view)
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(temporary, mode)
    try:
        os.chown(temporary, st.st_uid, st.st_gid)
    except (OSError, AttributeError):
        pass
    getattr(os, "replace", os.rename)(temporary, target)
    if os.path.exists("/proc/boot/pathtrust"):
        subprocess.call(["/proc/boot/pathtrust", "!" + target], env=STD_ENV)


def heal_rootdata_install_sh(target=None):
    """Remove any legacy boot hooks from /var/rootdata/install.sh that poison /bin/__root."""
    hook_path = target if target is not None else ROOTDATA_INSTALL_SH
    if not os.path.isfile(hook_path):
        return False
    raw_bytes = read_file(hook_path, 200000)
    raw = raw_bytes.decode("utf-8", "replace")
    # Migrate any existing font boot hook to /var/addons/bb10-font/init/start.sh before stripping
    if (
        FONT_BOOT_START in raw
        and os.path.isfile(FONT_BOOT_SCRIPT)
        and os.path.isfile(FONT_REGULAR_FILE)
        and not os.path.isfile(FONT_ADDON_SCRIPT)
    ):
        try:
            _ensure_font_addon_script()
        except Exception:
            pass
    cleaned = strip_legacy_boot_hooks(raw)
    if cleaned.encode("utf-8") == raw_bytes:
        return False
    if not _is_valid_autoroot_install_sh(cleaned):
        return False
    _write_rootdata_install_sh(cleaned.encode("utf-8"), target=hook_path)
    invalidate_caches()
    return True


def check_bin_root_poisoned():
    """Safely check if /bin/__root is currently returning EPERM after AutoRoot finished.

    CRITICAL: Never invoke /bin/__root unless /tmp/root.done already exists,
    otherwise probing it early would itself poison procnto's OBJECT_MEM_FD cache.
    """
    if not os.path.isfile(ROOT_DONE_FLAG):
        return False
    candidate = ""
    for path in ("/bin/__root", "/base/bin/__root"):
        if os.path.isfile(path) and os.access(path, os.X_OK):
            candidate = path
            break
    if not candidate:
        return False
    try:
        proc = subprocess.Popen(
            [candidate],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=STD_ENV,
        )
        proc.communicate(b"exit\n")
        return proc.returncode != 0
    except OSError:
        return True


def register_font_boot_hook():
    ensure_font_store()
    write_public_file(FONT_BOOT_SCRIPT, build_font_boot_script(), 0o755)
    if os.path.exists("/proc/boot/pathtrust"):
        if subprocess.call(["/proc/boot/pathtrust", "!" + FONT_BOOT_SCRIPT], env=STD_ENV) != 0:
            raise AgentError("font_pathtrust_failed")
    _ensure_font_addon_script()
    # Clean any legacy /var/rootdata/install.sh font hook so __root is never invoked early
    try:
        heal_rootdata_install_sh()
    except Exception:
        pass
    invalidate_caches()
    return True


def remove_font_boot_hook():
    _remove_font_addon_script()
    if os.path.isfile(ROOTDATA_INSTALL_SH):
        raw = read_file(ROOTDATA_INSTALL_SH, 200000).decode("utf-8", "replace")
        if FONT_BOOT_START in raw or FONT_BOOT_END in raw:
            cleaned = strip_font_boot_block(raw)
            if _is_valid_autoroot_install_sh(cleaned):
                _write_rootdata_install_sh(cleaned.encode("utf-8"))
    if os.path.lexists(FONT_BOOT_SCRIPT):
        try:
            os.unlink(FONT_BOOT_SCRIPT)
        except OSError:
            pass
    invalidate_caches()


def font_boot_hook_active():
    return os.path.isfile(FONT_ADDON_SCRIPT) and os.path.isfile(FONT_BOOT_SCRIPT)


def font_live_summary():
    state = read_font_state()
    m_is_link = os.path.islink(FONT_TARGET_MHEIM)
    b_is_link = os.path.islink(FONT_TARGET_MHEIB)
    m_target = os.readlink(FONT_TARGET_MHEIM) if m_is_link else ""
    b_target = os.readlink(FONT_TARGET_MHEIB) if b_is_link else ""
    reg_active = bool(m_is_link and m_target == FONT_REGULAR_FILE and os.path.isfile(FONT_REGULAR_FILE))
    bold_active = bool(b_is_link and b_target in (FONT_BOLD_FILE, FONT_REGULAR_FILE) and os.path.isfile(b_target))
    separate_bold = bool(bold_active and b_target == FONT_BOLD_FILE)
    reg_size = os.path.getsize(FONT_REGULAR_FILE) if os.path.isfile(FONT_REGULAR_FILE) else 0
    bold_size = os.path.getsize(FONT_BOLD_FILE) if os.path.isfile(FONT_BOLD_FILE) else 0
    addon_exists = os.path.isfile(FONT_ADDON_SCRIPT)
    legacy_hook_has_font = FONT_BOOT_START.encode("ascii") in read_boot_hook()
    script_exists = os.path.isfile(FONT_BOOT_SCRIPT)
    has_hook = bool(addon_exists and script_exists)
    can_restore = bool(
        reg_active
        or bold_active
        or m_is_link
        or b_is_link
        or os.path.islink(FONT_USR_MHEIM)
        or os.path.islink(FONT_USR_MHEIB)
        or addon_exists
        or legacy_hook_has_font
        or script_exists
        or os.path.isfile(FONT_REGULAR_FILE)
        or os.path.isfile(FONT_BOLD_FILE)
        or os.path.isfile(FONT_STATE_FILE)
    )
    return {
        "active": bool(reg_active),
        "partial": bool(reg_active and not bold_active),
        "can_restore": can_restore,
        "regular_active": reg_active,
        "bold_active": bold_active,
        "separate_bold": separate_bold,
        "boot_enabled": bool(reg_active and has_hook),
        "regular_name": str(state.get("regular_name") or "") if reg_active else "",
        "regular_source": str(state.get("regular_source") or "") if reg_active else "",
        "regular_size": int(reg_size) if reg_active else 0,
        "bold_name": str(state.get("bold_name") or "") if separate_bold else "",
        "bold_source": str(state.get("bold_source") or "") if separate_bold else "",
        "bold_size": int(bold_size) if separate_bold else 0,
        "applied_at": int(state.get("applied_at") or 0) if reg_active else 0,
    }


def scan_font_candidates(scan_dirs=None, limit=40):
    roots = scan_dirs if scan_dirs is not None else FONT_SCAN_DIRS
    found = []
    seen = set()
    for base_dir, max_depth in roots:
        if not os.path.isdir(base_dir):
            continue
        loc = os.path.basename(base_dir.rstrip("/")) or "shared"
        stack = [(base_dir, 0)]
        while stack and len(found) < limit:
            current, depth = stack.pop(0)
            try:
                entries = sorted(os.listdir(current))
            except OSError:
                continue
            for entry in entries:
                if entry.startswith("."):
                    continue
                full = current + "/" + entry
                if os.path.islink(full):
                    continue
                if os.path.isdir(full):
                    if depth + 1 < max_depth:
                        stack.append((full, depth + 1))
                    continue
                if not entry.lower().endswith(".ttf"):
                    continue
                real = os.path.realpath(full)
                if real in seen:
                    continue
                seen.add(real)
                try:
                    info = probe_ttf_file(real)
                except AgentError:
                    continue
                label = "%s (%s \u00b7 %s)" % (info["family"], entry, format_size_mb(info["size"]))
                found.append({
                    "path": real,
                    "filename": entry,
                    "location": loc,
                    "family": info["family"],
                    "size": info["size"],
                    "label": label,
                })
                if len(found) >= limit:
                    break
    return found


def apply_font_symlinks(has_bold):
    for stale in (FONT_USR_MHEIM, FONT_USR_MHEIB):
        if os.path.islink(stale):
            subprocess.call(["rm", stale], env=STD_ENV)
    bold_src = FONT_BOLD_FILE if has_bold else FONT_REGULAR_FILE
    if subprocess.call(["ln", "-sPf", FONT_REGULAR_FILE, FONT_TARGET_MHEIM], env=STD_ENV) != 0:
        raise AgentError("font_link_regular_failed")
    if subprocess.call(["ln", "-sPf", bold_src, FONT_TARGET_MHEIB], env=STD_ENV) != 0:
        raise AgentError("font_link_bold_failed")
    if not os.path.islink(FONT_TARGET_MHEIM) or not os.path.islink(FONT_TARGET_MHEIB):
        raise AgentError("font_link_verify_failed")
    if not os.path.exists(FONT_TARGET_MHEIM) or not os.path.exists(FONT_TARGET_MHEIB):
        raise AgentError("font_link_dangling")


def remove_font_symlinks():
    for target in (FONT_TARGET_MHEIM, FONT_TARGET_MHEIB, FONT_USR_MHEIM, FONT_USR_MHEIB):
        if os.path.islink(target):
            rc = subprocess.call(["rm", target], env=STD_ENV)
            if rc != 0 and os.path.islink(target):
                os.unlink(target)
    if os.path.islink(FONT_TARGET_MHEIM) or os.path.islink(FONT_TARGET_MHEIB):
        raise AgentError("font_unlink_failed")


def clear_bbchromium_font_cache():
    cleared = 0
    appdata_root = "/accounts/1000/appdata"
    if not os.path.isdir(appdata_root):
        return 0
    try:
        entries = os.listdir(appdata_root)
    except OSError:
        return 0
    for entry in entries:
        if entry.startswith("com.octoooo.bb10browser."):
            fonts_dir = appdata_root + "/" + entry + "/data/fonts"
            if os.path.isdir(fonts_dir):
                _cleanup_tree(fonts_dir)
                cleared += 1
    return cleared


CASCADES_ZYGOTE = "/bin/cascades /dev/cascades"
ZYGOTE_WAIT_SECONDS = 20


def parse_cascades_zygote_pids(pidin_text):
    pids = []
    seen = set()
    for line in pidin_text.splitlines():
        text = line.strip()
        if not text:
            continue
        parts = text.split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        args = parts[1].strip()
        if args != CASCADES_ZYGOTE:
            continue
        pid = int(parts[0])
        if pid in seen:
            continue
        seen.add(pid)
        pids.append(pid)
    return pids


def read_pidin_args():
    try:
        proc = subprocess.Popen(
            ["pidin", "-F", "%a %A"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=STD_ENV,
        )
        out, _err = proc.communicate()
    except OSError:
        return ""
    return out.decode("utf-8", "replace")


def reload_cascades_zygote(read_text=None, kill_pid=None, pause=None, timeout=ZYGOTE_WAIT_SECONDS):
    """Ask the launcher to replace the Cascades zygote, then wait until it has.

    Returns absent (none running), unchanged (the old pid is still there),
    respawned (a new pid is up), or missing (the old pid is gone and no
    replacement appeared).
    """
    if read_text is None:
        read_text = read_pidin_args
    if kill_pid is None:
        def kill_pid(pid):
            os.kill(pid, 15)
    if pause is None:
        pause = time.sleep
    before = parse_cascades_zygote_pids(read_text())
    if not before:
        return "absent"
    before_set = set(before)
    for pid in before:
        try:
            kill_pid(pid)
        except OSError:
            pass
    waited = 0
    while True:
        now = set(parse_cascades_zygote_pids(read_text()))
        if now and not (now & before_set):
            return "respawned"
        if waited >= timeout:
            if now & before_set:
                return "unchanged"
            return "missing"
        pause(1)
        waited += 1


def restart_font_target_apps():
    state = reload_cascades_zygote()
    if state != "respawned":
        return state, 0
    try:
        proc = subprocess.Popen(
            ["pidin", "ar"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=STD_ENV,
        )
        out, _err = proc.communicate()
    except OSError:
        return state, 0
    targets = (
        "libsettings",
        "sys.pim.messages",
        "sys.pim.calendar",
        "sys.pim.contacts",
        "sys.pim.remember",
        "app/native/browser",
        "com.octoooo.bb10browser",
        "content_shell",
        "sys.weather",
    )
    deny = (
        "navigator",
        "launcher",
        "octobbtools",
        "com.tcs.maps",
        "pidin",
    )
    my_pid = os.getpid()
    killed_pids = set()
    for line in out.decode("utf-8", "replace").splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        pid = int(parts[0])
        if pid == my_pid or pid in killed_pids:
            continue
        low = parts[1].lower()
        if CASCADES_ZYGOTE in low or any(d in low for d in deny):
            continue
        if any(t in low for t in targets):
            try:
                os.kill(pid, 15)
                killed_pids.add(pid)
            except OSError:
                pass
    return state, len(killed_pids)


def font_status_action():
    try:
        summary = font_live_summary()
        candidates = scan_font_candidates()
        return emit({
            "ok": True,
            "error": "",
            "summary": summary,
            "candidates": candidates,
            "message": "",
        })
    except Exception as exc:
        return emit({
            "ok": False,
            "error": str(exc),
            "summary": font_live_summary(),
            "candidates": [],
            "message": "",
        })


def font_apply_action():
    try:
        if not os.path.isfile(FONT_REQ_PRIVATE):
            raise AgentError("missing_font_request")
        raw_req = read_file(FONT_REQ_PRIVATE, 65536)
        try:
            os.unlink(FONT_REQ_PRIVATE)
        except OSError:
            pass
        req = json.loads(raw_req.decode("utf-8"))
        reg_path = validate_user_font_path(req.get("regular_path"))
        raw_bold_path = str(req.get("bold_path") or "").strip()
        bold_path = validate_user_font_path(raw_bold_path) if raw_bold_path else ""
        if bold_path and bold_path == reg_path:
            bold_path = ""
        reg_raw = read_file(reg_path, FONT_MAX_BYTES)
        reg_aligned, reg_info = align_ttf_bytes(reg_raw, "regular")
        reg_raw = None
        reg_family = reg_info["family"] or os.path.basename(reg_path)
        bold_aligned = None
        bold_family = ""
        if bold_path:
            bold_raw = read_file(bold_path, FONT_MAX_BYTES)
            bold_aligned, bold_info = align_ttf_bytes(bold_raw, "bold")
            bold_raw = None
            bold_family = bold_info["family"] or os.path.basename(bold_path)
        ensure_font_store()
        write_public_file(FONT_REGULAR_FILE, reg_aligned, 0o644)
        reg_len = len(reg_aligned)
        reg_aligned = None
        bold_len = 0
        has_bold = bold_aligned is not None
        if has_bold:
            write_public_file(FONT_BOLD_FILE, bold_aligned, 0o644)
            bold_len = len(bold_aligned)
            bold_aligned = None
        apply_font_symlinks(has_bold)
        if not has_bold and os.path.lexists(FONT_BOLD_FILE):
            try:
                os.unlink(FONT_BOLD_FILE)
            except OSError:
                pass
        state_obj = {
            "regular_name": reg_family,
            "regular_source": reg_path,
            "regular_size": reg_len,
            "bold_name": bold_family,
            "bold_source": bold_path,
            "bold_size": bold_len,
            "separate_bold": has_bold,
            "applied_at": int(time.time()),
        }
        write_public_file(
            FONT_STATE_FILE,
            json.dumps(state_obj, ensure_ascii=True, sort_keys=True).encode("utf-8"),
            0o644,
        )
        boot_ok = register_font_boot_hook()
        clear_bbchromium_font_cache()
        invalidate_caches()
        summary = font_live_summary()
        if bold_family:
            msg = "\u5df2\u5e94\u7528\u5e38\u89c4\u5b57\u4f53\u300c%s\u300d\u4e0e\u7c97\u4f53\u300c%s\u300d\u3002\u70b9\u51fb\u4e0b\u65b9\u91cd\u542f\u5e94\u7528\u5373\u53ef\u7acb\u5373\u751f\u6548\u3002" % (reg_family, bold_family)
        else:
            msg = "\u5df2\u5e94\u7528\u5b57\u4f53\u300c%s\u300d\uff08\u5df2\u540c\u6b65\u8986\u76d6\u5e38\u89c4\u4e0e\u7c97\u4f53\uff09\u3002\u70b9\u51fb\u4e0b\u65b9\u91cd\u542f\u5e94\u7528\u5373\u53ef\u7acb\u5373\u751f\u6548\u3002" % reg_family
        if not boot_ok:
            msg += "\uff08\u672a\u68c0\u6d4b\u5230\u5f00\u673a\u811a\u672c\uff0c\u91cd\u542f\u624b\u673a\u540e\u9700\u91cd\u65b0\u5e94\u7528\uff09"
        return emit({
            "ok": True,
            "error": "",
            "summary": summary,
            "candidates": scan_font_candidates(),
            "message": msg,
        })
    except Exception as exc:
        return emit({
            "ok": False,
            "error": str(exc),
            "summary": font_live_summary(),
            "candidates": scan_font_candidates(),
            "message": "",
        })
    finally:
        if os.path.isfile(FONT_REQ_PRIVATE):
            try:
                os.unlink(FONT_REQ_PRIVATE)
            except OSError:
                pass


def font_restore_action():
    try:
        remove_font_symlinks()
        remove_font_boot_hook()
        for path in (FONT_REGULAR_FILE, FONT_BOLD_FILE, FONT_STATE_FILE):
            if os.path.lexists(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass
        clear_bbchromium_font_cache()
        invalidate_caches()
        summary = font_live_summary()
        return emit({
            "ok": True,
            "error": "",
            "summary": summary,
            "candidates": scan_font_candidates(),
            "message": "\u5df2\u8fd8\u539f\u539f\u5382\u9ed1\u4f53\u5e76\u6e05\u7406\u5f00\u673a\u6302\u8f7d\u4e0e\u6d4f\u89c8\u5668\u7f13\u5b58\u3002\u70b9\u51fb\u91cd\u542f\u5e94\u7528\u6216\u91cd\u65b0\u6253\u5f00\u5e94\u7528\u5373\u53ef\u6062\u590d\u3002",
        })
    except Exception as exc:
        return emit({
            "ok": False,
            "error": str(exc),
            "summary": font_live_summary(),
            "candidates": scan_font_candidates(),
            "message": "",
        })


def font_restart_apps_action():
    try:
        clear_bbchromium_font_cache()
        state, apps = restart_font_target_apps()
        summary = font_live_summary()
        if state == "missing":
            return emit({
                "ok": False,
                "error": "\u5b57\u4f53\u670d\u52a1\u6ca1\u6709\u88ab\u7cfb\u7edf\u91cd\u65b0\u62c9\u8d77\u3002\u8bf7\u91cd\u542f\u624b\u673a\uff0c\u4e0d\u8981\u7ee7\u7eed\u70b9\u8bbe\u7f6e\u6216\u5de5\u5177\u7bb1\u3002",
                "summary": summary,
                "zygote_restarted": state,
                "apps_restarted": 0,
                "message": "",
            })
        if state != "respawned":
            if state == "unchanged":
                error = "\u754c\u9762\u670d\u52a1\u4ecd\u5728\u8fd0\u884c\u3002\u8bf7\u7a0d\u540e\u518d\u70b9\u4e00\u6b21\u91cd\u542f\u5e94\u7528\u3002"
            else:
                error = "\u6ca1\u6709\u770b\u5230\u754c\u9762\u670d\u52a1\u3002\u5982\u679c\u8bbe\u7f6e\u6253\u4e0d\u5f00\uff0c\u8bf7\u91cd\u542f\u624b\u673a\uff0c\u4e0d\u8981\u5173\u6389\u5de5\u5177\u7bb1\u3002"
            return emit({
                "ok": False,
                "error": error,
                "summary": summary,
                "zygote_restarted": state,
                "apps_restarted": 0,
                "message": "",
            })
        message = "\u7cfb\u7edf\u5df2\u91cd\u65b0\u62c9\u8d77\u754c\u9762\u670d\u52a1\uff0c\u5e76\u91cd\u542f\u4e86 %d \u4e2a\u5e94\u7528\u3002\u73b0\u5728\u6253\u5f00\u8bbe\u7f6e\u3001Hub \u6216\u6d4f\u89c8\u5668\u5373\u53ef\u770b\u5230\u65b0\u5b57\u4f53\u3002" % apps
        return emit({
            "ok": True,
            "error": "",
            "summary": summary,
            "zygote_restarted": state,
            "apps_restarted": apps,
            "message": message,
        })
    except Exception as exc:
        return emit({
            "ok": False,
            "error": str(exc),
            "summary": font_live_summary(),
            "message": "",
        })


def bar_package_name_ok(name):
    if not name or ".." in name:
        return False
    return _BAR_NAME.match(name) is not None


def validate_user_bar_path(path):
    raw_path = str(path or "").strip()
    if (not raw_path or "\x00" in raw_path or "\n" in raw_path or "\r" in raw_path):
        raise AgentError("\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002")
    if raw_path.startswith("file://"):
        raw_path = urllib.parse.unquote(raw_path[7:])
    if not raw_path.startswith("/"):
        raise AgentError("\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002")
    real = os.path.realpath(raw_path)
    allowed = ("/accounts/1000/shared/", "/accounts/1000/removable/")
    if not any(real.startswith(root) for root in allowed):
        raise AgentError("\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002")
    if os.path.islink(real) or not os.path.isfile(real):
        raise AgentError("\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002")
    if not real.lower().endswith(".bar"):
        raise AgentError("\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002")
    return real


def bar_system_reason(package_name):
    if package_name.startswith("sys.") or package_name == "com.tcs.maps":
        return "\u8fd9\u662f\u7cfb\u7edf\u5e94\u7528\uff0c\u4e0d\u80fd\u8986\u76d6\u3002"
    folder = find_dir(package_name + ".")
    if not folder:
        return ""
    try:
        real = os.path.realpath(folder)
    except OSError:
        return "\u65e0\u6cd5\u786e\u8ba4\u5df2\u5b89\u88c5\u5e94\u7528\u662f\u4e0d\u662f\u7cfb\u7edf\u5e94\u7528\u3002"
    if real in ("/base", "/radio") or real.startswith("/base/") or real.startswith("/radio/"):
        return "\u8fd9\u662f\u7cfb\u7edf\u5e94\u7528\uff0c\u4e0d\u80fd\u8986\u76d6\u3002"
    try:
        dev = os.stat(real).st_dev
    except OSError:
        return "\u65e0\u6cd5\u786e\u8ba4\u5df2\u5b89\u88c5\u5e94\u7528\u662f\u4e0d\u662f\u7cfb\u7edf\u5e94\u7528\u3002"
    for root in ("/base", "/radio"):
        try:
            if os.stat(root).st_dev == dev:
                return "\u8fd9\u662f\u7cfb\u7edf\u5e94\u7528\uff0c\u4e0d\u80fd\u8986\u76d6\u3002"
        except OSError:
            continue
    return ""


def _bar_manifest_fields(raw):
    values = headers(raw)
    entry = ""
    for line in raw.decode("utf-8", "replace").splitlines():
        if line.startswith("Entry-Point-Name: "):
            entry = line.split(": ", 1)[1].strip()
            break
    return values, entry


def describe_bar_file(path, data=None):
    filename = path.rsplit("/", 1)[-1]
    if "\\" in filename:
        filename = filename.rsplit("\\", 1)[-1]
    record = {
        "path": path,
        "filename": filename,
        "size": 0,
        "name": filename,
        "package_name": "",
        "version": "",
        "installed_version": "",
        "status": "invalid",
        "reason": "\u4e0d\u662f\u6709\u6548\u7684 BAR\u3002",
    }
    try:
        size = os.path.getsize(path) if data is None else len(data)
    except OSError:
        return record
    record["size"] = size
    if size > BAR_MAX_BYTES:
        record["reason"] = "\u6587\u4ef6\u8d85\u8fc7 256 MB\u3002"
        return record
    try:
        archive = zipfile.ZipFile(path if data is None else io.BytesIO(data))
        try:
            manifests = [item for item in archive.infolist()
                         if item.filename == "META-INF/MANIFEST.MF"]
            if len(manifests) != 1 or manifests[0].file_size > 2 * 1024 * 1024:
                return record
            raw = archive.read(manifests[0])
        finally:
            archive.close()
    except (zipfile.BadZipfile, zipfile.LargeZipFile, RuntimeError, ValueError, EOFError, IOError, OSError):
        return record
    values, entry = _bar_manifest_fields(raw)
    package_name = values.get("Package-Name", "")
    version = values.get("Package-Version", "")
    display = values.get("Application-Name") or entry or filename
    record["name"] = display
    record["package_name"] = package_name
    record["version"] = version
    if not package_name or not version:
        record["reason"] = "\u6e05\u5355\u7f3a\u5c11\u5305\u540d\u6216\u7248\u672c\u3002"
        return record
    if not bar_package_name_ok(package_name):
        record["reason"] = "\u5305\u540d\u542b\u6709\u4e0d\u5141\u8bb8\u7684\u5b57\u7b26\u3002"
        return record
    if not re.match(r"^[0-9]{1,10}(?:\.[0-9]{1,10}){0,3}\Z", version):
        return record
    reason = bar_system_reason(package_name)
    if reason:
        record["status"] = "system"
        record["reason"] = reason
        return record
    current = installed_version(package_name) or ""
    record["installed_version"] = current
    record["status"] = "installed" if current else "absent"
    record["reason"] = ""
    return record


def bar_install_allowed(record):
    return record.get("status") in ("absent", "installed")


def scan_bar_candidates(scan_dirs=None, extra_path=""):
    roots = scan_dirs if scan_dirs is not None else BAR_SCAN_DIRS
    found = []
    seen = set()
    truncated = False
    for base_dir, max_depth in roots:
        if truncated or not os.path.isdir(base_dir):
            if not os.path.isdir(base_dir):
                continue
            break
        stack = [(base_dir, 0)]
        while stack and not truncated:
            current, depth = stack.pop(0)
            try:
                entries = sorted(os.listdir(current))
            except OSError:
                continue
            for entry in entries:
                if entry.startswith("."):
                    continue
                full = current + "/" + entry
                if os.path.islink(full):
                    continue
                if os.path.isdir(full) and not os.path.islink(full):
                    if depth + 1 < max_depth:
                        stack.append((full, depth + 1))
                    continue
                if not entry.lower().endswith(".bar"):
                    continue
                if len(found) >= BAR_SCAN_LIMIT:
                    truncated = True
                    break
                try:
                    real = os.path.realpath(full)
                except OSError:
                    continue
                if real in seen:
                    continue
                seen.add(real)
                found.append(describe_bar_file(real))
    message = ""
    if extra_path:
        try:
            real_extra = os.path.realpath(validate_user_bar_path(extra_path))
        except AgentError as error:
            message = str(error)
        except OSError:
            message = "\u8def\u5f84\u4e0d\u5728\u5171\u4eab\u5b58\u50a8\u6216\u5b58\u50a8\u5361\u3002"
        else:
            if real_extra not in seen:
                found.append(describe_bar_file(real_extra))
                seen.add(real_extra)
    return {"candidates": found, "truncated": truncated, "message": message}


def consume_bar_request():
    path = BAR_REQ
    try:
        if not os.path.isfile(path):
            return ""
        raw = read_file(path, 8192)
        lines = raw.decode("utf-8", "replace").splitlines()
        if not lines:
            return ""
        return lines[0].strip()
    finally:
        try:
            if os.path.lexists(path):
                os.unlink(path)
        except OSError:
            pass


def bar_public_error(error):
    text = str(error)
    if text == "missing_installer":
        return "\u7f3a\u5c11\u7cfb\u7edf\u5b89\u88c5\u5668\u3002"
    if text == "sud_identity_mismatch":
        return "\u5b89\u88c5\u7ed3\u679c\u548c\u6e05\u5355\u5305\u540d\u4e0d\u4e00\u81f4\u3002"
    if text.startswith("registered_version_"):
        return "\u5b89\u88c5\u540e\u7248\u672c\u4e0e\u6e05\u5355\u4e0d\u4e00\u81f4\u3002"
    if text.startswith("sud_"):
        return "\u5b89\u88c5\u7ed3\u679c\u4e0d\u662f\u6210\u529f\uff1a" + text[4:] + "\u3002"
    if text.startswith("installer_"):
        return "\u5b89\u88c5\u7ed3\u679c\u4e0d\u662f\u6210\u529f\uff1a" + text + "\u3002"
    return text


def bar_status_action():
    try:
        extra = consume_bar_request()
        found = scan_bar_candidates(extra_path=extra)
        return emit({
            "ok": True,
            "error": "",
            "candidates": found["candidates"],
            "truncated": bool(found["truncated"]),
            "message": found["message"],
        })
    except AgentError as error:
        return emit({
            "ok": False,
            "error": bar_public_error(error),
            "candidates": [],
            "truncated": False,
            "message": "",
        })


def bar_install_action():
    try:
        path = consume_bar_request()
        if not path:
            raise AgentError("\u8bf7\u5148\u9009\u62e9\u8981\u5b89\u88c5\u7684 BAR\u3002")
        real = validate_user_bar_path(path)
        data = read_file(real, BAR_MAX_BYTES)
        record = describe_bar_file(real, data)
        if not bar_install_allowed(record):
            raise AgentError(record.get("reason") or "\u4e0d\u662f\u6709\u6548\u7684 BAR\u3002")
        install_user_bar(data, record["package_name"], record["version"])
        record["status"] = "installed"
        record["installed_version"] = record["version"]
        return emit({"ok": True, "error": "", "message": "", "candidate": record})
    except (AgentError, IOError, OSError) as error:
        return emit({"ok": False, "error": bar_public_error(error), "message": ""})


def launch_installed_folder(folder):
    name = folder.rsplit("/", 1)[-1]
    if not re.match(r"^[A-Za-z0-9._-]+\Z", name):
        raise AgentError("open_failed")
    control = "/pps/services/launcher/control"
    message = "msg::start\\ndat::%s\\nid::octobbtools\\n" % name
    command = "print \"%s\" > %s" % (message, control)
    uid = str(os.stat(control).st_uid)
    if subprocess.call(["/proc/boot/on", "-u", uid, "/bin/sh", "-c", command]) != 0:
        raise AgentError("open_failed")


def bar_open_action(package_name):
    try:
        if not bar_package_name_ok(package_name):
            raise AgentError("\u5305\u540d\u542b\u6709\u4e0d\u5141\u8bb8\u7684\u5b57\u7b26\u3002")
        reason = bar_system_reason(package_name)
        if reason:
            raise AgentError(reason)
        folder = find_dir(package_name + ".")
        if not folder:
            raise AgentError("\u5c1a\u672a\u5b89\u88c5\u5c31\u8981\u6c42\u6253\u5f00\u3002")
        launch_installed_folder(folder)
        return emit({"ok": True, "error": "", "opened": package_name})
    except AgentError as error:
        return emit({"ok": False, "error": bar_public_error(error)})


def describe(item, data, email_accounts=None, font_summary=None, map_ready=None):
    base = {
        "id": item["id"],
        "title": item["title"],
        "section": item.get("section", "app"),
        "kind": item["kind"],
        "bundled": bool(item.get("bundled", False)),
        "invoke": item.get("invoke_target", ""),
        "type": "item",
    }
    if item["kind"] == "tool" and item["id"] == "email":
        count = len(email_accounts) if isinstance(email_accounts, list) else -1
        if count > 0:
            detail = "\u5df2\u6dfb\u52a0 %d \u4e2a Hub \u90ae\u7bb1\uff0c\u70b9\u6b64\u67e5\u770b\u6216\u6dfb\u52a0" % count
            label = "\u7ba1\u7406"
        else:
            detail = "\u4e00\u952e\u628a QQ / 163 \u7b49\u90ae\u7bb1\u6dfb\u52a0\u5230\u7cfb\u7edf Hub"
            label = "\u6dfb\u52a0"
        base["state"] = "ready"
        base["detail"] = detail
        base["action_label"] = label
        return base
    if item["kind"] == "tool" and item["id"] == "font":
        if isinstance(font_summary, dict) and font_summary.get("active"):
            fname = font_summary.get("regular_name") or "\u81ea\u5b9a\u4e49\u5b57\u4f53"
            detail = "\u5df2\u542f\u7528\u300c%s\u300d\uff0c\u70b9\u6b64\u5207\u6362\u6216\u8fd8\u539f" % fname
            label = "\u7ba1\u7406"
        else:
            detail = "\u66ff\u6362\u7cfb\u7edf\u4e2d\u6587\u4e3a\u81ea\u5b9a\u4e49 TrueType (.ttf) \u5b57\u4f53"
            label = "\u8bbe\u7f6e"
        base["state"] = "ready"
        base["detail"] = detail
        base["action_label"] = label
        return base
    if item["kind"] == "tool" and item["id"] == "bar":
        base["state"] = "ready"
        base["detail"] = "\u4ece\u624b\u673a\u91cc\u9009\u62e9 .bar \u5e76\u5b89\u88c5"
        base["action_label"] = "\u5b89\u88c5"
        return base
    if item["kind"] == "patch":
        item_id = item["id"]
        up_label = "\u66f4\u65b0"
        if item_id == "weather":
            if not find_dir("sys.weather.") or not os.path.isfile("/usr/lib/libweatherlib.so.1"):
                base["state"] = "unavailable"
                base["detail"] = "\u672a\u68c0\u6d4b\u5230\u7cfb\u7edf\u539f\u88c5\u5929\u6c14\u5e94\u7528\uff08\u82e5\u88ab\u7cbe\u7b80\u5220\u9664\u8bf7\u5148\u6062\u590d sys.weather\uff09"
                base["action_label"] = "\u7f3a\u539f\u88c5"
                return base
            files_current = data is not None and weather_files_current(data)
            current = files_current and weather_health()
            present = True if current else weather_files_present()
            if map_ready is False:
                ok_detail = "\u5df2\u4fee\u590d\u81ea\u5e26\u5929\u6c14\uff08\u542f\u7528\u7cfb\u7edf\u5730\u56fe\u53ef\u63d0\u5347\u5b9a\u4f4d\u7cbe\u5ea6\uff09\uff0c\u70b9\u6b64\u6253\u5f00"
            else:
                ok_detail = "\u5df2\u4fee\u590d\u81ea\u5e26\u5929\u6c14\uff0c\u70b9\u6b64\u76f4\u63a5\u6253\u5f00"
            if files_current and not current:
                up_detail = "\u540e\u53f0\u5929\u6c14\u670d\u52a1\u672a\u8fd0\u884c\uff0c\u70b9\u6b64\u542f\u52a8\u5e76\u4fee\u590d"
                up_label = "\u542f\u52a8"
            else:
                up_detail = "\u53d1\u73b0\u65b0\u7248\u5929\u6c14\u4fee\u590d\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u4fee\u590d\u81ea\u5e26\u5929\u6c14\u5e94\u7528\uff0c\u70b9\u6b64\u4e00\u952e\u542f\u7528"
            done_label = "\u6253\u5f00"
        elif item_id == "map":
            if not find_dir("com.tcs.maps."):
                base["state"] = "unavailable"
                base["detail"] = "\u672a\u68c0\u6d4b\u5230\u539f\u88c5\u5730\u56fe\uff08AutoRoot V4 \u9ed8\u8ba4 patch.txt \u4f1a\u5220\u9664 com.tcs.maps\uff0c\u9700\u5148\u6062\u590d\u539f\u88c5\u5730\u56fe\uff09"
                base["action_label"] = "\u7f3a\u539f\u88c5"
                return base
            current = map_current(data) if data is not None else map_files_present()
            present = True if current else map_files_present()
            ok_detail = "\u5df2\u4fee\u590d\u81ea\u5e26\u5730\u56fe\uff0c\u70b9\u6b64\u76f4\u63a5\u6253\u5f00"
            if present and not current and not _port_open(8768):
                up_detail = "\u540e\u53f0\u5730\u56fe\u670d\u52a1\u672a\u8fd0\u884c\uff0c\u70b9\u6b64\u542f\u52a8\u5e76\u4fee\u590d"
                up_label = "\u542f\u52a8"
            else:
                up_detail = "\u53d1\u73b0\u65b0\u7248\u5730\u56fe\u4fee\u590d\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u4fee\u590d\u81ea\u5e26\u5730\u56fe\u5e94\u7528\uff0c\u70b9\u6b64\u4e00\u952e\u542f\u7528"
            done_label = "\u6253\u5f00"
        else:
            current = voice_current(data) if data is not None else voice_files_present()
            present = True if current else voice_files_present()
            ok_detail = "\u957f\u6309 0 \u952e\u6216\u8bed\u97f3\u952e\u8bf4\u8bdd\u8f93\u5165\uff0c\u70b9\u6b64\u5207\u6362\u5f15\u64ce"
            up_detail = "\u53d1\u73b0\u65b0\u7248\u8bed\u97f3\u670d\u52a1\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u6062\u590d\u952e\u76d8\u8bed\u97f3\u8f93\u5165\uff0c\u70b9\u6b64\u542f\u7528"
            done_label = "\u8bbe\u7f6e"
        if current:
            base["state"] = "installed"
            base["detail"] = ok_detail
            base["action_label"] = done_label
        elif present:
            base["state"] = "upgrade"
            base["detail"] = up_detail
            base["action_label"] = up_label
        else:
            base["state"] = "absent"
            base["detail"] = abs_detail
            base["action_label"] = "\u542f\u7528"
        return base
    current = installed_version(item["package_name"])
    installed = find_dir(item["package_name"] + ".")
    base["folder"] = installed.rsplit("/", 1)[-1] if installed else ""
    base["external_ready"] = True if (item.get("bundled") or data is not None) else False
    if not current:
        base["state"] = "absent"
        if item.get("bundled"):
            base["action_label"] = "\u5b89\u88c5"
            base["detail"] = "\u79bb\u7ebf\u5185\u7f6e\u5305\uff0c\u70b9\u6b64\u4e00\u952e\u5b89\u88c5"
        elif data is not None:
            base["action_label"] = "\u5b89\u88c5"
            base["detail"] = "\u5df2\u68c0\u6d4b\u5230\u5b89\u88c5\u5305\uff0c\u70b9\u6b64\u5b89\u88c5"
        else:
            ext = item.get("external_filename") or item["id"]
            base["action_label"] = "\u8bf4\u660e"
            base["detail"] = "\u8bf7\u5c06 %s \u653e\u5165 downloads \u76ee\u5f55" % ext
        return base
    if version_key(current) == version_key(item["version"]):
        base["state"] = "installed"
        base["detail"] = "\u5df2\u5b89\u88c5 v" + current + "\uff0c\u70b9\u6b64\u6253\u5f00"
        base["action_label"] = "\u6253\u5f00"
        return base
    if version_key(current) > version_key(item["version"]):
        base["state"] = "newer_on_phone"
        base["detail"] = "\u5df2\u5b89\u88c5\u66f4\u65b0\u7248\u672c v" + current + "\uff0c\u70b9\u6b64\u6253\u5f00"
        base["action_label"] = "\u6253\u5f00"
        return base
    base["state"] = "upgrade"
    if not item.get("bundled") and data is None:
        ext = item.get("external_filename") or item["id"]
        base["detail"] = "\u53ef\u5347\u7ea7\u5230 v%s\uff0c\u8bf7\u5c06\u65b0\u7248 %s \u653e\u5165 downloads \u76ee\u5f55" % (item["version"], ext)
        base["action_label"] = "\u8bf4\u660e"
    else:
        base["detail"] = "\u53ef\u4ece v" + current + " \u5347\u7ea7\u5230 v" + item["version"]
        base["action_label"] = "\u66f4\u65b0"
    return base


def load_catalog():
    raw = read_file(BASE + "/catalog.json", 131072)
    catalog = json.loads(raw.decode("utf-8"))
    if catalog.get("schema") != 2 or not isinstance(catalog.get("items"), list):
        raise AgentError("bad_catalog")
    seen = []
    for item in catalog["items"]:
        item_id = item.get("id")
        if item_id not in ALLOWED_ORDER or item_id in seen:
            raise AgentError("bad_catalog")
        seen.append(item_id)
        if item.get("kind") not in ("app", "patch", "tool"):
            raise AgentError("bad_catalog")
    if seen != ALLOWED_ORDER:
        raise AgentError("bad_catalog")
    return catalog["items"]


def snapshot_full(items, include_email=True):
    email_accounts = email_list_safe() if include_email else None
    font_summary = font_live_summary()
    map_ready = None
    map_item = find_item(items, "map")
    if map_item is not None:
        map_data = find_verified_package(map_item, strict=False)
        map_ready = map_current(map_data) if map_data is not None else map_files_present()
    rows = []
    for item in items:
        data = None
        if item["kind"] == "patch":
            data = find_verified_package(item, strict=False)
        elif item["kind"] == "app" and not item.get("bundled"):
            # Quick presence check for non-bundled large app without hashing 63MB on every inspect
            for path in package_candidates(item):
                if path and os.path.isfile(path) and os.path.getsize(path) == int(item["size"]):
                    data = True
                    break
        rows.append(describe(item, data, email_accounts, font_summary, map_ready=map_ready))
    return rows, email_accounts, font_summary


def snapshot(items):
    rows, _accounts, _font = snapshot_full(items, include_email=False)
    return rows


def pps(path):
    if not os.path.exists(path):
        return {}
    raw = read_file(path, 131072)
    values = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        if "::" in line:
            key, value = line.split("::", 1)
            values[key] = value
    return values


def write_zip(path, members):
    archive = zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED)
    try:
        for name, data in members:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    finally:
        archive.close()
    os.chmod(path, 0o600)


def run_checked(command, log_path, timeout_seconds):
    # Child install scripts create system-facing directories (/var/bb10_map,
    # /apps/sys.weather.*/native/lib, /accounts/1000/sysdata/asr) that non-root
    # services must traverse, so always run child processes under umask 022
    # while keeping the log file itself 0600.
    previous = os.umask(0o022)
    log = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.chmod(log_path, 0o600)
        except OSError:
            pass
        process = subprocess.Popen(
            command, stdout=log, stderr=log, close_fds=True, env=STD_ENV)
    finally:
        os.umask(previous)
        os.close(log)
    started = time.time()
    while process.poll() is None:
        if time.time() - started > timeout_seconds:
            try:
                process.kill()
            except Exception:
                pass
            try:
                process.wait()
            except Exception:
                pass
            raise AgentError("installer_timeout")
        time.sleep(0.5)
    if process.returncode != 0:
        tail = ""
        try:
            raw_log = read_file(log_path, 32768).decode("utf-8", "replace")
            for ln in reversed(raw_log.splitlines()):
                cleaned = ln.strip()
                if cleaned:
                    tail = cleaned[:140]
                    break
        except Exception:
            tail = ""
        if tail:
            raise AgentError("installer_exit_%s: %s" % (process.returncode, tail))
        raise AgentError("installer_exit_%s" % process.returncode)
    return process.returncode


def _is_elf_or_exec(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if not os.path.isfile(path) or os.path.islink(path):
        return False
    if st.st_mode & 0o111:
        return True
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            magic = os.read(fd, 4)
        finally:
            os.close(fd)
        return magic == b"\x7fELF"
    except OSError:
        return False


def trust_installed(package_name):
    folder = find_dir(package_name + ".")
    if not folder:
        return
    native = folder + "/native"
    if not os.path.isdir(native):
        return
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        for root_dir, _dirs, files in os.walk(native):
            for name in files:
                path = root_dir + "/" + name
                if _is_elf_or_exec(path):
                    if subprocess.call(
                        ["/proc/boot/pathtrust", "!" + path],
                        stdout=devnull,
                        stderr=devnull,
                        env=STD_ENV,
                    ) != 0:
                        raise AgentError("pathtrust_failed")
    finally:
        os.close(devnull)


def _cleanup_tree(path):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            for entry in os.listdir(path):
                _cleanup_tree(path + "/" + entry)
            os.rmdir(path)
        elif os.path.lexists(path):
            os.unlink(path)
    except OSError:
        pass


def install_app(item, data):
    return _install_bar_bytes(data, item["package_name"], item["version"], item["id"])


def install_user_bar(data, package_name, version):
    return _install_bar_bytes(data, package_name, version, package_name)


def _install_bar_bytes(data, package_name, version, manifest_name):
    job = "octo" + sha256(os.urandom(16))[:16]
    folder = BASE + "/jobs/" + job
    mkdir(BASE + "/jobs")
    mkdir(folder)
    package_id = "octobb-" + job
    manifest = ("Package-Id: %s\nPackage-Name: %s\nPackage-Version: %s\n" % (
        package_id, manifest_name, version)).encode("ascii")
    package = folder + "/package.zip"
    try:
        write_zip(package, (("MANIFEST", manifest), ("pkg.bar", data)))
        if os.path.islink(INSTALLER) or not os.path.isfile(INSTALLER):
            raise AgentError("missing_installer")
        run_checked(["/proc/boot/pathtrust", "!" + INSTALLER], folder + "/pathtrust.log", 20)
        previous = os.umask(0o022)
        log_file = folder + "/installer.log"
        log = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            try:
                os.chmod(log_file, 0o600)
            except OSError:
                pass
            try:
                process = subprocess.Popen(
                    [INSTALLER, package], stdout=log, stderr=log, close_fds=True, env=STD_ENV)
            except OSError:
                fallback = BASE + "/installer"
                write_file(fallback, read_file(INSTALLER, 1048576), 0o700)
                run_checked(["/proc/boot/pathtrust", "!" + fallback], folder + "/pathtrust.log", 20)
                process = subprocess.Popen(
                    [fallback, package], stdout=log, stderr=log, close_fds=True, env=STD_ENV)
        finally:
            os.umask(previous)
            os.close(log)
        job_pps = PPS + "/job." + package_id
        started = time.time()
        values = {}
        while time.time() - started < 180:
            values = pps(job_pps)
            if values.get("result"):
                break
            code = process.poll()
            if code not in (None, 0) and time.time() - started > 5:
                break
            time.sleep(1)
        if process.poll() is None:
            try:
                process.kill()
                process.wait()
            except Exception:
                pass
        if values.get("result") != "success":
            raise AgentError("sud_%s" % (values.get("result") or "pending"))
        if values.get("actual_name") and values.get("actual_name") != package_name:
            raise AgentError("sud_identity_mismatch")
        invalidate_caches()
        current = installed_version(package_name)
        if version_key(current) != version_key(version):
            raise AgentError("registered_version_%s" % current)
        trust_installed(package_name)
        return True
    finally:
        # Remove temporary package.zip (can be 60+ MB for BB-Chromium) once installation finishes
        _cleanup_tree(folder)


def install_patch_archive(name, data, allowed_members, subdirs, verify_fn, script_args=()):
    folder = BASE + "/" + name + "-src"
    mkdir(folder)
    for sub in subdirs:
        mkdir(folder + "/" + sub)
    archive = zipfile.ZipFile(io.BytesIO(data))
    names = archive.namelist()
    if set(names) != set(allowed_members):
        raise AgentError(name + "_package_changed")
    for member in names:
        target = folder + "/" + member
        write_file(target, archive.read(member), 0o700)
        if member.endswith((".sh", ".py")):
            run_checked(["/proc/boot/pathtrust", "!" + target], folder + "/pathtrust.log", 20)
    run_checked(["/bin/sh", folder + "/install.sh"] + list(script_args), folder + "/apply.log", 90)
    invalidate_caches()
    if not verify_fn(data):
        raise AgentError(name + "_not_current")


def install_weather(data):
    install_patch_archive(
        "weather",
        data,
        {"install.sh", "device/weather_shim.py", "device/start.sh",
         "device/patch_lib.py", "device/boot_hook.sh"},
        ("device",),
        weather_files_current,
        ("--toolbox-checks-health",),
    )
    wait_for_weather()


def install_map(data):
    install_patch_archive(
        "map",
        data,
        {"install.sh", "uninstall.sh", "device/map_shim.py",
         "device/patch_host.py", "device/set_prefs.py", "device/start.sh"},
        ("device",),
        map_current,
    )


def install_voice(data):
    install_patch_archive(
        "voice",
        data,
        {"install.sh", "phone/local_gateway.py", "phone/edge_client.py",
         "phone/point_dragon.py", "phone/start_local.sh", "phone/addon-start.sh"},
        ("phone",),
        voice_current,
    )


def find_item(items, item_id):
    for candidate in items:
        if candidate["id"] == item_id:
            return candidate
    return None


def install_one(items, item_id, force=False, do_snapshot=True):
    item = find_item(items, item_id)
    if item is None or item["kind"] == "tool":
        raise AgentError("unknown_item")
    data = find_verified_package(item, strict=False)
    row = describe(item, data if item["kind"] == "patch" else None)
    if row["state"] == "unavailable":
        raise AgentError(row["detail"])
    if not force:
        if row["state"] in ("installed", "newer_on_phone"):
            return snapshot_full(items) if do_snapshot else (None, None, None)
    if data is None:
        data = find_verified_package(item, strict=True)
    if item["kind"] == "app":
        install_app(item, data)
    elif item["id"] == "weather":
        if not force and weather_files_current(data):
            resume_enabled_weather(data)
        else:
            install_weather(data)
    elif item["id"] == "map":
        install_map(data)
    elif item["id"] == "voice":
        install_voice(data)
    else:
        raise AgentError("unknown_patch")
    invalidate_caches()
    return snapshot_full(items) if do_snapshot else (None, None, None)


def _ensure_patch_runtime(item_id):
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        def trust(path):
            if os.path.isfile(path):
                try:
                    os.chmod(path, 0o755)
                except OSError:
                    pass
                subprocess.call(
                    ["/proc/boot/pathtrust", "!" + path],
                    stdout=devnull, stderr=devnull, env=STD_ENV,
                )

        if item_id == "weather":
            folder = find_dir("sys.weather.")
            if folder:
                trust(folder + "/native/lib/libweatherlib.so.1")
            if not _port_open(8765) and os.path.isfile("/var/addons/bb10-weather/init/start.sh"):
                trust("/var/addons/bb10-weather/init/start.sh")
                subprocess.call(
                    ["/proc/boot/on", "-d", "/bin/sh", "/var/addons/bb10-weather/init/start.sh"],
                    stdout=devnull, stderr=devnull, env=STD_ENV,
                )
                for _ in range(10):
                    if _port_open(8765):
                        break
                    time.sleep(0.5)
        elif item_id == "map":
            folder = find_dir("com.tcs.maps.")
            if folder:
                trust(folder + "/native/libmaps.so.1.0.0")
                trust(folder + "/native/lib/mapview-renderengine/libRenderEngine3d.so")
            trust("/var/bb10_map/liblocalsearchservice.so")
            if not _port_open(8768) and os.path.isfile("/var/addons/bb10-map/init/start.sh"):
                trust("/var/addons/bb10-map/init/start.sh")
                subprocess.call(
                    ["/proc/boot/on", "-d", "/bin/sh", "/var/addons/bb10-map/init/start.sh"],
                    stdout=devnull, stderr=devnull, env=STD_ENV,
                )
                for _ in range(10):
                    if _port_open(8768):
                        break
                    time.sleep(0.5)
    except Exception:
        pass
    finally:
        os.close(devnull)


def open_item(items, item_id):
    item = find_item(items, item_id)
    if item is None:
        raise AgentError("open_unavailable")
    if item["kind"] == "app":
        prefix = item["package_name"] + "."
    elif item["kind"] == "patch" and item["id"] in PATCH_APP_PREFIX:
        prefix = PATCH_APP_PREFIX[item["id"]]
    else:
        raise AgentError("open_unavailable")
    folder = find_dir(prefix)
    if not folder:
        raise AgentError("not_installed")
    if item["kind"] == "patch" and item["id"] in ("weather", "map"):
        _ensure_patch_runtime(item["id"])
    launch_installed_folder(folder)
    return emit({"ok": True, "error": "", "opened": item_id})


def main():
    if os.geteuid() != 0:
        return result(False, [], "root_required")
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    mkdir(BASE)
    mkdir(PACKAGES)
    root_bridge_repaired = False
    try:
        root_bridge_repaired = bool(heal_rootdata_install_sh())
    except Exception:
        root_bridge_repaired = False
    if action == "email-status":
        return email_status_action()
    if action == "email-add":
        return email_add_action()
    if action == "font-status":
        return font_status_action()
    if action == "font-apply":
        return font_apply_action()
    if action == "font-restore":
        return font_restore_action()
    if action == "font-restart-apps":
        return font_restart_apps_action()
    if action == "bar-status":
        return bar_status_action()
    if action == "bar-install":
        return bar_install_action()
    if action == "bar-open" and len(sys.argv) == 3:
        return bar_open_action(sys.argv[2])
    items = load_catalog()
    if action == "inspect":
        if sys.argv[2:] == ["--resume-weather"]:
            weather = find_item(items, "weather")
            if weather:
                resume_enabled_weather(find_verified_package(weather))
        rows, accounts, font_summary = snapshot_full(items)
        extra = {}
        if root_bridge_repaired:
            extra["root_bridge_repaired"] = True
        if check_bin_root_poisoned():
            extra["root_bridge_needs_reboot"] = True
        return result(True, rows, "", accounts, font_summary, extra=extra if extra else None)
    if action == "install" and len(sys.argv) == 3:
        rows, accounts, font_summary = install_one(items, sys.argv[2], force=False)
        extra = {}
        if root_bridge_repaired:
            extra["root_bridge_repaired"] = True
        if check_bin_root_poisoned():
            extra["root_bridge_needs_reboot"] = True
        return result(True, rows, "", accounts, font_summary, extra=extra if extra else None)
    if action == "reinstall" and len(sys.argv) == 3:
        rows, accounts, font_summary = install_one(items, sys.argv[2], force=True)
        extra = {}
        if root_bridge_repaired:
            extra["root_bridge_repaired"] = True
        if check_bin_root_poisoned():
            extra["root_bridge_needs_reboot"] = True
        return result(True, rows, "", accounts, font_summary, extra=extra if extra else None)
    if action == "install-all":
        rows = snapshot(items)
        installed_count = 0
        failed_items = []
        for row in rows:
            if row["kind"] == "tool":
                continue
            if row["state"] in ("absent", "upgrade"):
                # Skip optional external large app when not staged yet so bundled items install smoothly
                if not row.get("bundled") and not row.get("external_ready"):
                    continue
                try:
                    install_one(items, row["id"], force=False, do_snapshot=False)
                    installed_count += 1
                except Exception as exc:
                    failed_items.append({
                        "id": row["id"],
                        "title": row.get("title") or row["id"],
                        "error": str(exc),
                    })
                    invalidate_caches()
        rows, accounts, font_summary = snapshot_full(items)
        extra = {
            "installed_count": installed_count,
            "failed_items": failed_items,
        }
        if root_bridge_repaired:
            extra["root_bridge_repaired"] = True
        if check_bin_root_poisoned():
            extra["root_bridge_needs_reboot"] = True
        if failed_items:
            err_parts = ["%s(%s)" % (f["title"], f["error"]) for f in failed_items]
            return result(False, rows, "\u90e8\u5206\u9879\u76ee\u672a\u5b8c\u6210\uff1a" + "\u3001".join(err_parts), accounts, font_summary, extra=extra)
        return result(True, rows, "", accounts, font_summary, extra=extra)
    if action == "open" and len(sys.argv) == 3:
        return open_item(items, sys.argv[2])
    return result(False, [], "bad_action")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AgentError as error:
        rows = []
        accounts = None
        font_summary = None
        try:
            rows, accounts, font_summary = snapshot_full(load_catalog())
        except Exception:
            rows = []
        sys.exit(result(False, rows, str(error), accounts, font_summary))
    except Exception as error:
        sys.exit(result(False, [], "agent_failed:%s" % error))
