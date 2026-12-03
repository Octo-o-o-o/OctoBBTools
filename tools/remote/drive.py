# Python 3.2. Copy the agent into place and replace this process with it.
import os
import shutil
import subprocess

SHARED = "/accounts/1000/shared/misc/octobbtools"
BASE = "/var/octobbtools"
os.umask(0o022)
if not os.path.isdir(BASE):
    os.mkdir(BASE, 0o700)
action = open(SHARED + "/action.txt").read().strip().split()
for name, mode in (("agent.py", 0o700), ("catalog.json", 0o600)):
    shutil.copyfile(SHARED + "/" + name, BASE + "/" + name)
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
