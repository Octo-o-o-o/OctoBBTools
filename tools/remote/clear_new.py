# Python 3.2. Remove unfinished install directories. Leave live applications untouched.
import os
import shutil

for name in os.listdir("/apps"):
    if name.startswith(".new."):
        shutil.rmtree("/apps/" + name)
        print("REMOVED", name)
print("LEFT", [name for name in os.listdir("/apps") if "octo" in name or name.startswith(".new")])
