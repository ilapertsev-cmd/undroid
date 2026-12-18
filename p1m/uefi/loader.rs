#![no_std]
#![no_main]

use core::ptr::null_mut;
use r_efi::efi;
mod menu;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "efiapi" fn efi_main(
    image: efi::Handle,
    table: *mut efi::SystemTable,
) -> efi::Status {
    let st = unsafe { &*table };
    let bs = unsafe { &*st.boot_services };
    let out = |msg: &str| {
        let mut line = [0u16; 128];
        for (c, v) in line.iter_mut().take(127).zip(msg.encode_utf16()) {
            *c = v;
        }
        unsafe {
            ((*st.con_out).output_string)(st.con_out, line.as_mut_ptr());
        }
    };
    out("\r\nUOAD UEFI / Lenovo P1ma40 / WT98735_A1\r\n");
    let mut display = menu::Display::open(bs);
    if let Some(screen) = &mut display {
        out("UOAD: GOP 720x1280\r\n");
        menu::select(st, screen, out);
    } else {
        out("UOAD: no GOP, serial fallback\r\n");
    }
    let payload = include_bytes!("../../build/p1m-uefi/next.efi");
    let mut child = null_mut();
    let status = unsafe {
        (bs.load_image)(
            false.into(),
            image,
            null_mut(),
            payload.as_ptr().cast_mut().cast(),
            payload.len(),
            &mut child,
        )
    };
    if status.is_error() {
        out("UOAD: LoadImage failed\r\n");
        if let Some(mut screen) = display {
            screen.draw(11);
            screen.close(bs);
        }
        return status;
    }
    out("UOAD: LoadImage OK, calling StartImage\r\n");
    let result = unsafe { (bs.start_image)(child, null_mut(), null_mut()) };
    if result.is_error() {
        out("UOAD: child returned an error\r\n");
    } else {
        out("UOAD: StartImage OK\r\n");
    }
    if let Some(mut screen) = display {
        screen.draw(if result.is_error() { 11 } else { 10 });
        screen.close(bs);
    }
    result
}
