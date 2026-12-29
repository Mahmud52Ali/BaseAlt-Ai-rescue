"""Only diagnostic reads and explicitly approved writes can reach the target."""
import os
import signal
import subprocess
from contextlib import suppress

from model.config import CONFIG_PATH
from .checks import FINDINGS, FOCUSED
from .storage import DISK_LIST, ROOT, target_path

JOURNAL_FILTERS = ("-b", "-p", "-u", "-o", "-t", "--grep", "--since", "--until", "-n")


def check_path(path):
    if path == str(ROOT) or path.startswith(f"{ROOT}/"):
        raise ValueError("Already inside the installed OS. Use /etc, /usr, etc. without /target.")


def readable_path(path):
    for report in (FINDINGS, FOCUSED):
        if path in (str(report), report.name):
            return report

    check_path(path)
    file = target_path(path)
    if file == ROOT / CONFIG_PATH.lstrip("/") or not file.is_file():
        raise ValueError("Not a readable diagnostic file")
    if not file.stat().st_mode & 0o004:
        raise ValueError("File is not world-readable")
    return file


def journal_command(args):
    """Use the installed journal, with a limited set of filters and rows."""
    journal = target_path("/var/log/journal")
    command = ["journalctl", "--directory", str(journal), "--no-pager"]
    filters = iter(args)
    limit = 100
    for arg in filters:
        if arg == "--no-pager":
            continue
        option, sep, value = arg.partition("=")
        if option not in JOURNAL_FILTERS:
            raise ValueError("Allowed journal filters: " + ", ".join(JOURNAL_FILTERS))
        if not sep:
            value = next(filters, "")
        if not value or value.startswith("-"):
            raise ValueError(f"Expected a value for {option}")

        if option == "-n":
            limit = min(200, max(1, int(value)))
        else:
            command.extend([option, value])
    return [*command, "-n", str(limit)]


def readonly_command(args):
    if args[0] == "lsblk":
        return DISK_LIST.copy()
    if args[0] == "journalctl":
        return journal_command(args[1:])
    for arg in args:
        check_path(arg)
    return ["chroot", "--userspec=65534:65534", str(ROOT), *args]


def write_command(command):
    if not os.path.ismount(ROOT) or os.statvfs(ROOT).f_flag & os.ST_RDONLY:
        return "Target is not mounted writable"
    print(f"Run as root in {ROOT}: {command!r}", flush=True)
    if input("Approve this command [y/N]? ").strip().lower() != "y":
        return "Operator rejected the command"
    # Keep timed-out shell pipelines from holding the target mounts open.
    with subprocess.Popen(
        ["chroot", str(ROOT), "/bin/sh", "-c", command],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root"},
    ) as process:
        try:
            output, _ = process.communicate(timeout=180)
        finally:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
    return f"Exit code: {process.returncode}\n" + output[:4000].decode(errors="replace")
