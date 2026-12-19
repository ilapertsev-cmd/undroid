"""Expose the complete ADK ISO as one temporary FAT32 volume to EDK II."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main(iso, launcher, *args):
    seven = shutil.which("7zz") or shutil.which("7z")
    if not seven or not all(shutil.which(x) for x in ("mformat", "mcopy")):
        raise SystemExit("Для ISO нужны 7-Zip (7z или 7zz) и mtools.")
    with tempfile.TemporaryDirectory(prefix="uoad-pe-") as temp:
        source = Path(temp) / "media"
        # A UDF El Torito boot partition alone does not include sources/boot.wim.
        subprocess.run([seven, "x", "-y", "-bd", f"-o{source}", iso, "-x![BOOT]"],
                       check=True, stdout=sys.stderr)
        size = 0
        for path in source.rglob("*"):
            if path.is_symlink():
                raise SystemExit("Символические ссылки в ISO не поддерживаются.")
            if path.is_file():
                length = path.stat().st_size
                if length >= 2**32:
                    raise SystemExit("Файл слишком велик для FAT32. Нужен WinPE, не установочный DVD.")
                size += length
        disk = Path(temp) / "winpe.img"
        with disk.open("wb") as file:
            file.truncate((128 + size // 2**20 + size // 2**23) * 2**20)
        subprocess.run(["mformat", "-F", "-v", "WINPE", "-i", disk, "::"], check=True)
        subprocess.run(["mcopy", "-s", "-i", disk, *source.iterdir(), "::/"], check=True)
        shutil.rmtree(source)
        return subprocess.call(["bash", launcher, *args], env=dict(os.environ, WINPE=str(disk)))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
