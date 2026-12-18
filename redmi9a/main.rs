#![no_std]
#![no_main]

use core::ptr::null_mut;
#[cfg(not(feature = "redmi-ramfb"))]
use r_efi::protocols::graphics_output as gop;
use r_efi::{
    efi,
    protocols::{absolute_pointer as touch, simple_text_input::InputKey},
};
#[path = "../src/display.rs"]
#[allow(dead_code)]
mod memory;
#[path = "../src/storage.rs"]
mod storage;
#[cfg(feature = "redmi-ramfb")]
#[path = "../src/tablet.rs"]
mod tablet;
mod display {
    pub const W: usize = 720;
    pub const H: usize = if cfg!(feature = "santoni") {
        1280
    } else {
        1600
    };
}
use display::{H, W};
const SIZE: usize = W * H * 4;
type Sprite = (usize, usize, usize);
#[cfg(feature = "santoni")]
macro_rules! assets {
    () => {
        "../build/redmi4x/"
    };
}
#[cfg(not(feature = "santoni"))]
macro_rules! assets {
    () => {
        "../build/redmi9a/"
    };
}
include!(concat!(assets!(), "atlas.rs"));
const DEVICES: [[Sprite; 2]; 3] = [[EFI0, EFI1], [MICROSD0, MICROSD1], [USB0, USB1]];

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}

struct Screen {
    frame: &'static mut [u8],
    atlas: &'static mut [u8],
    #[cfg(feature = "redmi-ramfb")]
    fb: &'static mut [u8],
    #[cfg(not(feature = "redmi-ramfb"))]
    gpu: *mut gop::Protocol,
}

impl Screen {
    fn new(bs: &efi::BootServices) -> Result<Self, efi::Status> {
        let atlas = memory::buffer(bs, BYTES)?;
        let compressed = include_bytes!(concat!(assets!(), "atlas.z"));
        let size = miniz_oxide::inflate::decompress_slice_iter_to_slice(
            atlas,
            core::iter::once(&compressed[..]),
            true,
            false,
        );
        if size != Ok(BYTES) {
            return Err(efi::Status::LOAD_ERROR);
        }
        let frame = memory::buffer(bs, SIZE)?;
        #[cfg(feature = "redmi-ramfb")]
        {
            let fb = memory::buffer(bs, SIZE)?;
            memory::set_mode::<W, H>(fb)?;
            tablet::start(bs);
            Ok(Self { frame, atlas, fb })
        }
        #[cfg(not(feature = "redmi-ramfb"))]
        unsafe {
            let mut raw = null_mut();
            let result =
                (bs.locate_protocol)(&mut gop::PROTOCOL_GUID.clone(), null_mut(), &mut raw);
            if result.is_error() {
                return Err(result);
            }
            let gpu = raw.cast::<gop::Protocol>();
            let info = &*(*(*gpu).mode).info;
            if info.horizontal_resolution != W as u32 || info.vertical_resolution != H as u32 {
                return Err(efi::Status::UNSUPPORTED);
            }
            Ok(Self { frame, atlas, gpu })
        }
    }
    fn show(&mut self) {
        #[cfg(feature = "redmi-ramfb")]
        self.fb.copy_from_slice(self.frame);
        #[cfg(not(feature = "redmi-ramfb"))]
        unsafe {
            ((*self.gpu).blt)(
                self.gpu,
                self.frame.as_mut_ptr().cast(),
                gop::BLT_BUFFER_TO_VIDEO,
                0,
                0,
                0,
                0,
                W,
                H,
                0,
            );
        }
    }
    fn put(&mut self, (offset, w, h): Sprite, x: usize, y: usize) {
        let y = y * H / 1600;
        for j in 0..h {
            let from = offset + j * w * 4;
            let to = ((j + y) * W + x) * 4;
            self.frame[to..to + w * 4].copy_from_slice(&self.atlas[from..from + w * 4]);
        }
    }
    fn draw(&mut self, ui: &Ui, time: [usize; 5]) {
        self.frame
            .copy_from_slice(&self.atlas[BASE.0..BASE.0 + SIZE]);
        if !cfg!(feature = "redmi-ramfb") {
            self.put(KEYS, 0, 1500);
        }
        if ui.clock {
            for (i, n) in time.iter().enumerate() {
                self.put(DIGITS[*n], 486 + i * 18, 27);
            }
        }
        for i in 0..3 {
            self.put(
                DEVICES[(ui.device + i) % 3][(i == 0) as usize],
                29 + 226 * i,
                395,
            );
            self.put(TABS[i][(ui.tab == i) as usize], 22 + 227 * i, 584);
        }
        let delay = 6 + ui.delay;
        let values = [
            [ui.device, 3, 4 + ui.auto as usize, delay],
            [4 + ui.clock as usize, 4 + ui.help as usize, delay, 9],
            [10, 11, 12, 13],
        ];
        for i in 0..4 {
            let a = (!ui.confirm && ui.focus == i) as usize;
            self.put(ROWS[4 * ui.tab + i][a], 24, 800 + 88 * i);
            self.put(VALS[values[ui.tab][i]][a], 397, 800 + 88 * i);
        }
        let hint = if ui.confirm {
            12
        } else if let Some(h) = ui.notice {
            h
        } else if !ui.help {
            8
        } else {
            [[0, 1, 2, 3], [4, 5, 3, 6], [7, 7, 7, 17]][ui.tab][ui.focus.min(3)]
        };
        self.put(HELPS[hint], 39, 1231);
        for i in 0..2 {
            let action = if ui.confirm { 1 + i } else { i * 3 };
            self.put(
                ACTIONS[action][(ui.focus == 4 + i) as usize],
                22 + 345 * i,
                1381,
            );
        }
        self.show();
    }
}

