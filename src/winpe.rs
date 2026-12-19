//! EFI filesystem and chainloading. Serial logging and GOP handoff are QEMU-only.
pub mod browser;
use core::{fmt::Write, ptr::null_mut};
use r_efi::{
    efi::{self, BootServices, Handle, Status},
    protocols::{
        device_path as dp, device_path_utilities as utils, file, graphics_output as gop,
        loaded_image, simple_file_system as fs,
    },
};

type Result<T> = core::result::Result<T, Status>;
const LOADERS: [&str; 2] = [
    r"\EFI\Microsoft\Boot\bootmgfw.efi",
    r"\EFI\BOOT\BOOTAA64.EFI",
];
const WIM: &str = r"\sources\boot.wim";
// Detect a second copy, including one renamed to bootmgfw.efi.
#[used]
#[unsafe(link_section = ".uoad")]
static SIGNATURE: [u8; 8] = *b"undroid\0";

// Use PL011 directly: writing to ConOut can repaint the firmware framebuffer.
struct Serial;
impl Write for Serial {
    fn write_str(&mut self, text: &str) -> core::fmt::Result {
        #[cfg(not(feature = "ramfb"))]
        let _ = text;
        #[cfg(feature = "ramfb")]
        for byte in text.bytes() {
            unsafe {
                while (0x09000018 as *const u32).read_volatile() & 32 != 0 {
                    core::hint::spin_loop();
                }
                (0x09000000 as *mut u32).write_volatile(byte as u32);
            }
        }
        Ok(())
    }
}
macro_rules! log {
    ($($arg:tt)*) => { let _ = writeln!(Serial, "undroid: {}\r", format_args!($($arg)*)); }
}
fn ok(status: Status) -> Result<()> {
    if status.is_error() {
        Err(status)
    } else {
        Ok(())
    }
}

fn protocol<T>(bs: &BootServices, handle: Handle, mut guid: efi::Guid) -> Result<*mut T> {
    let mut raw = null_mut();
    unsafe {
        ok((bs.handle_protocol)(handle, &mut guid, &mut raw))?;
    }
    if raw.is_null() {
        return Err(Status::NOT_FOUND);
    }
    Ok(raw.cast())
}

struct File(*mut file::Protocol);
impl Drop for File {
    fn drop(&mut self) {
        unsafe {
            ((*self.0).close)(self.0);
        }
    }
}
impl File {
    fn volume(bs: &BootServices, handle: Handle) -> Result<Self> {
        let s = protocol::<fs::Protocol>(bs, handle, fs::PROTOCOL_GUID)?;
        let mut f = null_mut();
        unsafe {
            ok(((*s).open_volume)(s, &mut f))?;
        }
        Ok(Self(f))
    }
    fn open(&self, path: &str) -> Result<Self> {
        let mut name = [0u16; 64];
        for (c, v) in name.iter_mut().zip(path.encode_utf16()) {
            *c = v;
        }
        self.open_name(&mut name)
    }
    fn open_name(&self, name: &mut [u16]) -> Result<Self> {
        if name.last() != Some(&0) {
            return Err(Status::BAD_BUFFER_SIZE);
        }
        let mut f = null_mut();
        unsafe {
            ok(((*self.0).open)(
                self.0,
                &mut f,
                name.as_mut_ptr(),
                file::MODE_READ,
                0,
            ))?;
        }
        Ok(Self(f))
    }
    fn read_at(&self, offset: u64, buf: &mut [u8]) -> Result<()> {
        let mut size = buf.len();
        unsafe {
            ok(((*self.0).set_position)(self.0, offset))?;
            ok(((*self.0).read)(self.0, &mut size, buf.as_mut_ptr().cast()))?;
        }
        if size != buf.len() {
            return Err(Status::VOLUME_CORRUPTED);
        }
        Ok(())
    }
    fn check_pe(&self) -> Result<()> {
        let mut dos = [0; 64];
        self.read_at(0, &mut dos)?;
        if &dos[..2] != b"MZ" {
            return Err(Status::LOAD_ERROR);
        }
        let offset = u32::from_le_bytes(dos[60..].try_into().unwrap()) as u64;
        let mut pe = [0; 96];
        self.read_at(offset, &mut pe)?;
        let word = |n: usize| u16::from_le_bytes([pe[n], pe[n + 1]]);
        if &pe[..4] != b"PE\0\0" {
            return Err(Status::LOAD_ERROR);
        }
        if word(4) != 0xaa64 || word(24) != 0x20b || word(92) != 10 {
            return Err(Status::UNSUPPORTED);
        }
        let count = word(6) as usize;
        if !(1..=96).contains(&count) {
            return Err(Status::LOAD_ERROR);
        }
        let mut sections = [0; 96 * 40];
        self.read_at(offset + 24 + word(20) as u64, &mut sections[..count * 40])?;
        if sections.chunks_exact(40).any(|s| &s[..8] == b".uoad\0\0\0") {
            log!("reject duplicate undroid image");
            return Err(Status::ACCESS_DENIED);
        }
        Ok(())
    }
    fn check_wim(&self) -> Result<()> {
        let mut header = [0; 96];
        self.read_at(0, &mut header)?;
        if &header[..8] != b"MSWIM\0\0\0" {
            return Err(Status::VOLUME_CORRUPTED);
        }
        // WIM XML_DATA resource: low 56 bits are the stored length, then file offset.
        let size = u64::from_le_bytes(header[72..80].try_into().unwrap()) & 0x00ff_ffff_ffff_ffff;
        let offset = u64::from_le_bytes(header[80..88].try_into().unwrap());
        if size == 0
            || size > 4 * 1024 * 1024
            || size % 2 != 0
            || offset.checked_add(size).is_none()
        {
            return Err(Status::VOLUME_CORRUPTED);
        }
        // Standard ADK XML is UTF-16LE. Reject mixed-architecture media too.
        let mut buf = [0; 4096];
        let mut pos = 0;
        let mut found = false;
        while pos < size {
            let len = (size - pos).min(buf.len() as u64) as usize;
            self.read_at(offset + pos, &mut buf[..len])?;
            for i in 0..len / 2 {
                buf[i] = if buf[2 * i + 1] == 0 { buf[2 * i] } else { 0 };
            }
            for tag in buf[..len / 2].windows(15) {
                if tag.starts_with(b"<ARCH>") {
                    if tag != b"<ARCH>12</ARCH>" {
                        return Err(Status::UNSUPPORTED);
                    }
                    found = true;
                }
            }
            if pos + len as u64 == size {
                break;
            }
            pos += len as u64 - 28;
        }
        if found {
            Ok(())
        } else {
            Err(Status::UNSUPPORTED)
        }
    }
}

