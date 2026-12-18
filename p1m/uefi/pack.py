"""Wrap the second stage as an Android v0 Image.gz-dtb for P1ma40 LK."""
import gzip
import hashlib
import struct
import sys
import zlib
from pathlib import Path

stage, reference, output = map(Path, sys.argv[1:])
ub = stage.read_bytes()
if ub[56:60] != b"ARM\x64" or struct.unpack_from("<Q", ub, 8)[0] != 0x80000:
    raise SystemExit("Expected ARM64 Linux header with text_offset 0x80000")
source = reference.read_bytes()
if hashlib.sha256(source).hexdigest() != "6ead262462fc355c84a478068be5c6f8054630ce30939cdd50e3fa9943d78d93":
    raise SystemExit("Unknown reference Image.gz-dtb")
stream = zlib.decompressobj(31)
stream.decompress(source)
dtb = stream.unused_data
magic, length = struct.unpack_from(">II", dtb)
if magic != 0xd00dfeed or length != len(dtb) or b"mediatek,MT6735M\0" not in dtb:
    raise SystemExit("Unexpected board DTB")
kernel = gzip.compress(ub, mtime=0) + dtb
# Empty newc archive: the EFI payload is linked into the second stage itself.
trailer = b"070701"+b"00000000"*4+b"00000001"+b"00000000"*6+b"0000000b00000000TRAILER!!!\0"
initrd = gzip.compress(trailer.ljust(512, b"\0"), mtime=0)
digest = hashlib.sha1()
for part in (kernel, initrd, b""):
    digest.update(part)
    digest.update(struct.pack("<I", len(part)))
header = struct.pack("<8s10I16s512s32s", b"ANDROID!", len(kernel), 0x40080000,
                     len(initrd), 0x44000000, 0, 0, 0x4e000000, 2048, 0, 0,
                     b"WT98735_A1", b"bootopt=64S3,32N2,64N2", digest.digest())
image = b"".join(p + bytes(-len(p) % 2048) for p in (header, kernel, initrd))
if len(image) > 16*1024*1024:
    raise SystemExit("Image exceeds P1ma40 boot partition size")
output.write_bytes(image)
