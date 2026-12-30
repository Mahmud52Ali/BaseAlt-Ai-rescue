"""Index the device IDs and firmware of the rescue kernel at build time."""
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys


def build_manifest(modules):
    aliases = defaultdict(list)
    for line in (modules / "modules.alias").read_text().splitlines():
        if line.startswith("alias "):
            _, pattern, driver = line.split()
            aliases[driver].append(pattern)

    drivers = {}
    for line in (modules / "modules.dep").read_text().splitlines():
        module, _, dependencies = line.partition(":")
        if not module.startswith("kernel/drivers/net/"):
            continue
        name = Path(module).name.split(".ko")[0].replace("-", "_")
        if name not in aliases:
            continue

        # A PCI driver can leave the firmware declarations to a helper module.
        paths = [modules / path for path in [module, *dependencies.split()]]
        result = subprocess.check_output(["modinfo", "-F", "firmware", *paths], text=True)
        firmware = set(result.splitlines())
        # These drivers also construct file names at runtime.
        if name == "iwlwifi":
            firmware.add("iwlwifi-*.pnvm")
        elif name == "ath12k":
            firmware.add("ath12k/**/*.bin")
        drivers[name] = {"aliases": aliases[name], "firmware": sorted(firmware)}

    if not drivers:
        raise RuntimeError("No network drivers found in the rescue kernel")
    return drivers


if __name__ == "__main__":
    modules = Path("/lib/modules") / sys.argv[1]
    manifest = build_manifest(modules)
    Path(sys.argv[2]).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"Indexed {len(manifest)} network drivers for {modules.name}")
