FROM alt:p11 AS firmware
RUN ulimit -n 65536 && apt-get update && apt-get install -y firmware-linux \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
# Keep only network firmware in the rescue image.
RUN cd /lib/firmware && mkdir /network && cp -a --parents \
    intel/iwlwifi iwlwifi-* rtl_nic rtlwifi rtw88 rtw89 ath10k ath11k ath12k \
    brcm mediatek /network/

FROM alt:p11 AS live
RUN ulimit -n 65536 && apt-get update && apt-get install -y \
    kernel-image-6.12 python3 udev kmod util-linux lsblk e2fsprogs xfsprogs \
    btrfs-progs dosfstools mdadm-tool lvm2 cryptsetup smartmontools iproute2 \
    ca-certificates systemd llama.cpp-cpu busybox nano cpio zstd \
    dbus NetworkManager NetworkManager-daemon NetworkManager-wifi \
    NetworkManager-tui wpa_supplicant \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Portable media cannot probe the destination machine at install time.
FROM live AS portable
COPY --from=firmware /network/ /lib/firmware/
