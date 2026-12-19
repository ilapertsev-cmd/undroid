#![no_std]
#![no_main]

use r_efi::efi;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "efiapi" fn efi_main(
    _: efi::Handle,
    table: *mut efi::SystemTable,
) -> efi::Status {
    let st = unsafe { &*table };
    let mut msg = [0u16; 64];
    for (c, v) in msg
        .iter_mut()
        .zip("undroid: second ARM64 EFI application running\r\n".encode_utf16())
    {
        *c = v;
    }
    unsafe { ((*st.con_out).output_string)(st.con_out, msg.as_mut_ptr()) }
}
