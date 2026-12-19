"""Boot the packaged default EFI in EDK II, then launch the second EFI via USB."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zlib

from PIL import Image


def command(vm, name, **args):
    vm.stdin.write(json.dumps({"execute": name, "arguments": args}) + "\n")
    vm.stdin.flush()
    for line in vm.stdout:
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        if "return" in reply:
            return
    raise RuntimeError("QEMU exited early")


def wait_for(vm, condition, message):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if vm.poll() is not None:
            raise RuntimeError("QEMU exited early")
        if condition():
            return
        time.sleep(.25)
    raise RuntimeError(message)


def test_menu(vm, root, lab=False):
    command(vm, "qmp_capabilities")
    capture = root / "screen.ppm"

    def selected(row, color, shot=None):
        command(vm, "screendump", filename=str(capture))
        with Image.open(capture) as im:
            if im.size != (1080, 2280):
                return False
            if im.getpixel((55, (844 + row * 88) * 2280 // 1600)) != color:
                return False
            if shot:
                im.save(Path("build/daisy") / (shot + ".png"))
            return True

    def key(code):
        command(vm, "send-key", keys=[{"type": "qcode", "data": code}])
        time.sleep(.18)

    def tap(x, y):
        for pressed in (True, False):
            command(vm, "input-send-event", events=[
                {"type": "abs", "data": {"axis": "x", "value": x*32768//720}},
                {"type": "abs", "data": {"axis": "y", "value": y*32768//1600}},
                {"type": "btn", "data": {"button": "left", "down": pressed}},
            ])
            time.sleep(.15)

    graphite = (48, 62, 77)
    wait_for(vm, lambda: selected(0, graphite, "menu"), "No daisy menu")
    if lab:
        out = Path("build/daisy")
        tap(580, 640)
        tap(125, 1108)
        offset, w, h = map(int, re.search(
            r"HELP15: Sprite = \((\d+), (\d+), (\d+)\)", (out / "atlas.rs").read_text()
        ).groups())
        atlas = zlib.decompress((out / "atlas.z").read_bytes())
        expected = Image.frombytes("RGB", (w, h), atlas[offset:offset+w*h*4], "raw", "BGRX")
        x, y = 39*1080//720, 1231*2280//1600
        dump = root / "frame.raw"

        def gpt_ok():
            command(vm, "pmemsave", val=0x90001000, size=1080*2280*4, filename=str(dump))
            frame = Image.frombytes("RGB", (1080, 2280), dump.read_bytes(), "raw", "BGRX")
            return frame.crop((x, y, x+w, y+h)) == expected

        wait_for(vm, gpt_ok, "GPT confirmation missing from physical splash memory")
        print("PASS: GPT detected by EFI, confirmed in guest RAM at 0x90001000")
        key("esc")
    key("right")
    key("down")
    key("down")
    wait_for(vm, lambda: selected(2, graphite, "graphite"), "Theme row not selected")
    for theme, color in [("sage", (50,69,62)), ("sand", (73,60,51)), ("default", graphite)]:
        key("ret")
        wait_for(vm, lambda: selected(2, color, theme), f"Theme failed: {theme}")
    tap(512, 1020)
    wait_for(vm, lambda: selected(2, (73,60,51)), "Direct sand selection failed")
    command(vm,"system_reset")
    wait_for(vm, lambda: selected(0,(73,60,51)), "Theme did not survive reboot")
    key("right")
    tap(125, 1108)
    wait_for(vm, lambda: selected(0, graphite), "Reset did not restore graphite")
    key("esc")
    wait_for(vm, lambda: selected(0, graphite), "Esc did not return to home")
    if not lab:
        tap(350,460)
        tap(180,1435)
        key("ret")  # root -> EFI
        command(vm, "screendump", filename=str(capture))
        with Image.open(capture) as im:
            im.save("build/daisy/browser.png")
            assert im.crop((96,470,310,520)).getextrema()[0][1] > 170, "Missing BOOT directory"
        key("down")  # BOOT -> CHECK.EFI
        key("ret")
        key("ret")
        wait_for(vm,lambda: b"StartImage returned EFI_STATUS=0x0000000000000000" in
                 (root/"serial.log").read_bytes(), "File browser did not launch EFI")
        wait_for(vm,lambda: selected(0,graphite), "Menu not restored after chainload")
        print("PASS: saved theme, browse EFI directory and chainload ARM64")
        tap(570,460)
    previous=(root/"serial.log").read_bytes().count(b"second ARM64 EFI application running")
    tap(180, 1435)
    wait_for(vm, lambda: (root / "serial.log").read_bytes().count(
             b"second ARM64 EFI application running")>previous, "EFI payload did not run")
    print("PASS: EDK II, daisy 1080x2280, three themes, USB keyboard, tablet, ARM64 EFI")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        lab = sys.argv[1:] == ["--lab"]
        if not lab:
            subprocess.run(["tar", "-xzf", "build/undroid-QEMU.tar.gz", "-C", root], check=True)
            subprocess.run(["mcopy","-i",root/"qemu.img","build/daisy/next.efi","::EFI/CHECK.EFI"],check=True)
        with subprocess.Popen(["./run.sh", "-display", "none", "-serial", f"file:{root}/serial.log",
                               "-qmp", "stdio"], cwd="build/daisy" if lab else root,
                              env=dict(os.environ, DAISY_LAB=str(int(lab)), UNDROID_VARS=str(root/"vars.fd")), stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as vm:
            try:
                test_menu(vm, root, lab)
            finally:
                vm.terminate()
