"""Boot the packaged default EFI in EDK II, then launch the second EFI via USB."""
import json
from pathlib import Path
import subprocess
import tempfile
import time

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


def test_menu(vm, root):
    command(vm, "qmp_capabilities")
    capture = root / "screen.ppm"

    def selected(row):
        command(vm, "screendump", filename=str(capture))
        with Image.open(capture) as im:
            if im.size != (720, 1280):
                return False
            # Compare the backgrounds of the first two setting rows.
            levels = [im.getpixel((34, y))[0] for y in (669, 740)]
            return levels[row] > 120 and levels[1-row] < 100

    wait_for(vm, lambda: selected(0), "No 720x1280 menu")
    command(vm, "send-key", keys=[{"type": "qcode", "data": "down"}])
    wait_for(vm, lambda: selected(1), "Keyboard did not move selection")
    for pressed in (True, False):
        command(vm, "input-send-event", events=[
            {"type": "abs", "data": {"axis": "x", "value": 8200}},
            {"type": "abs", "data": {"axis": "y", "value": 29400}},
            {"type": "btn", "data": {"button": "left", "down": pressed}},
        ])
        time.sleep(.15)
    wait_for(vm, lambda: b"second ARM64 EFI application running" in
             (root / "serial.log").read_bytes(), "EFI payload did not run")
    print("PASS: EDK II, 720x1280 menu, USB keyboard, tablet, second ARM64 EFI")


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    subprocess.run(["tar", "-xzf", "build/UOAD-QEMU.tar.gz", "-C", root], check=True)
    with subprocess.Popen(["./run.sh", "-display", "none", "-serial", "file:serial.log",
                           "-qmp", "stdio"], cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as vm:
        try:
            test_menu(vm, root)
        finally:
            vm.terminate()
