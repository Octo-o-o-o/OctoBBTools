"""Optional helper: capture real 720x720 screenshots from an unlocked Q20 into real-shots/."""
import importlib.util
import os
import time
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "recordings" / "octobbtools-showcase" / "real-shots"
OUT.mkdir(parents=True, exist_ok=True)

spec_v = importlib.util.spec_from_file_location("voice_install", r"C:\LifeSpace\bb10-voice-input\phone\install_settings_app.py")
voice = importlib.util.module_from_spec(spec_v)
spec_v.loader.exec_module(voice)

spec_a = importlib.util.spec_from_file_location("accept_phones", str(ROOT / "tools" / "accept_phones.py"))
accept = importlib.util.module_from_spec(spec_a)
spec_a.loader.exec_module(accept)


def grab_screen(iface, local_path, tag):
    remote = "/accounts/1000/shared/misc/octo_cap.png"
    cmd = (
        "echo 'PATH=/proc/boot:/bin:/usr/bin:/sbin:/base/bin; export PATH; "
        f"rm -f {remote}; "
        "exec 3>>/pps/services/multimedia/screencapture/control; "
        "print -u3 \"msg::screenPhotoSave\"; "
        f"print -u3 \"dat::{remote}\"; "
        f"print -u3 \"id::{tag}\"; "
        "sleep 2; "
        f"ls -la {remote} 2>/dev/null || echo NO_FILE' | /base/bin/u_root"
    )
    _st, out, _err = voice.ssh(iface, cmd, timeout=30)
    if "NO_FILE" in out:
        print(f"SKIP {tag}: screen may be asleep/locked")
        return False
    tr = accept.connect(iface)
    try:
        sftp = paramiko.SFTPClient.from_transport(tr)
        sftp.get(remote, str(local_path))
        sftp.close()
    finally:
        tr.close()
    print(f"SAVED {local_path.name} ({local_path.stat().st_size} bytes)")
    return local_path.stat().st_size > 5000


def main():
    password = os.environ.get("BB10_DEV_PASSWORD", "")
    if not password:
        raise SystemExit("BB10_DEV_PASSWORD is required")
    iface = None
    for idx in voice.interfaces():
        info = voice.identify(idx)
        if info.get("kind") == "Q20":
            iface = idx
            break
    if iface is None:
        raise SystemExit("Q20 not found on USB")
    proxy = voice.InterfaceProxy(iface, (443, 4455))
    proxy.start()
    conn = None
    try:
        if not accept.ssh_works(iface):
            conn = accept.open_ssh(iface, password)
        for item, target in (("home", "q20_home.png"), ("weather", "q20_weather.png"), ("map", "q20_map.png"), ("browser", "q20_browser.png")):
            if item == "home":
                try:
                    accept.deploy_action(password, "-launchApp")
                except SystemExit:
                    pass
            elif item in ("weather", "map"):
                voice.ssh(
                    iface,
                    f"echo 'PYTHONHOME=/usr PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload "
                    f"/usr/bin/python3.2 -B /var/octobbtools/agent.py open {item}' | /base/bin/u_root",
                    timeout=30,
                )
            else:
                accept.write_note(iface, "open-request", item + "\n")
                try:
                    accept.deploy_action(password, "-launchApp")
                except SystemExit:
                    pass
            time.sleep(4.0)
            grab_screen(iface, OUT / target, item)
    finally:
        if conn is not None and conn.poll() is None:
            conn.terminate()
        proxy.close()


if __name__ == "__main__":
    main()
