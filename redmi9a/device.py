"""Build a separate test image using an owner-supplied dandelion boot v2 DTB."""
from pathlib import Path
import hashlib
import json
import struct
import sys
import zlib

from inspect_phone import validate
from pack import build, out, raw_tree

def stock_parts(data):
    if not 2048 <= len(data) <= 64*1024**2:
        raise SystemExit("Неверный размер boot.img.")
    magic, ks, load, rs, ram, second, _, tags, page, version, osver = struct.unpack_from("<8s10I", data)
    recovery, _, header, dtlen, dtaddr = struct.unpack_from("<IQIIQ",data,1632)
    if (magic, load, ram, second, tags, page, version, recovery, header, dtaddr) != (
            b"ANDROID!", 0x40080000, 0x51b00000, 0, 0x47880000, 2048, 2, 0, 1660, 0x47880000):
        raise SystemExit("Разметка boot.img не соответствует проверенному профилю dandelion v2.")
    board = data[48:64].rstrip(b"\0")
    if board.lower() not in (b"", b"dandelion", b"mt6765"):
        raise SystemExit("Неизвестная плата в заголовке boot.img.")
    if not ks or not rs or not dtlen:
        raise SystemExit("В штатном образе отсутствуют ядро, ramdisk или DTB.")
    rdstart = page + ks + (-ks % page)
    dtstart = page + ks + (-ks % page) + rs + (-rs % page)
    if dtstart+dtlen > len(data):
        raise SystemExit("Образ обрезан.")
    table = data[dtstart:dtstart+dtlen]
    # AOSP v2 and Lineage's variant (additional empty legacy 'dt' field).
    digests = []
    for empty_fields in (2,3):
        digest = hashlib.sha1()
        for part in (data[page:page+ks],data[rdstart:rdstart+rs], *([b""]*empty_fields),table):
            digest.update(part+struct.pack("<I",len(part)))
        digests.append(digest.digest())
    if data[576:596] not in digests:
        raise SystemExit("Не совпал контрольный идентификатор boot.img.")
    dtb = raw_tree(table)
    gzip = zlib.decompressobj(31)
    try:
        kernel = gzip.decompress(data[page:page+ks],128*1024**2)
    except zlib.error:
        raise SystemExit("Профиль требует gzip-ядро ARM64.")
    if not gzip.eof or kernel[56:60] != b"ARM\x64" or b"Linux version " not in kernel:
        raise SystemExit("Нужен штатный Android boot.img, не сборка UOAD.")
    if gzip.unused_data not in (b"",dtb):
        raise SystemExit("Отдельный DTB и дерево после ядра различаются. Требуется разбор ревизии.")
    return table, dict(board=board,os_version=osver,append_tree=bool(gzip.unused_data))

def main(source):
    profile = json.loads((out/"phone.json").read_text())
    validate(profile)
    target = out/"UOAD-dandelion-device.img"
    if source.resolve() == target.resolve() or source.stat().st_size > 64*1024**2:
        raise SystemExit("Укажите отдельный штатный boot.img до 64 МиБ.")
    original = source.read_bytes()
    table, options = stock_parts(original)
    blob = build((out/"u-boot.bin").read_bytes(), table, **options)
    target.write_bytes(blob)
    report = dict(firmware=profile["firmware"],model=profile["model"],
                  stock_sha256=hashlib.sha256(original).hexdigest(),
                  dtb_sha256=hashlib.sha256(table).hexdigest(),
                  appended_dtb=options["append_tree"],image_sha256=hashlib.sha256(blob).hexdigest())
    (out/"device-build.json").write_text(json.dumps(report,indent=2)+"\n")
    print(target, "— сборка для проверки; соответствие версии MIUI нужно подтвердить вручную.")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
