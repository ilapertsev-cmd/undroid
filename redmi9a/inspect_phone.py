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

def inspect(santoni=False):
    adb = executable()
    devices = subprocess.check_output([adb, "devices"], text=True, timeout=10)
    rows = [s.split() for s in devices.splitlines()[1:] if s.strip()]
    if len(rows) != 1:
        name = "Redmi 4X" if santoni else "Redmi 9A"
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
    if santoni:
        result["soc_id"] = text("cat", "/sys/devices/soc0/soc_id")
        result["panel"] = text("cat", "/sys/class/graphics/fb0/msm_fb_panel_info")
        return result
    chosen = "/proc/device-tree/chosen/atag,videolfb"
    panel = read("cat", chosen+"-lcmname").split(b"\0")[0]
    if re.fullmatch(rb"[\w.,-]{1,120}", panel):
        result["panel"] = panel.decode()
    for key in ("islcmfound", "islcm_inited", "vramSize"):
        data = read("cat", chosen+"-"+key)
        if len(data)==4:
            result[key] = int.from_bytes(data, "big")
    return result

def validate(p):
    models = [p.get(k,"").lower() for k in ("device","vendor_device") if p.get(k)]
    if not models or any(m != "dandelion" for m in models):
        raise SystemExit("Ожидался dandelion; обнаружено: "+str(models))
    if p.get("platform","").lower() not in ("mt6765", "mt6762"):
        raise SystemExit("Неизвестная платформа: "+p.get("platform",""))
    if p.get("machine") != "aarch64" or not re.search(r"\b720x1600\b",p.get("display","")):
        raise SystemExit("Требуются ядро AArch64 и экран 720 × 1600.")
    if p.get("stride_bytes") not in ("", "2944"):
        raise SystemExit("Нужно уточнить шаг строки панели: "+p["stride_bytes"])
    if not p.get("firmware"):
        raise SystemExit("Не удалось определить номер прошивки.")

if __name__ == "__main__":
    try:
        santoni = sys.argv[1:] == ["santoni"]
        profile = inspect(santoni)
        print(json.dumps(profile, ensure_ascii=False, indent=2), flush=True)
        if santoni:
            if (profile["device"].lower() != "santoni" or
                profile["vendor_device"].lower() not in ("","santoni") or
                profile["platform"].lower() not in ("msm8937","msm8940") or
                profile["machine"] != "aarch64" or "720x1280" not in profile["display"]):
                raise SystemExit("Не подтверждён профиль Redmi 4X / santoni / ARM64.")
        else:
            validate(profile)
        target = Path("build/redmi4x/phone.json" if santoni else "build/redmi9a/phone.json")
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
        print("Профиль сохранён:",target)
    except (subprocess.SubprocessError,OSError) as e:
        sys.exit(f"Ошибка ADB: {e}")
