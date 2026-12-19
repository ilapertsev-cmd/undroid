# undroid · Mi A2 Lite · Быстрый старт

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
sha256sum -c undroid-QEMU.tar.gz.sha256
mkdir -p undroid-QEMU
tar -xzf undroid-QEMU.tar.gz -C undroid-QEMU
bash undroid-QEMU/run.sh
```

Если архив уже распакован / Already extracted? Run `bash run.sh`.
Другой путь к прошивке / Custom firmware: `UEFI_FD=/path/to/QEMU_EFI.fd bash run.sh`.

Мышь / click · ← → вкладки / tabs · ↑ ↓ выбор / select · Enter ОК · Esc назад / back.
**Настройки → Тема**: Графит · Шалфей · Песок / Graphite · Sage · Sand.
«Запустить» запускает тестовое приложение / **Запустить** runs the test EFI.
`qemu.img` — только для эмулятора / emulator only.

С собственным носителем ARM64 / With your own ARM64 media:

```bash
WINPE="/path/to/WinPE_ARM64.iso" bash run.sh
```

ISO: Python 3, 7-Zip (`7z` or `7zz`), `mtools`. RAW FAT32: `.img`.
Select **Windows PE** → **Запустить**. See [WINPE.md](WINPE.md).
Автозапуск через 5 секунд / Auto-start after 5 seconds:
`WINPE_AUTO=1 WINPE="/path/to/WinPE_ARM64.iso" bash run.sh`.

GPL-2.0-or-later. Исходники / Source: `undroid-source.tar.gz` in the same release.
