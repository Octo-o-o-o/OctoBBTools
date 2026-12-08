"""Build the pinned OctoBBTools catalog and package payloads."""
from __future__ import print_function

import hashlib
import io
import os
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEATHER = Path(r"C:\LifeSpace\bb10-weather-repair")
MAPS = Path(r"C:\LifeSpace\bb10-map-repair")
VOICE = Path(r"C:\LifeSpace\bb10-voice-input\phone")

SOURCES = (
    {
        "id": "weather",
        "title": "系统天气",
        "section": "system",
        "kind": "patch",
        "bundled": True,
        "invoke_target": "sys.weather.app",
        "path": None,
    },
    {
        "id": "map",
        "title": "系统地图",
        "section": "system",
        "kind": "patch",
        "bundled": True,
        "invoke_target": "",
        "path": None,
    },
    {
        "id": "voice",
        "title": "语音输入",
        "section": "system",
        "kind": "patch",
        "bundled": True,
        "invoke_target": "",
        "path": None,
    },
    {
        "id": "email",
        "title": "系统邮箱",
        "section": "system",
        "kind": "tool",
        "bundled": True,
        "invoke_target": "",
        "path": None,
    },
    {
        "id": "font",
        "title": "系统字体",
        "section": "system",
        "kind": "tool",
        "bundled": True,
        "invoke_target": "",
        "path": None,
    },
    {
        "id": "bar",
        "title": "安装 BAR",
        "section": "system",
        "kind": "tool",
        "bundled": True,
        "invoke_target": "",
        "path": None,
    },
    {
        "id": "recorder",
        "title": "通话录音",
        "section": "app",
        "kind": "app",
        "bundled": True,
        "invoke_target": "com.octoooo.bb10recorder.open",
        "path": Path(r"C:\LifeSpace\bbq10\opensource\bb10-call-recorder\assets\mobile\bb10-call-recorder.bar"),
    },
    {
        "id": "volte",
        "title": "BB10 VoLTE",
        "section": "app",
        "kind": "app",
        "bundled": True,
        "invoke_target": "com.octoooo.bb10volte.open",
        "path": Path(r"C:\LifeSpace\bbq10\opensource\q10-unicom-volte\assets\mobile\bb10-volte.bar"),
    },
    {
        "id": "auth",
        "title": "BB10 验证器",
        "section": "app",
        "kind": "app",
        "bundled": True,
        "invoke_target": "com.octoooo.bb10auth.open",
        "path": Path(r"C:\LifeSpace\bb10-authenticator\dist\bb10-authenticator.bar"),
    },
    {
        "id": "browser",
        "title": "BB-Chromium",
        "section": "app",
        "kind": "app",
        "bundled": False,
        "external_filename": "bb10-browser.bar",
        "invoke_target": "com.octoooo.bb10browser.open",
        "pinned_version": "2.2.0.5",
        "pinned_sha256": "5dd3bb9b371fae13ffafabcfa277ac0ea681a6538f75e4b59bf8c5e8ffef20ec",
        "fallback_path": ROOT / "dist" / "packages" / "browser",
        "path": Path(r"C:\LifeSpace\bb10-browser-repair\dist\bb10-browser.bar"),
    },
)

WEATHER_FILES = (
    "install.sh",
    "device/weather_shim.py",
    "device/start.sh",
    "device/patch_lib.py",
    "device/boot_hook.sh",
)

MAP_FILES = (
    "install.sh",
    "uninstall.sh",
    "device/map_shim.py",
    "device/patch_host.py",
    "device/set_prefs.py",
    "device/start.sh",
)

VOICE_SOURCE_FILES = (
    ("phone/local_gateway.py", "local_gateway.py"),
    ("phone/edge_client.py", "edge_client.py"),
    ("phone/point_dragon.py", "point_dragon.py"),
    ("phone/start_local.sh", "start_local.sh"),
    ("phone/addon-start.sh", "addon-start.sh"),
)

VOICE_FILES = ("install.sh",) + tuple(dest for dest, _src in VOICE_SOURCE_FILES)

