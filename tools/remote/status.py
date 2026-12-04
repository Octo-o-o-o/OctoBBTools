# Python 3.2. Report OctoBBTools UI logs, daemons, and boot hook counts.
import os
import subprocess

BASE = "/accounts/1000/shared/misc/octobbtools"


def read_log(name):
    path = os.path.join(BASE, name)
    if os.path.isfile(path):
        return open(path, "rb").read().decode("utf-8", "replace")
    return "none"


print("MAIN", read_log("debug-main.txt"))
print("QML %s" % read_log("debug-qml.txt"))
print("UI %s" % read_log("debug-ui.txt"))
try:
    text = subprocess.check_output(["/usr/bin/pidin", "ar"], stderr=subprocess.STDOUT)
except Exception:
    text = b""
blob = text.decode("utf-8", "replace")
print("PROC %s" % ("yes" if "octobbtools" in blob else "no"))
for line in blob.splitlines():
    if any(tok in line for tok in ("octobbtools", "root_helper.py", "map_shim.py", "weather_shim.py", "local_gateway.py", "bb10browser")):
        print(line[:180])
print("ADDONS weather=%d map=%d voice=%d font=%d" % (
    1 if os.path.isfile("/var/addons/bb10-weather/init/start.sh") else 0,
    1 if os.path.isfile("/var/addons/bb10-map/init/start.sh") else 0,
    1 if os.path.isfile("/var/addons/bb10-voice-input/init/start.sh") else 0,
    1 if os.path.isfile("/var/addons/bb10-font/init/start.sh") else 0,
))
if os.path.isfile("/var/rootdata/install.sh"):
    hook = open("/var/rootdata/install.sh", "rb").read().decode("utf-8", "replace")
    print("HOOKS weather=%d map=%d voice=%d font=%d octobbtools=%d legacy_octoinst=%d" % (
        hook.count("bb10-weather-boot"),
        hook.count("bb10-map-boot-start"),
        hook.count("bb10-voice-boot-start"),
        hook.count("bb10-font-boot-start"),
        hook.count("octobbtools-boot-start"),
        hook.count("octoinstaller-boot"),
    ))
