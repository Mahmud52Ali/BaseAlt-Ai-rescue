"""Offline system selection. Nothing from the installed fstab is executed."""
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from model.config import CONFIG_PATH

ROOT = Path("/target")
RAM = Path("/run/alt-ai-rescue")
DISK_LIST = ["lsblk", "-p", "-o", "NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS"]
DEVICE_TAGS = ("UUID=", "LABEL=", "PARTUUID=", "PARTLABEL=")
SYSTEM_MOUNTS = ("/usr", "/var", "/var/log", "/var/lib", "/boot", "/boot/efi", "/efi")
FILESYSTEMS = {
    "ext2": "", "ext3": "noload", "ext4": "noload",
    "xfs": "norecovery", "btrfs": "nologreplay", "vfat": "",
}


def run(*args, timeout=30):
    result = subprocess.run(
        args, check=True, capture_output=True, text=True, errors="replace", timeout=timeout
    )
    return result.stdout.strip()


@dataclass(frozen=True)
class Volume:
    device: str
    fstype: str
    subvol: str = ""

    def mount(self, path, writable=False, probe=False):
        options = ["rw"] if writable else ["ro", "nosuid", "nodev"]
        if not writable and FILESYSTEMS[self.fstype]:
            options.append(FILESYSTEMS[self.fstype])
        if probe:
            options.append("noexec")
        if self.subvol:
            options.append(self.subvol)
        run("mount", "-i", "-t", self.fstype, "-o", ",".join(options), self.device, path)


def target_path(name):
    """Refuse symlinks in paths used as mount points or read by the live host."""
    path = ROOT
    for part in Path(str(name).lstrip("/")).parts:
        path = path / part
        if part == ".." or path.is_symlink():
            raise ValueError(f"Unsafe target path: {name}")
    return path


def model_config(installed):
    if not installed or input("Use model.conf from selected OS [y/N]? ").strip().lower() != "y":
        return CONFIG_PATH
    config = target_path(CONFIG_PATH)
    if not config.is_file() or config.stat().st_mode & 0o077:
        raise RuntimeError("Need a private model.conf (0600)")
    return config


def smart_status(disk):
    try:
        result = subprocess.run(
            ["smartctl", "-n", "standby", "-H", disk], capture_output=True, timeout=8
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown (failed to query)"

    # smartctl encodes command errors in bits 0-2 and failing health in bit 3.
    if result.returncode & 7:
        return "unknown (unsupported, asleep or unavailable)"
    if result.returncode & 8:
        return "FAILED - preserve data before repair"
    return "warning" if result.returncode else "passed"


def health():
    """Query SMART health without starting tests or waking standby disks."""
    results = {}
    for line in run("lsblk", "-dnpo", "PATH,TYPE").splitlines():
        fields = line.split()
        if len(fields) != 2 or fields[1] != "disk":
            continue
        disk = fields[0]
        results[disk] = smart_status(disk)
        print(f"SMART {disk}: {results[disk]}")
    return results


def volumes():
    listing = run("lsblk", "-lnpo", "PATH,FSTYPE")
    for line in dict.fromkeys(listing.splitlines()):
        fields = line.split()
        if len(fields) == 2 and fields[1] in FILESYSTEMS:
            yield Volume(*fields)


def contains_system(volume):
    try:
        volume.mount(ROOT, probe=True)
    except subprocess.CalledProcessError as error:
        if not volume.subvol:
            print(error.stderr.strip())
        return False

    try:
        etc = target_path("/etc")
        # os-release may be a symlink. Only check for its presence.
        markers = ("altlinux-release", "os-release", "fstab")
        return any(os.path.lexists(etc / name) for name in markers)
    finally:
        run("umount", ROOT)


def discover():
    if os.path.ismount(ROOT):
        raise RuntimeError("Detach the current target first")
    found = []
    for volume in volumes():
        if volume.fstype == "vfat":
            continue
        if contains_system(volume):
            found.append(volume)
        elif volume.fstype == "btrfs":
            subvolume = Volume(volume.device, "btrfs", "subvol=@")
            if contains_system(subvolume):
                found.append(subvolume)
    return found


def read_fstab():
    path = target_path("/etc/fstab")
    if not path.is_file():
        return [], ["Missing /etc/fstab"]

    entries = []
    issues = []
    for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        if not 4 <= len(fields) <= 6 or not all(value.isdigit() for value in fields[4:]):
            issues.append(f"Malformed fstab line {number}")
        if len(fields) >= 4:
            source, name, kind, options = fields[:4]
            entries.append((source, name, kind, options.split(",")))
    return entries, issues


def resolve(source):
    if source.startswith("/dev/"):
        device = os.path.realpath(source)
    elif source.startswith(DEVICE_TAGS):
        matches = run("blkid", "-t", source, "-o", "device").splitlines()
        if len(matches) != 1:
            raise ValueError(f"Ambiguous device: {source}")
        device = os.path.realpath(matches[0])
    else:
        raise ValueError(f"Unsupported source: {source}")
    for volume in volumes():
        if os.path.realpath(volume.device) == device:
            return volume
    raise ValueError(f"Missing or unsupported filesystem: {source}")


def detach():
    if os.path.ismount(ROOT):
        run("umount", "-R", ROOT)


def mount_partition(source, name, options, writable):
    path = target_path(name)
    if os.path.ismount(path):
        raise ValueError("Duplicate mount")
    volume = resolve(source)
    if volume.fstype == "btrfs":
        for option in options:
            if re.fullmatch(r"subvol(id)?=[\w@./-]+", option):
                volume = Volume(volume.device, "btrfs", option)
                break
    volume.mount(path, writable)


def mount_system_partitions(writable):
    entries, _ = read_fstab()
    # Mount parents before children, even if fstab lists them in reverse.
    for name in SYSTEM_MOUNTS:
        for source, mountpoint, _, options in entries:
            if mountpoint != name or "noauto" in options:
                continue
            try:
                mount_partition(source, name, options, writable)
            except (ValueError, subprocess.CalledProcessError) as error:
                message = getattr(error, "stderr", None) or str(error)
                print(f"Skipped {name}: {message.strip()}")
                if writable:
                    raise RuntimeError(f"Cannot safely write with missing {name}") from error


def prepare_chroot():
    for name in ("/dev", "/proc", "/sys"):
        path = target_path(name)
        run("mount", "--rbind", name, path)
        run("mount", "--make-rslave", path)
    run("mount", "-t", "tmpfs", "tmpfs", target_path("/run"))


def attach(root, writable=False):
    """Reopen from scratch, since noload/norecovery cannot safely be remounted rw."""
    detach()
    root.mount(ROOT, writable)
    try:
        mount_system_partitions(writable)
        if writable:
            prepare_chroot()
    except BaseException:
        detach()
        raise
