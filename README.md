# undroid · Xiaomi Mi A2 Lite

Экспериментальное меню ARM64 UEFI на Rust для `daisy` (Snapdragon 625,
1080 × 2280). Разработка и проверка идут на QEMU `virt` с EDK II.
На телефоне требуется работающая UEFI с GOP; старт на реальном аппарате
и драйверы контроллеров MSM8953 ещё не проверены. EFI нельзя прошивать
вместо Android boot image.

## Сборка

Linux, GNU Make 4.3+, Rust stable через rustup, Python 3 с Pillow.

```bash
# Ubuntu 24.04
sudo apt install make mtools fontconfig fonts-dejavu-core python3-pil \
  qemu-system-arm qemu-system-gui qemu-efi-aarch64 7zip xorriso
# Или Fedora
sudo dnf install make mtools fontconfig dejavu-sans-fonts python3-pillow \
  qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64 7zip xorriso

rustup target add aarch64-unknown-uefi --toolchain stable
export RUSTUP_TOOLCHAIN=stable
make daisy
make qemu
```

`build/daisy/BOOTAA64.EFI` использует GOP. `build/daisy/qemu.img` — отдельный
FAT-диск для QEMU с ramfb. [Daisy Lab](daisy/README.md) воспроизводит
разметку и область заставки из Fastboot ROM. Образы в Git не входят.

## Управление

Мышь или касания, ← → вкладки, ↑ ↓ выбор, Enter подтверждение, Esc назад.
Тема, задержка таймера, часы и подсказки хранятся в UEFI. В QEMU для этого
служит `vars.fd` рядом с `qemu.img`. Выбор загрузчика и автозапуск не сохраняются.

* **Встроенный** запускает тестовое приложение; при сборке его можно заменить
  через `make daisy NEXT_EFI=/путь/к/приложению.efi`.
* **Файлы EFI** → **Запустить** открывает загрузочный том только для чтения.
  **Другие тома** открывает первый дополнительный том. В браузере ← → или
  касание заголовка переключают тома. Выберите папку или подтвердите запуск
  файла `.efi` повторным нажатием. Поддерживаются ARM64 EFI-приложения,
  включая загрузчики ОС. Прямой запуск Android `boot.img` не реализован.
* **Windows PE ARM64**: [подготовка носителя и запуск](WINPE.md).
  `make qemu-winpe` использует `media/WinPE_ARM64.img`.

## Проверки

```bash
make check-qemu      # меню, ввод, темы, файловый браузер, запуск EFI
make check-winpe     # тестовые носители без файлов Microsoft
make check-daisy-lab # требуется Fastboot ROM и fdtget
make daisy-info      # диагностика одного подключённого телефона через ADB
```

[Лицензия](LICENSE) · [Зависимости](THIRD_PARTY.md)
