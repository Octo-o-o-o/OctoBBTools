# Python 3.2. Clean up legacy OctoInstaller daemon, directories, addons, and boot hook.
# Preserves weather, map, voice, recorder, volte, browser, and user data.
import os
import shutil
import subprocess
import time


def remove_path(path):
    if not os.path.lexists(path):
        return
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    else:
        os.unlink(path)
    print("REMOVED", path)


# 1. Stop legacy root_helper.py processes (OctoBBTools v1.0.0.4 invokes /bin/__root directly via QProcess)
try:
    blob = subprocess.check_output(["/proc/boot/pidin", "ar"], stderr=subprocess.STDOUT).decode("utf-8", "replace")
except Exception:
    blob = ""
for line in blob.splitlines():
    if "root_helper.py" in line and "python" in line:
        pid = line.split()[0]
        if pid.isdigit():
            try:
                os.kill(int(pid), 15)
                print("STOPPED_HELPER", pid)
            except OSError:
                pass
time.sleep(0.3)

# 2. Remove legacy directories and deprecated root_helper daemon
remove_path("/var/octoinstaller")
remove_path("/accounts/1000/shared/misc/octoinstaller")
remove_path("/var/octobbtools/root_helper.py")
remove_path("/var/octobbtools/job.sh")
remove_path("/accounts/1000/shared/misc/octobbtools/job.in")
remove_path("/accounts/1000/shared/misc/octobbtools/job.out")
remove_path("/var/octobbtools/jobs")

# 3. Remove legacy octoinst-* staging addon dirs (NOT bb10-weather/map/voice/recorder/volte!)
addons = "/var/addons"
if os.path.isdir(addons):
    for name in sorted(os.listdir(addons)):
        if name.startswith("octoinst-"):
            remove_path(addons + "/" + name)

pps_upd = "/pps/system/installer/upd/current"
if os.path.isdir(pps_upd):
    for name in sorted(os.listdir(pps_upd)):
        if name.startswith("job.octoinst"):
            remove_path(pps_upd + "/" + name)

# 4. Strip legacy # octoinstaller-boot and deprecated # octobbtools-boot-start blocks from /var/rootdata/install.sh
hook_path = "/var/rootdata/install.sh"
if os.path.isfile(hook_path):
    raw = open(hook_path, "rb").read().decode("utf-8", "replace")
    if "octoinstaller-boot" in raw or "octobbtools-boot-start" in raw:
        out = []
        skip_mode = ""
        for line in raw.splitlines(True):
            stripped = line.strip()
            if not skip_mode:
                if stripped == "# octoinstaller-boot":
                    skip_mode = "legacy"
                    continue
                if stripped == "# octobbtools-boot-start":
                    skip_mode = "bounded"
                    continue
                out.append(line)
            elif skip_mode == "legacy":
                if stripped == "ENDHOOK":
                    skip_mode = ""
            elif skip_mode == "bounded":
                if stripped == "# octobbtools-boot-end":
                    skip_mode = ""
        cleaned = "".join(out).rstrip("\n") + "\n"
        tmp_path = hook_path + ".cleanup.tmp"
        handle = open(tmp_path, "wb")
        try:
            handle.write(cleaned.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            handle.close()
        try:
            os.chmod(tmp_path, 0o755)
        except OSError:
            pass
        os.rename(tmp_path, hook_path)
        try:
            subprocess.call(["/proc/boot/pathtrust", "!" + hook_path])
        except Exception:
            pass
        print("STRIPPED_DEPRECATED_BOOT_HOOKS")

# 5. Report any remaining legacy apps in /apps (BarDeploy -uninstallApp removes them cleanly)
legacy_apps = [
    name for name in sorted(os.listdir("/apps"))
    if name.startswith((
        "com.octolab.octoinstaller.",
        "com.octolab.bb10voice.",
        "com.octolab.octobbtools.",
        "com.octolab.bb10recorder.",
        "com.octolab.bb10volte.",
        "com.octolab.bb10browser.",
    ))
]
print("LEGACY_APPS_REMAINING", legacy_apps)