VOICE_INSTALL_SH = """#!/bin/sh
# Install the BlackBerry 10 on-device dictation gateway and Dragon redirect.
# Preserves any existing /accounts/1000/sysdata/asr/config.json and deepseek.key.

PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:$PATH
export PATH
umask 022
export PYTHONHOME=/usr
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload

HERE=$(CDPATH= cd "$(dirname "$0")" && pwd)
BASE=/accounts/1000/sysdata/asr

if [ ! -x /usr/bin/python3.2 ]; then
    echo "missing /usr/bin/python3.2"
    exit 1
fi
if [ ! -x /proc/boot/pathtrust ]; then
    echo "missing /proc/boot/pathtrust"
    exit 1
fi

mkdir -p "$BASE" "$BASE/i18n" /var/addons/bb10-voice-input/init
chmod 755 "$BASE" "$BASE/i18n" /var/addons /var/addons/bb10-voice-input /var/addons/bb10-voice-input/init
chmod 644 "$BASE"/prompts-*.cfg 2>/dev/null || true

cp "$HERE/phone/local_gateway.py" "$BASE/local_gateway.py"
cp "$HERE/phone/edge_client.py" "$BASE/edge_client.py"
cp "$HERE/phone/point_dragon.py" "$BASE/point_dragon.py"
cp "$HERE/phone/start_local.sh" "$BASE/start_local.sh"
cp "$HERE/phone/i18n/"*.json "$BASE/i18n/"
cp "$HERE/phone/addon-start.sh" /var/addons/bb10-voice-input/init/start.sh

chmod 644 "$BASE/local_gateway.py" "$BASE/edge_client.py" "$BASE/point_dragon.py" "$BASE/i18n/"*.json
chmod 755 "$BASE/start_local.sh" /var/addons/bb10-voice-input/init/start.sh

/proc/boot/pathtrust "!$BASE/local_gateway.py" || exit 1
/proc/boot/pathtrust "!$BASE/edge_client.py" || exit 1
/proc/boot/pathtrust "!$BASE/point_dragon.py" || exit 1
/proc/boot/pathtrust "!$BASE/start_local.sh" || exit 1
/proc/boot/pathtrust "!/var/addons/bb10-voice-input/init/start.sh" || exit 1

# Stop old voice gateway instances cleanly before starting the updated copy
for pattern in "[a]sr/start_local.sh" "[l]ocal_gateway.py"; do
    pidin ar | grep "$pattern" | awk '{print $1}' | while read old_pid; do
        [ -n "$old_pid" ] && kill -9 "$old_pid"
    done
done
rm -rf "$BASE/service.lock"
sleep 1

# Autoroot V4 btool natively starts /var/addons/bb10-voice-input/init/start.sh
# AFTER unlocking pathtrust and trusting root helpers.
# Strip any legacy /var/rootdata/install.sh hook so root helpers are never invoked early.
if [ -f /var/rootdata/install.sh ] && grep -q "^# bb10-voice-boot-start" /var/rootdata/install.sh 2>/dev/null; then
    tmp_hook="$BASE/install.sh.new"
    if awk 'BEGIN{skip=0} {sub(/\\r$/,"")} /^# bb10-voice-boot-start/{skip=1;next} /^# bb10-voice-boot-end/{skip=0;next} !skip{print}' \\
        /var/rootdata/install.sh > "$tmp_hook" \\
        && [ -s "$tmp_hook" ] \\
        && grep -qE "(ANDROID_PLAYER|start-android-core\\.sh)" "$tmp_hook"; then
        cat "$tmp_hook" > /var/rootdata/install.sh
        /proc/boot/pathtrust "!/var/rootdata/install.sh" 2>/dev/null || true
    fi
    rm -f "$tmp_hook"
fi

/bin/sh "$BASE/start_local.sh" </dev/null >> "$BASE/boot.log" 2>&1

wait_i=0
while [ "$wait_i" -lt 15 ]; do
    if pidin ar | grep -q "[l]ocal_gateway.py"; then
        echo "VOICE_INSTALLED"
        exit 0
    fi
    sleep 1
    wait_i=$((wait_i + 1))
done
echo "voice gateway did not start"
exit 1
"""

