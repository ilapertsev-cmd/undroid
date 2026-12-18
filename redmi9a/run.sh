#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [[ -f qemu.img ]]; then
    image=qemu.img
    profile=redmi4x
else
    profile=${PROFILE:-redmi9a}
    image=../build/$profile/qemu.img
fi
fw=${UEFI_FD:-}
if [[ -z $fw ]]; then
    for fw in /usr/share/edk2/aarch64/QEMU_EFI.fd /usr/share/qemu-efi-aarch64/QEMU_EFI.fd; do
        [[ ! -r $fw ]] || break
    done
fi
[[ -r $fw ]] || { echo "Не найден EDK II: $fw" >&2; exit 1; }
[[ -r $image ]] || { echo "Сначала выполните make $profile" >&2; exit 1; }
if [[ $# == 0 && $profile == redmi4x ]]; then
    set -- -display gtk,zoom-to-fit=on
fi
exec qemu-system-aarch64 -name "UOAD • $profile" -machine virt -cpu cortex-a53 \
  -m 1024M -smp 4 -bios "$fw" \
  -nic none -device ramfb -device qemu-xhci -device usb-kbd -device usb-tablet \
  -drive if=none,id=esp,file=$image,format=raw,snapshot=on \
  -device virtio-blk-pci,drive=esp,bootindex=1 "$@"
