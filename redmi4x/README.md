# UOAD Mobile UEFI — Redmi 4X (santoni)

Qualcomm MSM8940 / Snapdragon 435, ARM64, 720 × 1280. [Меню в QEMU](menu.png).
Сборка экспериментальная. На физическом смартфоне запуск не проверен.

## Fedora

Из корня UOAD с готовым `build/redmi4x/qemu.img`:

```bash
PROFILE=redmi4x bash redmi9a/run.sh
```

Для QEMU нужны `qemu-system-aarch64-core`, `qemu-ui-gtk`, `edk2-aarch64`.
Для пересборки установите зависимости из [основной инструкции](../README.md)
и [инструкции кросс-сборки](../p1m/uefi/README.md), а также `dtc`,
`e2fsprogs` и `android-tools`.

```bash
make run-redmi4x       # пересобрать EFI и открыть QEMU
make redmi4x-uefi      # собрать U-Boot, DTB и файловую систему ext2
make check-redmi4x     # проверить стандартную сборку с тестовым EFI
make redmi4x-inspect   # прочитать профиль подключённого Android через ADB
```

Для ADB включите отладку по USB, подключите один телефон и подтвердите
доступ на его экране. Профиль сохраняется в `build/redmi4x/phone.json`.
Скрипт не устанавливает lk2nd, не разблокирует и не прошивает телефон.

## Как устроен запуск

В `build/redmi4x/` находятся `BOOTAA64.EFI` для GOP и `qemu.img` для
EDK II с виртуальным экраном. Общий код меню лежит в `redmi9a/`; профиль
`santoni` выбирает отдельные ресурсы, разрешение и координаты касаний.
В QEMU работают мышь, стрелки, Enter и Esc. По умолчанию «Запустить»
вызывает тестовый ARM64 EFI. Другой файл можно встроить при сборке:
`make redmi4x-uefi NEXT_EFI=/путь/к/приложению.efi`.

`UOAD-santoni-lk2nd.ext2` — файловая система с `extlinux/extlinux.conf`,
`Image` и минимальным DTB. **Это не Android boot.img. Не записывайте её
в boot или recovery.** Она рассчитана на уже работающий
[lk2nd для santoni](https://github.com/msm8916-mainline/lk2nd/blob/b1a546b4eb3d2ad21c7f0121cb88fce62e11e078/lk2nd/device/dts/msm8952/msm8940-xiaomi-santoni.dts)
с поддержкой [extlinux и simplefb](https://github.com/msm8916-mainline/lk2nd/blob/b1a546b4eb3d2ad21c7f0121cb88fce62e11e078/Documentation/boot.md).
Сам lk2nd в комплект не входит. Профиль предполагает окно 50 МиБ без
initramfs, вход `0x80080000`, DTB в `0x83000000`. Драйвер принимает
включённый framebuffer `x8r8g8b8` с совпадающим резервом памяти.

Для телефона реализован опрос GPIO 91: отпустить «Громкость +» после
короткого нажатия — следующий пункт, после 0,6 с — выбрать, после 1,6 с —
сменить вкладку. Работа кнопки, дисплея и сброса на плате не подтверждена.
Драйверов сенсора, eMMC, microSD и USB OTG в этой ступени нет.
Проверка GPT требует предоставленного платформой EFI Block I/O.
Загрузка Android не реализована.

`check.py` извлекает файлы ext2 через debugfs, запускает `Image` в QEMU
с имитацией передачи DTB от lk2nd (`test.dts`), сравнивает основную часть
кадра с `menu.png` без часов и нижних подсказок, сохраняет `gop.png` и
проверяет запуск второго EFI через UART. Чтение ext2 самим lk2nd и работу
контроллеров Qualcomm этот тест не проверяет.