#[derive(Default)]
struct Ui {
    tab: usize,
    focus: usize,
    device: usize,
    delay: usize,
    auto: bool,
    clock: bool,
    help: bool,
    confirm: bool,
    notice: Option<usize>,
    countdown: usize,
}
enum Action {
    None,
    Boot,
    Reset,
    CheckDisk,
}
impl Ui {
    fn initial() -> Self {
        Self {
            clock: true,
            help: true,
            ..Self::default()
        }
    }
    fn activate(&mut self) -> Action {
        if self.confirm {
            if self.focus == 4 {
                return Action::Reset;
            }
            self.confirm = false;
            self.focus = 0;
        } else if self.focus == 4 {
            return Action::Boot;
        } else if self.focus == 5 {
            self.confirm = true;
        } else {
            match (self.tab, self.focus) {
                (0, 0) => self.device = (self.device + 1) % 3,
                (0, 2) => {
                    self.auto = !self.auto;
                    if self.auto {
                        self.countdown = 250 * (1 + self.delay);
                    }
                }
                (0, 3) | (1, 2) => self.delay = (self.delay + 1) % 3,
                (1, 0) => self.clock = !self.clock,
                (1, 1) => self.help = !self.help,
                (2, 3) => return Action::CheckDisk,
                (1, 3) => {
                    *self = Self::initial();
                    self.notice = Some(13);
                }
                _ => {}
            }
        }
        Action::None
    }
    fn back(&mut self) {
        self.tab = 0;
        self.confirm = false;
        self.focus = 0;
    }
    fn key(&mut self, k: InputKey) -> Action {
        let len = if self.confirm { 2 } else { 6 };
        match (k.scan_code, k.unicode_char) {
            (1, _) | (_, 107) | (2, _) | (_, 106) | (_, 9) => {
                let d = if k.scan_code == 1 || k.unicode_char == 107 {
                    len - 1
                } else {
                    1
                };
                self.focus = (self.focus + d) % len + 6 - len;
            }
            (3, _) | (4, _) | (_, 116) if !self.confirm => {
                self.tab = (self.tab + if k.scan_code == 4 { 2 } else { 1 }) % 3;
                self.focus = 0;
            }
            (_, 13 | 32) => return self.activate(),
            (23, _) | (_, 8 | 27) => self.back(),
            _ => {}
        }
        Action::None
    }
    fn tap(&mut self, x: usize, y: usize) -> Action {
        let y = y * 1600 / H;
        if (1381..1492).contains(&y) && ((22..353).contains(&x) || (367..698).contains(&x)) {
            self.focus = if x < 360 { 4 } else { 5 };
            return self.activate();
        }
        if self.confirm {
            return Action::None;
        }
        if (395..543).contains(&y) && (29..691).contains(&x) && (x - 29) % 226 < 209 {
            self.device = (self.device + (x - 29) / 226) % 3;
            self.tab = 0;
            self.focus = 0;
        } else if (584..701).contains(&y) && (22..698).contains(&x) {
            self.tab = (x - 22) / 227;
            self.focus = 0;
        } else if (800..1152).contains(&y) && (24..696).contains(&x) {
            self.focus = (y - 800) / 88;
            return self.activate();
        }
        Action::None
    }
}