#[derive(Clone, Copy)]
pub struct Media {
    device: Handle,
    path: &'static str,
}

fn inspect(bs: &BootServices, device: Handle) -> Result<Option<Media>> {
    let root = File::volume(bs, device)?;
    let wim = match root.open(WIM) {
        Err(Status::NOT_FOUND) => return Ok(None),
        other => other?,
    };
    wim.check_wim()?;
    log!("boot.wim: ARM64 XML architecture=12");
    root.open(r"\EFI\Microsoft\Boot\BCD")
        .or_else(|_| root.open(r"\Boot\BCD"))?;
    log!("BCD found");
    let mut error = Status::NOT_FOUND;
    for path in LOADERS {
        match root.open(path).and_then(|f| f.check_pe()) {
            Ok(()) => {
                log!("found ARM64 EFI application {path} on {device:p}");
                return Ok(Some(Media { device, path }));
            }
            Err(s) => {
                log!("{path}: EFI_STATUS={:#018X}", s.as_usize());
                if s != Status::NOT_FOUND {
                    error = s;
                }
            }
        }
    }
    Err(error)
}

pub fn discover(st: &efi::SystemTable, parent: Handle) -> Result<Option<Media>> {
    let bs = unsafe { &*st.boot_services };
    let loaded = protocol::<loaded_image::Protocol>(bs, parent, loaded_image::PROTOCOL_GUID)?;
    let own = unsafe { (*loaded).device_handle };
    let acpi = (0..st.number_of_table_entries).any(|i| unsafe {
        (*st.configuration_table.add(i)).vendor_guid == efi::ACPI_20_TABLE_GUID
    });
    log!("v0.5 Windows PE Boot Support; ACPI2={acpi}; own device={own:p}");
    let mut handles = null_mut();
    let mut count = 0;
    unsafe {
        ok((bs.locate_handle_buffer)(
            efi::BY_PROTOCOL,
            &mut fs::PROTOCOL_GUID.clone(),
            null_mut(),
            &mut count,
            &mut handles,
        ))?;
    }
    log!("Simple File System: {count} handle(s)");
    // A missing disk is normal in the standard profile. In the dedicated
    // profile, surface a missing/inaccessible FAT volume as an error.
    let expected = cfg!(feature = "ramfb") && crate::memory::fw_file(b"opt/uoad/winpe\0").is_some();
    let mut result = if expected {
        Err(Status::NO_MEDIA)
    } else {
        Ok(None)
    };
    for i in 0..count {
        let device = unsafe { *handles.add(i) };
        if device == own {
            log!("skip undroid device {device:p}");
            continue;
        }
        log!("probe filesystem {device:p}");
        match inspect(bs, device) {
            Ok(Some(media)) => {
                result = Ok(Some(media));
                break;
            }
            Ok(None) => {
                log!("no {WIM}");
                if expected && result.is_err_and(|s| s == Status::NO_MEDIA) {
                    result = Err(Status::NOT_FOUND);
                }
            }
            Err(s) => {
                log!("media rejected: EFI_STATUS={:#018X}", s.as_usize());
                result = Err(s);
            }
        }
    }
    unsafe {
        (bs.free_pool)(handles.cast());
    }
    if let Err(s) = result {
        log!("WinPE discovery failed: EFI_STATUS={:#018X}", s.as_usize());
    }
    result
}

