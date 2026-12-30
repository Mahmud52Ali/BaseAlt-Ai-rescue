#!/usr/bin/env bash
# Run only in a disposable ALT container with the normalized sources mounted read-only.
set -euo pipefail
cd /
[[ -d /out && -f /source/src/live/init && -f /.dockerenv ]]

# Copy the kernel and index its matching modules.
kernel=$(readlink -e /boot/vmlinuz)
version=${kernel#/boot/vmlinuz-}
test -d "/lib/modules/$version"
depmod "$version"
install -m644 "$kernel" /out/vmlinuz
python3 -B /source/src/firmware/manifest.py "$version" /out/firmware.json

install -m755 /source/src/live/init /init
install -m755 /source/src/live/network/start.sh /usr/sbin/alt-ai-rescue-network
install -m644 /source/src/live/network/NetworkManager.conf /etc/NetworkManager/NetworkManager.conf
install -d -m700 /etc/alt-ai-rescue /run/alt-ai-rescue
app=/usr/lib/alt-ai-rescue
mkdir -p "$app" /target /var/log /var/tmp
cd /source/src

# Never copy credentials from the build machine into the boot image.
cat > /etc/alt-ai-rescue/model.conf <<'EOF'
[model]
local = false
url =
model =
api_key =
timeout_seconds = 60
EOF
chmod 600 /etc/alt-ai-rescue/model.conf
find ai_agent collector live model -name '*.py' -type f -exec install -Dm644 '{}' "$app/{}" \;
cd /

# BusyBox init handles orphan reaping and gives the console a controlling tty.
echo '::respawn:/usr/bin/busybox cttyhack /usr/bin/python3 -m live.menu' > /etc/inittab
ln -sf /dev/null /etc/udev/rules.d/69-dm-lvm.rules
PYTHONPATH="$app" python3 -B -c 'import live.menu, ssl; assert ssl.create_default_context().get_ca_certs()'

image_files() {
    # Include the directories themselves, without state from the build container.
    for path in dev proc sys tmp run boot root var var/lib var/log var/tmp var/run; do
        if [[ -e "$path" || -L "$path" ]]; then
            printf '%s\0' "$path"
        fi
    done

    # Skip machine state and D-Bus activation of the unused cellular modem service.
    shopt -s nullglob
    find init bin lib lib64 sbin usr etc target mnt var/lib/ssl* \
        \( -path usr/lib/firmware -o -path usr/share/doc -o -path usr/share/locale -o -path usr/share/man \
           -o -path etc/hostname -o -path etc/hosts -o -path etc/resolv.conf \
           -o -name org.freedesktop.ModemManager1.service -o -name libnm-device-plugin-wwan.so \
           -o -path etc/machine-id -o -name __pycache__ \) -prune -o -print0
}

image_files | cpio --null -o -H newc | zstd -f -T2 -5 -o /out/initrd.img

# The portable Docker stage includes a firmware bundle for the optional ISO.
if [[ -d usr/lib/firmware ]]; then
    find usr/lib/firmware -print0 | cpio --null -o -H newc > /out/firmware.img
fi
