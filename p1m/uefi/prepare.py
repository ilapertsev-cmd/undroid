"""Install the board port in a disposable U-Boot v2025.10 source tree."""
from pathlib import Path
import shutil
import sys

src = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
model = sys.argv[2] if len(sys.argv)>2 else "p1m"
redmi = model in ("dandelion", "santoni")
santoni = model == "santoni"
vendor = "xiaomi" if redmi else "lenovo"
profile = src.parents[1]/("redmi4x" if santoni else "redmi9a") if redmi else src
board = root/"board"/vendor/model
board.mkdir(parents=True, exist_ok=True)
shutil.copyfile(src/"app.S", board/"app.S")
if santoni:
    shutil.copyfile(profile/"board.c", board/"board.c")
    (board/"Makefile").write_text("obj-y += board.o app.o\n")
else:
    for name in ("board.c", "video.c", "hardware.h", "storage.c"):
        shutil.copyfile(src/name, board/name)
    shutil.copyfile(profile/"input.c", board/"input.c")
    (board/"Makefile").write_text("obj-y += board.o app.o video.o input.o storage.o\n")
# Upstream GOP assumes packed rows. LK aligns the 720-pixel panel to 736.
gop = root/"lib/efi_loader/efi_gop.c"
code = gop.read_text().replace("width = gopobj->info.width;", "width = gopobj->info.pixels_per_scanline;")
code = code.replace("pixels_per_scanline = col;", "pixels_per_scanline = priv->line_length / VNBYTES(bpix);")
gop.write_text(code)
disk = root/"lib/efi_loader/efi_disk.c"
code = disk.read_text()
if "diskobj->media.read_only = 1;" not in code:
    code = code.replace("diskobj->media.media_present = 1;",
                        "diskobj->media.media_present = 1;\n\tdiskobj->media.read_only = 1;")
disk.write_text(code)
shutil.copyfile(profile/f"{model}.dts", root/f"arch/arm/dts/{model}.dts")
def config(filename):
    value = (src/filename).read_text()
    if redmi:
        value = value.replace("Lenovo P1ma40 (WT98735_A1)", "Xiaomi Redmi 4X" if santoni else "Xiaomi Redmi 9A")
        value = value.replace("TARGET_UOAD_P1M","TARGET_UOAD_"+model.upper())
        value = value.replace('"p1m"', f'"{model}"').replace('"lenovo"', '"xiaomi"')
    if santoni:
        value = value.replace("0x40000000","0x80000000").replace("0x40080000","0x80080000")
        value = value.replace("0x41000000","0x81000000").replace("0x42000000","0x82000000")
        value = value.replace("CONFIG_SYS_MALLOC_LEN=0x1000000","CONFIG_SYS_MALLOC_LEN=0x800000")
    return value

(root/f"configs/{model}_defconfig").write_text(config("p1m_defconfig"))
(root/f"include/configs/{model}.h").write_text("#define CFG_SYS_SDRAM_BASE "+("0x80000000" if santoni else "0x40000000")+"\n")
k = root/"arch/arm/Kconfig"
text = k.read_text()
if "config TARGET_UOAD_" in text:
    raise SystemExit("Use a clean U-Boot tree")
text = text.replace("config ARCH_QEMU\n", config("Kconfig")+"\nconfig ARCH_QEMU\n")
k.write_text(text + "\n" + config("board.kconfig"))
