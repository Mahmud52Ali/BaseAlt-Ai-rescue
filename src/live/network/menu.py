"""Network settings for the current rescue boot only."""
import configparser
import subprocess

from model.config import load_settings
from . import manager, profiles
from .api import check_api
from ..storage import model_config, run


def import_profile():
    entries = list(profiles.profiles())
    if not entries:
        print("No NetworkManager or Etcnet profiles found.")
        return
    for index, (source, path) in enumerate(entries, 1):
        print(f"{index}. {source} {path.name!r}")
    choice = input("Read profile number (including stored Wi-Fi key) or Enter to cancel: ").strip()
    if not choice.isdecimal() or not 1 <= int(choice) <= len(entries):
        return

    source, path = entries[int(choice) - 1]
    try:
        if source == "Etcnet":
            profile, name, mac = profiles.etcnet(path)
        else:
            profile, name, mac = profiles.network_manager(path)
    except (ValueError, KeyError, configparser.Error):
        print("Invalid or unsupported profile. Use the manual editor.")
        return

    kind = profile["connection"]["type"]
    print(f"{kind}, IPv4 {profile['ipv4']['method']}, adapter {name or 'any'!r}")
    if mac:
        print(f"Profile MAC: {mac!r}")
    device = manager.choose_device(kind, name, mac)
    if device and input(f"Apply in RAM and connect on {device} [y/N]? ").lower() == "y":
        manager.activate(profile, device)


def network_menu(installed):
    while True:
        print("\nNetwork:", manager.status())
        print("""1. Retry wired DHCP           2. Connect (Ethernet / Wi-Fi)
3. Edit IP, gateway and DNS   4. Import installed OS profile
5. Addresses, routes and DNS  6. Check model API
7. Disconnect                 Enter. Back""")
        action = input("Network action: ").strip()
        try:
            if not action:
                return
            if action == "1":
                manager.wired_dhcp()
            elif action == "2":
                subprocess.run(["nmtui", "connect"])
            elif action == "3":
                subprocess.run(["nmtui", "edit"])
                print("Use 2 to reconnect with the edited settings.")
            elif action == "4":
                if installed:
                    import_profile()
                else:
                    print("Select an OS first in the main menu.")
            elif action == "5":
                manager.details()
            elif action == "6":
                settings = load_settings(model_config(installed))
                if settings["local"]:
                    print("Local model selected. No API connection needed.")
                else:
                    check_api(settings["url"])
            elif action == "7":
                device = manager.choose_device()
                if device:
                    print(run("nmcli", "device", "disconnect", device))
        except subprocess.CalledProcessError as error:
            print(error.stderr or "Connection failed. Check /run/alt-ai-rescue/network.log")
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            print("Network:", error)
