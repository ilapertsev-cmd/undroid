//! QEMU-only test payload. Verify LoadImage preserved the external filesystem.
#![no_std]
#![no_main]
use core::ptr::null_mut;
use r_efi::{
    efi,
    protocols::{file, loaded_image, simple_file_system as fs},
};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "efiapi" fn efi_main(
    handle: efi::Handle,
    table: *mut efi::SystemTable,
) -> efi::Status {
    unsafe {
        let bs = &*(*table).boot_services;
        let mut raw = null_mut();
        if (bs.handle_protocol)(handle, &mut loaded_image::PROTOCOL_GUID.clone(), &mut raw)
            .is_error()
        {
            return efi::Status::NOT_FOUND;
        }
        let loaded = &*raw.cast::<loaded_image::Protocol>();
        if loaded.file_path.is_null()
            || (*loaded.file_path).sub_type != 4
            || (bs.handle_protocol)(
                loaded.device_handle,
                &mut fs::PROTOCOL_GUID.clone(),
                &mut raw,
            )
            .is_error()
        {
            return efi::Status::NO_MEDIA;
        }
        let volume = raw.cast::<fs::Protocol>();
        let mut root = null_mut();
        if ((*volume).open_volume)(volume, &mut root).is_error() {
            return efi::Status::DEVICE_ERROR;
        }
        let mut name = [0u16; 32];
        for (c, v) in name.iter_mut().zip(r"\sources\boot.wim".encode_utf16()) {
            *c = v;
        }
        let mut f = null_mut();
        let status = ((*root).open)(root, &mut f, name.as_mut_ptr(), file::MODE_READ, 0);
        ((*root).close)(root);
        if status.is_error() {
            return status;
        }
        let mut bytes = [0u8; 9];
        let mut n = bytes.len();
        let status = ((*f).read)(f, &mut n, bytes.as_mut_ptr().cast());
        ((*f).close)(f);
        if status.is_error() || &bytes[..8] != b"MSWIM\0\0\0" {
            return efi::Status::VOLUME_CORRUPTED;
        }
        for b in b"TEST EFI: external boot.wim accessible\r\n" {
            (0x09000000 as *mut u32).write_volatile(*b as u32);
        }
        if bytes[8] == 1 {
            // Cover the return-to-menu path for a child reporting a failure.
            return efi::Status::ABORTED;
        }
        efi::Status::SUCCESS
    }
}
