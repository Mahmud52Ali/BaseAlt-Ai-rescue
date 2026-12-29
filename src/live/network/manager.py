"""Small wrappers around NetworkManager's command line interface."""
from pathlib import Path
import subprocess
from uuid import uuid4

from ..storage import run

CONNECTIONS = Path("/run/NetworkManager/system-connections")


def status():
    try:
        addresses = run("ip", "-o", "address", "show", "scope", "global", timeout=2)
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    if not addresses:
        return "no address yet (Enter to refresh, 8 for settings)"
    links = []
    for line in addresses.splitlines():
        _, device, _, address, *_ = line.split()
        links.append(f"{device} {address}")
    return ", ".join(links)


def details():
    print(run("nmcli", "device", "status"))
    print(run("ip", "-br", "address"))
    print(run("ip", "route"))
    print(run("ip", "-6", "route", "show", "default"))
    print(Path("/etc/resolv.conf").read_text())


def devices(kind=None):
    rows = run("nmcli", "-t", "-f", "DEVICE,TYPE", "device", "status")
    names = []
    for row in rows.splitlines():
        name, _, device_type = row.partition(":")
        if device_type in ("ethernet", "wifi") and kind in (None, device_type):
            names.append(name)
    return names


def choose_device(kind=None, preferred="", mac=""):
    names = devices(kind)
    if not names:
        print("No matching adapter. Check the driver, firmware and cable.")
        return None

    for name in names:
        address = (Path("/sys/class/net") / name / "address").read_text().strip()
        print(f"  {name}  {address}")
        if address.lower() == mac.lower():
            return name
    if not mac and preferred in names:
        return preferred
    if not mac and not preferred and len(names) == 1:
        return names[0]
    choice = input("Adapter name or Enter to cancel: ").strip()
    if choice in names:
        return choice
    return None


def wired_dhcp():
    name = choose_device("ethernet")
    if name:
        profile = f"Rescue DHCP {name}"
        if profile not in run("nmcli", "-g", "NAME", "connection").splitlines():
            run("nmcli", "connection", "add", "save", "no", "type", "ethernet",
                "ifname", name, "con-name", profile, "ipv4.method", "auto")
        print(run("nmcli", "-w", "25", "connection", "up", "id", profile, "ifname", name))


def activate(profile, device):
    # Keep secrets out of the terminal, process arguments and target filesystem.
    uid = str(uuid4())
    path = CONNECTIONS / f"{uid}.nmconnection"
    profile["connection"].update({
        "id": f"Rescue {device} {uid[:8]}", "uuid": uid,
        "interface-name": device, "autoconnect": "false",
    })
    path.touch(mode=0o600, exist_ok=False)
    try:
        with path.open("w") as stream:
            profile.write(stream, space_around_delimiters=False)
        run("nmcli", "connection", "load", path)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    subprocess.run(["nmcli", "--ask", "-w", "35", "connection", "up",
                    "uuid", uid, "ifname", device], check=True)
