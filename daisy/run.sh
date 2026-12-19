#!/bin/bash
set -eu
if [[ -n ${WINPE:-} ]]; then
    [[ -f $WINPE && -r $WINPE ]] || { echo "Не найден образ WinPE: $WINPE" >&2; exit 1; }
    WINPE=$(realpath -- "$WINPE")
    if [[ ${WINPE,,} == *.iso ]]; then
        exec python3 "$(dirname "$0")/winpe_iso.py" "$WINPE" "$0" "$@"
    fi
fi
cd "$(dirname "$0")"
image=qemu.img
profile=daisy
fw=${UEFI_FD:-}
if [[ -z $fw ]]; then
    for fw in /usr/share/edk2/aarch64/QEMU_EFI.fd /usr/share/qemu-efi-aarch64/QEMU_EFI.fd; do
        [[ ! -r $fw ]] || break
    done
fi
[[ -r $fw ]] || { echo "Не найден EDK II: $fw" >&2; exit 1; }
[[ -r $image ]] || { echo "Сначала выполните make $profile" >&2; exit 1; }
if [[ $# == 0 ]]; then
    set -- -display gtk,zoom-to-fit=on
fi
machine=(-machine virt -cpu cortex-a53 -m 3072M -smp 8)
media=()
# Keep each QEMU installation's variable store separate from the boot disk.
vars=${UNDROID_VARS:-vars.fd}
if [[ ! -e $vars ]]; then
    truncate -s 64M "$vars"
fi
if [[ ${DAISY_LAB:-0} == 1 ]]; then
    media=(-fw_cfg name=opt/undroid/splash,file=lab/splash.bin
           -drive if=none,id=emmc,file=lab/emmc.img,format=raw,readonly=on
           -device virtio-blk-pci,drive=emmc,serial=daisy-lab,bootindex=3)
fi
if [[ -n ${WINPE:-} ]]; then
    machine=(-machine virt,acpi=on,gic-version=3 -accel tcg,thread=multi
             -cpu max,pauth-impdef=on -m 4096M -smp 4,sockets=1,cores=4,threads=1)
    media+=(-fw_cfg name=opt/uoad/winpe,string=1
           -drive "if=none,id=pe,file=${WINPE//,/,,},format=raw,snapshot=on"
           -device usb-storage,drive=pe,removable=on,bootindex=2)
    if [[ ${WINPE_AUTO:-0} == 1 ]]; then
        media+=(-fw_cfg name=opt/undroid/auto-pe,string=1)
    fi
    if [[ " $* " != *" -serial "* ]]; then
        media+=(-serial stdio -monitor none)
    fi
fi
exec qemu-system-aarch64 -name "undroid • $profile" "${machine[@]}" -bios "$fw" \
  -drive "if=pflash,unit=1,format=raw,file=${vars//,/,,}" \
  -nic none -device ramfb -device qemu-xhci -device usb-kbd -device usb-tablet \
  -drive if=none,id=esp,file=$image,format=raw,snapshot=on \
  -device virtio-blk-pci,drive=esp,bootindex=1 "${media[@]}" "$@"