// Portrait ramfb bypasses GOP. Return the display to the firmware's linear
// framebuffer before handing off so Boot Manager can draw in its own mode.
fn restore_gop(bs: &BootServices) -> Result<()> {
    let mut raw = null_mut();
    unsafe {
        ok((bs.locate_protocol)(
            &mut gop::PROTOCOL_GUID.clone(),
            null_mut(),
            &mut raw,
        ))?;
        let gpu = raw.cast::<gop::Protocol>();
        let mut index = (*(*gpu).mode).mode;
        for i in 0..(*(*gpu).mode).max_mode {
            let mut size = 0;
            let mut info = null_mut();
            if ((*gpu).query_mode)(gpu, i, &mut size, &mut info).is_error() || info.is_null() {
                continue;
            }
            let mode = *info;
            (bs.free_pool)(info.cast());
            if mode.horizontal_resolution == 1024
                && mode.vertical_resolution == 768
                && mode.pixel_format != gop::PIXEL_BLT_ONLY
            {
                index = i;
                break;
            }
        }
        ok(((*gpu).set_mode)(gpu, index))?;
        let mode = &*(*gpu).mode;
        let info = &*mode.info;
        log!(
            "GOP {}x{} stride={} format={} base={:#x}",
            info.horizontal_resolution,
            info.vertical_resolution,
            info.pixels_per_scan_line,
            info.pixel_format,
            mode.frame_buffer_base
        );
        if mode.frame_buffer_base == 0 || info.pixel_format == gop::PIXEL_BLT_ONLY {
            return Err(Status::UNSUPPORTED);
        }
    }
    Ok(())
}

impl Media {
    fn start(self, bs: &BootServices, parent: Handle) -> Result<()> {
        let current = inspect(bs, self.device)?.ok_or(Status::NOT_FOUND)?;
        if current.path != self.path {
            return Err(Status::MEDIA_CHANGED);
        }
        let mut name = [0; 64];
        for (v, c) in name.iter_mut().zip(self.path.encode_utf16()) {
            *v = c;
        }
        chainload(bs, parent, self.device, &name[..self.path.len()])
    }
    pub fn launch(self, bs: &BootServices, parent: Handle) -> Status {
        let status = self.start(bs, parent).err().unwrap_or(Status::SUCCESS);
        log!("back to undroid: EFI_STATUS={:#018X}", status.as_usize());
        status
    }
}

fn chainload(bs: &BootServices, parent: Handle, device: Handle, name: &[u16]) -> Result<()> {
    if name.len() > 255 {
        return Err(Status::BAD_BUFFER_SIZE);
    }
    let base = protocol::<dp::Protocol>(bs, device, dp::PROTOCOL_GUID)?;
    let mut raw = null_mut();
    // MEDIA_FILEPATH_DP including its terminating CHAR16 NUL.
    let mut node = [0u16; 258];
    node[0] = u16::from_le_bytes([dp::TYPE_MEDIA, dp::Media::SUBTYPE_FILE_PATH]);
    node[1] = (6 + 2 * name.len()) as u16;
    node[2..2 + name.len()].copy_from_slice(name);
    unsafe {
        ok((bs.locate_protocol)(
            &mut utils::PROTOCOL_GUID.clone(),
            null_mut(),
            &mut raw,
        ))?;
        let utils = &*raw.cast::<utils::Protocol>();
        let path = (utils.append_device_node)(base, node.as_ptr().cast());
        if path.is_null() {
            return Err(Status::OUT_OF_RESOURCES);
        }
        let mut child = null_mut();
        log!(
            "LoadImage DevicePath={} bytes",
            (utils.get_device_path_size)(path)
        );
        let status = (bs.load_image)(false.into(), parent, path, null_mut(), 0, &mut child);
        (bs.free_pool)(path.cast());
        log!("LoadImage EFI_STATUS={:#018X}", status.as_usize());
        if status.is_error() {
            if !child.is_null() {
                (bs.unload_image)(child);
            }
            return Err(status);
        }
        let ready = protocol::<loaded_image::Protocol>(bs, child, loaded_image::PROTOCOL_GUID)
            .and_then(|image| {
                if (*image).device_handle != device || (*image).file_path.is_null() {
                    return Err(Status::NO_MEDIA);
                }
                if cfg!(feature = "ramfb") {
                    restore_gop(bs)
                } else {
                    Ok(())
                }
            });
        if let Err(status) = ready {
            (bs.unload_image)(child);
            return Err(status);
        }
        log!("StartImage device={device:p}, Boot Services active");
        let status = (bs.start_image)(child, null_mut(), null_mut());
        log!("StartImage returned EFI_STATUS={:#018X}", status.as_usize());
        ok(status)
    }
}
