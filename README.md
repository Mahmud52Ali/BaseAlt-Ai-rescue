# ALT AI Rescue

ALT AI Rescue boots a separate x86_64 ALT p11 kernel and RAM filesystem from
GRUB or a hybrid ISO. The agent, Python, driver modules and storage tools run
in RAM. The installed system is mounted under `/target`. This works without
the installed kernel, initramfs, Python, systemd or a readable boot journal.
The installed GRUB entry still needs a working bootloader and readable
`/boot/alt-ai-rescue`. Keep the ISO on separate media for failures there.

## Recovery workflow

1. Select **ALT AI Rescue** in GRUB or boot the ISO from optical media, a VM,
   or a USB drive imaged with the ISO. Use x86_64 BIOS or UEFI with Secure
   Boot disabled. Allow at least 2 GiB RAM for API mode. Protect physical
   access to these boot options, which provide a root console.
2. Select **1** to list disks and probe Linux installations read-only.
   Choose a trusted system by device. Verify the printed mount tree.
   The console supports ext2/3/4, XFS and Btrfs (default subvolume or `@`),
   plus FAT for EFI. It attempts separate system volumes listed in fstab.
   Use **4** for a live shell and tools such as `smartctl`, `cryptsetup`,
   `mdadm` and `lvm`. Unlock or activate complex storage manually before
   rescanning. Do not repair mounted filesystems. Use **7** to detach.
3. Use **2** to inspect space, inodes, boot files, fstab and the most recent
   non-rescue boot of the selected disk. Offline journal index 0 is eligible.
   Results stay in `/run/alt-ai-rescue/` in RAM. Copy any reports you need
   before rebooting.
4. Choose **3** to run recovery. Wired DHCP starts automatically. If you need
   Wi-Fi or a static address, open **8** first. For a large scan, choose
   a source such as `offline checks` or the failed service, or **a** for all.
   A focused verdict applies only to the selected source. The complete scan
   remains in `/run/alt-ai-rescue/findings-latest.json`. Choose whether to use the
   installed system's private configuration or the in-memory file edited via
   **9**. The image contains no API key or model weights. If using a local
   model the GGUF must be available on the target or in RAM at
   `/run/alt-ai-rescue/model.gguf`. Local inference requires additional RAM.
5. Review the plan and each command. **5** opens a manual repair shell.
   Both repair paths reopen the selected filesystems read-write, bind
   `/dev`, `/proc`, `/sys` and supply a private `/run` for chroot. They need
   a functional target shell and libraries. For broken userspace use **4**
   to work from the live system. A root chroot can access real disks.
   Back up data before allowing changes. There is no automatic rollback.
6. On leaving repair the menu attempts to remount read-only and reruns
   static checks. **6** repeats the checks. Verify actual boot and services
   after restarting with **r**. **p** powers off.

## Network settings

NetworkManager starts in the background. Press Enter to refresh the address
in the main menu. An address alone does not guarantee access to the model.
Open **8** for the following options. All changes here last for this boot.

1. Retry DHCP on a wired adapter.
2. Connect to Ethernet or Wi-Fi with `nmtui`. A wireless adapter needs a
   supported driver and firmware. A VM usually presents a virtual Ethernet card.
3. Edit a connection, including its IP address, gateway and DNS. Reconnect
   with **2** to apply the changes.
4. Import one profile from the OS selected in the main menu. Review the
   adapter before confirming. The importer reads NetworkManager Ethernet
   and personal Wi-Fi profiles or Etcnet DHCP and static IPv4 settings.
   It copies basic addressing and DNS settings. VPN, VLAN, bonds, enterprise
   authentication and extra routes require manual setup. Stored Wi-Fi keys
   stay in private files in RAM. The importer never executes target scripts.
5. Inspect interfaces, routes and DNS servers.
6. Check the API server with an HTTP HEAD request. The check omits the API
   key, query string and diagnostics. Even HTTP 401 or 405 confirms that the
   server responded. The agent runs the same check before asking to send data.
7. Disconnect an adapter.

Press Enter to return. The offline tools remain available without networking.
During repair a read-only bind mount temporarily shares live DNS with chroot.
The installed resolver is visible again on exit. For startup failures see
`/run/alt-ai-rescue/network.log` in the live shell.

## Network firmware

The core RPM carries a base initramfs and a small index generated from the
rescue kernel. During installation or upgrade, `alt-ai-rescue-update` matches
device IDs from `/sys` to that index. It copies available firmware for the
matching drivers from `/lib/firmware` into `/boot/alt-ai-rescue/firmware.img`.
One driver can support several adapter models, so the archive can contain
multiple versions. The installer does not download firmware.

