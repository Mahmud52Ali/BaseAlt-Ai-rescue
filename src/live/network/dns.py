"""Lend the rescue resolver to chroot for the duration of a repair."""
from contextlib import contextmanager
import os
from pathlib import Path

from ..storage import run, target_path

RESOLV = Path("/etc/resolv.conf")


def resolver_path():
    file = target_path("/etc") / "resolv.conf"
    if not file.is_symlink():
        return file

    # Resolve absolute symlinks inside the installed OS, never on the live host.
    name = os.path.normpath(os.path.join("/etc", os.readlink(file)))
    if name.startswith("/run/"):
        path = target_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)  # private tmpfs
        return path
    if name == "/var/resolv/etc/resolv.conf":
        return target_path(name)
    raise ValueError("Unsupported resolv.conf symlink")


@contextmanager
def chroot_dns():
    if not RESOLV.exists() or "nameserver" not in RESOLV.read_text():
        yield
        return

    try:
        path = resolver_path()
        if not path.parent.is_dir() or (path.exists() and not path.is_file()):
            raise ValueError("Invalid resolver path")
    except (OSError, ValueError):
        print("Cannot share DNS safely. Keeping the installed resolver.")
        yield
        return

    created = not path.exists()
    if created:
        path.touch(exist_ok=False)
    try:
        run("mount", "--bind", "-o", "ro", RESOLV, path)
        try:
            yield
        finally:
            run("umount", path)
    finally:
        if created and path.is_file() and not path.stat().st_size:
            path.unlink()
