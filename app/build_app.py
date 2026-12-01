"""Build the OctoBBTools BAR with the pinned BB10 toolchain."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "app" / "native"
sys.path.insert(0, str(ROOT / "tools"))
import package_lib

IMAGE = (
    "ghcr.io/xiazy/blackberry10-toolchain"
    "@sha256:60ce49510a37ed92368cca010bbaabf97b12d209b9fab179e8491b266bb2578f"
)


def docker(*args):
    command = [
        "docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "-v", str(SOURCE) + ":/src", "-w", "/src", IMAGE,
    ]
    command.extend(args)
    subprocess.run(command, check=True)


def main():
    assets = SOURCE / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    pycache = assets / "__pycache__"
    if pycache.exists():
        shutil.rmtree(pycache)
    catalog, blobs = package_lib.catalog_items()
    (assets / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    packages = ROOT / "dist" / "packages"
    packages.mkdir(parents=True, exist_ok=True)
    bundled = assets / "packages"
    if bundled.exists():
        shutil.rmtree(bundled)
    bundled.mkdir(parents=True, exist_ok=True)
    for item in catalog["items"]:
        if item["id"] not in blobs:
            continue
        blob = blobs[item["id"]]
        (packages / item["id"]).write_bytes(blob)
        if item.get("bundled"):
            (bundled / item["id"]).write_bytes(blob)
    (SOURCE / "build").mkdir(parents=True, exist_ok=True)
    docker("cmake", "-S", "/src", "-B", "/src/build/cmake", "-DCMAKE_TOOLCHAIN_FILE=/opt/bb10-toolchain.cmake")
    docker("cmake", "--build", "/src/build/cmake", "--parallel", "2")
    docker(
        "blackberry-nativepackager", "-devMode", "-package",
        "build/com.octoooo.octobbtools.bar", "bar-descriptor.xml",
        "-configuration", "Device-Debug",
    )
    dist = ROOT / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    packaged = SOURCE / "build" / "com.octoooo.octobbtools.bar"
    output = dist / "octobbtools.bar"
    shutil.copyfile(packaged, output)
    wrapped = package_lib.installer_zip("octobbtools-self", "octobbtools", "1.0.0", output.read_bytes())
    (dist / "octobbtools-install.zip").write_bytes(wrapped)
    print("%s %s" % (output, output.stat().st_size))


if __name__ == "__main__":
    main()
