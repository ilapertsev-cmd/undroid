"""Read a narrow hardware profile from one authorized Android device."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

def executable():
    adb = os.getenv("ADB") or shutil.which("adb")
    if not adb:
        for candidate in (Path.home()/"Android/Sdk/platform-tools/adb",):
            if candidate.is_file():
                return str(candidate)
        raise SystemExit("Не найден adb. В Fedora: sudo dnf install android-tools")
    return adb

def inspect():
    adb = executable()
    devices = subprocess.check_output([adb, "devices"], text=True, timeout=10)
    rows = [s.split() for s in devices.splitlines()[1:] if s.strip()]
    if len(rows) != 1:
        name = "Mi A2 Lite"
        raise SystemExit(f"Подключите по USB один {name} с включённой отладкой USB.")
    if rows[0][1] != "device":
        raise SystemExit("ADB: "+rows[0][1]+". Подтвердите доступ на экране телефона.")

    def read(*args):
        r = subprocess.run([adb, "-s", rows[0][0], "exec-out", *args],
                           capture_output=True, timeout=10)
        return r.stdout if not r.returncode else b""

    def text(*args):
        value = read(*args).decode("utf-8", "replace").strip()
        if "Permission denied" in value or "No such file" in value:
            return ""
        return value[:200]

    result = {key: text("getprop", prop) for key, prop in {
        "device":"ro.product.device", "vendor_device":"ro.product.vendor.device",
        "model":"ro.product.model", "platform":"ro.board.platform",
        "firmware":"ro.build.version.incremental", "android":"ro.build.version.release",
        "flash_locked":"ro.boot.flash.locked", "verified_boot":"ro.boot.verifiedbootstate",
        "slot":"ro.boot.slot_suffix"}.items()}
    result["machine"] = text("uname", "-m")
    result["display"] = text("wm", "size").split("\n")[0]
    result["stride_bytes"] = text("cat", "/sys/class/graphics/fb0/stride")
    result["inputs"] = [s[:80] for s in text("cat", "/sys/class/input/input*/name").splitlines()
                        if re.search("touch|goodix|novatek|himax|focal|ilitek|tpd|fts|nvt|chipone|kpd",s,re.I)]
    # DT properties are optional: production Android often denies shell access.
    result["soc_id"] = text("cat", "/sys/devices/soc0/soc_id")
    result["panel"] = text("cat", "/sys/class/graphics/fb0/msm_fb_panel_info")
    return result

if __name__ == "__main__":
    try:
        profile = inspect()
        print(json.dumps(profile, ensure_ascii=False, indent=2), flush=True)
        if (profile["device"].lower() not in ("daisy", "daisy_sprout") or
                profile["vendor_device"].lower() not in ("", "daisy", "daisy_sprout") or
                profile["platform"].lower() != "msm8953" or
                profile["machine"] != "aarch64" or "1080x2280" not in profile["display"]):
                raise SystemExit("Не подтверждён профиль Mi A2 Lite / daisy / MSM8953.")
        target = Path("build/daisy/phone.json")
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
        print("Профиль сохранён:",target)
    except (subprocess.SubprocessError,OSError) as e:
        sys.exit(f"Ошибка ADB: {e}")
