"""undroid · Mi A2 Lite. Render at twice panel resolution; share sprite offsets."""
from pathlib import Path
import subprocess
import zlib

from PIL import Image, ImageDraw, ImageFont

out = Path("build/daisy")
out.mkdir(parents=True, exist_ok=True)
font = subprocess.check_output(["fc-match", "-f", "%{file}", "Adwaita Sans"], text=True)
themes = {
    # background, surface, selection, text, secondary, highlight, button ink
    "atlas": ("#15191f", "#20262e", "#303e4d", "#dce3eb", "#a0adbc", "#a1bfda", "#182b3c"),
    "sage": ("#171e1c", "#222c29", "#32453e", "#dbe6dd", "#a4b8ac", "#a2cbb6", "#183228"),
    "sand": ("#26211f", "#332c28", "#493c33", "#ede0d3", "#c1ac9c", "#dbb895", "#3d291b"),
}
labels = ["Первое устройство", "Режим загрузки", "Автозапуск", "Таймер",
          "Часы", "Подсказки", "Тема", "Сброс настроек",
          "Платформа", "Кодовое имя", "Архитектура", "Проверка GPT"]
values = ["Встроенный EFI", "Файлы EFI", "Другие тома", "UEFI", "Выкл.", "Вкл.",
          "5 сек.", "10 сек.", "15 сек.", "Сбросить", "MSM8953", "daisy",
          "AArch64", "Проверить", "Windows PE ARM64", "Графит", "Шалфей", "Песок"]
hints = [
    ("Выберите источник загрузки", "Коснитесь карточки или нажмите Enter."),
    ("UEFI ARM64", "Другие режимы загрузки недоступны."),
    ("Запуск по таймеру", "Любое нажатие отменяет отсчёт."),
    ("Время до запуска", "Выберите 5, 10 или 15 секунд."),
    ("Часы в верхней строке", "Время предоставляет прошивка UEFI."),
    ("Подсказки к настройкам", "Нажмите, чтобы скрыть или показать их."),
    ("Вернуть начальные настройки?", "Тема, таймер, часы и подсказки будут сброшены."),
    ("Профиль Xiaomi Mi A2 Lite", "Характеристики заданы в профиле."),
    ("", ""), ("Носитель недоступен", "Для этого источника пока нет драйвера."),
    ("Приложение завершено", "Управление возвращено в undroid."),
    ("Ошибка загрузки", "Проверьте архитектуру EFI."),
    ("Перезагрузить устройство?", "Выберите «Да» или «Отмена»."),
    ("Настройки сброшены", "Восстановлена тема «Графит»."),
    ("Запуск встроенного EFI…", ""), ("Сигнатура GPT найдена", "Сектор 1 прочитан."),
    ("GPT не обнаружена", "Проверьте доступность носителя."),
    ("Проверка таблицы разделов", "Чтение сектора 1 без записи на диск."),
    ("Windows PE ARM64", "Нажмите «Запустить» для загрузки."),
    ("Запуск Windows Boot Manager…", "Windows PE ARM64"),
    ("Ошибка загрузки EFI", ""), ("Требуется загрузчик ARM64", ""),
    ("Загрузочный файл не найден", ""), ("Ошибка чтения носителя или EFI", ""),
    ("Запуск EFI запрещён", ""), ("Носитель недоступен. Проверьте FAT32.", ""),
    ("Цветовая тема", "Нажмите для смены. Выбор сохраняется в UEFI."),
    ("Настройки действуют до перезапуска", "UEFI не удалось сохранить изменения."),
    ("Файлы загрузочного тома", "Нажмите «Запустить» для просмотра папок и EFI."),
    ("Другие тома UEFI", "Нажмите «Запустить». В браузере ← → меняют том."),
]


def pt(*coords):
    return tuple(round(v * (3 if i % 2 == 0 else 2.85)) for i, v in enumerate(coords))


def canvas(w, h):
    global img, d
    img = Image.new("RGB", pt(w, h), bg)
    d = ImageDraw.Draw(img)


