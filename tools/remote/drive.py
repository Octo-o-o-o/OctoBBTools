# Python 3.2. Copy the agent into place and replace this process with it.
import os
import shutil
import subprocess
import sys

folders = [name for name in os.listdir("/apps") if name.startswith("com.octoooo.octobbtools.")]
if len(folders) != 1:
    raise SystemExit("expected one installed OctoBBTools")
assets = "/apps/" + folders[0] + "/native/assets"
BASE = "/var/octobbtools"
os.umask(0o022)
if not os.path.isdir(BASE):
    os.mkdir(BASE, 0o700)
action = sys.argv[1:]
if len(action) != 1 or action[0] not in ("inspect", "install-all", "email-status", "font-status", "bar-status"):
    raise SystemExit("unsupported acceptance action")
for name, mode in (("agent.py", 0o700), ("catalog.json", 0o600)):
    shutil.copyfile(assets + "/" + name, BASE + "/" + name)
    os.chmod(BASE + "/" + name, mode)
subprocess.check_call(["/proc/boot/pathtrust", "!" + BASE + "/agent.py"])
os.execve(
    "/usr/bin/python3.2",
    ["/usr/bin/python3.2", "-B", BASE + "/agent.py"] + action,
    {
        "PYTHONHOME": "/usr",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PATH": "/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:/base/usr/bin",
        "LD_LIBRARY_PATH": "/proc/boot:/lib:/usr/lib:/lib/dll:/base/lib:/base/usr/lib:/usr/lib/qt4/lib",
        "PYTHONPATH": "/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload",
    },
)
