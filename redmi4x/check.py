"""Boot the actual ext2 payload with a synthetic lk2nd handoff on virt."""
from pathlib import Path
import os
import select
import struct
import subprocess
import tempfile
import time
from PIL import Image

out = Path("build/redmi4x")
disk = out/"UOAD-santoni-lk2nd.ext2"
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for path in ("Image","msm8940-xiaomi-santoni.dtb","extlinux/extlinux.conf"):
        data = subprocess.check_output(["debugfs","-R","cat /"+path,disk],stderr=subprocess.DEVNULL)
        if not data or data != (out/"lk2nd"/path).read_bytes():
            raise SystemExit("ext2 mismatch: "+path)
        (root/Path(path).name).write_bytes(data)
    image = (root/"Image").read_bytes()
    if image[56:60] != b"ARMd" or struct.unpack_from("<Q",image,8)[0] != 0x80000:
        raise SystemExit("ARM64 header mismatch")
    subprocess.run(["dtc","-I","dts","-O","dtb","-o",root/"test.dtb","redmi4x/test.dts"],check=True)
    # movz x0,#0x8300,lsl #16; movz x1,#0x8008,lsl #16; br x1
    (root/"start").write_bytes(struct.pack("<III",0xd2b06000,0xd2b00101,0xd61f0020))
    args = ["qemu-system-aarch64","-machine","virt","-cpu","cortex-a53","-m","1280M",
            "-nic","none","-display","none","-serial","stdio","-monitor","none",
            "-qmp","unix:control,server=on,wait=off","-kernel","start",
            "-device","loader,file=Image,addr=0x80080000,force-raw=on",
            "-device","loader,file=test.dtb,addr=0x83000000,force-raw=on"]
    with subprocess.Popen(args,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as vm:
        def expect(marker):
            log = bytearray()
            end = time.monotonic()+12
            while marker not in log:
                if not select.select([vm.stdout],[],[],max(0,end-time.monotonic()))[0]:
                    raise SystemExit("Timeout: "+repr(marker))
                part = os.read(vm.stdout.fileno(),4096)
                if not part:
                    raise SystemExit("QEMU stopped")
                log.extend(part)
                print(part.decode(errors="replace"),end="",flush=True)
        try:
            expect(b"Booting")
            import socket, json
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(5)
                sock.connect(str(root/"control"))
                stream = sock.makefile("rb")
                stream.readline()
                def qmp(name,**args):
                    sock.sendall(json.dumps(dict(execute=name,arguments=args)).encode()+b"\n")
                    while True:
                        res = json.loads(stream.readline())
                        if "error" in res:
                            raise SystemExit(res)
                        if "return" in res:
                            return
                qmp("qmp_capabilities")
                ref = Image.open("redmi4x/menu.png").convert("RGB")
                end = time.monotonic()+8
                while True:
                    qmp("pmemsave",val=0x84000000,size=2944*1280,filename="fb")
                    frame = Image.frombytes("RGB",(720,1280),(root/"fb").read_bytes(),"raw","BGRX",2944)
                    box = (0,72,720,1200)
                    if frame.crop(box).tobytes() == ref.crop(box).tobytes():
                        break
                    if time.monotonic() > end:
                        frame.save(out/"failed.png")
                        raise SystemExit("GOP mismatch")
                    time.sleep(.15)
                frame.save(out/"gop.png")
            vm.stdin.write(b"jjjj\r")
            vm.stdin.flush()
            expect(b"second ARM64 EFI application running")
        finally:
            vm.terminate()
