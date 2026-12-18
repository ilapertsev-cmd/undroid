# UOAD for QEMU · Быстрый старт

Linux, QEMU AArch64 + EDK II. Компилятор не нужен. No compiler required.
Install one set of packages / Установите пакеты для своей системы:

```bash
# Fedora
sudo dnf install qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64
# Ubuntu / Debian
sudo apt install qemu-system-arm qemu-system-gui qemu-efi-aarch64
```

В папке с архивом и файлом `.sha256` / From the download directory:

```bash
sha256sum -c UOAD-QEMU.tar.gz.sha256
mkdir -p UOAD-QEMU
tar -xzf UOAD-QEMU.tar.gz -C UOAD-QEMU
bash UOAD-QEMU/run.sh
```

Если архив уже распакован / Already extracted? Run `bash run.sh`.
Другой путь к прошивке / Custom firmware: `UEFI_FD=/path/to/QEMU_EFI.fd bash run.sh`.

Мышь / click · ← → вкладки / tabs · ↑ ↓ выбор / select · Enter ОК · Esc назад / back.
«Запустить» запускает тестовое приложение / **Запустить** runs the test EFI.
`qemu.img` — только для эмулятора / emulator only.

GPL-2.0-or-later. Исходники / Source: `UOAD-source.tar.gz` in the same release.
