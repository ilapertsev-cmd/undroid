#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/redmi4x
cache=${XDG_CACHE_HOME:-$HOME/.cache}/uoad
mkdir -p "$cache" "$out/lk2nd/extlinux"
archive="$cache/u-boot-2025.10.tar.gz"
if [[ ! -s $archive ]]; then
    curl -fL --retry 2 https://codeload.github.com/u-boot/u-boot/tar.gz/refs/tags/v2025.10 -o "$archive.part"
    mv "$archive.part" "$archive"
fi
echo "5414ee86562abc5ed524c6dc5e092511ad281441020a88e7027de6e83fd16116  $archive" | sha256sum -c
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
tar -xzf "$archive" -C "$tmp" --strip-components=1
python3 p1m/uefi/prepare.py "$tmp" santoni
cp "$out/BOOTAA64.EFI" "$tmp/p1m.efi"
export ARCH=arm CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
export HOSTCFLAGS="${HOSTCFLAGS:-} -DOPENSSL_ENGINE_STUBS"
make -s -C "$tmp" santoni_defconfig
make -s -C "$tmp" -j"${JOBS:-6}" u-boot.bin
cp "$tmp/u-boot.bin" "$out/lk2nd/Image"
dtc -I dts -O dtb -o "$out/lk2nd/msm8940-xiaomi-santoni.dtb" redmi4x/handoff.dts
cp redmi4x/extlinux.conf "$out/lk2nd/extlinux/"
mke2fs -q -t ext2 -b 4096 -I 128 -L UOAD -d "$out/lk2nd" -F "$tmp/uoad.img" 32M
mv "$tmp/uoad.img" "$out/UOAD-santoni-lk2nd.ext2"
