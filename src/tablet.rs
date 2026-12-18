//! QEMU usb-tablet reports absolute 15-bit coordinates on interrupt endpoint 1.
//! ArmVirt's console may expose AbsolutePointer without a USB tablet driver.
use crate::display::{H, W};
use core::{
    ffi::c_void,
    ptr::null_mut,
    sync::atomic::{AtomicBool, AtomicU32, Ordering::Relaxed},
};
use r_efi::{efi, protocols::usb_io as usb};

static DOWN: AtomicBool = AtomicBool::new(false);
static CLICK: AtomicU32 = AtomicU32::new(0);

unsafe extern "efiapi" fn report(
    data: *mut c_void,
    len: usize,
    _: *mut c_void,
    result: u32,
) -> efi::Status {
    if result == usb::NOERROR && len >= 5 && !data.is_null() {
        let b = unsafe { core::slice::from_raw_parts(data.cast::<u8>(), len) };
        let down = b[0] & 1 != 0;
        if !DOWN.swap(down, Relaxed) && down {
            let x = u16::from_le_bytes([b[1], b[2]]) as u32;
            let y = u16::from_le_bytes([b[3], b[4]]) as u32;
            CLICK.store((y << 16) | x, Relaxed);
        }
    }
    efi::Status::SUCCESS
}

pub fn click() -> Option<(usize, usize)> {
    let c = CLICK.swap(0, Relaxed) as usize;
    (c != 0).then_some(((c & 65535) * W / 32768, (c >> 16) * H / 32768))
}

pub fn start(bs: &efi::BootServices) {
    let mut guid = usb::PROTOCOL_GUID;
    let mut count = 0;
    let mut handles = null_mut();
    unsafe {
        if (bs.locate_handle_buffer)(
            efi::BY_PROTOCOL,
            &mut guid,
            null_mut(),
            &mut count,
            &mut handles,
        )
        .is_error()
        {
            return;
        }
        for &handle in core::slice::from_raw_parts(handles, count) {
            let mut raw = null_mut();
            if (bs.handle_protocol)(handle, &mut guid, &mut raw).is_error() {
                continue;
            }
            let io = raw.cast::<usb::Protocol>();
            let mut iface = core::mem::zeroed();
            let mut device = core::mem::zeroed();
            if ((*io).get_interface_descriptor)(io, &mut iface).is_error()
                || ((*io).get_device_descriptor)(io, &mut device).is_error()
                || device.id_vendor != 0x0627
                || iface.interface_class != 3
                || iface.interface_protocol == 1
            {
                continue;
            }
            // The application stays resident until the VM resets.
            if !((*io).async_interrupt_transfer)(
                io,
                0x81,
                true.into(),
                10,
                8,
                Some(report),
                null_mut(),
            )
            .is_error()
            {
                break;
            }
        }
        (bs.free_pool)(handles.cast());
    }
}
