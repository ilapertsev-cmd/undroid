#![no_std]
#![no_main]

use core::ptr::null_mut;
#[cfg(not(feature = "ramfb"))]
use r_efi::protocols::graphics_output as gop;
use r_efi::{
    efi,
    protocols::{absolute_pointer as touch, simple_text_input::InputKey},
};
#[allow(dead_code)]
#[path = "display.rs"]
mod memory;
mod storage;
#[cfg(feature = "ramfb")]
mod tablet;
mod winpe;
const W: usize = 1080;
const H: usize = 2280;
#[cfg(not(feature = "ramfb"))]
mod panel;
mod settings;
const SIZE: usize = W * H * 4;
type Sprite = (usize, usize, usize);
include!("../build/daisy/atlas.rs");
const DEVICES: [[Sprite; 2]; 4] = [
    [EFI0, EFI1],
    [MICROSD0, MICROSD1],
    [USB0, USB1],
    [WINPE0, WINPE1],
];

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}

struct Screen {
    theme: usize,
    frame: &'static mut [u8],
    atlas: &'static mut [u8],
    #[cfg(feature = "ramfb")]
    fb: &'static mut [u8],
    #[cfg(not(feature = "ramfb"))]
    gpu: *mut gop::Protocol,
}

impl Screen {
    fn new(bs: &efi::BootServices) -> Result<Self, efi::Status> {
        let atlas = memory::buffer(bs, BYTES)?;
        let compressed = include_bytes!("../build/daisy/atlas.z");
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
        #[cfg(feature = "ramfb")]
        {
            let fb = memory::daisy_frame(bs, SIZE)?;

            memory::set_mode::<W, H>(fb)?;
            tablet::start(bs);
            Ok(Self {
                frame,
                atlas,
                fb,

                theme: 0,
            })
        }
        #[cfg(not(feature = "ramfb"))]
        unsafe {
            let mut raw = null_mut();
            let result =
                (bs.locate_protocol)(&mut gop::PROTOCOL_GUID.clone(), null_mut(), &mut raw);
            if result.is_error() {
                return Err(result);
            }
            let gpu = raw.cast::<gop::Protocol>();
            if gpu.is_null() || (*gpu).mode.is_null() || (*(*gpu).mode).info.is_null() {
                return Err(efi::Status::NOT_READY);
            }

            {
                let current = *(*(*gpu).mode).info;
                if current.horizontal_resolution != W as u32
                    || current.vertical_resolution != H as u32
                {
                    for index in 0..(*(*gpu).mode).max_mode {
                        let mut size = 0;
                        let mut raw_info = null_mut();
                        if ((*gpu).query_mode)(gpu, index, &mut size, &mut raw_info).is_error()
                            || raw_info.is_null()
                        {
                            continue;
                        }
                        let mode = *raw_info;
                        (bs.free_pool)(raw_info.cast());
                        if mode.horizontal_resolution == W as u32
                            && mode.vertical_resolution == H as u32
                        {
                            let status = ((*gpu).set_mode)(gpu, index);
                            if status.is_error() {
                                return Err(status);
                            }
                            break;
                        }
                    }
                }
            }
            let info = &*(*(*gpu).mode).info;
            if info.horizontal_resolution != W as u32 || info.vertical_resolution != H as u32 {
                return Err(efi::Status::UNSUPPORTED);
            }
            Ok(Self {
                frame,
                atlas,
                gpu,

                theme: 0,
            })
        }
    }
    fn show(&mut self) {
        #[cfg(feature = "ramfb")]
        self.fb.copy_from_slice(self.frame);
        #[cfg(not(feature = "ramfb"))]
        unsafe {
            let status = ((*self.gpu).blt)(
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
            if status.is_error() {
                panel::present(self.gpu, self.frame);
            }
        }
    }
    fn put(&mut self, (offset, w, h): Sprite, x: usize, y: usize) {
        let x = x * W / 720;
        let y = y * H / 1600;
        for j in 0..h {
            let from = offset + j * w * 4;
            let to = ((j + y) * W + x) * 4;
            self.frame[to..to + w * 4].copy_from_slice(&self.atlas[from..from + w * 4]);
        }
    }
    fn intro(&mut self, bs: &efi::BootServices) {
        let (_, w, h) = LOGOS[0];
        let background = self.atlas[..4].try_into().map(u32::from_ne_bytes).unwrap();
        for pixel in self.frame.chunks_exact_mut(4) {
            pixel.copy_from_slice(&background.to_ne_bytes());
        }
        for (start, _, _) in LOGOS {
            for row in 0..h {
                let dst = (((H - h) / 2 + row) * W + (W - w) / 2) * 4;
                let src = start + row * w * 4;
                self.frame[dst..dst + w * 4].copy_from_slice(&self.atlas[src..src + w * 4]);
            }
            self.show();
            unsafe {
                (bs.stall)(35000);
            }
        }
    }
    fn select_theme(&mut self, theme: usize) {
        if self.theme != theme {
            let data: &[u8] = match theme {
                1 => include_bytes!("../build/daisy/sage.z"),
                2 => include_bytes!("../build/daisy/sand.z"),
                _ => include_bytes!("../build/daisy/atlas.z"),
            };
            if miniz_oxide::inflate::decompress_slice_iter_to_slice(
                self.atlas,
                core::iter::once(data),
                true,
                false,
            ) != Ok(BYTES)
            {
                return;
            }
            self.theme = theme;
        }
    }
    fn draw(&mut self, ui: &Ui, time: [usize; 5]) {
        self.select_theme(ui.theme);
        self.frame
            .copy_from_slice(&self.atlas[BASE.0..BASE.0 + SIZE]);
        if !cfg!(feature = "ramfb") {
            self.put(KEYS, 0, 1500);
        }
        if ui.clock {
            for (i, n) in time.iter().enumerate() {
                self.put(DIGITS[*n], 600 + i * 18, 27);
            }
        }
        for i in 0..3 {
            self.put(DEVICES[ui.slot(i)][(i == 0) as usize], 29 + 226 * i, 395);
            self.put(TABS[i][(ui.tab == i) as usize], 22 + 227 * i, 584);
        }
        let delay = 6 + ui.delay;
        let values = [
            [
                if ui.slot(0) == 3 { 14 } else { ui.slot(0) },
                3,
                4 + ui.auto as usize,
                delay,
            ],
            [
                4 + ui.clock as usize,
                4 + ui.help as usize,
                15 + ui.theme,
                9,
            ],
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
        } else if ui.tab == 1 && ui.focus == 2 {
            26
        } else if !ui.help {
            8
        } else if ui.tab == 0 && ui.focus == 0 {
            [0, 28, 29, 18][ui.slot(0)]
        } else {
            [[0, 1, 2, 3], [4, 5, 3, 6], [7, 7, 7, 17]][ui.tab][ui.focus.min(3)]
        };
        self.put(HELPS[hint], 39, 1231);
        if let Some(code) = ui.status {
            self.put(STATUS, 39, 1288);
            for i in 0..16 {
                self.put(HEXS[(code >> (60 - 4 * i)) & 15], 219 + 16 * i, 1288);
            }
        }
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
    theme: usize,
    has_winpe: bool,
    status: Option<usize>,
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
    // The existing priority strip is a three-slot carousel.
    fn order(&self) -> &'static [usize] {
        if self.has_winpe {
            &[0, 3, 1, 2]
        } else {
            &[0, 1, 2]
        }
    }
    fn slot(&self, n: usize) -> usize {
        self.order()[(self.device + n) % self.order().len()]
    }
    fn error(&mut self, status: efi::Status) {
        self.status = Some(status.as_usize());
        self.notice = Some(match status {
            efi::Status::UNSUPPORTED => 21,
            efi::Status::NOT_FOUND => 22,
            efi::Status::NO_MEDIA | efi::Status::MEDIA_CHANGED => 25,
            efi::Status::LOAD_ERROR | efi::Status::VOLUME_CORRUPTED => 23,
            efi::Status::ACCESS_DENIED | efi::Status::SECURITY_VIOLATION => 24,
            _ => 20,
        });
    }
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
                (0, 0) => self.device = (self.device + 1) % self.order().len(),
                (0, 2) => {
                    self.auto = !self.auto;
                    if self.auto {
                        self.countdown = 250 * (1 + self.delay);
                    }
                }
                (1, 2) => self.theme = (self.theme + 1) % 3,
                (0, 3) => self.delay = (self.delay + 1) % 3,
                (1, 0) => self.clock = !self.clock,
                (1, 1) => self.help = !self.help,
                (2, 3) => return Action::CheckDisk,
                (1, 3) => {
                    *self = Self {
                        has_winpe: self.has_winpe,
                        ..Self::initial()
                    };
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
        let x = x * 720 / W;
        let y = y * 1600 / H;
        if (1381..1492).contains(&y) && ((22..353).contains(&x) || (367..698).contains(&x)) {
            self.focus = if x < 360 { 4 } else { 5 };
            return self.activate();
        }
        if self.confirm {
            return Action::None;
        }
        if (395..543).contains(&y) && (29..691).contains(&x) && (x - 29) % 226 < 209 {
            self.device = (self.device + (x - 29) / 226) % self.order().len();
            self.tab = 0;
            self.focus = 0;
        } else if (584..701).contains(&y) && (22..698).contains(&x) {
            self.tab = (x - 22) / 227;
            self.focus = 0;
        } else if (800..1152).contains(&y) && (24..696).contains(&x) {
            self.focus = (y - 800) / 88;
            if self.tab == 1 && self.focus == 2 && (427..529).contains(&x) {
                self.theme = (x - 427) / 34;
                return Action::None;
            }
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
    let bytes = include_bytes!("../build/daisy/next.efi");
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
        #[cfg(feature = "ramfb")]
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
    settings::load(rt, &mut ui);
    screen.select_theme(ui.theme);
    screen.intro(bs);
    let media = match winpe::discover(st, parent) {
        Ok(m) => {
            ui.has_winpe = m.is_some();
            if cfg!(feature = "ramfb")
                && ui.has_winpe
                && memory::fw_file(b"opt/undroid/auto-pe\0").is_some()
            {
                ui.device = 1;
                ui.delay = 0;
                ui.auto = true;
                ui.countdown = 250;
                ui.notice = Some(2);
            }
            m
        }
        Err(s) => {
            ui.error(s);
            None
        }
    };
    let mut time = clock(rt);
    let mut ticks = 0;
    screen.draw(&ui, time);
    loop {
        let before = settings::encode(&ui);
        let mut key = InputKey {
            scan_code: 0,
            unicode_char: 0,
        };
        let mut dirty = true;
        let mut action =
            if unsafe { (input.read_key_stroke)(st.con_in, &mut key) } == efi::Status::SUCCESS {
                ui.countdown = 0;
                ui.notice = None;
                ui.status = None;
                ui.key(key)
            } else if let Some((x, y)) = pointer.poll() {
                ui.countdown = 0;
                ui.notice = None;
                ui.status = None;
                ui.tap(x, y)
            } else {
                dirty = false;
                Action::None
            };
        if dirty && before != settings::encode(&ui) && !settings::save(rt, &ui) {
            ui.notice = Some(27);
        }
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
                let result = match ui.slot(0) {
                    0 => {
                        ui.notice = Some(14);
                        screen.draw(&ui, time);
                        Some(launch(bs, parent))
                    }
                    device @ (1 | 2) => {
                        ui.focus = 0;
                        let result = winpe::browser::browse(
                            st,
                            parent,
                            &mut screen,
                            &mut pointer,
                            device == 2,
                        );
                        #[cfg(feature = "ramfb")]
                        memory::set_mode::<W, H>(screen.fb)?;
                        match result {
                            Ok(false) => {
                                ui.notice = None;
                                screen.draw(&ui, time);
                                continue;
                            }
                            Ok(true) => Some(efi::Status::SUCCESS),
                            Err(s) => Some(s),
                        }
                    }
                    3 => {
                        ui.notice = Some(19);
                        screen.draw(&ui, time);
                        let status = media.map_or(efi::Status::NO_MEDIA, |m| m.launch(bs, parent));
                        #[cfg(feature = "ramfb")]
                        memory::set_mode::<W, H>(screen.fb)?;
                        Some(status)
                    }
                    _ => None,
                };
                match result {
                    Some(s) if s.is_error() => ui.error(s),
                    Some(_) => ui.notice = Some(10),
                    None => ui.notice = Some(9),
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