def save(name):
    w, h = (img.width + 1) // 2, img.height // 2
    defs.append(f"const {name}: Sprite = ({len(data)}, {w}, {h});")
    frame = img.resize((w, h), Image.Resampling.LANCZOS)
    data.extend(frame.convert("RGBA").tobytes("raw", "BGRA"))


def text(x, y, s, size, color, anchor="lm", weight=500, limit=660):
    while True:
        f = ImageFont.truetype(font, size * 3)
        if "AdwaitaSans" in font:
            f.set_variation_by_axes([min(size, 32), weight])
        if f.getlength(s) <= limit * 3:
            break
        size -= 1
    d.text(pt(x, y), s, color, f, anchor=anchor)


def box(x, y, w, h, radius, color, edge=None):
    d.rounded_rectangle(pt(x, y, x+w, y+h), radius*3, color, edge, 5)


def line(points, color, width=2):
    d.line(pt(*points), color, width*3, joint="curve")


def render():
    global img
    glyphs = list(range(32,127)) + list(range(1040,1104)) + [1025,1105]
    for i, code in enumerate(glyphs):
        canvas(16, 32)
        text(8,16,chr(code),21,fg,"mm",limit=16)
        save(f"CHAR{i}")
    defs.append(f"const CHARS: [Sprite;{len(glyphs)}] = [" +
                ",".join(f"CHAR{i}" for i in range(len(glyphs))) + "];")
    canvas(720,1600)
    text(32,110,"Файлы EFI",43,fg,weight=620)
    text(32,170,"Только чтение   ·   ← →  Сменить том",22,muted)
    for i, label in enumerate(("Назад","Выше","Ниже")):
        box(26+i*225,1415,212,90,25,surface)
        text(132+i*225,1460,label,24,accent,"mm")
    text(360,1550,"↑ ↓  Выбор    Enter  Открыть    Esc  Назад",21,muted,"mm")
    save("BROWSER")
    for i in range(12):
        canvas(350, 160)
        t = i/11
        text(175, 80 + round(14*(1-t)**2), "undroid", 63, accent, "mm", 650)
        img = Image.blend(Image.new("RGB", img.size, bg), img, t*t*(3-2*t))
        save(f"LOGO{i}")
    defs.append("const LOGOS: [Sprite;12] = [" + ",".join(f"LOGO{i}" for i in range(12)) + "];")
    canvas(720, 1600)
    # Keep the centre of the top edge clear for the camera cutout.
    d.arc(pt(32, 29, 59, 57), 0, 180, accent, 12)
    line([34, 30, 34, 44], accent, 4)
    line([57, 30, 57, 44], accent, 4)
    text(72, 43, "undroid", 30, fg, weight=650)
    text(30, 165, "Mi A2 Lite", 53, fg, weight=610)
    text(32, 231, "Snapdragon 625  ·  ARM64", 23, muted)
    text(32, 274, "1080 × 2280", 22, muted)
    # A quiet, layered landscape in the profile colours.
    d.ellipse(pt(540, 130, 616, 210), accent)
    for points, color in [
        ([369,289, 480,186, 526,223, 556,196, 670,289], selected),
        ([353,289, 438,235, 484,261, 595,184, 695,289], surface),
    ]:
        d.polygon(pt(*points), color)
    line([32, 327, 688, 327], surface)
    text(32, 363, "Источник загрузки", 24, muted)
    text(32, 754, "Параметры", 25, muted)
    line([32, 1196, 688, 1196], surface)
    text(360, 1540, "↑ ↓  Выбор      ← →  Раздел      Enter  ОК      Esc  Назад", 20, muted, "mm")
    save("BASE")
    canvas(720, 80)
    text(360, 40, "Для управления нужна клавиатура UEFI", 21, muted, "mm")
    save("KEYS")
    for i, c in enumerate("0123456789:–"):
        canvas(18, 36)
        text(9, 18, c, 24, muted, "mm")
        save(f"DIGIT{i}")
    for i, (name, title) in enumerate(zip(("EFI", "MICROSD", "USB", "WINPE"),
                                           ("Встроенный", "Файлы EFI", "Другие тома", "Windows PE"))):
        for active in (0, 1):
            canvas(209, 148)
            box(2, 2, 204, 143, 23, selected if active else surface, accent if active else None)
            c = accent if active else muted
            if i == 0:
                box(83, 34, 42, 44, 8, None, c)
                box(97, 49, 14, 14, 3, c)
                for t in (0, 12, 24):
                    for y in (26, 78):
                        line([92+t, y, 92+t, y+8], c)
                    for x in (75, 125):
                        line([x, 44+t, x+8, 44+t], c)
            elif i == 1:
                line([74,78,74,34,96,34,103,43,134,43,134,78,74,78],c,3)
            elif i == 2:
                box(87, 47, 34, 36, 7, None, c)
                line([93,47,93,29,115,29,115,47], c)
                line([104,58,104,72], c)
            else:
                for x in (81,106):
                    for y in (32,58):
                        box(x, y, 21, 22, 2, c)
            text(104, 112, title, 23, fg if active else muted, "mm", 560, 190)
            save(name+str(active))
    for i, title in enumerate(("Загрузка", "Настройки", "Система")):
        for active in (0, 1):
            canvas(222, 117)
            if active:
                box(6, 20, 210, 77, 38, selected)
            text(111, 58, title, 25, accent if active else muted, "mm", 600, 205)
            save(f"TAB{i}_{active}")
    for group, names, w in [("ROW", labels, 373), ("VAL", values, 299)]:
        for i, title in enumerate(names):
            for active in (0, 1):
                canvas(w, 88)
                if active:
                    box(0 if group == "ROW" else -24, 3, w+24, 81, 19, selected)
                if group == "ROW":
                    text(22, 44, title, 25, fg, limit=w-35)
                else:
                    text(w-22, 44, title, 23, accent if active else muted, "rm", 540, w-34)
                    if i >= 15:
                        for k, colors in enumerate(themes.values()):
                            box(36+34*k, 32, 22, 23, 11, colors[5])
                            if k == i-15:
                                box(31+34*k, 27, 32, 33, 16, None, fg)
                save(f"{group}{i}_{active}")
    for i, (title, note) in enumerate(hints):
        canvas(642, 108)
        text(7, 28, title, 23, fg, limit=628)
        text(7, 72, note, 21, muted, limit=628)
        save(f"HELP{i}")
    for i, c in enumerate("0123456789ABCDEF"):
        canvas(16, 34)
        text(8, 17, c, 21, muted, "mm")
        save(f"HEX{i}")
    canvas(180, 34)
    text(7, 17, "EFI_STATUS: 0x", 20, muted, limit=167)
    save("STATUS")
    for i, title in enumerate(("Запустить", "Да", "Отмена", "Перезагрузка")):
        for active in (0, 1):
            canvas(331, 111)
            primary = i < 2
            box(5, 6, 320, 98, 30, accent if primary else surface, fg if active else None)
            color = ink if primary else fg
            if i == 0:
                d.polygon(pt(66, 45, 66, 67, 83, 56), color)
            text(181 if i == 0 else 165, 55, title, 26, color, "mm", 620, 290)
            save(f"ACTION{i}_{active}")
    for name, n in [("DIGIT",12), ("HELP",len(hints)), ("HEX",16)]:
        defs.append(f"const {name}S: [Sprite;{n}] = ["+",".join(f"{name}{i}" for i in range(n))+"];")
    for name, n in [("ROW",12), ("VAL",len(values)), ("TAB",3), ("ACTION",4)]:
        defs.append(f"const {name}S: [[Sprite;2];{n}] = ["+",".join(f"[{name}{i}_0,{name}{i}_1]" for i in range(n))+"];")
    defs.append(f"const BYTES: usize = {len(data)};")


for name, (bg, surface, selected, fg, muted, accent, ink) in themes.items():
    defs, data = [], bytearray()
    render()
    if name == "atlas":
        layout = defs
    elif layout != defs:
        raise ValueError("Incompatible theme layout")
    (out / f"{name}.z").write_bytes(zlib.compress(data))
(out / "atlas.rs").write_text("\n".join(layout))
