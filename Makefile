TARGET = aarch64-unknown-uefi
.PHONY: all run qemu qemu-pack dist check-qemu check-winpe qemu-winpe
all: daisy
run: qemu

.PHONY: daisy daisy-info daisy-check run-daisy
build/daisy/atlas.z build/daisy/sage.z build/daisy/sand.z build/daisy/atlas.rs &: daisy/art.py
	python3 $<

daisy: build/daisy/atlas.z build/daisy/sage.z build/daisy/sand.z build/daisy/atlas.rs
	cargo build --locked --release --target $(TARGET) --bin check-efi
	cp "$(or $(NEXT_EFI),target/$(TARGET)/release/check-efi.efi)" build/daisy/next.efi
	cargo build --locked --release --target $(TARGET) --bin undroid
	cp target/$(TARGET)/release/undroid.efi build/daisy/BOOTAA64.EFI
	cargo build --locked --release --target $(TARGET) --bin undroid --features ramfb
	rm -f build/daisy/qemu.img.tmp
	truncate -s 32M build/daisy/qemu.img.tmp
	mformat -i build/daisy/qemu.img.tmp ::
	mmd -i build/daisy/qemu.img.tmp ::EFI ::EFI/BOOT
	mcopy -i build/daisy/qemu.img.tmp target/$(TARGET)/release/undroid.efi ::EFI/BOOT/BOOTAA64.EFI
	mv build/daisy/qemu.img.tmp build/daisy/qemu.img
	install -m 755 daisy/run.sh build/daisy/run.sh
	install -m 644 daisy/winpe_iso.py build/daisy/
	echo daisy > build/daisy/profile

daisy-info:
	python3 daisy/inspect_phone.py

daisy-check: check-qemu
run-daisy: qemu

.PHONY: daisy-lab run-daisy-lab check-daisy-lab
daisy-lab: daisy
	python3 daisy/firmware.py

run-daisy-lab: daisy-lab
	DAISY_LAB=1 ./build/daisy/run.sh

check-daisy-lab: daisy-lab
	python3 tests/qemu.py --lab

qemu-pack: daisy
	tar -czf build/undroid-QEMU.tar.gz LICENSE THIRD_PARTY.md QUICKSTART.md WINPE.md -C build/daisy run.sh winpe_iso.py profile qemu.img
	cd build && sha256sum undroid-QEMU.tar.gz > undroid-QEMU.tar.gz.sha256

check-qemu: qemu-pack
	python3 tests/qemu.py

dist:
	@test -z "$$(git status --porcelain)" || { echo "Commit changes before packaging"; exit 1; }
	$(MAKE) check-qemu
	git archive --prefix=undroid/ -o build/undroid-source.tar.gz HEAD

qemu:
	@test -f build/daisy/run.sh -a -f build/daisy/qemu.img || $(MAKE) qemu-pack
	./build/daisy/run.sh

.PHONY: daisy-winpe
daisy-winpe: export DAISY_LAB = 1
daisy-winpe: daisy-lab
qemu-winpe daisy-winpe: export WINPE ?= media/WinPE_ARM64.img
qemu-winpe daisy-winpe: export WINPE_AUTO ?= 1
qemu-winpe: qemu-pack
qemu-winpe daisy-winpe:
	@test -f "$$WINPE" || { echo "Укажите WINPE=/путь/к/WinPE_ARM64.iso или положите RAW в media/WinPE_ARM64.img"; exit 1; }
	./build/daisy/run.sh

check-winpe: qemu-pack
	cargo build --locked --release --target $(TARGET) --bin media-check
	python3 tests/winpe.py
