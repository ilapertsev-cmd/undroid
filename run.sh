#!/bin/bash
set -eu
cd "$(dirname "$0")"
fw=${UEFI_FD:-/usr/share/edk2/aarch64/QEMU_EFI.fd}
[[ -r $fw ]] || { echo "Не найден EDK II: $fw" >&2; exit 1; }
[[ -r build/uoad.img ]] || { echo "Сначала выполните make" >&2; exit 1; }
exec qemu-system-aarch64 -name 'UOAD • ARM64' -machine virt -cpu cortex-a72 \
  -m 512M -smp 2 -bios "$fw" -nic none -device ramfb \
  -device qemu-xhci -device usb-kbd -device usb-tablet \
  -drive if=none,id=esp,file=build/uoad.img,format=raw,snapshot=on \
  -device virtio-blk-pci,drive=esp,bootindex=1 "$@"
