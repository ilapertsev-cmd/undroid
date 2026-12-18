//! Read the primary GPT signature on fixed disks, without modifying media.
use core::ptr::null_mut;
use r_efi::{efi, protocols::block_io};

pub fn gpt_present(bs: &efi::BootServices) -> bool {
    #[repr(align(512))]
    struct Sector([u8; 512]);
    let mut buffer = Sector([0; 512]);
    let mut handles = null_mut();
    let mut count = 0;
    let mut guid = block_io::PROTOCOL_GUID;
    unsafe {
        if (bs.locate_handle_buffer)(
            efi::BY_PROTOCOL,
            &mut guid,
            null_mut(),
            &mut count,
            &mut handles,
        )
        .is_error()
            || handles.is_null()
        {
            return false;
        }
        let mut found = false;
        for &handle in core::slice::from_raw_parts(handles, count) {
            let mut raw = null_mut();
            if (bs.handle_protocol)(handle, &mut guid, &mut raw).is_error() || raw.is_null() {
                continue;
            }
            let io = raw.cast::<block_io::Protocol>();
            let Some(m) = (*io).media.as_ref() else {
                continue;
            };
            if m.logical_partition
                || m.removable_media
                || !m.media_present
                || m.block_size != 512
                || m.io_align > 512
                || m.last_block < 1
            {
                continue;
            }
            if !((*io).read_blocks)(io, m.media_id, 1, 512, buffer.0.as_mut_ptr().cast()).is_error()
                && &buffer.0[..8] == b"EFI PART"
            {
                found = true;
                break;
            }
        }
        (bs.free_pool)(handles.cast());
        found
    }
}
