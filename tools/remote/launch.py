# Python 3.2. Ask the system launcher to open one installed folder.
import os

SHARED = "/accounts/1000/shared/misc/octobbtools"
folder = open(SHARED + "/launch_folder.txt").read().strip()
if "/" in folder or folder.startswith("."):
    raise SystemExit("bad folder")
text = ("msg::start\ndat::%s\nid::octobbtools\n" % folder).encode("ascii")
descriptor = os.open("/pps/services/launcher/control", os.O_WRONLY)
try:
    os.write(descriptor, text)
finally:
    os.close(descriptor)
print("LAUNCHED %s" % folder)