INVOKE_PATCH = {
    "recorder": (
        "BB10 通话录音",
        "com.octoooo.bb10recorder.open",
        "BB10 通话录音",
        "native/assets/icon.png",
        "actions=bb.action.OPEN;types=*;uris=bb10recorder://;",
    ),
    "volte": (
        "BB10 VoLTE",
        "com.octoooo.bb10volte.open",
        "BB10 VoLTE",
        "native/assets/icon.png",
        "actions=bb.action.OPEN;types=*;uris=bb10volte://;",
    ),
    "auth": (
        "BB10 验证器",
        "com.octoooo.bb10auth.open",
        "BB10 验证器",
        "native/assets/icon.png",
        "actions=bb.action.OPEN;types=*;uris=bb10auth://;",
    ),
    "browser": (
        "BB-Chromium",
        "com.octoooo.bb10browser.open",
        "BB-Chromium",
        "{114x114}native/assets/icon.png",
        "actions=bb.action.OPEN,bb.action.VIEW;types=*;uris=http://,https://;",
    ),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    data = Path(path).read_bytes()
    if not data:
        raise ValueError("empty file: %s" % path)
    return data


def manifest_headers(raw):
    values = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        if ": " not in line or line.startswith(" "):
            continue
        key, value = line.split(": ", 1)
        if key.startswith(("Package-", "Application-")) and key not in values:
            values[key] = value.strip()
    return values


def ensure_invoke_target(data, entry_name, target_key, label, icon, uri_filter):
    """The toolchain packager drops invoke-target XML. The phone registers the manifest fields."""
    marker = ("Invoke-Target-Key: %s" % target_key).encode("utf-8")
    source = zipfile.ZipFile(io.BytesIO(data))
    try:
        if marker in source.read("META-INF/MANIFEST.MF"):
            return data
        buffer = io.BytesIO()
        patched = zipfile.ZipFile(buffer, "w")
        try:
            for info in source.infolist():
                payload = source.read(info.filename)
                if info.filename == "META-INF/MANIFEST.MF":
                    text = payload.decode("utf-8")
                    newline = "\r\n" if "\r\n" in text else "\n"
                    text = text.replace("\r\n", "\n")
                    entry_match = re.search(r"^Entry-Point-Name:[^\n]*\n", text, re.M)
                    if not entry_match or "\nArchive-Asset-Name:" not in text:
                        raise ValueError("manifest has no entry point: %s" % entry_name)
                    if "Entry-Point-Key: e1\n" not in text:
                        text = text.replace(entry_match.group(0), entry_match.group(0) + "Entry-Point-Key: e1\n", 1)
                    invoke = (
                        "\nInvoke-Target-Key: %s\n"
                        "Invoke-Target-Label: %s\n"
                        "Invoke-Target-Icon: %s\n"
                        "Invoke-Target-Entry-Point-Ref: e1\n"
                        "Invoke-Target-Type: application\n"
                        "Invoke-Target-Filter: %s\n\n"
                    ) % (target_key, label, icon, uri_filter)
                    text = text.replace("\nArchive-Asset-Name:", invoke + "Archive-Asset-Name:", 1)
                    if newline != "\n":
                        text = text.replace("\n", newline)
                    payload = text.encode("utf-8")
                patched.writestr(info, payload)
        finally:
            patched.close()
        return buffer.getvalue()
    finally:
        source.close()


def bar_identity(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        header = manifest_headers(archive.read("META-INF/MANIFEST.MF"))
    name = header.get("Package-Name", "")
    version = header.get("Package-Version", "")
    if not name.startswith("com.octoooo.") or not version:
        raise ValueError("BAR identity is incomplete")
    return {"package_name": name, "version": version}


def zip_entry(name, data):
    info = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info, data


def weather_payload():
    files = {}
    ordered = list(WEATHER_FILES)
    for name in WEATHER_FILES:
        files[name] = read_bytes(WEATHER / name.replace("/", os.sep)).replace(b"\r\n", b"\n")
    for p in sorted((WEATHER / "device" / "i18n").glob("*.json")):
        arc = "device/i18n/%s" % p.name
        ordered.append(arc)
        files[arc] = read_bytes(p).replace(b"\r\n", b"\n")
    script = files["install.sh"]
    if b"/var/addons/bb10-weather/init/start.sh" not in script:
        raise ValueError("weather install.sh missing /var/addons starter")
    if b"__root" in script or b"u_root" in script or b'cat >> "$tmp_hook"' in script:
        raise ValueError("weather install.sh must not inject root helper hooks into /var/rootdata/install.sh")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ordered:
            info, data = zip_entry(name, files[name])
            archive.writestr(info, data)
    return buffer.getvalue()


def map_payload():
    files = {}
    ordered = list(MAP_FILES)
    for name in MAP_FILES:
        source = ROOT / "tools/map/map_shim.py" if name == "device/map_shim.py" else MAPS / name
        files[name] = read_bytes(source).replace(b"\r\n", b"\n")
    for p in sorted((ROOT / "tools" / "map" / "i18n").glob("*.json")):
        arc = "i18n/%s" % p.name
        ordered.append(arc)
        files[arc] = read_bytes(p).replace(b"\r\n", b"\n")
    script = files["install.sh"]
    if b"/var/addons/bb10-map/init/start.sh" not in script:
        raise ValueError("map install.sh missing /var/addons starter")
    if b"__root" in script or b"u_root" in script or b'cat >> "$tmp_hook"' in script:
        raise ValueError("map install.sh must not inject root helper hooks into /var/rootdata/install.sh")
    if b"/radio/" in script:
        raise ValueError("map install.sh must not touch /radio/")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ordered:
            info, data = zip_entry(name, files[name])
            archive.writestr(info, data)
    return buffer.getvalue()


def voice_payload():
    files = {"install.sh": VOICE_INSTALL_SH.replace("\r\n", "\n").encode("utf-8")}
    ordered = list(VOICE_FILES)
    for dest, src in VOICE_SOURCE_FILES:
        files[dest] = read_bytes(VOICE / src).replace(b"\r\n", b"\n")
    for p in sorted((VOICE / "i18n").glob("*.json")):
        arc = "phone/i18n/%s" % p.name
        ordered.append(arc)
        files[arc] = read_bytes(p).replace(b"\r\n", b"\n")
    script = files["install.sh"]
    if b"/var/addons/bb10-voice-input/init/start.sh" not in script:
        raise ValueError("voice install.sh missing /var/addons starter")
    if b"__root" in script or b"u_root" in script or b'cat >> "$tmp_hook"' in script:
        raise ValueError("voice install.sh must not inject root helper hooks into /var/rootdata/install.sh")
    if b"/radio/" in script:
        raise ValueError("voice install.sh must not touch /radio/")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ordered:
            info, data = zip_entry(name, files[name])
            archive.writestr(info, data)
    return buffer.getvalue()


def installer_zip(package_id, title, version, bar):
    manifest = (
        "Package-Id: %s\nPackage-Name: %s\nPackage-Version: %s\n"
        % (package_id, title, version)
    ).encode("ascii")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in (("MANIFEST", manifest), ("pkg.bar", bar)):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return buffer.getvalue()


def catalog_items():
    items = []
    blobs = {}
    for source in SOURCES:
        item = {
            "id": source["id"],
            "title": source["title"],
            "section": source["section"],
            "kind": source["kind"],
            "bundled": bool(source["bundled"]),
            "invoke_target": source["invoke_target"],
        }
        if source.get("external_filename"):
            item["external_filename"] = source["external_filename"]
        if source["kind"] == "tool":
            item["sha256"] = ""
            item["size"] = 0
            items.append(item)
            continue
        if source["kind"] == "patch":
            if source["id"] == "weather":
                data = weather_payload()
            elif source["id"] == "map":
                data = map_payload()
            elif source["id"] == "voice":
                data = voice_payload()
            else:
                raise ValueError("unknown patch source: %s" % source["id"])
            identity = {}
        else:
            pinned = source.get("pinned_version")
            fallback = source.get("fallback_path")
            data = None
            identity = None
            if source["path"] is not None and Path(source["path"]).is_file():
                cand = read_bytes(source["path"])
                if source["id"] in INVOKE_PATCH:
                    cand = ensure_invoke_target(cand, *INVOKE_PATCH[source["id"]])
                cand_id = bar_identity(cand)
                if not pinned or (cand_id["version"] == pinned and sha256(cand) == source["pinned_sha256"]):
                    data = cand
                    identity = cand_id
            if data is None and fallback is not None and Path(fallback).is_file():
                cand = read_bytes(fallback)
                if source["id"] in INVOKE_PATCH:
                    cand = ensure_invoke_target(cand, *INVOKE_PATCH[source["id"]])
                cand_id = bar_identity(cand)
                if not pinned or (cand_id["version"] == pinned and sha256(cand) == source["pinned_sha256"]):
                    data = cand
                    identity = cand_id
            if data is None:
                raise ValueError(
                    "missing matching BAR for %s (pinned=%s)" % (source["id"], pinned or "any")
                )
        item["sha256"] = sha256(data)
        item["size"] = len(data)
        item.update(identity)
        items.append(item)
        blobs[source["id"]] = data
    return {"schema": 2, "items": items}, blobs
