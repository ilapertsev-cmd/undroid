#![no_std]
#![no_main]

mod display;
mod tablet;
use core::ptr::null_mut;
use display::{SIZE, W, stamp};
use r_efi::{efi, protocols::simple_text_input::InputKey};

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Page {
    Home,
    Boot,
    Settings,
    Info,
    Reset,
    Done,
}
use Page::*;

struct Ui {
    page: Page,
    focus: usize,
    last: usize,
    animate: bool,
    clock: bool,
    progress: usize,
}

impl Ui {
    // See ui.py for the ordering of frames and sprites.
    fn frame(&self) -> usize {
        (match self.page {
            Home => 0,
            Boot => 4,
            Settings => 5,
            Info => 8,
            Reset => 9,
            Done => 11,
        }) + self.focus
    }
    fn rows(&self) -> &[usize] {
        match self.page {
            Home => &[350, 444, 538, 632],
            Settings => &[306, 400, 632],
            Reset => &[632, 538],
            _ => &[632],
        }
    }
    fn back(&mut self) {
        self.page = Home;
        self.focus = self.last;
    }
    fn enter(&mut self, rt: &efi::RuntimeServices) {
        match (self.page, self.focus) {
            (Home, i) => {
                self.last = i;
                self.page = [Boot, Settings, Info, Reset][i];
                self.focus = 0;
                self.progress = 0;
            }
            (Settings, 0) => self.animate = !self.animate,
            (Settings, 1) => self.clock = !self.clock,
            (Reset, 1) => unsafe {
                (rt.reset_system)(efi::RESET_COLD, efi::Status::SUCCESS, 0, null_mut())
            },
            _ => self.back(),
        }
    }
    fn draw(&self, out: &mut [u8], assets: &[u8], time: [usize; 5]) {
        let start = SIZE * self.frame();
        out.copy_from_slice(&assets[start..start + SIZE]);
        let sprites = &assets[12 * SIZE..];
        const SWITCH: usize = 52 * 32 * 4;
        if self.page == Settings {
            for (y, enabled) in [(330, self.animate), (424, self.clock)] {
                let i = enabled as usize * SWITCH;
                stamp(out, 375, y, 52, &sprites[i..i + SWITCH]);
            }
        }
        if self.clock {
            const DIGIT: usize = 12 * 28 * 4;
            for (n, digit) in time.into_iter().enumerate() {
                let i = 2 * SWITCH + digit * DIGIT;
                stamp(out, 32 + n * 12, 15, 12, &sprites[i..i + DIGIT]);
            }
        }
        if self.page == Boot {
            for y in 411..419 {
                let start = (y * W + 54) * 4;
                for p in out[start..start + self.progress * 4].chunks_exact_mut(4) {
                    p.copy_from_slice(&[214, 232, 77, 0]);
                }
            }
        }
    }
}

fn clock(rt: &efi::RuntimeServices) -> [usize; 5] {
    let mut t = efi::Time::default();
    unsafe {
        (rt.get_time)(&mut t, null_mut());
    }
    let (h, m) = (t.hour as usize, t.minute as usize);
    [h / 10, h % 10, 10, m / 10, m % 10]
}

fn run(st: &efi::SystemTable) -> Result<(), efi::Status> {
    let (bs, rt, input) = unsafe { (&*st.boot_services, &*st.runtime_services, &*st.con_in) };
    unsafe {
        (bs.set_watchdog_timer)(0, 0, 0, null_mut());
    }
    let assets = display::buffer(bs, 12 * SIZE + 2 * 52 * 32 * 4 + 11 * 12 * 28 * 4)?;
    let packed = include_bytes!("../build/ui.bin");
    let n = miniz_oxide::inflate::decompress_slice_iter_to_slice(
        assets,
        core::iter::once(&packed[..]),
        true,
        false,
    );
    if n != Ok(assets.len()) {
        return Err(efi::Status::LOAD_ERROR);
    }
    let fb = display::buffer(bs, SIZE)?;
    let next = display::buffer(bs, SIZE)?;
    display::portrait(fb)?;
    tablet::start(bs);
    let mut ui = Ui {
        page: Home,
        focus: 0,
        last: 0,
        animate: true,
        clock: true,
        progress: 0,
    };
    let mut time = clock(rt);
    ui.draw(fb, assets, time);
    let mut tick = 0;
    loop {
        let old = ui.page;
        let mut dirty = false;
        let mut key = InputKey {
            scan_code: 0,
            unicode_char: 0,
        };
        if unsafe { (input.read_key_stroke)(st.con_in, &mut key) } == efi::Status::SUCCESS {
            let count = ui.rows().len();
            match (key.scan_code, key.unicode_char) {
                (1, _) => ui.focus = (ui.focus + count - 1) % count,
                (2, _) | (_, 9) => ui.focus = (ui.focus + 1) % count,
                (23, _) | (_, 27 | 8) => ui.back(),
                (_, 13 | 32) => ui.enter(rt),
                _ => {}
            }
            dirty = true;
        } else if let Some((x, y)) = tablet::click() {
            if (28..452).contains(&x) {
                if let Some(i) = ui
                    .rows()
                    .iter()
                    .position(|&top| (top..top + 80).contains(&y))
                {
                    ui.focus = i;
                    ui.enter(rt);
                    dirty = true;
                }
            }
        }
        if ui.page == Boot {
            ui.progress += 6;
            if ui.progress > 372 {
                ui.page = Done;
            }
            dirty = true;
        }
        tick += 1;
        if tick == 50 {
            let now = clock(rt);
            dirty |= now != time;
            time = now;
            tick = 0;
        }
        if dirty {
            ui.draw(next, assets, time);
            if old != ui.page && ui.animate {
                // Slide the content, keeping the status and keyboard bars still.
                for delta in [140, 96, 60, 32, 14, 4] {
                    let start = 60 * W * 4;
                    let end = 745 * W * 4;
                    let shift = delta * 4;
                    for (dst, src) in fb[start..end]
                        .chunks_exact_mut(W * 4)
                        .zip(next[start..end].chunks_exact(W * 4))
                    {
                        if ui.page == Home {
                            dst[..W * 4 - shift].copy_from_slice(&src[shift..]);
                        } else {
                            dst[shift..].copy_from_slice(&src[..W * 4 - shift]);
                        }
                    }
                    unsafe {
                        (bs.stall)(16000);
                    }
                }
            }
            fb.copy_from_slice(next);
        }
        unsafe {
            (bs.stall)(16000);
        }
    }
}

#[unsafe(no_mangle)]
pub extern "efiapi" fn efi_main(_: efi::Handle, table: *mut efi::SystemTable) -> efi::Status {
    run(unsafe { &*table }).unwrap_err()
}
