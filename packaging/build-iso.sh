#!/usr/bin/env bash
# Build a BIOS + x86_64 UEFI hybrid ISO with the portable network firmware.
set -euo pipefail
live=${1:?directory with vmlinuz and initrd.img}
output=${2:?output.iso}
for platform in i386-pc x86_64-efi; do
    test -f "/usr/lib/grub/$platform/modinfo.sh" || { echo "Missing GRUB $platform" >&2; exit 1; }
done
tree=$(mktemp -d)
trap 'rm -rf -- "$tree"' EXIT
mkdir -p "$tree/boot/grub"
cp "$live"/{vmlinuz,initrd.img,firmware.img} "$tree/boot/"
cat > "$tree/boot/grub/grub.cfg" <<'EOF'
if serial --unit=0 --speed=115200; then
    terminal_input --append serial
    terminal_output --append serial
fi
set timeout=4
set default=0
menuentry 'ALT AI Rescue' {
    linux /boot/vmlinuz rdinit=/init quiet alt_ai_rescue=1
    initrd /boot/initrd.img /boot/firmware.img
}
menuentry 'ALT AI Rescue (serial ttyS0 115200)' --hotkey=s {
    linux /boot/vmlinuz rdinit=/init console=ttyS0,115200 alt_ai_rescue=1
    initrd /boot/initrd.img /boot/firmware.img
}
EOF
grub-mkrescue -o "$output" "$tree"
