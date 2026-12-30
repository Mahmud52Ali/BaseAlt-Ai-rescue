#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

spec=packaging/alt-ai-rescue.spec
version=$(awk '$1 == "Version:" { print $2; exit }' "$spec")
release=$(awk '$1 == "Release:" { print $2; exit }' "$spec")
if [[ -z "$version" || -z "$release" ]]; then
    printf 'Set Version and Release in %s\n' "$spec" >&2
    exit 1
fi

builder_image=ai-resque-rpmbuild:p11
if ! docker image inspect "$builder_image" >/dev/null 2>&1; then
    docker build -t "$builder_image" - <<'DOCKERFILE'
FROM alt:p11
RUN apt-get update && apt-get install -y rpm-build xz && useradd -m builder
DOCKERFILE
fi

output_root="$PWD/packets"
mkdir -p "$output_root"
build_dir=$(mktemp -d "$output_root/.build.XXXXXX")
trap 'rm -rf -- "$build_dir"' EXIT

source_name="alt-ai-rescue-$version"
source_dir="$build_dir/source/$source_name"
mkdir -p "$source_dir" "$build_dir/rpms"
# A renamed file can still have its old path in the index before commit.
git ls-files -z -- LICENSE README.md grub packaging src |
    while IFS= read -r -d '' path; do
        if [[ -f "$path" ]]; then
            printf '%s\0' "$path"
        fi
    done |
    tar --null -T - -cf - | tar -xf - -C "$source_dir"
find "$source_dir" -type f -exec sed -i 's/\r$//' {} +

# Build the kernel and initramfs before the RPMs.
live_image=ai-resque-live:p11
target=live
if [[ ${BUILD_ISO:-0} == 1 ]]; then
    target=portable
fi
docker build --target "$target" -t "$live_image" - < "$source_dir/packaging/live.Dockerfile"
mkdir "$build_dir/live"
docker run --rm --network none \
    --mount "type=bind,source=$source_dir,target=/source,readonly" \
    --mount "type=bind,source=$build_dir/live,target=/out" \
    "$live_image" bash /source/packaging/build-live.sh
if [[ ${BUILD_ISO:-0} == 1 ]]; then
    bash "$source_dir/packaging/build-iso.sh" "$build_dir/live" \
        "$build_dir/rpms/alt-ai-rescue-$version-$release-x86_64.iso"
fi

tar -C "$build_dir/source" -cf "$build_dir/$source_name.tar" "$source_name"

docker run --rm -i --mount "type=bind,source=$build_dir,target=/artifacts" \
    "$builder_image" bash -s -- "$source_name" <<'BUILD' 2>&1 | tee "$build_dir/rpms/build.log"
set -euo pipefail
export LC_ALL=C

source_name=$1
rpm_tree=$(mktemp -d)
mkdir "$rpm_tree/SOURCES"
xz -c "/artifacts/$source_name.tar" > "$rpm_tree/SOURCES/$source_name.tar.xz"
cp /artifacts/live/{vmlinuz,initrd.img,firmware.json} "$rpm_tree/SOURCES/"
tar -xf "/artifacts/$source_name.tar" -C "$rpm_tree" \
    "$source_name/packaging/alt-ai-rescue.spec"
chown -R builder:builder "$rpm_tree"
runuser -u builder -- rpmbuild --define "_topdir $rpm_tree" -ba \
    "$rpm_tree/$source_name/packaging/alt-ai-rescue.spec"

rpms=("$rpm_tree"/RPMS/noarch/*.rpm)
if ((${#rpms[@]} != 3)); then
    printf 'Expected three noarch RPM packages\n' >&2
    exit 1
fi
cp "${rpms[@]}" /artifacts/rpms/
rpm -qp --qf '%{NAME} %{VERSION}-%{RELEASE} %{ARCH}\n' /artifacts/rpms/*.noarch.rpm
rpm -K /artifacts/rpms/*.noarch.rpm
BUILD

output_dir="$output_root/$version-$release.${build_dir##*.}"
mv -T -- "$build_dir/rpms" "$output_dir"
printf '\nRPM packages and build log: %s\n' "$output_dir"
