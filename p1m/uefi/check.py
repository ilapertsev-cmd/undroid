"""Verify the Android v0 wrapper and run its actual ARM64 payload on QEMU virt."""
from pathlib import Path
import hashlib
import json
import os
import select
import socket
import time
import struct
import subprocess
import tempfile
import zlib
from PIL import Image

out = Path("build/p1m-uefi")
image = (out/"UOAD-P1ma40-experimental.img").read_bytes()
magic, size, load, rdlen, rdaddr, second, _, tags, page, version = struct.unpack_from("<8s9I", image)
if (magic, load, rdaddr, second, tags, page, version) != (
        b"ANDROID!", 0x40080000, 0x44000000, 0, 0x4e000000, 2048, 0):
    raise SystemExit("Incorrect P1ma40 header")
rd = page + size + (-size % page)
kernel = image[page:page+size]
sha = hashlib.sha1()
for part in (kernel, image[rd:rd+rdlen], b""):
    sha.update(part + struct.pack("<I", len(part)))
if sha.digest() != image[576:596]:
    raise SystemExit("Incorrect boot image identifier")
gzip = zlib.decompressobj(31)
stage = gzip.decompress(kernel)
if not gzip.eof or stage != (out/"u-boot.bin").read_bytes():
    raise SystemExit("Stage mismatch")
if b"mediatek,MT6735M\0" not in gzip.unused_data:
    raise SystemExit("Missing LK board tree")
log = bytearray()

def expect(message):
    offset = len(log)
    deadline = time.monotonic() + 8
    while message not in log[offset:]:
        if not select.select([vm.stdout], [], [], max(0, deadline - time.monotonic()))[0]:
            raise SystemExit(f"Timeout waiting for {message!r}")
        chunk = os.read(vm.stdout.fileno(), 4096)
        if not chunk:
            raise SystemExit("VM exited")
        log.extend(chunk)
        print(chunk.decode(errors="replace"), end="", flush=True)

def qmp(command, **args):
    client.sendall(json.dumps({"execute":command, "arguments":args}).encode()+b"\n")
    while True:
        reply = json.loads(messages.readline())
        if "error" in reply:
            raise SystemExit(reply)
        if "return" in reply:
            return

with tempfile.TemporaryDirectory() as tmp:
    binary = Path(tmp)/"stage.bin"
    binary.write_bytes(stage)
    client, server = socket.socketpair()
    client.settimeout(5)
    with client, server, client.makefile("rb") as messages, subprocess.Popen([
                           "qemu-system-aarch64", "-machine", "virt", "-cpu", "cortex-a53",
                           "-m", "256M", "-nic", "none", "-display", "none", "-serial", "stdio",
                           "-chardev", f"socket,id=control,fd={server.fileno()}",
                           "-mon", "chardev=control,mode=control",
                           "-kernel", str(binary)], stdout=subprocess.PIPE, stdin=subprocess.PIPE,
                           pass_fds=(server.fileno(),)) as vm:
        try:
            server.close()
            messages.readline()
            qmp("qmp_capabilities")
            expect(b"menu ready")
            dump = Path(tmp)/"screen"
            qmp("pmemsave", val=0x4c000000, size=736*1280*4, filename=str(dump))
            screen = Image.frombytes("RGB", (720,1280), dump.read_bytes(), "raw", "BGRX", 736*4)
            screen.save(out/"qemu.png")
            if screen.tobytes() != Image.open(out/"preview.png").convert("RGB").tobytes():
                raise SystemExit("GOP rendering differs from the intended image")
            for key, result in [(b"4", b"confirm reset"), (b"3", b"menu ready"),
                                (b"2", b"GPT unavailable"), (b"4", b"menu ready"),
                                (b"3", b"device info"), (b"4", b"menu ready"),
                                (b"4", b"confirm reset"), (b"4", b"menu ready"),
                                (b"j", b"menu ready"), (b"\r", b"StartImage OK")]:
                vm.stdin.write(key)
                vm.stdin.flush()
                expect(result)
        finally:
            vm.terminate()
            (out/"qemu.log").write_bytes(log.replace(b"\r", b""))
for expected in (b"LoadImage OK", b"second ARM64 EFI application running", b"StartImage OK"):
    if expected not in log:
        raise SystemExit("Missing: " + expected.decode())
