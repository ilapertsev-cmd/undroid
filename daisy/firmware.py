"""Build a QEMU-only memory descriptor and empty A/B disk from Xiaomi's Fastboot ROM."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tarfile
import uuid
import zlib

OUT = Path("build/daisy/lab")
ROM = "daisy_global_images_V11.0.21.0.QDLMIXM_20210630.0000.00_10.0_5cab9352ea.tgz"
HASHES = {
    "boot.img": "269d2b218fd77174c81a3e524c1ac30f334cd6d19dbc72f7dff8fde727b7a225",
    "gpt_main0.bin": "58ecfffeae49c2667dd9e58bec5f1ebb7f17996fa42ff00606e4ca0d0c5d835e",
}


def extract():
    default = Path.home() / "Загрузки/undroid-daisy/firmware" / ROM
    with tarfile.open(os.getenv("DAISY_ROM", default), "r|gz") as archive:
        images = {}
        for member in archive:
            name = Path(member.name).name
            if name in HASHES and member.isfile() and member.size <= 64 << 20:
                data = archive.extractfile(member).read()
                if hashlib.sha256(data).hexdigest() != HASHES[name]:
                    raise ValueError(f"{name}: expected Global V11.0.21.0.QDLMIXM")
                images[name] = data
                if len(images) == len(HASHES):
                    return images
    raise ValueError("Missing boot.img or GPT in Fastboot archive")


def cells(node, prop):
    cmd = ["fdtget", "-t", "x", OUT / "daisy.dtb", node, prop]
    return [int(v, 16) for v in subprocess.check_output(cmd, text=True).split()]


def profile(boot):
    size, kernel, _, ramdisk, _, _, tags, page = struct.unpack_from("<8I", boot, 8)
    stream = zlib.decompressobj(31)
    image = stream.decompress(boot[page:page + size])
    trees = stream.unused_data
    count = 0
    matches = []
    while trees:
        magic, length = struct.unpack_from(">II", trees)
        if magic != 0xd00dfeed or not 40 <= length <= len(trees):
            raise ValueError("Invalid appended DTB")
        tree, trees = trees[:length], trees[length:]
        if b"MSM8953 + PMI8950 daisy QRD SKU3\0" in tree:
            matches.append((count, tree))
        count += 1
    (index, tree), = matches
    (OUT / "daisy.dtb").write_bytes(tree)
    if cells("/", "qcom,msm-id") != [293, 0] or cells("/", "qcom,board-id") != [0x1000b, 9]:
        raise ValueError("Unexpected board ID")
    mdp = "/soc/qcom,mdss_mdp@1a00000"
    splash = "/reserved-memory/splash_region@0x90001000"
    link = mdp + "/qcom,mdss_fb_primary/qcom,cont-splash-memory"
    if cells(link, "linux,contiguous-region") != cells(splash, "phandle"):
        raise ValueError("Splash region not used by primary display")
    _, base, _, length = cells(splash, "reg")
    _, dfps, _, reserved = cells("/reserved-memory/dfps_data_mem@90000000", "reg")
    if base < dfps + reserved or length < 1080 * 2280 * 4:
        raise ValueError("Invalid splash reservation")
    panels = {}
    for model in ("ili7807", "hx8399c", "otm1911"):
        node = f"{mdp}/qcom,mdss_dsi_{model}_fhdplus_video"
        panels[model] = [cells(node, "qcom,mdss-dsi-" + key)[0] for key in
                         ("panel-width", "panel-height", "panel-framerate", "bpp")]
        if panels[model][:2] != [1080, 2280]:
            raise ValueError(model)
    (OUT / "splash.bin").write_bytes(struct.pack(">QQ", base, length))
    return {
        "boot_header": dict(kernel=hex(kernel), ramdisk=hex(ramdisk), tags=hex(tags), page=page),
        "arm64_text_offset": hex(struct.unpack_from("<Q", image, 8)[0]),
        "dtb_index": index, "dtb_count": count, "dfps": hex(dfps),
        "splash": hex(base), "splash_bytes": length, "panels_wh_hz_bpp": panels,
        "soc_reg_cells": {node: list(map(hex, cells(node, "reg"))) for node in
                          (mdp, "/soc/serial@78af000", "/soc/sdhci@7824900")},
    }


def disk(template):
    # Factory GPT is a template: alternate LBA and last usable LBA are zero.
    sectors = 32_000_000_000 // 512
    mbr, header = bytearray(template[:512]), bytearray(template[512:1024])
    start, count, size, crc = struct.unpack_from("<QIII", header, 72)
    entries = bytearray(template[start*512:start*512 + count*size])
    if zlib.crc32(entries) != crc:
        raise ValueError("GPT entries CRC mismatch")
    last = sectors - 34
    layout = {}
    previous = 33
    for pos in range(0, len(entries), size):
        name = entries[pos+56:pos+128].decode("utf-16le").rstrip("\0")
        first, end = struct.unpack_from("<QQ", entries, pos+32)
        if name == "userdata":
            end = last
            struct.pack_into("<Q", entries, pos+40, end)
        if not previous < first <= end <= last:
            raise ValueError(name)
        previous = end
        layout[name] = [first, end]
        entries[pos+16:pos+32] = uuid.uuid4().bytes_le
    header[56:72] = uuid.uuid4().bytes_le
    struct.pack_into("<I", mbr, 458, sectors - 1)
    struct.pack_into("<Q", header, 48, last)
    struct.pack_into("<I", header, 88, zlib.crc32(entries))
    tmp = OUT / "emmc.tmp"
    with tmp.open("wb") as target:
        target.truncate(sectors * 512)
        target.write(mbr)
        for current, other, table in [(1, sectors-1, 2), (sectors-1, 1, sectors-33)]:
            struct.pack_into("<QQ", header, 24, current, other)
            struct.pack_into("<Q", header, 72, table)
            struct.pack_into("<I", header, 16, 0)
            struct.pack_into("<I", header, 16, zlib.crc32(header[:92]))
            target.seek(current * 512)
            target.write(header)
            target.seek(table * 512)
            target.write(entries)
    tmp.replace(OUT / "emmc.img")
    return layout


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    images = extract()
    report = profile(images["boot.img"])
    report["virtual_lba"] = disk(images["gpt_main0.bin"])
    (OUT / "profile.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"DTB #{report['dtb_index']} / {report['dtb_count']}, splash {report['splash']}, "
          f"{len(report['virtual_lba'])} virtual partitions")
