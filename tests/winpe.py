"""Synthetic WinPE directory layout, no Microsoft files. Exercise real EDK II."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import time

from PIL import Image
from qemu import command, wait_for

out = Path("build/daisy").resolve()
bins = Path("target/aarch64-unknown-uefi/release")


def fixture(root, name):
    tree = root/"files"
    boot = tree/"EFI/BOOT"
    ms = tree/"EFI/Microsoft/Boot"
    for folder in (boot, ms, tree/"sources"):
        folder.mkdir(parents=True)
    (ms/"BCD").write_bytes(b"test only")
    arch = "0" if name == "wrong-wim" else "12"
    xml = f"<WIM><IMAGE><WINDOWS><ARCH>{arch}</ARCH></WINDOWS></IMAGE></WIM>".encode("utf-16le")
    header = bytearray(208)
    header[:8] = b"MSWIM\0\0\0"
    header[8] = int(name == "abort")
    struct.pack_into("<QQQ", header, 72, len(xml), len(header), len(xml))
    (tree/"sources/boot.wim").write_bytes(header + xml)
    data = bytearray((bins/"media-check.efi").read_bytes())
    if name == "wrong-machine":
        # Invalid test header, never execute it.
        offset, = struct.unpack_from("<I", data, 60)
        struct.pack_into("<H", data, offset+4, 0)
    if name == "duplicate":
        data = (bins/"undroid.efi").read_bytes()
    if name == "iso":
        (ms/"bootmgfw.efi").write_bytes(data)
        disk = root/"test ARM64.iso"
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-J", "-R", "-o", disk, tree],
                       check=True)
    else:
        (boot/"BOOTAA64.EFI").write_bytes(data)
        disk = root/"test ARM64.img"
        with disk.open("wb") as stream:
            stream.truncate(128*1024**2)
        subprocess.run(["mformat","-F","-i",disk,"::"], check=True)
        subprocess.run(["mcopy","-s","-i",disk,*tree.iterdir(),"::/"],check=True)
    return disk


def exercise(name, root):
    log = out/f"{name}.log"
    log.write_bytes(b"")
    args = [out/"run.sh","-display","none","-serial",f"file:{log}","-qmp","stdio"]
    auto = name in ("auto", "wrong-machine")
    with subprocess.Popen(args,env=dict(os.environ,WINPE=str(fixture(root,name)),WINPE_AUTO=str(int(auto)),UNDROID_VARS=str(root/"vars.fd")),
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as vm:
        def expect(text):
            wait_for(vm,lambda: text in log.read_bytes(),f"Missing {text!r}, see {log}")

        def key(code):
            command(vm,"send-key",keys=[{"type":"qcode","data":code}])
            time.sleep(.25)

        def shot(suffix):
            command(vm,"screendump",filename=str(root/"screen.ppm"))
            with Image.open(root/"screen.ppm") as frame:
                assert frame.size == (1080,2280)
                frame.save(out/f"{name}-{suffix}.png")

        try:
            command(vm,"qmp_capabilities")
            expect(b"ACPI2=true")
            expect(b"skip undroid device")
            if name in ("duplicate","wrong-machine","wrong-wim"):
                expect(b"reject duplicate" if name=="duplicate" else b"EFI_STATUS=0x8000000000000003")
                time.sleep(.5)
                shot("error")
                key("esc")
                key("up")
                key("up")
                key("ret")
                expect(b"second ARM64 EFI application running")
                assert b"StartImage device" not in log.read_bytes()
            else:
                path = br"\EFI\Microsoft\Boot\bootmgfw.efi" if name=="iso" else br"\EFI\BOOT\BOOTAA64.EFI"
                expect(b"found ARM64 EFI application "+path)
                time.sleep(.5)
                if not auto:
                    key("ret")
                    shot("selected")
                    key("up")
                    key("up")
                    key("ret")
                expect(b"TEST EFI: external boot.wim accessible")
                expect(b"StartImage returned EFI_STATUS=" +
                       (b"0x8000000000000015" if name=="abort" else b"0x0000000000000000"))
                time.sleep(.5)
                shot("return")
            print("PASS:",name,flush=True)
        finally:
            if vm.poll() is None:
                command(vm,"quit")


if __name__ == "__main__":
    for case in ("auto","raw","iso","duplicate","wrong-machine","wrong-wim","abort"):
        with tempfile.TemporaryDirectory() as folder:
            exercise(case,Path(folder))
