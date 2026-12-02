# -*- coding: utf-8 -*-
"""On-phone OctoBBTools agent. Python 3.2 on BlackBerry 10. One JSON line on stdout."""
from __future__ import print_function

import hashlib
import io
import json
import os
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
MAP_HOST_MARKER = b"704b5c4f7e7d666d74\x00\x00"
ALLOWED_ORDER = ["weather", "map", "voice", "email", "recorder", "volte", "browser"]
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
    },
    {
        "id": "163",
        "label": "163",
        "domains": ("163.com",),
        "imap_server": "imap.163.com",
        "pop_server": "pop.163.com",
        "smtp_server": "smtp.163.com",
    },
    {
        "id": "126",
        "label": "126",
        "domains": ("126.com",),
        "imap_server": "imap.126.com",
        "pop_server": "pop.126.com",
        "smtp_server": "smtp.126.com",
    },
    {
        "id": "yeah",
        "label": "Yeah",
        "domains": ("yeah.net",),
        "imap_server": "imap.yeah.net",
        "pop_server": "pop.yeah.net",
        "smtp_server": "smtp.yeah.net",
    },
    {
        "id": "sina",
        "label": "Sina",
        "domains": ("sina.com", "sina.cn"),
        "imap_server": "imap.sina.com",
        "pop_server": "pop.sina.com",
        "smtp_server": "smtp.sina.com",
    },
    {
        "id": "aliyun",
        "label": "Aliyun",
        "domains": ("aliyun.com",),
        "imap_server": "imap.aliyun.com",
        "pop_server": "pop3.aliyun.com",
        "smtp_server": "smtp.aliyun.com",
    },
)


class AgentError(Exception):
    pass


def emit(payload):
    print("OCTO_JSON " + json.dumps(payload, ensure_ascii=True, sort_keys=True))
    return 0 if payload.get("ok") else 1


def result(ok, items, error="", email_accounts=None):
    payload = {"ok": True if ok else False, "error": error, "items": items}
    if email_accounts is not None:
        payload["email_accounts"] = email_accounts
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


def weather_current(data):
    folder = find_dir("sys.weather.")
    if not folder:
        return False
    library = folder + "/native/lib/libweatherlib.so.1"
    shim = "/var/bb10_weather/device/weather_shim.py"
    addon = "/var/addons/bb10-weather/init/start.sh"
    if not os.path.isfile(addon):
        return False
    hook_bytes = read_boot_hook()
    if b"bb10-weather-boot2" not in hook_bytes:
        return False
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        expected = archive.read("device/weather_shim.py")
        live_shim = read_file(shim, len(expected) + 1)
        if live_shim != expected:
            return False
        library_bytes = read_file(library, 4000000)
    except (OSError, IOError, KeyError, zipfile.BadZipfile, AgentError):
        return False
    return library_bytes.count(WEATHER_URL) == 3


def weather_files_present():
    folder = find_dir("sys.weather.")
    if not folder:
        return False
    if not os.path.isfile("/var/bb10_weather/device/weather_shim.py") or not os.path.isfile("/var/addons/bb10-weather/init/start.sh"):
        return False
    if b"bb10-weather-boot2" not in read_boot_hook():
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
    try:
        for offset, expected in checks:
            os.lseek(fd, offset, os.SEEK_SET)
            if os.read(fd, len(expected)) != expected:
                return False
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def map_current(data):
    folder = find_dir("com.tcs.maps.")
    if not folder:
        return False
    library = folder + "/native/libmaps.so.1.0.0"
    backup = "/var/bb10_map/libmaps.so.1.0.0.orig"
    addon = "/var/addons/bb10-map/init/start.sh"
    if not os.path.isfile(backup) or not os.path.isfile(addon):
        return False
    if b"bb10-map-boot-start" not in read_boot_hook():
        return False
    if not map_binary_patched_file(library):
        return False
    if os.path.isfile("/base/usr/lib/liblocalsearchservice.so") and not os.path.isfile("/var/bb10_map/liblocalsearchservice.so"):
        return False
    if (
        os.path.isfile("/base/usr/lib/qt4/plugins/mapview-renderengine/libRenderEngine3d.so")
        and not os.path.isfile(folder + "/native/lib/mapview-renderengine/libRenderEngine3d.so")
    ):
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
    return True


