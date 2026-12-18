"""Generate a compact, independently composable 720 × 1600 EFI skin."""
import math
from pathlib import Path
import subprocess
import zlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import sys
santoni = sys.argv[1:] == ["santoni"]
model = "Redmi 4X" if santoni else "Redmi 9A"
out = Path("build/redmi4x" if santoni else "build/redmi9a")
out.mkdir(parents=True, exist_ok=True)
font = subprocess.check_output(["fc-match", "-f", "%{file}", "Adwaita Sans"], text=True)
atlas = bytearray()
defs = []
S = 2
white, dim, gray = "#f7f7f7", "#b7b9be", "#85878c"


def pt(*a):
    return tuple(round(x*S) for x in a)


def canvas(w, h, color="#090a0b"):
    global img, d
    img = Image.new("RGB", pt(w,h), color)
    d = ImageDraw.Draw(img)


def save(name):
    w, h = img.width//S, img.height//S
    if santoni:
        # Keep the aspect ratio of glyphs while fitting a 16:9 panel.
        h = round(h * .8)
    defs.append(f"const {name}: Sprite = ({len(atlas)}, {w}, {h});")
    atlas.extend(img.resize((w,h), Image.Resampling.LANCZOS).convert("RGBA").tobytes("raw","BGRA"))


def text(x, y, s, size, color=white, weight=500, anchor="lm", italic=False):
    f = ImageFont.truetype(font.replace("Regular", "Italic") if italic else font, size*S)
    if "AdwaitaSans" in font:
        f.set_variation_by_axes([min(size,32), weight])
    if santoni:
        mask = Image.new("L", (img.width, size*S*2))
        ImageDraw.Draw(mask).text(pt(x,size), s, 255, f, anchor=anchor)
        mask = mask.resize((mask.width, round(mask.height*1.2)), Image.Resampling.LANCZOS)
        img.paste(color, (0,round(y*S)-mask.height//2,img.width,round(y*S)-mask.height//2+mask.height),mask)
    else:
        d.text(pt(x,y), s, color, f, anchor=anchor)


def line(coords, color, width=2):
    d.line(pt(*coords), color, round(S*width), joint="curve")


def rect(x,y,w,h,fill=None,edge=None,r=0,stroke=1):
    d.rounded_rectangle(pt(x,y,x+w-1,y+h-1),r*S,fill,edge,stroke*S)


def grad(x,y,w,h,top,bottom,metal=False):
    for j in range(h):
        v = round(top+(bottom-top)*j/(h-1)) + (3 if metal and j%3==0 else 0)
        v = max(0,min(252,v))
        d.rectangle(pt(x,y+j,x+w-1,y+j+1),(v,v+1,v+3))


def circle(x,y,r,color,width=2):
    d.ellipse(pt(x-r,y-r,x+r,y+r),outline=color,width=round(width*S))


def glyph(kind,x,y,c):
    if kind==0:
        line([x,y-16,x,y+5,x-9,y-4,x,y+5,x+9,y-4],c,3)
        line([x-14,y+3,x-14,y+13,x+14,y+13,x+14,y+3],c,3)
    if kind==1:
        for dx,dy in [(-6,-10),(7,0),(-3,10)]:
            line([x-15,y+dy,x+dx-5,y+dy],c,2)
            line([x+dx+5,y+dy,x+15,y+dy],c,2)
            circle(x+dx,y+dy,4,c,2)
    if kind==2:
        circle(x,y,15,c,3)
        line([x,y-2,x,y+8],c,3)
        circle(x,y-7,1.5,c,2)
    if kind==3:
        d.arc(pt(x-16,y-16,x+16,y+16),-135,185,c,3*S)
        line([x-12,y-19,x-12,y-10,x-3,y-10],c,3)


canvas(720,1600)
grad(0,0,720,88,27,2)
text(28,43,"UOAD",52,white,900,italic=True)
text(208,48,"MOBILE  UEFI",23,dim,690)
line([28,87,692,87],"#818388",2)
line([28,90,692,90],"#323337",1)
text(690,45,"v0.3",23,dim,550,"rm")
grad(0,94,720,230,10,24,True)
for i in range(9):
    x = 210+i*24
    line([x,97,x-135,320],"#1b1c1e",1)
# Hardware overview: analog chapter ring and the profile's rated frequency.
cx,cy = 133,210
for r,color,w in [(104,"#060607",6),(101,"#67686c",1),(95,"#25272a",6),(75,"#505257",2),(71,"#0a0a0a",3)]:
    circle(cx,cy,r,color,w)
for k in range(51):
    a = math.radians(135+270*k/50)
    q = 79 if k%5==0 else 84
    line([cx+q*math.cos(a),cy+q*math.sin(a),cx+92*math.cos(a),cy+92*math.sin(a)],
         white if k<42 else "#56585c",3 if k%5==0 else 2)
text(cx,188,"CPU MAX",17,dim,650,"mm")
text(cx,222,"1.40" if santoni else "2.00",42,white,730,"mm")
text(cx,262,"GHz",21,dim,600,"mm")
text(267,142,model,44,white,720)
text(267,194,"Qualcomm Snapdragon 435" if santoni else "MediaTek Helio G25",28,white,550)
line([267,224,690,224],"#48494c",1)
text(267,254,"8 × Cortex-A53",24,dim)
text(690,254,"ARM64",24,white,650,"rm")
text(267,293,"Экран",23,dim)
text(690,293,"720 × 1280" if santoni else "720 × 1600",24,white,620,"rm")
line([0,325,720,325],"#696b70",2)
text(28,367,"ПРИОРИТЕТ ЗАГРУЗКИ",24,white,740)
text(690,367,"Коснитесь для выбора",20,dim,440,"rm")
for n in range(2):
    x = 240+n*226
    line([x,461,x+7,468,x,475],gray,3)
rect(22,748,676,408,"#101113","#616367",5)
grad(24,750,672,49,46,26,True)
text(49,776,"ПАРАМЕТР",20,dim,660)
text(666,776,"ЗНАЧЕНИЕ",20,dim,660,"rm")
rect(22,1182,676,167,"#111214","#525458",4)
grad(24,1184,672,42,46,29,True)
glyph(2,53,1205,white)
text(82,1206,"СПРАВКА",20,white,650)
text(360,1545,"↑ ↓  Выбор     ← →  Раздел     Enter  ОК     Esc  Назад",22,dim,500,"mm")
line([24,1582,696,1582],"#515256",1)
save("BASE")
canvas(720,80)
if santoni:
    text(360,19,"Громкость +   ·   коротко — следующий пункт",21,dim,500,"mm")
    text(360,52,"Удержание 0,6 с — ОК     1,6 с — раздел",21,dim,500,"mm")
else:
    text(360,19,"Громкость ±  ·  выбор     Удержание +  ·  раздел",21,dim,500,"mm")
    text(360,52,"Удержание −  ·  ОК     Обе клавиши  ·  назад",21,dim,500,"mm")
save("KEYS")

for n in range(12):
    canvas(18,36,"#0c0d0e")
    text(9,18, "0123456789:–"[n],27,white,660,"mm")
    save(f"DIGIT{n}")

for n,name in enumerate(["EFI","MICROSD","USB"]):
    for active in (0,1):
        canvas(209,148)
        grad(2,2,205,144,64 if active else 34,13,True)
        rect(0,0,209,148,None,white if active else "#626468",7,3 if active else 1)
        if active:
            for k in range(4,13):
                rect(k,k,209-2*k,148-2*k,None,(max(60,185-k*13),)*3,4)
        c = white if active else "#c8c9cd"
        if n==0:
            for i in range(6):
                x=79+i*10
                for y in [19,88]:
                    rect(x,y,5,10,c)
                    rect(y+28,x-47,10,5,c)
            rect(69,26,70,65,"#131416",c,5,2)
            rect(76,33,56,51,None,"#747579",3,1)
            text(104,59,"EFI",22,c,770,"mm")
        elif n==1:
            line([77,93,77,60,84,53,84,33,96,21,131,21,131,93,77,93],c,3)
            for i in range(5):
                rect(93+i*7,29,4,17,c)
            text(107,72,"SD",22,c,750,"mm")
        else:
            rect(85,19,39,29,None,c,2,3)
            for x in (94,109):
                rect(x,28,6,9,c)
            rect(79,44,51,51,"#17181b",c,6,3)
            line([104,83,104,54,100,59,104,54,108,59],c,2)
            line([94,64,94,69,104,76,114,68,114,63],c,2)
        text(104,121,["Встроенный","microSD","USB OTG"][n],23,c,640,"mm")
        save(name+str(active))

for n,title in enumerate(["Загрузка","Настройки","Система"]):
    for active in (0,1):
        canvas(222,117)
        grad(2,3,218,111,76 if active else 38,12,True)
        if active:
            for k in range(14):
                v=round(220*math.exp(-k/4)+26)
                rect(k,k,222-2*k,117-2*k,None,(v,)*3,4)
        rect(0,0,222,117,None,white if active else "#65676b",4,2 if active else 1)
        glyph(n,111,36,white if active else dim)
        text(111,81,title,27,white if active else dim,650,"mm")
        save(f"TAB{n}_{active}")

labels = ["Первое устройство","Режим загрузки","Автозапуск","Таймер запуска",
          "Часы UEFI","Справка","Задержка запуска","Сброс настроек",
          "Платформа","Кодовое имя","Архитектура","Проверка eMMC"]
values = ["Встроенный EFI","microSD","USB OTG","UEFI","Выкл.","Вкл.","5 сек.","10 сек.","15 сек.",
          "По умолчанию","MSM8940" if santoni else "MT6765","santoni" if santoni else "dandelion","AArch64","Проверить"]
for group,names,w in [("ROW",labels,373),("VAL",values,299)]:
    for i,s in enumerate(names):
        for active in (0,1):
            canvas(w,88,"#101113")
            if active:
                grad(0,0,w,88,238,167,True)
                line([0,1,w,1],white,2)
            else:
                line([0,87,w,87],"#393a3d",1)
            c = "#101114" if active else (white if group=="ROW" else "#d2d4d9")
            if group=="ROW":
                text(23,44,s,26,c,590)
            else:
                text(w-23,44,"[ "+s+" ]",24,c,570,"rm")
            save(f"{group}{i}_{active}")
help_lines = [
    ("Выберите устройство, с которого UEFI", "попробует загрузиться первым."),
    ("Поддерживается только UEFI ARM64.", "Режим Legacy недоступен."),
    ("Запуск по таймеру без нажатий.", "Любой ввод отменяет отсчёт."),
    ("Выберите задержку: 5, 10 или 15 секунд.", "Отсчёт начнётся при включении автозапуска."),
    ("Показывать часы в верхней панели,", "если прошивка предоставляет время."),
    ("Нажмите, чтобы включить или скрыть", "описания параметров."),
    ("Сбросить параметры текущего сеанса.", "Данные на устройстве не изменятся."),
    (f"Характеристики профиля {model}.", "Значения не измеряются в реальном времени."),
    ("Справка отключена.", "Включить: Настройки → Справка."),
    ("В этом прототипе нет драйвера носителя.", "Выберите встроенное EFI-приложение."),
    ("EFI-приложение успешно завершено.", "Управление возвращено в UOAD."),
    ("Ошибка загрузки EFI-приложения.", "Проверьте архитектуру и формат файла."),
    ("Перезагрузить устройство?", "Нажмите «Да» или «Отмена»."),
    ("Восстановлены начальные настройки.", "Автозапуск выключен."),
    ("Запускается встроенное EFI-приложение…",""),
    ("Устройство ответило через EFI Block I/O.", "Сигнатура GPT найдена в секторе 1."),
    ("Сигнатура GPT не прочитана.", "Носитель может быть недоступен из UEFI."),
    ("Чтение сектора 1 без записи на диск.", "Нажмите ОК для проверки сигнатуры GPT."),
]
for i,(a,b) in enumerate(help_lines):
    canvas(642,108,"#111214")
    text(8,31,a,24,white,520)
    text(8,74,b,23,dim,450)
    save(f"HELP{i}")
for i,label in enumerate(["Запустить","Да","Отмена","Перезагрузка"]):
    for focus in (0,1):
        canvas(331,111)
        grad(2,2,327,107,240 if focus else 56,149 if focus else 17,True)
        rect(0,0,331,111,None,white if focus else gray,6,2)
        color = "#0d0e10" if focus else white
        if i==0:
            d.polygon(pt(61,41,61,70,83,55),color)
        if i==3:
            glyph(3,43,55,color)
        text(184 if i in (0,3) else 165,55,label,27,color,670,"mm")
        save(f"ACTION{i}_{focus}")
for name,n in [("DIGIT",12),("HELP",len(help_lines))]:
    defs.append(f"const {name}S: [Sprite;{n}] = ["+",".join(f"{name}{i}" for i in range(n))+"];")
for name,n in [("ROW",12),("VAL",len(values)),("TAB",3),("ACTION",4)]:
    defs.append(f"const {name}S: [[Sprite;2];{n}] = ["+",".join(f"[{name}{i}_0,{name}{i}_1]" for i in range(n))+"];")
defs.append(f"const BYTES: usize = {len(atlas)};")
(out/"atlas.rs").write_text("\n".join(defs))
(out/"atlas.z").write_bytes(zlib.compress(atlas))
