"""Interactive console for the independent ALT AI Rescue image."""
import os
import subprocess
from contextlib import contextmanager

from model.config import CONFIG_PATH
from .checks import collect, report, select_findings
from .launcher import launch_agent
from .network.dns import chroot_dns
from .network.manager import status
from .network.menu import network_menu
from .storage import (
    DISK_LIST, RAM, ROOT, attach, detach, discover, health, run,
)


def select_system():
    detach()
    print(run(*DISK_LIST))
    health()
    systems = discover()
    if not systems:
        print("No visible system. Use the live shell for LUKS, LVM or RAID, then rescan.")
        return None
    for index, system in enumerate(systems, start=1):
        print(f"{index}. {system.device} {system.fstype} {system.subvol}")
    answer = input("Select trusted OS number or Enter to cancel: ").strip()
    if not answer.isdecimal() or not 1 <= int(answer) <= len(systems):
        return None

    root = systems[int(answer) - 1]
    attach(root)
    print(run("findmnt", "-R", ROOT))
    return root


@contextmanager
def repair(root):
    print(f"Opening {root.device} read-write for repair")
    try:
        attach(root, writable=True)
        with chroot_dns():
            yield
    finally:
        os.sync()
        attach(root)
        report(root, "after")


def repair_shell(root):
    answer = input(f"Allow writes to {root.device} and enter chroot [y/N]? ")
    if answer.lower() == "y":
        with repair(root):
            subprocess.run(
                ["chroot", ROOT, "/bin/sh", "-i"], check=True,
                env={"PATH": os.environ["PATH"], "TERM": "linux", "HOME": "/root"},
            )


def choose_action(root):
    print("\n=== ALT AI Rescue | independent ALT Linux ===")
    print(f"Target: {root.device + ' (read-only)' if root else 'none selected'}")
    print("Network:", status())
    if not root and os.path.ismount(ROOT):
        print("WARNING: target still mounted. Close open files and use 7 to detach.")
    print("""
1. Find and mount installed OS    2. Scan journal and disks
3. Run AI recovery                4. Live shell
5. Repair in chroot               6. Verify installed OS
7. Detach target                  8. Network settings
9. Edit RAM model.conf
r. Reboot                         p. Power off""")
    return input("Select action: ").strip().lower()


def main():
    if not RAM.is_dir() or not os.path.ismount("/proc"):
        raise RuntimeError("Start this menu from the live initramfs")

    root = None
    while True:
        try:
            if not os.path.ismount(ROOT) or not (os.statvfs(ROOT).f_flag & os.ST_RDONLY):
                root = None

            action = choose_action(root)
            if action in ("2", "3", "5", "6") and not root:
                print("Select an OS first.")
                continue

            if action == "1":
                # Never reuse the previous selection if probing is interrupted.
                root = None
                root = select_system()
            elif action == "2":
                collect(root)
            elif action == "3":
                data = collect(root)
                findings = select_findings(data)
                launch_agent(findings, repair(root))
            elif action == "4":
                print("Live RAM shell. Installed system at /target. Type exit to return.")
                subprocess.run(["/bin/bash", "--noprofile", "--norc", "-i"])
                detach()
                root = None
            elif action == "5":
                repair_shell(root)
            elif action == "6":
                report(root, "verify")
            elif action == "7":
                detach()
                root = None
            elif action == "8":
                network_menu(installed=root is not None)
            elif action == "9":
                subprocess.run(["nano", CONFIG_PATH], check=True)
            elif action in ("r", "p"):
                detach()
                os.sync()
                run("busybox", "poweroff" if action == "p" else "reboot", "-f")
        except subprocess.CalledProcessError as error:
            print("Failed:", error.stderr or error)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as error:
            print("Failed:", error)
        except KeyboardInterrupt:
            print("Cancelled")


if __name__ == "__main__":
    main()
