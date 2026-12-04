"""Install OctoBBTools on connected Q10/Q20, migrate legacy OctoInstaller/Voice apps, and verify all 9 capabilities."""
import hashlib
import importlib.util
import json
import os
import shlex
import socket
import struct
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

import paramiko
from paramiko import RSAKey, Transport

ROOT = Path(__file__).resolve().parents[1]
VOICE = Path(r"C:\LifeSpace\bb10-voice-input\phone\install_settings_app.py")
spec = importlib.util.spec_from_file_location("voice_install", str(VOICE))
voice = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voice)

KEY = r"C:\LifeSpace\bb10-weather\private\bb10_dev"
SHARED = "/accounts/1000/shared/misc/octobbtools"

PACKAGES = {
    "com.octoooo.bb10recorder": "recorder",
    "com.octoooo.bb10volte": "volte",
    "com.octoooo.bb10auth": "auth",
    "com.octoooo.bb10browser": "browser",
}


def version_key(value):
    if not value:
        return None
    parts = str(value).split(".")
    if not parts or any(not part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    while len(numbers) < 4:
        numbers.append(0)
    return tuple(numbers[:4])


def connect(interface):
    sock = socket.socket()
    sock.setsockopt(socket.IPPROTO_IP, 31, struct.pack("!I", interface))
    sock.settimeout(300)
    sock.connect(("169.254.0.1", 22))
    transport = Transport(sock, strict_kex=False)
    transport.connect(username="devuser", pkey=RSAKey.from_private_key_file(KEY))
    return transport


def upload(interface, local, remote):
    transport = connect(interface)
    try:
        sftp = paramiko.SFTPClient.from_transport(transport)
        folder = remote.rsplit("/", 1)[0]
        parts = folder.split("/")
        current = ""
        for part in parts:
            if not part:
                continue
            current += "/" + part
            try:
                sftp.stat(current)
            except IOError:
                sftp.mkdir(current)
        sftp.put(str(local), remote)
        sftp.close()
    finally:
        transport.close()


def run_python(interface, local, remote_name, timeout, args=()):
    # QNX requires a file for root Python. Stage only repository probes in
    # a private devuser directory and remove them after the SSH call.
    if local.resolve() != (ROOT / "tools" / "remote" / Path(remote_name).name).resolve():
        raise ValueError("unexpected device probe")
    folder = "/accounts/devuser/.octobbtools-" + uuid.uuid4().hex
    remote = folder + "/probe.py"
    transport = connect(interface)
    try:
        with paramiko.SFTPClient.from_transport(transport) as sftp:
            sftp.mkdir(folder, mode=0o700)
            try:
                sftp.put(str(local), remote)
                invocation = (
                    "/proc/boot/pathtrust !%s && PYTHONHOME=/usr PYTHONDONTWRITEBYTECODE=1 "
                    "PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload "
                    "/usr/bin/python3.2 -B %s" % (remote, remote)
                )
                if args:
                    invocation += " " + " ".join(shlex.quote(arg) for arg in args)
                command = "print -r -- " + shlex.quote(invocation) + " | /base/bin/u_root"
                status, text, error = voice.ssh(interface, command, timeout=timeout)
            finally:
                try:
                    sftp.remove(remote)
                finally:
                    sftp.rmdir(folder)
    finally:
        transport.close()
    sys.stdout.write(text)
    if error.strip():
        sys.stdout.write(error[-1000:])
    if status != 0:
        raise SystemExit("remote command failed: %s" % status)
    return text


def write_note(interface, name, text):
    path = ROOT / "dist" / name
    path.write_text(text, encoding="ascii", newline="\n")
    upload(interface, path, SHARED + "/" + name)


def installed_versions(interface):
    text = run_python(interface, ROOT / "tools" / "remote" / "versions.py", "versions.py", 40)
    found = {}
    patches = {"weather": False, "map": False, "voice": False}
    legacy = []
    self_folder = ""
    self_hashes = {}
    for line in text.splitlines():
        if line.startswith("WEATHER "):
            patches["weather"] = line.split()[-1] == "1"
        elif line.startswith("MAP "):
            patches["map"] = line.split()[-1] == "1"
        elif line.startswith("VOICE "):
            patches["voice"] = line.split()[-1] == "1"
        elif line.startswith("APP "):
            parts = line.split()
            if len(parts) == 3:
                found[parts[1]] = parts[2]
            elif len(parts) == 2:
                found[parts[1]] = ""
        elif line.startswith("LEGACY "):
            legacy.append(line.split(" ", 1)[1].strip())
        elif line.startswith("SELF_FOLDER "):
            self_folder = line.split(" ", 1)[1].strip()
        elif line.startswith("SELF_HASH "):
            parts = line.split()
            if len(parts) == 3:
                self_hashes[parts[1]] = parts[2]
            elif len(parts) == 2:
                self_hashes[parts[1]] = ""
    return patches, found, legacy, self_folder, self_hashes


def self_bar_matches(self_folder, self_hashes):
    if not self_folder or not self_hashes:
        return False
    with zipfile.ZipFile(ROOT / "dist" / "octobbtools.bar") as archive:
        for rel, phone_hash in self_hashes.items():
            try:
                expected = hashlib.sha256(archive.read(rel)).hexdigest()
            except KeyError:
                return False
            if phone_hash != expected:
                return False
    return True


def install_self(interface, password):
    try:
        deploy_action(password, "-terminateApp")
    except SystemExit:
        pass
    try:
        voice.ssh(interface, "echo 'slay -f octobbtools >/dev/null 2>&1' | /base/bin/u_root", timeout=15)
    except Exception:
        pass
    time.sleep(1.5)
    deploy_action(password, "-installApp")
    _p, _v, _l, folder, hashes = installed_versions(interface)
    if not self_bar_matches(folder, hashes):
        raise SystemExit("installed toolkit files differ from candidate")
    return folder


def launch(interface, folder):
    write_note(interface, "launch_folder.txt", folder + "\n")
    run_python(interface, ROOT / "tools" / "remote" / "launch.py", "launch.py", 20)
    time.sleep(3)
    status, processes, error = voice.ssh(interface, "pidin ar", timeout=20)
    sys.stdout.write(error[-400:])
    return status == 0 and "octobbtools" in processes


def stage_external_if_needed(interface, catalog, versions):
    """Only stage non-bundled external packages (browser) if not already at catalog version.
    All 6 bundled items (weather, map, voice, recorder, volte, auth) install directly from OctoBBTools.bar!
    """
    by_id = dict((item["id"], item) for item in catalog["items"])
    needed = []
    for package_name, item_id in PACKAGES.items():
        if by_id[item_id].get("bundled"):
            continue
        phone_version = version_key(versions.get(package_name, ""))
        catalog_version = version_key(by_id[item_id]["version"])
        if phone_version is None or phone_version < catalog_version:
            needed.append(item_id)
    for item_id in needed:
        print("UPLOAD_EXTERNAL", item_id)
        upload(interface, ROOT / "dist" / "packages" / item_id, SHARED + "/" + item_id)
        write_note(interface, "stage_id.txt", item_id + "\n")
        run_python(interface, ROOT / "tools" / "remote" / "stage.py", "stage.py", 180)
    return needed


def run_agent(interface, action):
    timeout = 420 if action == "install-all" else 240
    return run_python(interface, ROOT / "tools" / "remote" / "drive.py", "drive.py", timeout, (action,))


def parse_agent_json(text):
    marker = "OCTO_JSON "
    idx = text.rfind(marker)
    if idx < 0:
        raise SystemExit("agent returned no OCTO_JSON")
    line = text[idx + len(marker):].splitlines()[0].strip()
    return json.loads(line)


def prime(port):
    probe = socket.socket()
    probe.settimeout(3)
    try:
        probe.connect(("127.0.0.1", port))
        probe.sendall(b"ping")
    except Exception as exc:
        print("prime", port, type(exc).__name__)
    finally:
        probe.close()


def ssh_works(interface):
    try:
        status, text, _error = voice.ssh(interface, "echo SSH_OK", timeout=12)
    except Exception as exc:
        print("ssh probe", type(exc).__name__)
        return False
    return status == 0 and "SSH_OK" in text


def authorize_key(interface, password):
    public_key = Path(r"C:\LifeSpace\bb10-weather\private\bb10_dev.pub")
    if not public_key.is_file():
        raise SystemExit("missing dev public key")
    command = voice.java_command(voice.NDK / "lib" / "Connect.jar", [
        "127.0.0.1", "-password", password, "-sshPublicKey", str(public_key),
    ])
    log_path = voice.ROOT / ".tools" / "connect.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(log_path, "w", encoding="utf-8", errors="replace")
    process = subprocess.Popen(command, stdout=log_handle, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 50
    try:
        while time.time() < deadline:
            log_handle.flush()
            raw = log_path.read_text(encoding="utf-8", errors="replace")
            if "ssh key successfully transferred" in raw or "Successfully connected" in raw:
                time.sleep(2)
                if ssh_works(interface):
                    print("SSH authorized")
                    return process
            if process.poll() is not None:
                break
            time.sleep(0.4)
    finally:
        log_handle.close()
        raw = log_path.read_text(encoding="utf-8", errors="replace")
        if password:
            raw = raw.replace(password, "(password)")
            log_path.write_text(raw, encoding="utf-8")
    print(raw[-500:])
    if process.poll() is None:
        process.terminate()
    raise SystemExit("dev key was not accepted")


def open_ssh(interface, password):
    last = "ssh did not open"
    for attempt in (1, 2, 3):
        for port in (443, 4455):
            prime(port)
            time.sleep(0.3)
        try:
            if ssh_works(interface):
                return None
            return authorize_key(interface, password)
        except SystemExit as exc:
            last = str(exc).replace(password, "(password)")
            print("connect attempt", attempt)
            print(last[-300:])
            time.sleep(2)
    raise SystemExit(last[-300:])


def deploy_action(password, action, extra_args=None):
    args = [action, "127.0.0.1"]
    if extra_args is None:
        args.append(str(ROOT / "dist" / "octobbtools.bar"))
    else:
        args.extend(extra_args)
    args.extend(["-password", password])
    command = voice.java_command(voice.NDK / "lib" / "BarDeploy.jar", args)
    result = subprocess.run(command, capture_output=True, timeout=180)
    text = (result.stdout + result.stderr).decode("utf-8", "replace")
    if password:
        text = text.replace(password, "(password)")
    sys.stdout.write(text[-1500:])
    if result.returncode != 0:
        raise SystemExit("%s failed\n%s" % (action, text[-500:]))


def uninstall_legacy_apps(interface, password, legacy_folders):
    try:
        voice.ssh(interface, "echo 'slay -f octoinstaller bb10voice octobbtools >/dev/null 2>&1' | /base/bin/u_root", timeout=15)
    except Exception:
        pass
    time.sleep(2)
    for fullname in legacy_folders:
        print("UNINSTALL_LEGACY", fullname)
        try:
            deploy_action(password, "-uninstallApp", ["-package-fullname", fullname])
        except SystemExit as exc:
            print("UNINSTALL_WARN", fullname, str(exc)[-300:])


def reset_dev_agent(interface, password):
    try:
        voice.ssh(interface, "echo 'slay qconn' | /base/bin/u_root", timeout=15)
    except Exception as exc:
        print("qconn", type(exc).__name__)
    time.sleep(2)
    return authorize_key(interface, password)


def launch_until_ready(interface, password):
    try:
        deploy_action(password, "-launchApp")
        return None
    except SystemExit as exc:
        message = str(exc)
        if "application is opening" not in message and "application is closing" not in message:
            raise
        print("reset dev agent")
        held = reset_dev_agent(interface, password)
        try:
            deploy_action(password, "-launchApp")
        except SystemExit:
            if held is not None and held.poll() is None:
                held.terminate()
            raise
        return held


def open_companion_app(interface, password, item_id, invoke_target, proc_name):
    try:
        deploy_action(password, "-terminateApp")
    except SystemExit as exc:
        print(str(exc)[-200:])
    time.sleep(3)
    write_note(interface, "debug-ui.txt", "")
    write_note(interface, "debug-main.txt", "")
    write_note(interface, "open-request", item_id + "\n")
    held = None
    try:
        held = launch_until_ready(interface, password)
    except SystemExit as exc:
        print(str(exc)[-300:])
        return False
    marker = "invoke-sent " + invoke_target
    for _ in range(12):
        time.sleep(3)
        status, ui, ui_error = voice.ssh(
            interface, "cat /accounts/1000/shared/misc/octobbtools/debug-ui.txt", timeout=20)
        proc_status, processes, proc_error = voice.ssh(interface, "pidin ar", timeout=20)
        sys.stdout.write(ui_error[-200:])
        sys.stdout.write(proc_error[-200:])
        if status == 0 and proc_status == 0 and marker in ui and proc_name in processes:
            # Wait briefly to verify the process does not immediately crash after QML load
            time.sleep(2)
            p2_status, p2_procs, _ = voice.ssh(interface, "pidin ar", timeout=20)
            if p2_status == 0 and proc_name in p2_procs:
                if held is not None and held.poll() is None:
                    held.terminate()
                return True
    if held is not None and held.poll() is None:
        held.terminate()
    return False


def open_browser(interface, password):
    return open_companion_app(interface, password, "browser", "com.octoooo.bb10browser.open", "bb10browser")


def open_authenticator(interface, password):
    ok = open_companion_app(interface, password, "auth", "com.octoooo.bb10auth.open", "bb10auth")
    if not ok:
        try:
            _st, log_txt, _err = voice.ssh(
                interface,
                "echo 'cat /accounts/1000/appdata/com.octoooo.bb10auth.*/data/last-qml-error.log 2>/dev/null || true' | /base/bin/u_root",
                timeout=15,
            )
            if log_txt.strip():
                print("AUTH_QML_ERROR_LOG:\n" + log_txt.strip())
        except Exception:
            pass
    return ok


def verify_weather_http(interface):
    cmd = (
        "PYTHONHOME=/usr PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload "
        "/usr/bin/python3.2 -c \"import urllib.request, xml.etree.ElementTree as ET; "
        "url = 'http://127.0.0.1:8765/widget/rimbb10/city-find.asp?location=%E4%B8%8A%E6%B5%B7'; "
        "root = ET.fromstring(urllib.request.urlopen(url, timeout=15).read()); "
        "ns = '{http://www.accuweather.com}'; cities = root.find(ns + 'citylist'); "
        "rows = cities.findall(ns + 'location'); "
        "count = int(cities.get('us')) + int(cities.get('intl')); "
        "print('HAS_CITY', 0 < len(rows) == count and "
        "all(r.get('city') and r.get('location', '').startswith('cityId:') for r in rows))\""
    )
    status, text, err = voice.ssh(interface, cmd, timeout=20)
    sys.stdout.write("WEATHER_HTTP: " + text)
    if err.strip():
        sys.stdout.write(err[-400:])
    return status == 0 and "HAS_CITY True" in text


def verify_voice_http(interface):
    cmd = (
        "PYTHONHOME=/usr PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload "
        "/usr/bin/python3.2 -c \"import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8766/settings.json', timeout=5).read().decode('utf-8'))\""
    )
    status, text, err = voice.ssh(interface, cmd, timeout=15)
    try:
        settings = json.loads(text)
    except ValueError:
        settings = {}
    ok = status == 0 and isinstance(settings, dict) and settings.get("ok") is True
    print("VOICE_HTTP:", ok)
    return ok


def verify_map_http(interface):
    cmd = (
        "PYTHONHOME=/usr PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload "
        "/usr/bin/python3.2 -c \"import urllib.request; d = urllib.request.urlopen('http://127.0.0.1:8768/mat/day', timeout=5).read(); print('MAT_LEN', len(d))\""
    )
    status, text, err = voice.ssh(interface, cmd, timeout=15)
    sys.stdout.write("MAP_HTTP: " + text)
    if err.strip():
        sys.stdout.write(err[-400:])
    size = text.strip().split()
    return status == 0 and len(size) == 2 and size[0] == "MAT_LEN" and size[1].isdigit() and int(size[1]) > 0


def one_phone(info, password, catalog, proxy=None, connect_process=None):
    interface = info["interface"]
    print("=== PHONE", info["kind"], "if", interface, "===")
    if proxy is None:
        proxy = voice.InterfaceProxy(interface, (4455, 443))
        proxy.start()
    try:
        if connect_process is None and not ssh_works(interface):
            connect_process = open_ssh(interface, password)
        patches, versions, legacy, self_folder, self_hashes = installed_versions(interface)
        print("BEFORE", info["kind"], "patches=", patches, "apps=", versions, "legacy=", legacy)
        if legacy:
            uninstall_legacy_apps(interface, password, legacy)
            time.sleep(2)
            run_python(interface, ROOT / "tools" / "remote" / "cleanup_legacy.py", "cleanup_legacy.py", 30)
        if self_bar_matches(self_folder, self_hashes):
            folder = self_folder
            print("SELF_UP_TO_DATE", info["kind"], folder)
        else:
            folder = install_self(interface, password)
            print("INSTALLED", info["kind"], folder)
        needed = stage_external_if_needed(interface, catalog, versions)
        print("STAGED_EXTERNAL", info["kind"], needed)

        # Run inspect & install-all through agent.py (all 6 bundled items come straight from OctoBBTools.bar!)
        inspect_data = parse_agent_json(run_agent(interface, "inspect"))
        if not inspect_data.get("ok"):
            raise SystemExit("%s inspect failed: %s" % (info["kind"], inspect_data))
        install_data = parse_agent_json(run_agent(interface, "install-all"))
        if not install_data.get("ok"):
            raise SystemExit("%s install-all failed: %s" % (info["kind"], install_data))
        by_id = dict((row["id"], row) for row in install_data.get("items", []))
        for item_id in ("weather", "map", "voice", "recorder", "volte", "auth", "browser"):
            st = by_id.get(item_id, {}).get("state")
            if st not in ("installed", "newer_on_phone"):
                raise SystemExit("%s item %s not installed: %s" % (info["kind"], item_id, by_id.get(item_id)))
        if by_id.get("email", {}).get("state") != "ready":
            raise SystemExit("%s email tool not ready: %s" % (info["kind"], by_id.get("email")))
        if by_id.get("font", {}).get("state") != "ready":
            raise SystemExit("%s font tool not ready: %s" % (info["kind"], by_id.get("font")))

        bar_data = parse_agent_json(run_agent(interface, "bar-status"))
        if not bar_data.get("ok"):
            raise SystemExit("%s bar-status failed" % info["kind"])

        # Verify built-in Email PIM & System Font status queries
        email_data = parse_agent_json(run_agent(interface, "email-status"))
        if not email_data.get("ok"):
            raise SystemExit("%s email-status failed: %s" % (info["kind"], email_data))
        print("EMAIL_ACCOUNTS", info["kind"], len(email_data.get("accounts", [])))
        font_data = parse_agent_json(run_agent(interface, "font-status"))
        if not font_data.get("ok"):
            raise SystemExit("%s font-status failed: %s" % (info["kind"], font_data))
        print("FONT_ACTIVE", info["kind"], bool((font_data.get("summary") or {}).get("active")))

        # Verify built-in Weather, Voice & Map local daemons
        if not verify_weather_http(interface):
            raise SystemExit("%s weather HTTP city-find check failed" % info["kind"])
        if not verify_voice_http(interface):
            raise SystemExit("%s voice HTTP settings check failed" % info["kind"])
        if not verify_map_http(interface):
            raise SystemExit("%s map HTTP material check failed" % info["kind"])

        # Verify clean /var/rootdata/install.sh (ZERO early __root hooks!) and native /var/addons boot starters
        final_status = run_python(interface, ROOT / "tools" / "remote" / "status.py", "status.py", 30)
        if "HOOKS weather=0 map=0 voice=0 font=0 octobbtools=0 legacy_octoinst=0" not in final_status:
            raise SystemExit("%s unexpected legacy /var/rootdata/install.sh hooks:\n%s" % (info["kind"], final_status))
        if "ADDONS weather=1 map=1 voice=1" not in final_status:
            raise SystemExit("%s missing native /var/addons boot starters:\n%s" % (info["kind"], final_status))
        _p, _v, legacy_after, _sf, _sh = installed_versions(interface)
        if legacy_after:
            print("LEGACY_PENDING_DISMISS", info["kind"], legacy_after)

        # Launch UI and verify Cascades scene (note: first run on a new Package-Id shows OS permission prompt until user taps Allow)
        try:
            deploy_action(password, "-terminateApp")
        except SystemExit:
            pass
        for log in ("debug-main.txt", "debug-qml.txt"):
            write_note(interface, log, "")
        launch(interface, folder)
        try:
            replacement = launch_until_ready(interface, password)
            if replacement is not None:
                connect_process = replacement
        except SystemExit as exc:
            print("UI_LAUNCH_NOTE", info["kind"], str(exc)[-240:])
        time.sleep(3)
        status_text = run_python(interface, ROOT / "tools" / "remote" / "status.py", "status.py", 30)
        if "QML load" in status_text:
            raise SystemExit("%s QML failed to load:\n%s" % (info["kind"], status_text))
        if "scene" in status_text.splitlines() and "no-scene" not in status_text.splitlines():
            print("UI", info["kind"], "scene OK")
            if open_authenticator(interface, password):
                print("OPEN", info["kind"], "auth OK")
            else:
                raise SystemExit("%s authenticator did not stay open" % info["kind"])
            if open_browser(interface, password):
                print("OPEN", info["kind"], "browser OK")
            else:
                raise SystemExit("%s browser did not stay open" % info["kind"])
        else:
            raise SystemExit("%s Cascades scene unconfirmed; check unlock and first-run permissions" % info["kind"])
        print("=== READY", info["kind"], "===")
    finally:
        if connect_process is not None and connect_process.poll() is None:
            connect_process.terminate()
        if proxy is not None:
            proxy.close()


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    password = os.environ.get("BB10_DEV_PASSWORD", "")
    if not password:
        raise SystemExit("BB10_DEV_PASSWORD is required")
    bar = ROOT / "dist" / "octobbtools-install.zip"
    catalog_path = ROOT / "app" / "native" / "assets" / "catalog.json"
    if not bar.is_file() or not catalog_path.is_file():
        raise SystemExit("run python app/build_app.py first")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    candidates = []
    for index in voice.interfaces():
        info = voice.identify(index)
        if info.get("kind") in ("Q10", "Q20", "Passport"):
            print("IF", index, info.get("kind"))
            candidates.append((index, info))
        elif voice.port_open(index, 4455):
            print("IF", index, "dev-port-4455-open (will authorize)")
            candidates.append((index, None))
        else:
            print("IF", index, info.get("kind") or info.get("error"))
    if not candidates:
        raise SystemExit("no BB10 developer-mode phones found on USB")
    done = []
    for index, info in candidates:
        if only and info is not None and info.get("kind") != only:
            continue
        proxy = voice.InterfaceProxy(index, (443, 4455))
        proxy.start()
        process = None
        try:
            if not ssh_works(index):
                process = authorize_key(index, password)
            if info is None:
                info = voice.identify(index)
                print("IF", index, "identified", info.get("kind") or info.get("error"))
            kind = info.get("kind")
            if kind not in ("Q10", "Q20", "Passport") or (only and kind != only):
                if process is not None and process.poll() is None:
                    process.terminate()
                proxy.close()
                continue
        except Exception:
            if process is not None and process.poll() is None:
                process.terminate()
            proxy.close()
            raise
        # one_phone takes ownership of proxy and process and closes them in finally
        one_phone(info, password, catalog, proxy, process)
        done.append(kind)
    if only and only not in done:
        raise SystemExit("phone not found: %s (processed: %s)" % (only, done))
    if not done:
        raise SystemExit("no Q10/Q20/Passport phones were processed")
    print("ALL_PHONES_READY", sorted(done))


if __name__ == "__main__":
    main()
