# Python 3.2. Print installed app versions, patch states, self hashes, and legacy apps.
import hashlib
import os

NAMES = (
    "com.octoooo.bb10recorder",
    "com.octoooo.bb10volte",
    "com.octoooo.bb10auth",
    "com.octoooo.bb10browser",
)
LEGACY_PREFIXES = (
    "com.octolab.octoinstaller.",
    "com.octolab.bb10voice.",
    "com.octolab.octobbtools.",
    "com.octolab.bb10recorder.",
    "com.octolab.bb10volte.",
    "com.octolab.bb10browser.",
)
WEATHER_URL = b"http://127.0.0.1:8765/xxxxxxxxxxwidget/rimbb10/"
MAP_HOST_MARKER = b"704b5c4f7e7d666d74\x00\x00"

hook = open("/var/rootdata/install.sh", "rb").read() if os.path.isfile("/var/rootdata/install.sh") else b""

weather = False
folders = [name for name in os.listdir("/apps") if name.startswith("sys.weather.")]
if len(folders) == 1 and os.path.isfile("/var/bb10_weather/device/weather_shim.py") and os.path.isfile("/var/addons/bb10-weather/init/start.sh"):
    library = "/apps/" + folders[0] + "/native/lib/libweatherlib.so.1"
    if os.path.isfile(library):
        blob = open(library, "rb").read()
        weather = b"bb10-weather-boot2" in hook and blob.count(WEATHER_URL) == 3

maps = False
mfolders = [name for name in os.listdir("/apps") if name.startswith("com.tcs.maps.")]
if (
    len(mfolders) == 1
    and os.path.isfile("/var/bb10_map/device/map_shim.py")
    and os.path.isfile("/var/bb10_map/uninstall.sh")
    and os.path.isfile("/var/addons/bb10-map/init/start.sh")
):
    mlib = "/apps/" + mfolders[0] + "/native/libmaps.so.1.0.0"
    if os.path.isfile(mlib):
        mblob = open(mlib, "rb").read()
        maps = (
            b"bb10-map-boot-start" in hook
            and len(mblob) > 0x1CC8B5 + len(MAP_HOST_MARKER)
            and mblob[0x1CC8B5:0x1CC8B5 + len(MAP_HOST_MARKER)] == MAP_HOST_MARKER
        )

voice = (
    b"bb10-voice-boot-start" in hook
    and os.path.isfile("/accounts/1000/sysdata/asr/local_gateway.py")
    and os.path.isfile("/accounts/1000/sysdata/asr/edge_client.py")
    and os.path.isfile("/accounts/1000/sysdata/asr/point_dragon.py")
    and os.path.isfile("/accounts/1000/sysdata/asr/start_local.sh")
    and os.path.isfile("/var/addons/bb10-voice-input/init/start.sh")
)

print("WEATHER %s" % (1 if weather else 0))
print("MAP %s" % (1 if maps else 0))
print("VOICE %s" % (1 if voice else 0))

for prefix in NAMES:
    matches = [name for name in os.listdir("/apps") if name.startswith(prefix + ".")]
    version = ""
    if len(matches) == 1:
        raw = open("/apps/" + matches[0] + "/META-INF/MANIFEST.MF", "rb").read().decode("utf-8", "replace")
        for line in raw.splitlines():
            if line.startswith("Package-Version: "):
                version = line.split(": ", 1)[1].strip()
    print("APP %s %s" % (prefix, version))

for name in sorted(os.listdir("/apps")):
    for legacy in LEGACY_PREFIXES:
        if name.startswith(legacy):
            print("LEGACY %s" % name)

self_matches = [name for name in sorted(os.listdir("/apps")) if name.startswith("com.octoooo.octobbtools.")]
if len(self_matches) == 1:
    sf = self_matches[0]
    print("SELF_FOLDER %s" % sf)
    for rel in (
        "native/octobbtools",
        "native/assets/agent.py",
        "native/assets/catalog.json",
        "native/assets/main.qml",
        "native/assets/VoicePage.qml",
        "native/assets/EmailPage.qml",
        "native/assets/FontPage.qml",
        "native/assets/AboutPage.qml",
        "native/assets/icon.png",
        "native/assets/brand-mark.png",
        "native/assets/packages/weather",
        "native/assets/packages/map",
        "native/assets/packages/voice",
        "native/assets/packages/recorder",
        "native/assets/packages/volte",
        "native/assets/packages/auth",
    ):
        p = "/apps/" + sf + "/" + rel
        h = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.isfile(p) else ""
        print("SELF_HASH %s %s" % (rel, h))