def map_files_present():
    folder = find_dir("com.tcs.maps.")
    if not folder:
        return False
    if (
        b"bb10-map-boot-start" not in read_boot_hook()
        or not os.path.isfile("/var/bb10_map/device/map_shim.py")
        or not os.path.isfile("/var/addons/bb10-map/init/start.sh")
    ):
        return False
    return map_binary_patched_file(folder + "/native/libmaps.so.1.0.0")


def voice_current(data):
    if b"bb10-voice-boot-start" not in read_boot_hook():
        return False
    checks = (
        ("phone/local_gateway.py", "/accounts/1000/sysdata/asr/local_gateway.py"),
        ("phone/edge_client.py", "/accounts/1000/sysdata/asr/edge_client.py"),
        ("phone/point_dragon.py", "/accounts/1000/sysdata/asr/point_dragon.py"),
        ("phone/start_local.sh", "/accounts/1000/sysdata/asr/start_local.sh"),
        ("phone/addon-start.sh", "/var/addons/bb10-voice-input/init/start.sh"),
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
    if isinstance(obj, str) and secret and len(secret) >= 4 and secret in obj:
        return obj.replace(secret, "(secret)")
    return obj


def pim_call(token, method, path, payload=None):
    data = None
    hdrs = {"Pim-Session": token, "API-Version": "1.0"}
    if payload is not None:
        data = urllib.parse.urlencode({"json": json.dumps(payload)}).encode("utf-8")
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request("http://127.0.0.1:8888" + path, data=data, headers=hdrs)
    req.get_method = lambda: method
    try:
        response = urllib.request.urlopen(req, timeout=60)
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


def pim_list_mail_accounts(token):
    code, body = pim_call(token, "GET", "/accounts")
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
        return pim_list_mail_accounts(token)
    except Exception:
        return None
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def normalize_email_address(email):
    email = str(email or "").strip()
    if email.count("@") != 1 or any(ch.isspace() for ch in email):
        raise AgentError("\u90ae\u7bb1\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
    local, domain = email.split("@")
    if not local or "." not in domain:
        raise AgentError("\u90ae\u7bb1\u5730\u5740\u683c\u5f0f\u4e0d\u6b63\u786e")
    return local + "@" + domain.lower()


def email_preset_lookup(preset_id, email):
    if preset_id and preset_id != "auto" and preset_id != "custom":
        for preset in EMAIL_PRESETS:
            if preset["id"] == preset_id:
                return preset
        return None
    if preset_id == "custom":
        return None
    domain = email.rsplit("@", 1)[-1].lower()
    for preset in EMAIL_PRESETS:
        if domain in preset["domains"]:
            return preset
    return None


def resolve_email_config(req):
    email = normalize_email_address(req.get("email"))
    protocol = str(req.get("protocol") or "imap").strip().lower()
    if protocol not in ("imap", "pop"):
        raise AgentError("bad_protocol")
    preset_id = str(req.get("preset") or "auto").strip().lower()
    preset = email_preset_lookup(preset_id, email)
    incoming = str(req.get("incoming_server") or "").strip()
    smtp = str(req.get("smtp_server") or "").strip()
    if not incoming and preset:
        incoming = preset["imap_server"] if protocol == "imap" else preset["pop_server"]
    if not smtp and preset:
        smtp = preset["smtp_server"]
    if not incoming or not smtp:
        raise AgentError("\u8bf7\u586b\u5199\u6536\u4fe1\u670d\u52a1\u5668\u548c SMTP \u670d\u52a1\u5668")
    password = str(req.get("password") or "").strip()
    if not password:
        raise AgentError("\u8bf7\u586b\u5199\u90ae\u7bb1\u6388\u6743\u7801\u6216\u5bc6\u7801")
    user = str(req.get("user") or "").strip() or email
    description = str(req.get("description") or "").strip()
    if not description and preset:
        description = preset["label"]
    your_name = str(req.get("your_name") or "").strip()
    return {
        "provider": "imapemail" if protocol == "imap" else "popemail",
        "email": email,
        "user": user,
        "smtp_user": user,
        "password": password,
        "description": description or email,
        "your_name": your_name,
        "incoming_server": incoming,
        "smtp_server": smtp,
    }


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
        if cfg["provider"] == "imapemail" and "gmail" in wanted:
            settings["append_to_sent_folder"] = False
        payload = {
            "provider": cfg["provider"],
            "name": cfg["description"],
            "settings": settings,
        }
        code, body = pim_call(token, "POST", "/accounts", payload)
        created, text = pim_load_json(body)
        if isinstance(created, dict) and created.get("exception"):
            raise AgentError(str(email_redact(created.get("exception"), secret)))
        if code < 200 or code >= 300 or not isinstance(created, dict):
            raise AgentError(email_redact(text[:300], secret))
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
        return emit({
            "ok": False,
            "created": False,
            "already_exists": False,
            "error": email_redact(str(exc), secret),
            "accounts": email_list_safe() or [],
        })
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


def describe(item, data, email_accounts=None):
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
    if item["kind"] == "patch":
        item_id = item["id"]
        if item_id == "weather":
            current = weather_current(data) if data is not None else weather_files_present()
            present = True if current else weather_files_present()
            ok_detail = "\u5df2\u4fee\u590d\u81ea\u5e26\u5929\u6c14\uff0c\u70b9\u6b64\u76f4\u63a5\u6253\u5f00"
            up_detail = "\u53d1\u73b0\u65b0\u7248\u5929\u6c14\u4fee\u590d\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u4fee\u590d\u81ea\u5e26\u5929\u6c14\u5e94\u7528\uff0c\u70b9\u6b64\u4e00\u952e\u542f\u7528"
            done_label = "\u6253\u5f00"
        elif item_id == "map":
            current = map_current(data) if data is not None else map_files_present()
            present = True if current else map_files_present()
            ok_detail = "\u5df2\u4fee\u590d\u81ea\u5e26\u5730\u56fe\uff0c\u70b9\u6b64\u76f4\u63a5\u6253\u5f00"
            up_detail = "\u53d1\u73b0\u65b0\u7248\u5730\u56fe\u4fee\u590d\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u4fee\u590d\u81ea\u5e26\u5730\u56fe\u5e94\u7528\uff0c\u70b9\u6b64\u4e00\u952e\u542f\u7528"
            done_label = "\u6253\u5f00"
        else:
            current = voice_current(data) if data is not None else voice_files_present()
            present = True if current else voice_files_present()
            ok_detail = "\u957f\u6309 0 \u952e\u8bf4\u8bdd\u8f93\u5165\uff0c\u70b9\u6b64\u5207\u6362\u5f15\u64ce"
            up_detail = "\u53d1\u73b0\u65b0\u7248\u8bed\u97f3\u670d\u52a1\uff0c\u70b9\u6b64\u66f4\u65b0"
            abs_detail = "\u6062\u590d\u952e\u76d8\u957f\u6309 0 \u952e\u8bed\u97f3\u8f93\u5165\uff0c\u70b9\u6b64\u542f\u7528"
            done_label = "\u8bbe\u7f6e"
        if current:
            base["state"] = "installed"
            base["detail"] = ok_detail
            base["action_label"] = done_label
        elif present:
            base["state"] = "upgrade"
            base["detail"] = up_detail
            base["action_label"] = "\u66f4\u65b0"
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


def snapshot_with_email(items):
    email_accounts = email_list_safe()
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
        rows.append(describe(item, data, email_accounts))
    return rows, email_accounts


def snapshot(items):
    rows, _accounts = snapshot_with_email(items)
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
    previous = os.umask(0o007)
    log = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        process = subprocess.Popen(
            command, stdout=log, stderr=log, close_fds=True, env=STD_ENV)
    finally:
        os.umask(previous)
        os.close(log)
    started = time.time()
    while process.poll() is None:
        if time.time() - started > timeout_seconds:
            raise AgentError("installer_timeout")
        time.sleep(0.5)
    if process.returncode != 0:
        raise AgentError("installer_exit_%s" % process.returncode)
    return process.returncode


def trust_installed(package_name):
    folder = find_dir(package_name + ".")
    if not folder:
        return
    native = folder + "/native"
    if not os.path.isdir(native):
        return
    for name in os.listdir(native):
        path = native + "/" + name
        if os.path.isfile(path) and os.stat(path).st_mode & 0o111:
            if subprocess.call(["/proc/boot/pathtrust", "!" + path]) != 0:
                raise AgentError("pathtrust_failed")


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
    job = "octo" + sha256(os.urandom(16))[:16]
    folder = BASE + "/jobs/" + job
    mkdir(BASE + "/jobs")
    mkdir(folder)
    package_id = "octobb-" + job
    manifest = ("Package-Id: %s\nPackage-Name: %s\nPackage-Version: %s\n" % (
        package_id, item["id"], item["version"])).encode("ascii")
    package = folder + "/package.zip"
    try:
        write_zip(package, (("MANIFEST", manifest), ("pkg.bar", data)))
        if os.path.islink(INSTALLER) or not os.path.isfile(INSTALLER):
            raise AgentError("missing_installer")
        run_checked(["/proc/boot/pathtrust", "!" + INSTALLER], folder + "/pathtrust.log", 20)
        previous = os.umask(0o007)
        log = os.open(folder + "/installer.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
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
        if values.get("result") != "success":
            raise AgentError("sud_%s" % (values.get("result") or "pending"))
        if values.get("actual_name") and values.get("actual_name") != item["package_name"]:
            raise AgentError("sud_identity_mismatch")
        invalidate_caches()
        current = installed_version(item["package_name"])
        if version_key(current) != version_key(item["version"]):
            raise AgentError("registered_version_%s" % current)
        trust_installed(item["package_name"])
        return True
    finally:
        # Remove temporary package.zip (can be 60+ MB for BB-Chromium) once installation finishes
        _cleanup_tree(folder)


def install_patch_archive(name, data, allowed_members, subdirs, verify_fn):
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
    run_checked(["/bin/sh", folder + "/install.sh"], folder + "/apply.log", 90)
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
        weather_current,
    )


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
    if not force:
        row = describe(item, data if item["kind"] == "patch" else None)
        if row["state"] in ("installed", "newer_on_phone"):
            return snapshot_with_email(items) if do_snapshot else (None, None)
    if data is None:
        data = find_verified_package(item, strict=True)
    if item["kind"] == "app":
        install_app(item, data)
    elif item["id"] == "weather":
        install_weather(data)
    elif item["id"] == "map":
        install_map(data)
    elif item["id"] == "voice":
        install_voice(data)
    else:
        raise AgentError("unknown_patch")
    invalidate_caches()
    return snapshot_with_email(items) if do_snapshot else (None, None)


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
    name = folder.rsplit("/", 1)[-1]
    control = "/pps/services/launcher/control"
    message = "msg::start\\ndat::%s\\nid::octobbtools\\n" % name
    command = "print \"%s\" > %s" % (message, control)
    uid = str(os.stat(control).st_uid)
    if subprocess.call(["/proc/boot/on", "-u", uid, "/bin/sh", "-c", command]) != 0:
        raise AgentError("open_failed")
    return emit({"ok": True, "error": "", "opened": item_id})


def main():
    if os.geteuid() != 0:
        return result(False, [], "root_required")
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    mkdir(BASE)
    mkdir(PACKAGES)
    if action == "email-status":
        return email_status_action()
    if action == "email-add":
        return email_add_action()
    items = load_catalog()
    if action == "inspect":
        rows, accounts = snapshot_with_email(items)
        return result(True, rows, "", accounts)
    if action == "install" and len(sys.argv) == 3:
        rows, accounts = install_one(items, sys.argv[2], force=False)
        return result(True, rows, "", accounts)
    if action == "reinstall" and len(sys.argv) == 3:
        rows, accounts = install_one(items, sys.argv[2], force=True)
        return result(True, rows, "", accounts)
    if action == "install-all":
        rows = snapshot(items)
        for row in rows:
            if row["kind"] == "tool":
                continue
            if row["state"] in ("absent", "upgrade"):
                # Skip optional external large app when not staged yet so bundled items install smoothly
                if not row.get("bundled") and not row.get("external_ready"):
                    continue
                install_one(items, row["id"], force=False, do_snapshot=False)
        rows, accounts = snapshot_with_email(items)
        return result(True, rows, "", accounts)
    if action == "open" and len(sys.argv) == 3:
        return open_item(items, sys.argv[2])
    return result(False, [], "bad_action")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AgentError as error:
        rows = []
        try:
            rows = snapshot(load_catalog())
        except Exception:
            rows = []
        sys.exit(result(False, rows, str(error)))
    except Exception as error:
        sys.exit(result(False, [], "agent_failed:%s" % error))
