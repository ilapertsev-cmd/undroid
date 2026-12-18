use core::ptr::{read_volatile, write_volatile};
use r_efi::efi;

pub const W: usize = 480;
pub const H: usize = 856;
pub const SIZE: usize = W * H * 4;

pub fn buffer(bs: &efi::BootServices, size: usize) -> Result<&'static mut [u8], efi::Status> {
    let mut address = 0;
    let st = unsafe {
        (bs.allocate_pages)(
            efi::ALLOCATE_ANY_PAGES,
            efi::LOADER_DATA,
            size.div_ceil(4096),
            &mut address,
        )
    };
    if st.is_error() {
        return Err(st);
    }
    // Each allocation is disjoint and retained until ResetSystem.
    Ok(unsafe { core::slice::from_raw_parts_mut(address as *mut u8, size) })
}

// QEMU virt exposes fw_cfg at this MMIO address. Set ramfb directly because
// the EDK II GOP mode list does not normally include portrait resolutions.
const CFG: usize = 0x0902_0000;
fn read<const N: usize>() -> [u8; N] {
    core::array::from_fn(|_| unsafe { read_volatile(CFG as *const u8) })
}

pub fn portrait(fb: &mut [u8]) -> Result<(), efi::Status> {
    set_mode::<W, H>(fb)
}

pub fn set_mode<const WIDTH: usize, const HEIGHT: usize>(fb: &mut [u8]) -> Result<(), efi::Status> {
    if fb.len() < WIDTH * HEIGHT * 4 {
        return Err(efi::Status::BAD_BUFFER_SIZE);
    }
    unsafe { write_volatile((CFG + 8) as *mut u16, 0x19u16.to_be()) };
    for _ in 0..u32::from_be_bytes(read()) {
        let entry = read::<64>();
        if &entry[8..18] != b"etc/ramfb\0" {
            continue;
        }
        let key = u16::from_be_bytes([entry[4], entry[5]]) as u32;
        // RAMFBCfg: guest address, DRM fourcc, flags, width, height, pitch.
        let addr = fb.as_ptr() as u64;
        let config = [
            (addr >> 32) as u32,
            addr as u32,
            u32::from_le_bytes(*b"XR24"),
            0,
            WIDTH as u32,
            HEIGHT as u32,
            (WIDTH * 4) as u32,
        ]
        .map(u32::to_be);
        #[repr(C)]
        struct Dma {
            control: u32,
            length: u32,
            address: u64,
        }
        let mut dma = Dma {
            control: ((key << 16) | 0x18).to_be(), // SELECT | WRITE
            length: 28u32.to_be(),
            address: (config.as_ptr() as u64).to_be(),
        };
        unsafe {
            core::arch::asm!("dsb sy");
            write_volatile((CFG + 16) as *mut u64, (&raw mut dma as u64).to_be());
            core::arch::asm!("dsb sy");
            return match read_volatile(&dma.control) {
                0 => Ok(()),
                _ => Err(efi::Status::DEVICE_ERROR),
            };
        }
    }
    Err(efi::Status::NOT_FOUND)
}

pub fn stamp(fb: &mut [u8], x: usize, y: usize, w: usize, sprite: &[u8]) {
    for (dy, row) in sprite.chunks_exact(w * 4).enumerate() {
        let start = ((y + dy) * W + x) * 4;
        fb[start..start + row.len()].copy_from_slice(row);
    }
}
