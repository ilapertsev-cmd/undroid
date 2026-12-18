# UOAD · UEFI on All Devices

[English](README.en.md) · [Быстрый старт](QUICKSTART.md) · [Как помочь](CONTRIBUTING.md) · [Другие профили](PROFILES.md)

UOAD — экспериментальное загрузочное меню на Rust для ARM64 UEFI. Основная
версия запускается в QEMU с EDK II. Для экспериментов достаточно компьютера
с Linux, даже на x86-64 без KVM.

<img src="redmi4x/menu.png" width="320" alt="Меню UOAD в QEMU: приоритет загрузки, параметры и справка">

В портретном меню 720 × 1280 можно включить таймер, выбрать устройство,
запустить встроенное EFI-приложение и вернуться в меню. Работают мышь
и клавиатура. Интерфейс на русском. Характеристики телефона в шапке —
данные профиля. Загрузка ОС, microSD и USB OTG пока не реализована.

## Запуск за несколько минут

Если есть готовый `UOAD-QEMU.tar.gz`, [запустите его без компилятора](QUICKSTART.md).
Для сборки из клона репозитория установите [Rust через rustup](https://rustup.rs/)
и пакеты вашей системы:

```bash
# Fedora
sudo dnf install make gcc mtools python3-pillow fontconfig adwaita-sans-fonts qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64

# Ubuntu 24.04 / Debian
sudo apt install build-essential mtools python3-pil fontconfig fonts-dejavu-core qemu-system-arm qemu-system-gui qemu-efi-aarch64
```

В корне репозитория:

```bash
rustup target add aarch64-unknown-uefi
make qemu
```

Клик имитирует касание. **← →** меняют вкладку, **↑ ↓** выбирают пункт,
**Enter** подтверждает, **Esc** возвращает на главную. Для выхода закройте окно.

## Попробовать своё EFI

```bash
make qemu-pack NEXT_EFI=/путь/к/приложению.efi
make qemu
```

Выберите «Встроенный EFI» → «Запустить». Нужен файл ARM64 UEFI.
`make qemu` использует готовый диск, если он есть. После правок выполните
`make qemu-pack` для пересборки. `make check-qemu` пересобирает стандартный
пример и проверяет его без графического окна.

## Участие

Начните с [карты кода и первой задачи](CONTRIBUTING.md). Обсуждения и PR
принимаются на русском и английском. Экспериментальные
[порты телефонов](PROFILES.md) не проверены на физических устройствах.
Образ QEMU предназначен только для эмулятора.

Лицензия проекта: [GPL-2.0-or-later](LICENSE). [Зависимости](THIRD_PARTY.md).