fn clock(rt: &efi::RuntimeServices) -> [usize; 5] {
    let mut t = efi::Time::default();
    if unsafe { (rt.get_time)(&mut t, null_mut()) }.is_error() || t.hour >= 24 || t.minute >= 60 {
        return [11, 11, 10, 11, 11];
    }
    let (h, m) = (t.hour as usize, t.minute as usize);
    [h / 10, h % 10, 10, m / 10, m % 10]
}
fn launch(bs: &efi::BootServices, parent: efi::Handle) -> efi::Status {
    let bytes = include_bytes!(concat!(assets!(), "next.efi"));
    let mut handle = null_mut();
    unsafe {
        let result = (bs.load_image)(
            false.into(),
            parent,
            null_mut(),
            bytes.as_ptr().cast_mut().cast(),
            bytes.len(),
            &mut handle,
        );
        if result.is_error() {
            return result;
        }
        (bs.start_image)(handle, null_mut(), null_mut())
    }
}
struct Pointer {
    protocol: *mut touch::Protocol,
    held: bool,
}
impl Pointer {
    fn poll(&mut self) -> Option<(usize, usize)> {
        #[cfg(feature = "redmi-ramfb")]
        if let Some(p) = tablet::click() {
            return Some(p);
        }
        let p = self.protocol;
        if p.is_null() {
            return None;
        }
        let mut s = touch::State::default();
        if unsafe { ((*p).get_state)(p, &mut s) } != efi::Status::SUCCESS {
            return None;
        }
        let pressed = s.active_buttons & 1 != 0;
        let old = core::mem::replace(&mut self.held, pressed);
        if !pressed || old {
            return None;
        }
        let m = unsafe { &*(*p).mode };
        let scale = |v: u64, min: u64, max: u64, n: usize| {
            (v.saturating_sub(min) as u128 * (n - 1) as u128
                / max.saturating_sub(min).max(1) as u128) as usize
        };
        Some((
            scale(s.current_x, m.absolute_min_x, m.absolute_max_x, W),
            scale(s.current_y, m.absolute_min_y, m.absolute_max_y, H),
        ))
    }
}

fn run(parent: efi::Handle, st: &efi::SystemTable) -> Result<(), efi::Status> {
    let (bs, rt, input) = unsafe { (&*st.boot_services, &*st.runtime_services, &*st.con_in) };
    let mut raw = null_mut();
    unsafe {
        (bs.set_watchdog_timer)(0, 0, 0, null_mut());
        (bs.locate_protocol)(&mut touch::PROTOCOL_GUID.clone(), null_mut(), &mut raw);
    }
    let mut pointer = Pointer {
        protocol: raw.cast(),
        held: false,
    };
    let mut screen = Screen::new(bs)?;
    let mut ui = Ui::initial();
    let mut time = clock(rt);
    let mut ticks = 0;
    screen.draw(&ui, time);
    loop {
        let mut key = InputKey {
            scan_code: 0,
            unicode_char: 0,
        };
        let mut dirty = true;
        let mut action =
            if unsafe { (input.read_key_stroke)(st.con_in, &mut key) } == efi::Status::SUCCESS {
                ui.countdown = 0;
                ui.notice = None;
                ui.key(key)
            } else if let Some((x, y)) = pointer.poll() {
                ui.countdown = 0;
                ui.notice = None;
                ui.tap(x, y)
            } else {
                dirty = false;
                Action::None
            };
        if ui.countdown > 0 {
            ui.countdown -= 1;
            if ui.countdown == 0 {
                action = Action::Boot;
                dirty = true;
            }
        } else if ui.auto {
            ui.auto = false;
            dirty = true;
        }
        match action {
            Action::CheckDisk => {
                ui.notice = Some(if storage::gpt_present(bs) { 15 } else { 16 });
            }
            Action::Boot => {
                ui.auto = false;
                if ui.device != 0 {
                    ui.notice = Some(9);
                } else {
                    ui.notice = Some(14);
                    screen.draw(&ui, time);
                    ui.notice = Some(if launch(bs, parent).is_error() {
                        11
                    } else {
                        10
                    });
                }
            }
            Action::Reset => unsafe {
                (rt.reset_system)(efi::RESET_COLD, efi::Status::SUCCESS, 0, null_mut());
            },
            Action::None => {}
        }
        ticks += 1;
        if ticks == 50 {
            let updated = clock(rt);
            dirty |= updated != time;
            time = updated;
            ticks = 0;
        }
        if dirty {
            screen.draw(&ui, time);
        }
        unsafe {
            (bs.stall)(20_000);
        }
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "efiapi" fn efi_main(
    parent: efi::Handle,
    table: *mut efi::SystemTable,
) -> efi::Status {
    run(parent, unsafe { &*table }).unwrap_err()
}
