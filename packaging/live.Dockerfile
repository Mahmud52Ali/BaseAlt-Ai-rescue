FROM alt:p11
RUN ulimit -n 65536 && apt-get update && apt-get install -y \
    kernel-image-6.12 python3 udev kmod util-linux lsblk e2fsprogs xfsprogs \
    btrfs-progs dosfstools mdadm-tool lvm2 cryptsetup smartmontools iproute2 \
    dhcpcd ca-certificates systemd llama.cpp-cpu busybox nano cpio zstd \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
