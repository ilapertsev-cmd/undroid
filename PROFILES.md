# UOAD — дополнительные профили и первый прототип

**Текущая версия для QEMU:** `make qemu` открывает портретное меню 720 × 1280.
`make qemu-pack` пересобирает только эмуляторную версию и создаёт
`build/UOAD-QEMU.tar.gz`. Распакуйте в отдельную папку и запустите
`bash run.sh`. Для Fedora: `sudo dnf install qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64`.
Управление: мышь, стрелки, Enter и Esc. [Снимок экрана](redmi4x/menu.png).

Первый прототип для QEMU AArch64. Это приложение UEFI на Rust, которое запускает
EDK II с виртуального FAT-диска. Оно демонстрирует меню в стиле смартфона,
не содержит ОС и не предназначено для прошивки телефонов.

![Главный экран в QEMU](UOAD.png)

## Redmi 4X — профиль santoni

`make run-redmi4x` — меню 720 × 1280 в QEMU. `make redmi4x-uefi` собирает
экспериментальную вторую ступень для lk2nd. [Снимок](redmi4x/menu.png)
и [инструкция](redmi4x/README.md).

## Redmi 9A — профиль dandelion

Монохромное меню UOAD Mobile UEFI, 720 × 1600. `make run-redmi9a`
запускает интерактивную версию в QEMU. [Снимок экрана](redmi9a/menu.png)
и [инструкция по сборке](redmi9a/README.md).

## Lenovo P1ma40: экспериментальный загрузчик UEFI

Отдельная цель `make p1m-uefi` собирает вторую ступень на базе U-Boot
для запуска ARM64 EFI-приложений после MediaTek LK. Проверка — `make check-p1m`.
Подробности и ограничения: [p1m/uefi/README.md](p1m/uefi/README.md).

## Lenovo P1m: меню для Android

`build/UOAD-P1m.apk` — отдельное приложение для Android 5.0+ с графикой
720 × 1280. Скопируйте APK по USB в Download, откройте его на телефоне
и выберите «Установить». Запустите UOAD из списка приложений.
Меню читает часы, заряд и сведения об Android. «Вернуться в Android»
закрывает приложение, «Перезапустить UOAD» сбрасывает настройки меню.
Это порт интерфейса, он не меняет загрузчик. Образ `uoad.img` предназначен
только для QEMU.

Для пересборки: JDK 17, zip, зависимости `ui.py` из раздела ниже,
Android SDK Platform 34 и Build Tools 34.0.0. Укажите `ANDROID_HOME`
и выполните `make p1m`. Можно отдельно задать `ANDROID_JAR`, `BUILD_TOOLS`.
Для JDK 25 используйте `ECJ_JAR=/путь/ecj-3.38.0.jar make p1m`, чтобы
обойти несовместимость javac 25 с D8 из Build Tools 34. Локальный ключ
для подписи демо создаётся в `~/.local/share/uoad/p1m-debug.jks`.

## Быстрый запуск на Fedora

Если QEMU и EDK II уже установлены, достаточно:

```bash
./run.sh
```

Для готовой сборки нужен `build/uoad.img`. Если его нет, выполните сборку ниже.
Установка пакетов для запуска:

```bash
sudo dnf install qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64
```

Скрипт использует `/usr/share/edk2/aarch64/QEMU_EFI.fd`. Другой путь можно
передать через `UEFI_FD=/путь/к/QEMU_EFI.fd ./run.sh`. На x86_64 эмуляция
работает без KVM. Дождитесь окончания старта EDK II. Для выхода закройте окно QEMU.

## Сборка из исходников

```bash
sudo dnf install make mtools python3-pillow fontconfig adwaita-sans-fonts rustup
# Если Rust ещё не настроен: rustup default stable
rustup target add aarch64-unknown-uefi
make
./run.sh
```

Если `rustup` уже установлен, ставить его через DNF повторно не нужно.
Нужен современный Rust с поддержкой edition 2024. При первой сборке Cargo
скачивает зависимости из `Cargo.lock`. `make run` собирает и запускает проект,
`make clean` удаляет сборку.

`ui.py` рисует экраны и элементы управления. Cargo встраивает их в
`build/BOOTAA64.EFI`, а mtools помещает файл в `EFI/BOOT/` образа
`build/uoad.img`. Конфигурация `run.sh` важна: `src/display.rs` настраивает
`ramfb` через `fw_cfg` машины `virt`, а `src/tablet.rs` читает USB HID
от QEMU `usb-tablet`.

## Управление

Нажмите на кнопку мышью или используйте ↑/↓, Enter и Esc. Ввод мыши
имитирует одиночное касание. Часы показывают время UEFI, заряд 87% условный.

* **Загрузить систему** — демонстрация с индикатором прогресса.
* **Настройки** — включение и отключение переходов и часов до перезапуска.
* **Информация об устройстве** — параметры виртуальной машины из `run.sh`.
* **Перезагрузка** — вызов UEFI ResetSystem после подтверждения. По умолчанию выбрана отмена.

Проверено в Fedora 45 с QEMU 11.1.3 и EDK II `edk2-aarch64-20261117`:
загрузка до экрана 480 × 856, клавиатура, нажатия через USB-планшет,
скрытие часов, демозагрузка и возврат в главное меню после сброса.
`UOAD.png` — снимок экрана эмулятора.
