# Python 3.2. Copy one staged package into the private package directory.
import os
import shutil

SHARED = "/accounts/1000/shared/misc/octobbtools"
item = open(SHARED + "/stage_id.txt").read().strip()
if not item.replace("-", "").isalnum():
    raise SystemExit("bad item")
base = "/var/octobbtools/packages"
if not os.path.isdir("/var/octobbtools"):
    os.mkdir("/var/octobbtools", 0o700)
if not os.path.isdir(base):
    os.mkdir(base, 0o700)
target = base + "/" + item
shutil.copyfile(SHARED + "/" + item, target)
os.chmod(target, 0o600)
print("STAGED %s %s" % (item, os.path.getsize(target)))
