#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/redmi9a
cache=${XDG_CACHE_HOME:-$HOME/.cache}/uoad
mkdir -p "$cache"
fetch() {
    if [[ ! -s $cache/$1 ]]; then
        curl -fL --retry 2 "$2" -o "$cache/$1.part"
        mv "$cache/$1.part" "$cache/$1"
    fi
    echo "$3  $cache/$1" | sha256sum -c
}
fetch u-boot-2025.10.tar.gz https://codeload.github.com/u-boot/u-boot/tar.gz/refs/tags/v2025.10 \
  5414ee86562abc5ed524c6dc5e092511ad281441020a88e7027de6e83fd16116
fetch dandelion.dtb https://raw.githubusercontent.com/Redmi-MT6765/android_device_xiaomi_dandelion/72544f8dd2b200eb6ae7a1fd6b8fd21ed061bf8b/prebuilt/dtb \
  d07200e09664a8ea64ec58b8ef05ef58976a1910e7d659325d86abd58db061e2
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
tar -xzf "$cache/u-boot-2025.10.tar.gz" -C "$tmp" --strip-components=1
python3 p1m/uefi/prepare.py "$tmp" dandelion
# app.S uses the same internal incbin filename for both board builds.
cp "$out/BOOTAA64.EFI" "$tmp/p1m.efi"
export ARCH=arm CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
export HOSTCFLAGS="${HOSTCFLAGS:-} -DOPENSSL_ENGINE_STUBS"
make -s -C "$tmp" dandelion_defconfig
make -s -C "$tmp" -j"${JOBS:-6}" u-boot.bin
cp "$tmp/u-boot.bin" "$out/"
cp "$tmp/.config" "$out/uboot.config"
python3 redmi9a/pack.py "$cache/dandelion.dtb"
