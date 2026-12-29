#!/bin/sh
# PID 1 starts this in the background. The console also works without a network.
set -e
umask 022
mkdir -p /run/dbus /var/lib/NetworkManager
mkdir -p -m 700 /run/NetworkManager/system-connections
dbus-uuidgen --ensure=/etc/machine-id
dbus-daemon --system --fork
wpa_supplicant -B -u || echo "Wi-Fi unavailable"
exec NetworkManager --no-daemon
