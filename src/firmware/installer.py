#!/usr/bin/python3 -I
"""Build a network firmware archive for this machine, without changing initrd.img."""
from fnmatch import fnmatchcase
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

MANIFEST = Path("/usr/share/alt-ai-rescue/firmware.json")
FIRMWARE = Path("/lib/firmware")
IMAGE = Path("/boot/alt-ai-rescue/firmware.img")


def device_ids(sysfs):
    # Probe the buses even when the host has no working driver for an adapter.
    if not (sysfs / "bus").is_dir():
        raise RuntimeError("Mount /sys before updating firmware")
    paths = set(sysfs.glob("class/net/*/device/modalias"))
    for bus in ("pci", "usb", "sdio"):
        paths.update((sysfs / "bus" / bus / "devices").glob("*/modalias"))
    return {path.read_text().strip() for path in paths}


def matching_files(root, pattern):
    if pattern.startswith("/") or ".." in Path(pattern).parts:
        raise ValueError(f"Invalid firmware name: {pattern}")
    for suffix in ("", ".xz", ".zst"):
        for path in root.glob(pattern + suffix):
            if path.is_file() and path.resolve().is_relative_to(root):
                yield path.relative_to(root)


def select_firmware(drivers, devices, root):
    files = set()
    for name, driver in drivers.items():
        if not any(fnmatchcase(device, pattern)
                   for pattern in driver["aliases"] for device in devices):
            continue
        print(f"Network driver: {name}")
        missing = 0
        for pattern in driver["firmware"]:
            matches = list(matching_files(root, pattern))
            # Intel may advertise a newer API than the firmware package provides.
            if not matches and name == "iwlwifi" and pattern.endswith(".ucode"):
                family = pattern.rsplit("-", 1)[0]
                matches = list(matching_files(root, family + "-*.ucode"))
            if not matches:
                missing += 1
            files.update(matches)
        if missing:
            print(f"Warning: {name}: {missing} firmware candidates missing in {root}. "
                  "Some adapter variants may not work.", file=sys.stderr)
    return files


def write_archive(root, files, image):
    # /lib is a symlink to usr/lib in the rescue image. Include parent directories
    # before their files and copy firmware symlinks as self-contained files.
    with tempfile.TemporaryDirectory() as work:
        staging = Path(work)
        folder = staging / "usr/lib/firmware"
        for name in files:
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, target)

        entries = ["usr/lib/firmware"]
        entries.extend(str(path.relative_to(staging)) for path in sorted(folder.rglob("*")))
        # Replace the previous archive only after cpio has finished successfully.
        with tempfile.TemporaryDirectory(dir=image.parent) as tmp:
            temporary = Path(tmp) / image.name
            with temporary.open("wb") as output:
                subprocess.run(
                    ["cpio", "--quiet", "--null", "-o", "-H", "newc"],
                    cwd=staging, input=("\0".join(entries) + "\0").encode(),
                    stdout=output, check=True,
                )
            temporary.replace(image)


def update(manifest=MANIFEST, sysfs=Path("/sys"), firmware=FIRMWARE, image=IMAGE):
    drivers = json.loads(manifest.read_text())
    root = firmware.resolve()
    files = select_firmware(drivers, device_ids(sysfs), root)
    if not files:
        image.unlink(missing_ok=True)
        print("No matching firmware files. Rescue will use the base image.")
        return
    write_archive(root, files, image)
    print(f"Installed {len(files)} firmware files in {image}")


if __name__ == "__main__":
    try:
        update()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Firmware update failed: {error}")