GRUB loads the extra archive alongside the base initramfs when present.
No access to the installed OS is needed at boot. Systems with no matching
firmware files use only the base image. Missing firmware may prevent the
affected adapter from working. Install the appropriate firmware on the host
and run `alt-ai-rescue-update` as root after a firmware or hardware change.
Connect any USB adapters you plan to use first. The command needs a mounted
`/sys` and the correct `/boot`. It needs no GRUB regeneration.

The optional ISO retains a portable firmware bundle for use on other machines.

## Source layout

- `src/live/` boots the system, shows the menu and manages the mounted OS.
  The menu calls `launcher.py` to start recovery. The `network/` directory
  handles connections, profile import, API checks and DNS for chroot.
- `src/collector/` selects the boot and extracts journal findings.
- `src/ai_agent/agent.py` runs diagnosis, planning and repair. The `tools/`
  directory separates tool implementations, model schemas and command validation.
- `src/model/` contains the API client, configuration, local server and installer.
- `src/firmware/` builds the driver index and the machine-specific firmware archive.

## Packages

- `alt-ai-rescue-core` installs the live kernel and initramfs under
  `/boot/alt-ai-rescue`, the GRUB generator and API client. The live image
  includes the llama.cpp runtime. Core does not download weights.
- `alt-ai-rescue-local` depends on `alt-ai-rescue-core`. Its installer downloads
  and verifies the weights under `/var/lib/alt-ai-rescue/models/`.
- `alt-ai-rescue` depends on `alt-ai-rescue-local` and keeps the usual full
  installation available under the original package name.

Install the desired RPM with `apt-get install <path-to-rpm>`. Check free
space on /boot first and verify the generated GRUB entry. Regenerate the
active grub.cfg manually if the installer cannot detect it.

## Model configuration

Edit `/etc/alt-ai-rescue/model.conf` as root. It is the only user model
configuration file and is preserved across RPM upgrades. The package installs
it with mode `0600` because it can contain an API key.

The core package starts with `local = false`. On a fresh installation,
`alt-ai-rescue-local` changes it to `true` only if the configuration is still
untouched. Package upgrades leave the selected model unchanged. Removing
`alt-ai-rescue-local` removes the installed weights and sets `local = false`.
The local server uses the generic API model ID
`alt-ai-rescue-local`, independent of the GGUF file's name. The `url`, `model`,
and `api_key` fields are used only when `local = false`.

For an API-only installation, fill in the full chat/completions endpoint and
model ID. For example, [Gemini's OpenAI-compatible
endpoint](https://ai.google.dev/gemini-api/docs/openai) can be configured as follows:

```ini
[model]
local = false
url = https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
model = <Gemini model ID supported by your API account>
api_key = <your API key>
timeout_seconds = 60
```

The same fields work with other services that implement the OpenAI-compatible
chat/completions request and tool-call response format. `api_key` may be empty
for an endpoint that does not require a bearer token. The current agent sends
system findings and tool output to the selected API, so use a service you trust.

The live console reads configuration for each run. In local mode it starts
llama.cpp in rescue RAM and stops it when the session ends. Starting with
alt10, the RPM no longer installs a second menu or recovery services in the
installed OS.

## Build and checks

From a Linux shell with Docker, Git and GNU tar run the following command.
The ISO option requires grub-mkrescue with both i386-pc and x86_64-efi
modules, xorriso and mtools. Set `BUILD_ISO=1` to include that image.

```sh
bash packaging/build-rpm-p11.sh
```

Run `python3 packaging/test-firmware.py` on Linux with GNU cpio to test
firmware selection and archive replacement without changing the host.

On a Linux host with KVM, QEMU, Docker and mkfs.ext4, test the ISO with
`python3 packaging/test-live.py path/to/image.iso`. Add `--uefi` for OVMF.
The test uses a disposable disk, automatic DHCP, a static NetworkManager
profile and scripted API responses.
It checks plan confirmation, chroot repair and the subsequent read-only
checks. It does not evaluate model quality or boot a full workstation.

Check Python and shell syntax with:

```sh
python3 -m compileall -q src
for f in src/model/install-model grub/42_alt_ai_rescue src/live/init; do
    sh -n "$f" || exit 1
done
for f in packaging/*.sh; do
    bash -n "$f" || exit 1
done
```
