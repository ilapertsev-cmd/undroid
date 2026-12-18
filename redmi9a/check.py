"""Exercise the packed second stage with the real GOP stride, via QEMU's UART."""
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import struct
import subprocess
import tempfile
import time
import zlib
import sys
from pack import raw_tree
from PIL import Image

out = Path("build/redmi9a")
device = "--device" in sys.argv
blob = (out/("UOAD-dandelion-device.img" if device else "UOAD-dandelion-experimental.img")).read_bytes()
magic, size, load, rdsize, rdaddr, second, _, tags, page, version = struct.unpack_from("<8s9I", blob)
if (magic, load, rdaddr, second, tags, page, version) != (
        b"ANDROID!", 0x40080000, 0x51b00000, 0, 0x47880000, 2048, 2):
    raise SystemExit("Bad dandelion boot header")
header_size, dtbsize, dtaddr = struct.unpack_from("<IIQ", blob, 1644)
rd = page + size + (-size % page)
dt = rd + rdsize + (-rdsize % page)
kernel, table = blob[page:page+size], blob[dt:dt+dtbsize]
sha = hashlib.sha1()
for part in (kernel, blob[rd:rd+rdsize], b"", b"", table):
    sha.update(part + struct.pack("<I", len(part)))
if header_size != 1660 or dtaddr != tags or sha.digest() != blob[576:596]:
    raise SystemExit("Android header v2 or digest mismatch")
gzip = zlib.decompressobj(31)
stage = gzip.decompress(kernel)
appended = True
if device:
    report = json.loads((out/"device-build.json").read_text())
    if (hashlib.sha256(blob).hexdigest() != report["image_sha256"] or
            hashlib.sha256(table).hexdigest() != report["dtb_sha256"]):
        raise SystemExit("Device image differs from build report")
    appended = report["appended_dtb"]
tree = raw_tree(table)
if not gzip.eof or stage != (out/"u-boot.bin").read_bytes() or gzip.unused_data != (tree if appended else b""):
    raise SystemExit("Bad stage or DTB")

def qmp(cmd, **args):
    sock.sendall(json.dumps({"execute":cmd, "arguments":args}).encode()+b"\n")
    while True:
        reply = json.loads(messages.readline())
        if "error" in reply:
            raise SystemExit(reply)
        if "return" in reply:
            return

def expect(text):
    deadline = time.monotonic()+10
    log = bytearray()
    while text not in log:
        if not select.select([vm.stdout], [], [], max(0, deadline-time.monotonic()))[0]:
            raise SystemExit(f"UART timeout: {text!r}")
        data = os.read(vm.stdout.fileno(), 4096)
        if not data:
            raise SystemExit("QEMU stopped")
        log.extend(data)
        print(data.decode(errors="replace"), end="", flush=True)

with tempfile.TemporaryDirectory() as temp:
    binary = Path(temp)/"Image"
    binary.write_bytes(stage)
    sock, server = socket.socketpair()
    sock.settimeout(5)
    with sock, server, sock.makefile("rb") as messages, subprocess.Popen([
            "qemu-system-aarch64", "-machine", "virt", "-cpu", "cortex-a53",
            "-m", "256M", "-nic", "none", "-display", "none", "-serial", "stdio",
            "-chardev", f"socket,id=qmp,fd={server.fileno()}", "-mon", "chardev=qmp,mode=control",
            "-kernel", str(binary)], pass_fds=(server.fileno(),),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
        try:
            server.close()
            messages.readline()
            qmp("qmp_capabilities")
            expect(b"Booting")
            # Check the final separator before comparing the full image.
            dump = Path(temp)/"surface"
            reference = Image.open("redmi9a/menu.png").convert("RGB")
            deadline = time.monotonic()+8
            while True:
                qmp("pmemsave", val=0x4c000000+1582*736*4, size=720*4, filename=str(dump))
                if dump.read_bytes()[100*4:100*4+3] == bytes(reference.getpixel((100,1582))[::-1]):
                    break
                if time.monotonic() >= deadline:
                    raise SystemExit("No GOP frame")
                time.sleep(.1)
            qmp("pmemsave", val=0x4c000000, size=736*1600*4, filename=str(dump))
            screen = Image.frombytes("RGB", (720,1600), dump.read_bytes(), "raw", "BGRX", 736*4)
            screen.save(out/"gop.png")
            if screen.crop((0,88,720,1500)).tobytes() != reference.crop((0,88,720,1500)).tobytes():
                raise SystemExit("GOP differs from EDK II below the clock")
            vm.stdin.write(b"jjjj\r")
            vm.stdin.flush()
            expect(b"second ARM64 EFI application running")
        finally:
            vm.terminate()
