# undroid · Windows PE ARM64

Цепочка: QEMU AArch64 → EDK II → undroid → выбор Windows PE ARM64 →
Windows Boot Manager → Windows PE. Проверено в QEMU 11.1.3 на Fedora:
Windows PE ARM64, сборка 26100 из дополнения ADK 10.1.26100.9457,
загрузилась с FAT32 через `\EFI\BOOT\BOOTAA64.EFI` до командной строки.
После `wpeinit` команда `ver` показала `10.0.26100.1`, а `set proc` —
`PROCESSOR_ARCHITECTURE=ARM64`. Этот тест проводился отдельно от
автоматических тестов, без включения файлов Microsoft в репозиторий.

## 1. Создать WinPE на Windows

1. С [сайта Microsoft](https://learn.microsoft.com/windows-hardware/get-started/adk-install)
   установите Windows ADK с компонентом **Deployment Tools**, затем
   **Windows PE add-on** той же версии с поддержкой ARM64.
2. Откройте **Deployment and Imaging Tools Environment** от имени администратора.
   Для `copype` укажите новый каталог. Выполните:

```bat
copype arm64 C:\WinPE_ARM64
Dism /Get-WimInfo /WimFile:C:\WinPE_ARM64\media\sources\boot.wim /Index:1
MakeWinPEMedia /ISO C:\WinPE_ARM64 C:\WinPE_ARM64.iso
```

Проверьте в выводе DISM архитектуру **ARM64**. Не используйте `amd64` или `x86`.
Перенесите ISO на Linux. Не добавляйте файлы WinPE в Git.
Справка Microsoft: [CopyPE](https://learn.microsoft.com/windows-hardware/manufacture/desktop/copype-command-line-options),
[MakeWinPEMedia](https://learn.microsoft.com/windows-hardware/manufacture/desktop/winpe-create-usb-bootable-drive).

## 2. Запустить на Linux

Установите зависимости QEMU из README. Для ISO дополнительно:

```bash
# Fedora
sudo dnf install 7zip mtools python3
# Ubuntu 24.04
sudo apt install 7zip mtools python3
```

Из корня репозитория:

```bash
# Для локального RAW-образа media/WinPE_ARM64.img:
make qemu-winpe
# С картой памяти и разметкой Daisy Lab:
make daisy-winpe
# Без автозапуска:
make daisy-winpe WINPE_AUTO=0
# Для произвольного пути:
make qemu-winpe WINPE="$HOME/Downloads/WinPE_ARM64.iso"
# Или готовый файл RAW с томом FAT32:
make qemu-winpe WINPE="$HOME/Downloads/WinPE_ARM64.img"
```

Из распакованного архива без Rust:

```bash
WINPE="$HOME/Downloads/WinPE_ARM64.iso" bash run.sh
```

Для `.iso` скрипт извлекает файлы ISO/UDF через 7-Zip и создаёт временный
том FAT32. Это позволяет открыть EFI, BCD и WIM на **одной** файловой системе:
сам по себе загрузочный раздел El Torito может содержать только EFI.
Оставьте свободное место для двух копий содержимого и запаса под FAT.
Можно задать `TMPDIR` на диске с достаточным местом. Один файл должен быть
меньше 4 ГиБ. Остальные расширения трактуются как RAW, не как QCOW2 или VHDX.
`.wim` без загрузочного тома не подходит. QEMU работает в режиме snapshot.

`make qemu-winpe` и `make daisy-winpe` выбирают проверенный носитель WinPE
автоматически. Любая клавиша или касание отменяет таймер на 5 секунд.
`make daisy-winpe` требует [архив Xiaomi и fdtget](daisy/README.md).
При запуске через `run.sh` для такого же поведения задайте `WINPE_AUTO=1`.

Для ручного выбора в разделе «Загрузка» щёлкните **Windows PE** в верхней полосе. В строке
«Первое устройство» появится **Windows PE ARM64**. Нажмите **Запустить**.
С клавиатуры от начального экрана: Enter, ↑, ↑, Enter. При переходе к Windows
экран может оставаться чёрным несколько десятков секунд. Дождитесь окончания
`wpeinit`, затем выполните `ver` и `echo %PROCESSOR_ARCHITECTURE%` → `ARM64`.

## 3. Что проверяет undroid

Профиль `virt` с ACPI и GICv3, TCG `max,pauth-impdef=on`, 4 ядра, 4096 МиБ,
EDK II, ramfb, USB-клавиатура и абсолютный USB-указатель. Диск undroid — VirtIO
с bootindex 1. WinPE — USB Mass Storage за xHCI с bootindex 2; для этого тома
не требуется драйвер VirtIO в WinPE. Нужны штатные USB-драйверы в образе.
Перед запуском undroid возвращает управление экраном GOP (предпочтительно 1024 × 768).

`src/winpe.rs` перечисляет Simple File System, пропускает свой том и
проверяет на внешнем томе:

- `\sources\boot.wim` с сигнатурой MSWIM и стандартным XML ADK UTF-16LE
  с `<ARCH>12</ARCH>` (ARM64). Смешанные архитектуры не поддерживаются.
- `\EFI\Microsoft\Boot\BCD` или `\Boot\BCD`.
- Сначала `\EFI\Microsoft\Boot\bootmgfw.efi`, затем `\EFI\BOOT\BOOTAA64.EFI`.
  Принимаются EFI-приложения PE32+ с Machine `0xAA64`. Копии undroid и UOAD v0.4
  с собственной секцией `.uoad` исключаются. Это проверка формата, не подписи.

Загрузчик повторно проверяется при запуске. В `LoadImage` передаётся полный
Device Path тома с узлом FilePath, без буфера образа. undroid сверяет `DeviceHandle`
дочернего образа и вызывает `StartImage`. `ExitBootServices` остаётся за
загрузчиком ОС. Если управление возвращается, восстанавливается меню 1080 × 2280.

## 4. Диагностика

Serial выводится в терминал. Для записи из корня проекта:

```bash
make qemu-winpe WINPE="$HOME/Downloads/WinPE_ARM64.iso" 2>&1 | tee winpe.log
grep -a 'undroid:' winpe.log
```

Ищите `ACPI2=true`, `Simple File System`, `found ARM64 EFI application`,
`LoadImage EFI_STATUS=0x0000000000000000` и `StartImage device=...`.
Последняя строка подтверждает вызов, но не загрузку Windows. Если EFI вернул
ошибку, её код виден в справке. **Esc** возвращает на главную.
После замены носителя перезапустите VM.

| EFI_STATUS | Что проверить |
|---|---|
| `0x8000000000000003` | Архитектуру EFI и XML WIM, формат PE32+ |
| `0x800000000000000C` | Доступность тома FAT32 в EDK II |
| `0x800000000000000E` | Наличие BCD, WIM и файлов EFI |
| `0x800000000000000F` | Скопированный undroid вместо загрузчика |
| `0x800000000000001A` | Политику проверки подписи в прошивке |

`make check-qemu check-winpe` запускает тесты без окна. Дополнительно нужны
`xorriso` и 7-Zip. Тесты создают синтетические данные и своё приложение
`tests/efi/media_check.rs`, не содержат Windows и не проверяют разбор BCD
загрузчиком Microsoft. Логи и кадры сохраняются в `build/daisy/`.
