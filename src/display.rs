use core::ptr::{read_volatile, write_volatile};
use r_efi::efi;

pub fn buffer(bs: &efi::BootServices, size: usize) -> Result<&'static mut [u8], efi::Status> {
    allocate(bs, size, efi::ALLOCATE_ANY_PAGES, 0)
}

#[cfg(feature = "ramfb")]
pub fn daisy_frame(bs: &efi::BootServices, size: usize) -> Result<&'static mut [u8], efi::Status> {
    let Some(key) = fw_file(b"opt/undroid/splash\0") else {
        return buffer(bs, size);
    };
    unsafe { write_volatile((CFG + 8) as *mut u16, key.to_be()) };
    let base = u64::from_be_bytes(read());
    let len = u64::from_be_bytes(read());
    if base == 0
        || base % 4096 != 0
        || len < size.next_multiple_of(4096) as u64
        || base.checked_add(len).is_none()
    {
        return Err(efi::Status::BAD_BUFFER_SIZE);
    }
    // Only use guest RAM granted by EDK II, never write directly to unclaimed pages.
    allocate(bs, size, efi::ALLOCATE_ADDRESS, base)
}

fn allocate(
    bs: &efi::BootServices,
    size: usize,
    kind: efi::AllocateType,
    mut address: u64,
) -> Result<&'static mut [u8], efi::Status> {
    let st =
        unsafe { (bs.allocate_pages)(kind, efi::LOADER_DATA, size.div_ceil(4096), &mut address) };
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

pub fn fw_file(name: &[u8]) -> Option<u16> {
    unsafe { write_volatile((CFG + 8) as *mut u16, 0x19u16.to_be()) };
    for _ in 0..u32::from_be_bytes(read()) {
        let entry = read::<64>();
        if entry[8..].starts_with(name) {
            return Some(u16::from_be_bytes([entry[4], entry[5]]));
        }
    }
    None
}

pub fn set_mode<const WIDTH: usize, const HEIGHT: usize>(fb: &mut [u8]) -> Result<(), efi::Status> {
    if fb.len() < WIDTH * HEIGHT * 4 {
        return Err(efi::Status::BAD_BUFFER_SIZE);
    }
    let key = fw_file(b"etc/ramfb\0").ok_or(efi::Status::NOT_FOUND)? as u32;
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
        match read_volatile(&dma.control) {
            0 => Ok(()),
            _ => Err(efi::Status::DEVICE_ERROR),
        }
    }
}
