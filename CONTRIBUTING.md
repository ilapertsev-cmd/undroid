# Как помочь / Contributing

Пишите по-русски или по-английски. Russian and English are welcome.
Start with [the build guide](README.en.md). No phone is required.

1. Создайте форк и ветку / Fork and branch: `git switch -c improve-menu`.
2. Внесите одно изменение / Keep each PR focused.
3. Проверьте / Test: `cargo fmt --check`, `make check-qemu`, `make qemu`.
4. Опишите результат, для интерфейса приложите скриншот /
   Describe the result and attach a screenshot for UI changes.

## Карта проекта / Code map

| Файл / File | Назначение / Purpose |
|---|---|
| `redmi9a/art.py` | Генерация изображений и текста / UI sprites and text |
| `redmi9a/main.rs` | Общее меню, клавиши, таймер, запуск EFI / shared menu logic |
| `src/display.rs`, `src/tablet.rs` | QEMU ramfb, USB HID |
| `p1m/uefi/check.rs` | Демонстрационное EFI / sample EFI payload |
| `redmi9a/run.sh` | Запуск QEMU / launcher |
| `tests/qemu.py` | Загрузка из архива, клавиатура и касание / packaged boot and input test |

`santoni` selects the 720 × 1280 layout; `redmi-ramfb` enables QEMU devices.
The directory names reflect the original mobile ports. Use Make to generate
the graphics and embedded payload before compiling the Rust menu.

**Первые задачи / Starter ideas:** добавить английский перевод подсказок,
проверить запуск на Debian или расширить тест отмены перезагрузки.
Translate the help text, verify the Debian setup, or test reset cancellation.

Не добавляйте прошивки, ключи подписи и данные телефонов. Please keep
firmware dumps, signing keys and device information out of patches.
Contributions use the project license, GPL-2.0-or-later.
