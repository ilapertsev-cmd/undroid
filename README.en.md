# UOAD · UEFI on All Devices

[Русский](README.md) · [Run a prebuilt archive](QUICKSTART.md) · [Contribute](CONTRIBUTING.md)

An experimental Rust ARM64 UEFI boot menu for QEMU and EDK II. Try it on
Linux without a phone or KVM. The current UI is in Russian.

<img src="redmi4x/menu.png" width="320" alt="Portrait UOAD boot menu running in QEMU">

## Build from a clone

Install [rustup](https://rustup.rs/) and the packages for your distribution:

```bash
# Ubuntu 24.04 / Debian
sudo apt install build-essential mtools python3-pil fontconfig fonts-dejavu-core qemu-system-arm qemu-system-gui qemu-efi-aarch64
# Fedora
sudo dnf install make gcc mtools python3-pillow fontconfig adwaita-sans-fonts qemu-system-aarch64-core qemu-ui-gtk edk2-aarch64
```

```bash
rustup target add aarch64-unknown-uefi
make qemu
```

Click to tap, use Left/Right for tabs, Up/Down to select, Enter to confirm,
Esc to go home. Choose **Запустить** to launch the embedded ARM64 EFI app.
To replace it, run `make qemu-pack NEXT_EFI=/path/to/app.efi` then `make qemu`.
Rebuild after edits with `make qemu-pack`. Run `make check-qemu` for a
headless test with the default payload.

Phone specs are a profile, not detected hardware. OS boot, microSD and USB OTG
boot are not implemented. Hardware ports are experimental and unverified.
Do not flash the QEMU disk to a phone.

[GPL-2.0-or-later](LICENSE) · [Third-party notices](THIRD_PARTY.md)
