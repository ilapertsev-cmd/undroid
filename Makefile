TARGET = aarch64-unknown-uefi
IMAGE = build/uoad.img

.PHONY: all run clean p1m p1m-uefi check-p1m redmi9a run-redmi9a redmi9a-uefi redmi9a-inspect redmi9a-device
all: $(IMAGE)

build/ui.bin: ui.py
	mkdir -p build
	python3 ui.py

$(IMAGE): build/ui.bin $(wildcard src/*.rs) Cargo.toml Cargo.lock Makefile
	cargo build --locked --release --target $(TARGET) --bin uoad
	cp target/$(TARGET)/release/uoad.efi build/BOOTAA64.EFI
	truncate -s 32M $@
	mformat -i $@ ::
	mmd -i $@ ::EFI ::EFI/BOOT
	mcopy -i $@ build/BOOTAA64.EFI ::EFI/BOOT/

run: all
	./run.sh

p1m:
	bash p1m/build.sh

p1m-uefi:
	bash p1m/uefi/build.sh

check-p1m:
	python3 p1m/uefi/check.py

build/redmi9a/atlas.z: redmi9a/art.py
	python3 $<

redmi9a: build/redmi9a/atlas.z
	cargo build --locked --release --target $(TARGET) --bin p1m-check
	cp "$(or $(NEXT_EFI),target/$(TARGET)/release/p1m-check.efi)" build/redmi9a/next.efi
	cargo build --locked --release --target $(TARGET) --bin dandelion
	cp target/$(TARGET)/release/dandelion.efi build/redmi9a/BOOTAA64.EFI
	cargo build --locked --release --target $(TARGET) --bin dandelion --features redmi-ramfb
	truncate -s 32M build/redmi9a/qemu.img
	mformat -i build/redmi9a/qemu.img ::
	mmd -i build/redmi9a/qemu.img ::EFI ::EFI/BOOT
	mcopy -i build/redmi9a/qemu.img target/$(TARGET)/release/dandelion.efi ::EFI/BOOT/BOOTAA64.EFI

run-redmi9a: redmi9a
	bash redmi9a/run.sh

redmi9a-uefi: redmi9a
	bash redmi9a/build.sh

redmi9a-inspect:
	python3 redmi9a/inspect_phone.py

redmi9a-device: redmi9a-inspect
	@test -r "$(STOCK_BOOT)" || { echo "Укажите STOCK_BOOT=/путь/к/boot.img от этой версии MIUI"; exit 1; }
	$(MAKE) redmi9a-uefi
	python3 redmi9a/device.py "$(STOCK_BOOT)"
	python3 redmi9a/check.py --device

.PHONY: redmi4x redmi4x-uefi run-redmi4x redmi4x-inspect check-redmi4x
build/redmi4x/atlas.z: redmi9a/art.py
	python3 $< santoni

redmi4x: build/redmi4x/atlas.z
	cargo build --locked --release --target $(TARGET) --bin p1m-check
	cp "$(or $(NEXT_EFI),target/$(TARGET)/release/p1m-check.efi)" build/redmi4x/next.efi
	cargo build --locked --release --target $(TARGET) --bin dandelion --features santoni
	cp target/$(TARGET)/release/dandelion.efi build/redmi4x/BOOTAA64.EFI
	cargo build --locked --release --target $(TARGET) --bin dandelion --features santoni,redmi-ramfb
	$(MAKE) redmi4x-disk

.PHONY: qemu qemu-pack redmi4x-disk check-qemu dist
redmi4x-disk:
	rm -f build/redmi4x/qemu.img.tmp
	truncate -s 32M build/redmi4x/qemu.img.tmp
	mformat -i build/redmi4x/qemu.img.tmp ::
	mmd -i build/redmi4x/qemu.img.tmp ::EFI ::EFI/BOOT
	mcopy -i build/redmi4x/qemu.img.tmp target/$(TARGET)/release/dandelion.efi ::EFI/BOOT/BOOTAA64.EFI
	mv build/redmi4x/qemu.img.tmp build/redmi4x/qemu.img
	install -m 755 redmi9a/run.sh build/redmi4x/run.sh

qemu-pack: build/redmi4x/atlas.z
	cargo build --locked --release --target $(TARGET) --bin p1m-check
	cp "$(or $(NEXT_EFI),target/$(TARGET)/release/p1m-check.efi)" build/redmi4x/next.efi
	cargo build --locked --release --target $(TARGET) --bin dandelion --features santoni,redmi-ramfb
	$(MAKE) redmi4x-disk
	tar -czf build/UOAD-QEMU.tar.gz LICENSE THIRD_PARTY.md QUICKSTART.md -C build/redmi4x run.sh qemu.img
	cd build && sha256sum UOAD-QEMU.tar.gz > UOAD-QEMU.tar.gz.sha256

check-qemu: qemu-pack
	python3 tests/qemu.py

dist:
	@test -z "$$(git status --porcelain)" || { echo "Commit changes before packaging"; exit 1; }
	$(MAKE) check-qemu
	git archive --prefix=UOAD/ -o build/UOAD-source.tar.gz HEAD

qemu:
	@test -f build/redmi4x/run.sh -a -f build/redmi4x/qemu.img || $(MAKE) qemu-pack
	./build/redmi4x/run.sh

run-redmi4x: redmi4x
	PROFILE=redmi4x bash redmi9a/run.sh

redmi4x-uefi: redmi4x
	bash redmi4x/build.sh

check-redmi4x:
	python3 redmi4x/check.py

redmi4x-inspect:
	python3 redmi9a/inspect_phone.py santoni

clean:
	rm -rf build target
