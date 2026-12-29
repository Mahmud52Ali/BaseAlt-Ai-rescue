Name: alt-ai-rescue
Version: 1.0
Release: alt10

Summary: ALT AI Rescue with a local model
License: GPL-3.0-or-later
Group: System/Configuration/Boot and Init

Source: %name-%version.tar.xz
Source1: vmlinuz
Source2: initrd.img

BuildArch: noarch
Requires: alt-ai-rescue-local = %version-%release

%description
Installs the ALT AI Rescue recovery environment and local model support.

%package core
Summary: Recovery boot mode for ALT Linux with an API model
Group: System/Configuration/Boot and Init
Requires: grub-common
# The live kernel and userspace are x86_64, even though RPM treats them as data.
Requires: /lib64/ld-linux-x86-64.so.2

%description core
Boots an independent recovery environment from GRUB. Configure an
OpenAI-compatible API in /etc/alt-ai-rescue/model.conf.

%package local
Summary: Local model installer for ALT AI Rescue
Group: System/Configuration/Boot and Init
Requires: alt-ai-rescue-core = %version-%release
Requires: /usr/bin/curl
Requires: coreutils
Requires: diffutils
Requires: sed

%description local
Downloads and verifies the model weights for the llama.cpp runtime
included in the rescue image.

%prep
%setup

%build

%install
# The Python application and its runtime are already inside the initramfs.
install -Dm644 %SOURCE1 %buildroot/boot/alt-ai-rescue/vmlinuz
install -Dm644 %SOURCE2 %buildroot/boot/alt-ai-rescue/initrd.img

# grub-common handles changes to /etc/grub.d via its RPM filetrigger.
install -Dm755 grub/42_alt_ai_rescue %buildroot%_sysconfdir/grub.d/42_alt_ai_rescue

install -d -m700 %buildroot%_sysconfdir/alt-ai-rescue
install -m600 src/model/model.conf %buildroot%_sysconfdir/alt-ai-rescue/model.conf
install -Dm644 src/model/model.conf %buildroot%_datadir/alt-ai-rescue/model.conf.default
install -Dm755 src/model/install-model %buildroot%_libexecdir/alt-ai-rescue/install-model

%post local
%_libexecdir/alt-ai-rescue/install-model || exit 1

# Only select local inference for a fresh install with untouched settings.
model_config=%_sysconfdir/alt-ai-rescue/model.conf
default_config=%_datadir/alt-ai-rescue/model.conf.default
if [ "$1" -eq 1 ] && cmp -s "$model_config" "$default_config"; then
    sed -i 's/^local = false$/local = true/' "$model_config" || exit 1
fi

%preun local
if [ "$1" -eq 0 ]; then
    model_config=%_sysconfdir/alt-ai-rescue/model.conf
    if [ -f "$model_config" ]; then
        sed -i 's/^[[:space:]]*local[[:space:]]*=.*/local = false/' "$model_config" || exit 1
    fi
    rm -f -- /var/lib/alt-ai-rescue/models/model.gguf || exit 1
fi

%files
# The main package contains only dependencies.

%files local
%dir %_libexecdir/alt-ai-rescue
%_libexecdir/alt-ai-rescue/install-model

%files core
/boot/alt-ai-rescue
%_sysconfdir/grub.d/42_alt_ai_rescue
%dir %_datadir/alt-ai-rescue
%_datadir/alt-ai-rescue/model.conf.default
%attr(0700,root,root) %dir %_sysconfdir/alt-ai-rescue
%config(noreplace) %attr(0600,root,root) %_sysconfdir/alt-ai-rescue/model.conf
