#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=build/p1m-uefi
cache=${XDG_CACHE_HOME:-$HOME/.cache}/uoad
mkdir -p "$out" "$cache"
python3 ui.py --p1m-uefi
fetch() {
    if [[ ! -s $cache/$1 ]]; then
        curl --fail --location --retry 2 "$2" -o "$cache/$1.part"
        mv "$cache/$1.part" "$cache/$1"
    fi
}
fetch u-boot-2025.10.tar.gz https://codeload.github.com/u-boot/u-boot/tar.gz/refs/tags/v2025.10
fetch p1m-Image.gz-dtb https://raw.githubusercontent.com/svoboda18/android_twrp_lenovo_p1m/master/prebuilt/kernel
echo "5414ee86562abc5ed524c6dc5e092511ad281441020a88e7027de6e83fd16116  $cache/u-boot-2025.10.tar.gz" | sha256sum -c
target=aarch64-unknown-uefi
if [[ -n ${NEXT_EFI:-} ]]; then
    cp "$NEXT_EFI" "$out/next.efi"
else
    cargo build --locked --release --target "$target" --bin p1m-check
    cp "target/$target/release/p1m-check.efi" "$out/next.efi"
fi
cargo build --locked --release --target "$target" --bin p1m-loader
cp "target/$target/release/p1m-loader.efi" "$out/BOOTAA64.EFI"
# Build in a fresh tree outside the project: U-Boot forbids spaces in paths.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
tar -xzf "$cache/u-boot-2025.10.tar.gz" -C "$tmp" --strip-components=1
python3 p1m/uefi/prepare.py "$tmp"
cp "$out/BOOTAA64.EFI" "$tmp/p1m.efi"
export ARCH=arm CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
export HOSTCFLAGS="${HOSTCFLAGS:-} -DOPENSSL_ENGINE_STUBS"
make -s -C "$tmp" p1m_defconfig
make -s -C "$tmp" -j"${JOBS:-6}" u-boot.bin
cp "$tmp/u-boot.bin" "$out/"
cp "$tmp/.config" "$out/uboot.config"
python3 p1m/uefi/pack.py "$out/u-boot.bin" "$cache/p1m-Image.gz-dtb" "$out/UOAD-P1ma40-experimental.img"
