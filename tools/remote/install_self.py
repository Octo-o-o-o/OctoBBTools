# Python 3.2. Register the OctoBBTools BAR through /var/rootdata/installer.
import os
import shutil
import subprocess
import time

BASE = "/var/octobbtools"
SHARED = "/accounts/1000/shared/misc/octobbtools"
job = "job.octobbtools-self"
job_path = "/pps/system/installer/upd/current/" + job
if os.path.exists(job_path):
    os.unlink(job_path)
if not os.path.isdir(BASE):
    os.mkdir(BASE, 0o700)
target = BASE + "/self.zip"
shutil.copyfile(SHARED + "/self.zip", target)
os.chmod(target, 0o600)
exe = BASE + "/self-installer-" + str(int(time.time()))
shutil.copyfile("/var/rootdata/installer", exe)
os.chmod(exe, 0o700)
subprocess.check_call(["/proc/boot/pathtrust", "!" + exe])
log = open(BASE + "/self.log", "wb")
previous = os.umask(0o022)
try:
    process = subprocess.Popen([exe, target], stdout=log, stderr=log)
finally:
    os.umask(previous)
    log.close()
started = time.time()
values = ""
try:
    while time.time() - started < 180:
        if not os.path.exists(job_path):
            time.sleep(1)
            continue
        handle = os.open(job_path, os.O_RDONLY)
        try:
            values = os.read(handle, 65536).decode("utf-8", "replace")
        finally:
            os.close(handle)
        if "result::" in values:
            break
        if process.poll() not in (None, 0) and time.time() - started > 8:
            break
        time.sleep(1)
    if process.poll() is None:
        try:
            process.terminate()
            time.sleep(1)
            if process.poll() is None:
                process.kill()
        except Exception:
            pass
finally:
    for stale in (exe, target):
        try:
            if os.path.isfile(stale):
                os.unlink(stale)
        except OSError:
            pass
print("JOB %s" % job)
print(values.encode("ascii", "replace").decode("ascii"))
print("EXIT %s" % process.poll())
matches = [name for name in os.listdir("/apps") if name.startswith("com.octoooo.octobbtools.")]
folder = matches[0] if len(matches) == 1 else ""
if folder:
    native = "/apps/" + folder + "/native"
    for name in os.listdir(native):
        path = native + "/" + name
        if os.path.isfile(path) and os.stat(path).st_mode & 0o111:
            subprocess.check_call(["/proc/boot/pathtrust", "!" + path])
print("APPS", [name for name in os.listdir("/apps") if "octo" in name or name.startswith(".new")])
print("FOLDER %s" % folder)
