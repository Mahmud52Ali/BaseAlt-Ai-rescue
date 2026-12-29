"""Read a selected profile as data. Never execute scripts from the installed OS."""
import configparser
from ipaddress import IPv4Address, IPv4Interface

from ..storage import target_path

NM = "/etc/NetworkManager/system-connections"
ETCNET = "/etc/net/ifaces"


def profiles():
    for source, folder in (("NetworkManager", NM), ("Etcnet", ETCNET)):
        root = target_path(folder)
        if not root.is_dir():
            continue
        for item in sorted(root.iterdir()):
            if item.is_symlink() or item.name.startswith("."):
                continue
            if source == "NetworkManager" and item.is_file():
                yield source, item
            elif source == "Etcnet" and item.name not in ("lo", "default", "unknown"):
                options = item / "options"
                if options.is_symlink() or not options.is_file():
                    continue
                yield source, item


def read_file(path):
    if path.is_symlink():
        raise ValueError("Symlinks are not supported")
    if not path.exists():
        return ""
    if not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("Invalid network profile")
    return path.read_text(encoding="utf-8")


def copy_wifi(source, profile, path):
    wifi = source["wifi"] if "wifi" in source else source["802-11-wireless"]
    if wifi.get("mode", "infrastructure") != "infrastructure":
        raise ValueError("Only Wi-Fi client mode is supported")
    profile["wifi"] = {"ssid": wifi["ssid"], "hidden": wifi.get("hidden", "false")}

    section = "wifi-security" if "wifi-security" in source else "802-11-wireless-security"
    if section not in source:
        return
    security = source[section]
    if security["key-mgmt"] not in ("wpa-psk", "sae"):
        raise ValueError("Only WPA-PSK and SAE are supported")
    profile["wifi-security"] = {"key-mgmt": security["key-mgmt"]}
    if security.get("psk") and security.get("psk-flags", "0") == "0":
        if path.stat().st_mode & 0o077:
            raise ValueError("Wi-Fi credentials require a private file")
        profile["wifi-security"]["psk"] = security["psk"]


def network_manager(path):
    source = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    source.read_string(read_file(path))
    for section in source.values():
        if any("\n" in value or "\0" in value for value in section.values()):
            raise ValueError("Invalid keyfile value")
    connection = source["connection"]
    aliases = {"802-3-ethernet": "ethernet", "802-11-wireless": "wifi"}
    kind = aliases.get(connection["type"], connection["type"])
    if kind not in ("ethernet", "wifi") or "802-1x" in source:
        raise ValueError("Only Ethernet and personal Wi-Fi are supported")
    if "master" in connection or "controller" in connection:
        raise ValueError("Managed ports cannot be imported separately")

    # Copy only settings needed for a standalone connection.
    profile = configparser.ConfigParser(interpolation=None)
    profile["connection"] = {"type": kind}
    for section in ("ipv4", "ipv6"):
        settings = source[section] if section in source else {}
        method = settings.get("method", "auto")
        if method not in ("auto", "manual", "disabled", "ignore", "dhcp"):
            raise ValueError("Unsupported IP method")
        profile[section] = {"method": method}
        for key in ("address1", "gateway", "dns", "dns-search", "ignore-auto-dns", "never-default"):
            if key in settings:
                profile[section][key] = settings[key]

    section = kind if kind in source else connection["type"]
    mac = source.get(section, "mac-address", fallback="")
    if kind == "wifi":
        copy_wifi(source, profile, path)
    return profile, connection.get("interface-name", ""), mac


def etcnet(folder):
    options = {}
    for line in read_file(folder / "options").splitlines():
        key, _, value = line.partition("#")[0].partition("=")
        options[key.strip()] = value.strip().strip("'\"")
    if options.get("TYPE", "eth") != "eth":
        raise ValueError("Only Etcnet Ethernet is supported")

    protocol = options.get("BOOTPROTO", "static").lower()
    if protocol in ("dhcp", "dhcp4"):
        ip = {"method": "auto"}
    elif protocol == "static":
        address = read_file(folder / "ipv4address").strip()
        ip = {"method": "manual", "address1": str(IPv4Interface(address))}
        for line in read_file(folder / "ipv4route").splitlines():
            fields = line.split()
            if fields[:2] == ["default", "via"] and len(fields) >= 3:
                ip["gateway"] = str(IPv4Address(fields[2]))
    else:
        raise ValueError("Only DHCP and static IPv4 are supported")

    dns = []
    for line in read_file(folder / "resolv.conf").splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] == "nameserver":
            dns.append(str(IPv4Address(fields[1])))
    if dns:
        ip["dns"] = ";".join(dns) + ";"

    profile = configparser.ConfigParser(interpolation=None)
    profile["connection"] = {"type": "ethernet"}
    profile["ipv4"] = ip
    return profile, folder.name, options.get("HWADDR", "")
