# undroid · Xiaomi Mi A2 Lite (`daisy`)

Основной профиль: Qualcomm MSM8953 (Snapdragon 625), 8 × Cortex-A53,
Adreno 506, экран 1080 × 2280. Не путать с Mi A2 (`jasmine`).

```bash
make daisy           # собрать EFI для GOP и отдельный диск эмулятора
make qemu            # запустить профиль
make daisy-check     # проверить меню, темы, ввод и запуск EFI в QEMU
make daisy-info      # прочитать параметры одного подключённого Android через ADB
```

Для сборки нужны [зависимости из README](../README.md). Для диагностики —
`android-tools`, при необходимости `make daisy-info ADB=/путь/к/adb`.
Отчёт `build/daisy/phone.json` содержит модель, платформу, экран, слот A/B
и доступные свойства загрузки. Скрипт не монтирует и не записывает разделы.

**Настройки → Тема**: нажмите на кружок или используйте Enter для смены
темы по кругу. Клавиши от главной страницы: →, ↓, ↓, Enter.
Темы «Графит», «Шалфей» и «Песок» используют одинаковые размеры элементов.
Выбор сохраняется в переменной UEFI `undroid`. Сброс настроек возвращает «Графит».

## QEMU с картой из заводской прошивки

```bash
# Нужен fdtget (Fedora: dtc, Debian: device-tree-compiler).
# Если архив в другой папке: export DAISY_ROM=/путь/к/архиву.tgz
make check-daisy-lab
make run-daisy-lab
make daisy-winpe     # автоматическая загрузка media/WinPE_ARM64.img
```

`daisy/firmware.py` по умолчанию читает Fastboot Global V11.0.21.0.QDLMIXM
из `~/Загрузки/undroid-daisy/firmware/`. Проверяет SHA-256 `boot.img` и
`gpt_main0.bin`. Результаты остаются локально в `build/daisy/lab/`.
Повторный запуск без пересборки: `DAISY_LAB=1 ./build/daisy/run.sh`.

Для [Windows PE ARM64](../WINPE.md) используются 4 виртуальных ядра `max`,
4 ГиБ RAM, GICv3 и ACPI. Сохраняются область заставки и виртуальная GPT.
WinPE загружается с отдельного USB-тома. Для ручного выбора добавьте `WINPE_AUTO=0`.

Из 58 DTB после gzip-ядра выбран №27 (с нуля), MSM ID 293,
board ID `0x1000b 9`. `profile.json` содержит параметры панелей, регистры
и границы разделов в секторах по 512 байт. Сверка: Xiaomi `daisy-q-oss`,
`arch/arm/boot/dts/qcom/msm8953-{daisy,mdss}.dtsi` и `msm8953-qrd-sku3-daisy.dts`.

| Данные прошивки | Использование |
|---|---|
| `0x90000000` + `0x1000` | DFPS, исключена из буфера |
| `0x90001000` + `0x13ff000` | cont_splash_mem; начало используется для ramfb через AllocateAddress |
| `0x01a00000`, `0x07824900`, `0x078af000` | MDP, SDHCI, UART; только справочные адреса MSM8953 |
| `0x80008000`, `0x81000000`, `0x80000100` | поля kernel, ramdisk и tags заголовка Android |

Адреса заголовка не являются гарантированной картой памяти после LK.
У распакованного ARM64 Image `text_offset=0x80000`; при размещении от
`0x80000000` ядро пересекло бы ramdisk из заголовка. Поэтому эти адреса
не используются для загрузки Android. `memory/reg` в DTB заполнен нулями.

Диск `emmc.img` — разреженный файл на 32 млрд байт. В заводском шаблоне
не задан конец диска. Для виртуальной ёмкости пересчитаны конец `userdata`,
обе GPT и CRC, сгенерированы новые GUID. Все 60 разделов пустые.
QEMU подключает диск только для чтения через VirtIO. Проверка выбирает
«Система → Проверка GPT» и сравнивает сообщение об успехе с пикселями
из гостевой памяти по адресу области заставки. Сборка для GOP этот
механизм не использует.

## Границы проверки

* `build/daisy/qemu.img` — FAT-диск **только для QEMU**. `virt` с ramfb,
  8 виртуальными Cortex-A53 и 3 ГиБ RAM не эмулирует контроллеры Qualcomm.
  [WinPE](../WINPE.md) использует отдельный профиль QEMU.
* `build/daisy/BOOTAA64.EFI` — приложение ARM64 для уже работающей UEFI.
  Ищет режим GOP 1080 × 2280, использует стандартные ввод UEFI и
  Absolute Pointer при наличии. Нет обращений к QEMU ramfb в этой сборке.
  Это не Android boot image. Самостоятельная загрузка на Mi A2 Lite,
  кнопки, сенсор, eMMC и вывод через реальную панель ещё не проверены.
* Перед аппаратным портированием сверить ревизию, активный слот, дисплей,
  загрузочную цепочку и доступность разрешённого старта из RAM.
  Не прошивать EFI в `boot_a`/`boot_b`.

Источники: [TeamWin BoardConfig](https://github.com/TeamWin/android_device_xiaomi_daisy/blob/android-8.1/BoardConfig.mk),
[профиль PixelExperience](https://github.com/PixelExperience/wiki/blob/master/_data/devices/daisy.yml),
[дерево lk2nd](https://github.com/msm8916-mainline/lk2nd/blob/main/lk2nd/device/dts/msm8953/msm8953-xiaomi-daisy.dts).
В дереве lk2nd описано несколько вариантов панели, поэтому модель сенсора
не фиксируется по одному названию телефона.
