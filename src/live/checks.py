"""Inspect the mounted OS using tools from the rescue image."""
import json
import os
import subprocess

from collector.collector import build_findings, diagnostic_finding
from .storage import (
    DEVICE_TAGS, DISK_LIST, RAM, ROOT, SYSTEM_MOUNTS,
    health, read_fstab, resolve, run, target_path,
)

FINDINGS = RAM / "findings-latest.json"
FOCUSED = RAM / "findings-selected.json"


def check_space(issues):
    sizes = {}
    for path in ("/", "/var", "/boot", "/usr", "/var/log", "/boot/efi"):
        directory = target_path(path)
        if not os.path.ismount(directory):
            continue
        stat = os.statvfs(directory)
        free = stat.f_bavail * stat.f_frsize
        sizes[path] = {"free_bytes": free, "free_inodes": stat.f_favail}
        if free < 16 * 1024**2 or (stat.f_files and not stat.f_favail):
            issues.append(f"{path}: low space or no free inodes ({free} bytes free)")
    return sizes


def check_fstab(root):
    entries, issues = read_fstab()
    for source, name, kind, options in entries:
        if kind == "swap" or set(options) & {"noauto", "nofail", "_netdev", "bind"}:
            continue
        if not source.startswith(("/dev/", *DEVICE_TAGS)):
            continue
        try:
            volume = resolve(source)
        except (ValueError, subprocess.CalledProcessError):
            issues.append(f"fstab {name}: cannot uniquely resolve {source}")
            continue

        if name == "/" and volume.device != root.device:
            issues.append(f"fstab root {source} differs from selected {root.device}")
        if kind not in ("auto", volume.fstype):
            issues.append(f"fstab {name}: {kind} differs from {volume.fstype}")
        if name in SYSTEM_MOUNTS and not os.path.ismount(target_path(name)):
            issues.append(f"fstab {name}: required filesystem not mounted")
    return issues


def check(root):
    if not os.path.ismount(ROOT):
        raise RuntimeError("No target mounted")
    issues = check_fstab(root)
    sizes = check_space(issues)
    boot = target_path("/boot")
    for pattern in ("vmlinuz*", "initrd*"):
        if not any(boot.glob(pattern)):
            issues.append(f"No /boot/{pattern} on mounted target")
    return {"device": root.device, "subvol": root.subvol, "space": sizes, "issues": issues}


def report(root, phase):
    result = check(root)
    (RAM / f"{phase}.json").write_text(json.dumps(result, indent=2))
    print(f"{phase}: {root.device} {root.subvol}")
    for path, stats in result["space"].items():
        print(f"  {path}: {stats['free_bytes'] // 1024**2} MiB available")
    for issue in result["issues"]:
        print(f"  [!] {issue}")
    if not result["issues"]:
        print("  Static checks passed. Boot still needs verification.")
    return result


def collect(root):
    result = report(root, "before")
    data = build_findings(target_path("/var/log/journal"))
    data["offline"] = result
    data["devices"] = run(*DISK_LIST)
    data["smart"] = health()
    offline = [diagnostic_finding(issue, "offline checks") for issue in result["issues"]]
    data["findings"] = offline + data["findings"]

    FOCUSED.unlink(missing_ok=True)
    FINDINGS.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Journal boot: {data['target_boot'] or 'unavailable'}")
    print(f"{len(data['findings'])} entries in {FINDINGS}")
    for message in data["limitations"]:
        print(message)
    return data


def select_findings(data):
    """Offer one source for large reports, leaving the full scan intact."""
    items = data["findings"]
    groups = {}
    for item in items:
        groups.setdefault(item["source"], []).append(item)
    if len(items) <= 6 or len(groups) < 2:
        return FINDINGS

    sources = list(groups)
    print("Choose a diagnostic focus. Full scan remains in", FINDINGS)
    for number, source in enumerate(sources, 1):
        matches = groups[source]
        preview = ascii(matches[0]["message"])[:44]
        print(f"{number:2}. {ascii(source)} ({len(matches)}) {preview}")

    answer = input("Source number [1], or a for all: ").strip().lower() or "1"
    if answer == "a":
        return FINDINGS
    if not answer.isdecimal() or not 1 <= int(answer) <= len(sources):
        raise ValueError("Invalid source number")

    source = sources[int(answer) - 1]
    selected = groups[source]
    print(f"Checking only {ascii(source)} ({len(selected)}/{len(items)} findings)")
    FOCUSED.write_text(json.dumps({**data, "findings": selected}, ensure_ascii=False))
    return FOCUSED
