"""Android boot header v2 and DT table for Redmi 9A (dandelion)."""
import gzip
import hashlib
import struct
import sys
from pathlib import Path

out = Path("build/redmi9a")

def raw_tree(table):
    if len(table) < 64:
        raise SystemExit("Truncated device tree")
    if table.startswith(bytes.fromhex("d00dfeed")):
        dtb = table
    else:
        magic, size, header, step, count, entry = struct.unpack_from(">6I", table)
        if (magic, size, count) != (0xd7b7ab1e, len(table), 1) or not (
                32 <= header <= entry <= size-step and step >= 32):
            raise SystemExit("Expected a single-entry dandelion DT table")
        length, start = struct.unpack_from(">II", table, entry)
        if start < entry+step or start+length > size:
            raise SystemExit("Invalid DT table entry")
        dtb = table[start:start+length]
    if len(dtb) < 40 or struct.unpack_from(">II", dtb) != (0xd00dfeed,len(dtb)):
        raise SystemExit("Invalid or concatenated DTB")
    if not all(s in dtb for s in (b"mediatek,MT6765\0", b"kp@10010000\0",
            b"mediatek,mt6765-toprgu\0", b"msdc@11230000\0")):
        raise SystemExit("Wrong platform DT")
    return dtb

def build(image, table, *, board=b"dandelion", os_version=0, append_tree=True):
    if image[56:60] != b"ARM\x64" or struct.unpack_from("<Q", image, 8)[0] != 0x80000:
        raise SystemExit("Unexpected ARM64 entry point")
    dtb = raw_tree(table)
    kernel = gzip.compress(image, mtime=0) + (dtb if append_tree else b"")
    trailer = b"070701"+b"00000000"*4+b"00000001"+b"00000000"*6+b"0000000b00000000TRAILER!!!\0"
    ramdisk = gzip.compress(trailer.ljust(512,b"\0"), mtime=0)
    sha = hashlib.sha1()
    for part in (kernel, ramdisk, b"", b"", table):
        sha.update(part + struct.pack("<I",len(part)))
    base = 0x40078000
    tags = base + 0x07808000
    header = struct.pack("<8s10I16s512s32s1024sIQIIQ", b"ANDROID!",len(kernel),base+0x8000,
                         len(ramdisk),base+0x11a88000,0,0,tags,2048,2,os_version,
                         board,b"bootopt=64S3,32N2,64N2",sha.digest(),b"",0,0,1660,len(table),tags)
    blob = b"".join(part + bytes(-len(part)%2048) for part in (header,kernel,ramdisk,table))
    if len(blob) > 67108864:
        raise SystemExit("Image exceeds 64 MiB")
    return blob

if __name__ == "__main__":
    blob = build((out/"u-boot.bin").read_bytes(), Path(sys.argv[1]).read_bytes())
    (out/"UOAD-dandelion-experimental.img").write_bytes(blob)
