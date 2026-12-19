//! Fallback for firmware with linear GOP but no working BufferToVideo blit.
//! Never assume the DT splash reservation is the live panel scanout.
use crate::{H, W, gop};

pub unsafe fn present(gpu: *mut gop::Protocol, frame: &[u8]) {
    let Some(mode) = (unsafe { (*gpu).mode.as_ref() }) else {
        return;
    };
    let Some(info) = (unsafe { mode.info.as_ref() }) else {
        return;
    };
    let rgb = match info.pixel_format {
        gop::PIXEL_RED_GREEN_BLUE_RESERVED_8_BIT_PER_COLOR => true,
        gop::PIXEL_BLUE_GREEN_RED_RESERVED_8_BIT_PER_COLOR => false,
        _ => return,
    };
    let base = mode.frame_buffer_base as usize;
    let stride = info.pixels_per_scan_line as usize;
    let bytes = stride * H * 4;
    if info.horizontal_resolution as usize != W
        || info.vertical_resolution as usize != H
        || base == 0
        || base % 4 != 0
        || stride < W
        || bytes > mode.frame_buffer_size
        || base.checked_add(bytes).is_none()
        || frame.len() != W * H * 4
    {
        return;
    }
    for (y, row) in frame.chunks_exact(W * 4).enumerate() {
        for (x, pixel) in row.chunks_exact(4).enumerate() {
            let mut p = [pixel[0], pixel[1], pixel[2], 0];
            if rgb {
                p.swap(0, 2);
            }
            let dst = (base + 4 * (y * stride + x)) as *mut u32;
            unsafe {
                dst.write_volatile(u32::from_le_bytes(p));
            }
        }
    }
}
