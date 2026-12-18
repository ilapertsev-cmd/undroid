"""Render the static UI at 3x, then pack BGRX frames for the EFI app."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from math import hypot, exp, sin, cos, pi
import subprocess
import sys
from pathlib import Path
import zlib

W, H, S = 480, 856, 3
fontfile = subprocess.check_output(["fc-match", "-f", "%{file}", "Adwaita Sans"], text=True)
white, aqua, muted = "#f3f9ff", "#4de8d6", "#9eb5cf"


def box(coords):
    return tuple(round(v*S) for v in coords)


def rect(coords, r, color, edge=None, width=1):
    d.rounded_rectangle(box(coords), round(r*S), color, edge, round(width*S))


def line(points, color, width=2):
    d.line(box(points), color, round(width*S), joint="curve")


def text(x, y, value, size, color=white, weight=500, anchor="mm"):
    f = ImageFont.truetype(fontfile, size*S)
    if "AdwaitaSans" in fontfile:
        f.set_variation_by_axes([min(32, size), weight])
    d.text(box((x, y)), value, color, f, anchor=anchor)


def circle(x, y, r, color, stroke=0):
    d.ellipse(box((x-r, y-r, x+r, y+r)), None if stroke else color, color, round(stroke*S))


def icon(i, x, y, c):
    if i == 0:
        d.arc(box((x-12, y-12, x+12, y+12)), -58, 238, c, 8)
        rect((x-1.4, y-14, x+1.4, y), 1.4, c)
    elif i == 1:
        pts = []
        for n in range(8):
            for delta, r in [(-.39, 11), (-.23, 11), (-.16, 14), (.16, 14), (.23, 11)]:
                a = n*pi/4 + delta
                pts.extend((x+r*cos(a), y+r*sin(a)))
        line(pts+pts[:2], c, 2.2)
        circle(x, y, 5.3, c, 2)
    elif i == 2:
        circle(x, y, 13.5, c, 2.3)
        circle(x, y-6, 1.6, c)
        rect((x-1.3, y-2, x+1.3, y+7), 1, c)
    elif i == 3:
        d.arc(box((x-12, y-12, x+12, y+12)), -137, 188, c, 8)
        line([x-9, y-15, x-9, y-7, x-1, y-7], c, 2.5)
    elif i == 4:
        line([x+3, y-9, x-6, y, x+3, y+9], c, 2.5)
    else:
        line([x-10, y, x-3, y+7, x+11, y-8], c, 3)


bg = Image.new("RGB", (W, H))
for y in range(H):
    for x in range(W):
        a = exp(-((x-240)/208)**2-((y-154)/151)**2)
        b = 1-y/H
        bg.putpixel((x, y), (int(6+5*b), int(14+13*b+36*a), int(31+24*b+39*a)))
bg = bg.resize((W*S, H*S))
d = ImageDraw.Draw(bg)
android = "--p1m" in sys.argv
firmware = "--p1m-uefi" in sys.argv
if android or firmware:
    clean = bg.copy()
text(409, 29, "87%", 15, white, 600, "rm")
rect((417, 22, 444, 36), 4, None, muted, 1.4)
rect((420, 25, 438, 33), 1.5, aqua)
rect((446, 27, 447.5, 31), .6, muted)
line([32, 747, 448, 747], "#23334a", 1)
for x, w, key, label in [(33, 48, "↑ ↓", "Выбор"), (181, 52, "Enter", "ОК"), (308, 40, "Esc", "Назад")]:
    rect((x, 766, x+w, 792), 6, "#101e33", "#364960")
    text(x+w/2, 779, key, 14, white, 550)
    text(x+w+9, 779, label, 14, muted, 500, "lm")
text(240, 822, "UOAD  v0.1    ·    QEMU ARM64", 13, "#718aa8", 550)
if android:
    bg = clean
    d = ImageDraw.Draw(bg)
    line([32, 747, 448, 747], "#23334a", 1)
    text(240, 782, "Lenovo P1m    ·    Демо для Android", 16, muted)
    text(240, 817, "Нажмите на пункт меню для выбора", 14, "#829bb6")

# Circuit traces behind a stack of luminous silicon dies.
home = bg.copy()
d = ImageDraw.Draw(home)
for sign in (-1, 1):
    for n, (y, end, offset) in enumerate([(94, 122, 34), (117, 71, 27), (144, 39, 0),
                                          (162, 95, 14), (186, 57, 28), (203, 141, 20)]):
        m = 1 if n < 3 else -1
        p = lambda x: 240 + sign*x
        line([240, y+m*offset, p(end-23-offset), y+m*offset, p(end-23), y, p(end), y],
             "#1b5874", 1)
        circle(p(end), y, 2.5, "#3fa7b9" if n%2 else "#25738c")
    for i in range(8):
        for j in range(8):
            circle(p(75+i*19), 76+j*19, .65, "#23516a")
for dy, fill, edge in [(36, "#0b3149", "#1a92a4"), (18, "#0c505f", "#22caba"),
                       (0, "#138a92", "#86fff4")]:
    pts = [(240, 75+dy), (320, 117+dy), (240, 159+dy), (160, 117+dy)]
    for depth in (9, 0):
        path = [v for x, y in pts for v in (x, y+depth)]
        d.polygon(box(path), "#092539" if depth else fill)
        line(path+path[:2], edge, 1.6)
    for s in (-1, 1):
        for k in range(7):
            x = 14+k*9
            line([240+s*x, 161+dy-x*.525, 240+s*x, 165+dy-x*.525], edge, 1.5)
line([240, 83, 305, 117, 240, 151, 175, 117, 240, 83], "#49c9c5", 1)
line([210, 115, 231, 126, 240, 128, 249, 126, 270, 115], "#e1fffc", 9)
for x in (210, 270):
    circle(x, 115, 4.5, "#e1fffc")
text(240, 253, "UOAD", 60, white, 760)
text(240, 302, "UEFI on All Devices", 18, "#a7bfd8", 500)

frames = bytearray()


def save(im):
    size = (im.width // S, im.height // S)
    frames.extend(im.resize(size, Image.Resampling.LANCZOS).tobytes("raw", "BGRX"))


def button(y, label, symbol, active):
    c = "#052737" if active else white
    rect((28, y, 452, y+80), 19, aqua if active else "#11243e",
         "#8bfff0" if active else "#233c58")
    icon(symbol, 69, y+40, c if active else aqua)
    text(104, y+40, label, 20, c, 620, "lm")
    if symbol != 4:
        line([413, y+33, 420, y+40, 413, y+47], c if active else "#819ab8", 2.2)


menu = ["Загрузить систему", "Настройки", "Информация об устройстве", "Перезагрузка"]
if firmware:
    # Keep the real firmware separate from both QEMU's simulated status
    # bar and Android's UI. The menu is drawn by the ARM64 EFI loader.
    from struct import pack
    out = Path("build/p1m-uefi")
    out.mkdir(parents=True, exist_ok=True)
    home.paste(clean.crop(box((0, 0, W, 60))), (0, 0))
    home.paste(clean.crop(box((0, 730, W, H))), (0, 730*S))
    menu[:2] = ["Запуск EFI-приложения", "Проверка eMMC"]
    pages = [
        ("eMMC доступна", "Сектор 1 прочитан • таблица GPT найдена"),
        ("eMMC недоступна", "Нет доступа к GPT через EFI Block I/O"),
        ("Профиль P1ma40", "WT98735_A1  ·  ARM64  ·  720 × 1280"),
        ("Перезагрузить?", "Нажмите «Перезагрузить» для подтверждения"),
        ("Перезагрузить?", "Нажмите «Перезагрузить» для подтверждения"),
        ("Запуск EFI", "Передача управления приложению"),
        ("EFI завершено", "Приложение вернуло управление"),
        ("Ошибка EFI", "Не удалось выполнить приложение"),
    ]
    for frame in range(4+len(pages)):
        im = (home if frame < 4 else clean).copy()
        d = ImageDraw.Draw(im)
        text(32, 30, "UOAD  /  UEFI", 15, aqua, 650, "lm")
        text(448, 30, "P1ma40", 15, muted, 550, "rm")
        if frame < 4:
            for i, label in enumerate(menu):
                button(350+94*i, label, i, i == frame)
            text(240, 772, "Громкость ±  ·  выбор     Удержание  ·  ОК", 16, muted)
            text(240, 814, "Автозапуск через 10 с без ввода", 15, aqua)
        else:
            title, note = pages[frame-4]
            icon(3 if frame in (7, 8) else 2, 240, 195, aqua)
            text(240, 270, title, 30, white, 680)
            text(240, 340, note, 16, muted)
            if frame in (7, 8):
                button(538, "Перезагрузить", 3, frame == 8)
                button(632, "Отмена", 4, frame == 7)
            elif frame < 7:
                button(632, "Назад", 4, True)
        img = im.resize((720, 1280), Image.Resampling.LANCZOS)
        if frame == 0:
            img.save(out/"preview.png")
        raw = img.convert("RGBA").tobytes("raw", "BGRA")
        compressed = zlib.compress(raw)
        frames.extend(pack("<I", len(compressed)))
        frames.extend(compressed)
    (out/"screens.bin").write_bytes(frames)
    sys.exit(0)
if android:
    assets = Path("build/p1m/assets")
    assets.mkdir(parents=True, exist_ok=True)
    launcher = Path("build/p1m/res/drawable-nodpi")
    launcher.mkdir(parents=True, exist_ok=True)
    home.crop(box((148, 48, 332, 232))).resize((144, 144), Image.Resampling.LANCZOS).save(launcher / "chip.png")
    menu[0] = "Вернуться в Android"
    menu[3] = "Перезапустить UOAD"
    for page in range(4):
        im = (home if page == 0 else bg).copy()
        d = ImageDraw.Draw(im)
        if page == 0:
            for i, label in enumerate(menu):
                button(350+94*i, label, i, i == 0)
        else:
            icon(page, 240, 130, aqua)
            text(240, 204, menu[page], 28, white, 680)
            if page == 1:
                for i, label in enumerate(["Анимация переходов", "Часы на экране"]):
                    y = 306+i*94
                    rect((28, y, 452, y+80), 19, "#11243e", "#233c58")
                    text(53, y+40, label, 19, white, 570, "lm")
            elif page == 3:
                text(240, 325, "Сбросить настройки меню?", 21)
                text(240, 365, "Телефон продолжит работать.", 17, muted)
                button(538, "Перезапустить UOAD", 3, False)
            button(632, "Отмена" if page == 3 else "В главное меню", 4, True)
        im.resize((720, 1280), Image.Resampling.LANCZOS).save(assets / f"{page}.png")
    sys.exit(0)
for focus in range(4):
    im = home.copy()
    d = ImageDraw.Draw(im)
    for i, label in enumerate(menu):
        button(350+94*i, label, i, i == focus)
    save(im)

for page, count in [(0, 1), (1, 3), (2, 1), (3, 2), (5, 1)]:
    for focus in range(count):
        im = bg.copy()
        d = ImageDraw.Draw(im)
        rect((206, 101, 274, 169), 23, "#103852", "#206276")
        icon(page, 240, 135, aqua)
        text(240, 219, menu[page] if page < 4 else "Демо завершено", 28, white, 680)
        if page == 1:
            for i, label in enumerate(["Анимация переходов", "Часы на экране"]):
                y = 306+i*94
                rect((28, y, 452, y+80), 19, "#11243e", aqua if focus == i else "#233c58", 2)
                text(53, y+40, label, 19, white, 570, "lm")
            text(240, 535, "Настройки действуют до перезагрузки", 16, muted)
        elif page == 2:
            for i, (k, v) in enumerate([("Платформа", "QEMU virt"), ("Процессор", "Cortex-A72 × 2"),
                                        ("Архитектура", "AArch64"), ("Память", "512 МБ"),
                                        ("Экран", "480 × 856"), ("Прошивка", "EDK II")]):
                y = 301+i*50
                text(40, y, k, 17, muted, 500, "lm")
                text(440, y, v, 17, white, 600, "rm")
                line([40, y+25, 440, y+25], "#203851", 1)
        elif page == 3:
            text(240, 337, "Перезапустить эмулятор?", 21)
            text(240, 381, "Настройки будут сброшены.", 17, muted)
            button(538, "Перезагрузить", 3, focus == 1)
        elif page == 0:
            text(240, 350, "Демонстрационная загрузка", 20)
            rect((54, 411, 426, 419), 4, "#25415b")
        else:
            text(240, 349, "Интерфейс работает в QEMU.", 19)
            text(240, 390, "В прототипе нет образа ОС.", 17, muted)
        button(632, "Отмена" if page == 3 else "В главное меню", 4, focus == (2 if page == 1 else 0))
        save(im)

for enabled in (False, True):
    im = Image.new("RGB", (52*S, 32*S), "#11243e")
    d = ImageDraw.Draw(im)
    rect((2, 3, 50, 29), 13, aqua if enabled else "#48637f")
    circle(37 if enabled else 15, 16, 10, "#092239" if enabled else white)
    save(im)
for char in "0123456789:":
    im = bg.crop(box((32, 15, 44, 43)))
    d = ImageDraw.Draw(im)
    text(6, 14, char, 17, white, 650)
    save(im)
with open("build/ui.bin", "wb") as out:
    out.write(zlib.compress(frames, 6))
