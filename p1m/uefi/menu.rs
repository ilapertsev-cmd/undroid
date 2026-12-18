use core::ptr::null_mut;
use r_efi::{
    efi,
    protocols::{graphics_output as gop, simple_text_input::InputKey},
};
#[path = "../../src/storage.rs"]
mod storage;
use storage::gpt_present;

const SIZE: usize = 720 * 1280 * 4;
const SCREENS: &[u8] = include_bytes!("../../build/p1m-uefi/screens.bin");

pub struct Display {
    protocol: *mut gop::Protocol,
    pixels: *mut u8,
}

impl Display {
    pub fn open(bs: &efi::BootServices) -> Option<Self> {
        let mut p = null_mut();
        let mut pixels = null_mut();
        unsafe {
            if (bs.locate_protocol)(&mut gop::PROTOCOL_GUID.clone(), null_mut(), &mut p).is_error()
            {
                return None;
            }
            let protocol = p.cast::<gop::Protocol>();
            let info = &*(*(*protocol).mode).info;
            if info.horizontal_resolution != 720
                || info.vertical_resolution != 1280
                || info.pixels_per_scan_line < 720
                || (bs.allocate_pool)(efi::LOADER_DATA, SIZE, &mut pixels).is_error()
            {
                return None;
            }
            Some(Self {
                protocol,
                pixels: pixels.cast(),
            })
        }
    }

    pub fn draw(&mut self, frame: usize) -> bool {
        let mut data = SCREENS;
        for i in 0..=frame {
            let Some((header, rest)) = data.split_at_checked(4) else {
                return false;
            };
            let len = u32::from_le_bytes(header.try_into().unwrap()) as usize;
            let Some((compressed, remaining)) = rest.split_at_checked(len) else {
                return false;
            };
            data = remaining;
            if i != frame {
                continue;
            }
            let dst = unsafe { core::slice::from_raw_parts_mut(self.pixels, SIZE) };
            if miniz_oxide::inflate::decompress_slice_iter_to_slice(
                dst,
                core::iter::once(compressed),
                true,
                false,
            ) != Ok(SIZE)
            {
                return false;
            }
            return unsafe {
                !((*self.protocol).blt)(
                    self.protocol,
                    self.pixels.cast(),
                    gop::BLT_BUFFER_TO_VIDEO,
                    0,
                    0,
                    0,
                    0,
                    720,
                    1280,
                    0,
                )
                .is_error()
            };
        }
        false
    }

    pub fn close(self, bs: &efi::BootServices) {
        unsafe {
            (bs.free_pool)(self.pixels.cast());
        }
    }
}

pub fn select(st: &efi::SystemTable, display: &mut Display, log: impl Fn(&str)) {
    let bs = unsafe { &*st.boot_services };
    let input = unsafe { &*st.con_in };
    let mut focus = 0;
    let mut frame = 0;
    let mut drawn = usize::MAX;
    let mut idle = 0;
    loop {
        if drawn != frame {
            if !display.draw(frame) {
                log("UOAD: BLT failed\r\n");
                return;
            }
            log(match frame {
                4 => "UOAD: GPT signature found\r\n",
                5 => "UOAD: GPT unavailable\r\n",
                6 => "UOAD: device info\r\n",
                7 | 8 => "UOAD: confirm reset\r\n",
                _ => "UOAD: menu ready\r\n",
            });
            drawn = frame;
        }
        let mut key = InputKey {
            scan_code: 0,
            unicode_char: 0,
        };
        if unsafe { (input.read_key_stroke)(st.con_in, &mut key) } != efi::Status::SUCCESS {
            unsafe {
                (bs.stall)(20_000);
            }
            idle += 1;
            if idle == 500 && frame < 4 {
                break;
            }
            continue;
        }
        idle = 0;
        let c = key.unicode_char;
        let enter = matches!(c, 13 | 32);
        let direction = match (key.scan_code, c) {
            (1, _) | (_, 107) => 3,
            (2, _) | (_, 106) => 1,
            _ => 0,
        };
        if key.scan_code == 23 || matches!(c, 8 | 27) {
            frame = focus;
            continue;
        }
        if frame >= 7 {
            if direction != 0 {
                frame = 15 - frame;
            } else if c == 51 || (frame == 8 && enter) {
                unsafe {
                    ((*st.runtime_services).reset_system)(
                        efi::RESET_COLD,
                        efi::Status::SUCCESS,
                        0,
                        null_mut(),
                    );
                }
            } else if enter || c == 52 {
                frame = focus;
            }
        } else if frame >= 4 {
            if enter || c == 52 || direction != 0 {
                frame = focus;
            }
        } else if direction != 0 {
            focus = (focus + direction) % 4;
            frame = focus;
        } else if enter || (49..=52).contains(&c) {
            if !enter {
                focus = (c - 49) as usize;
            }
            frame = match focus {
                0 => break,
                1 => {
                    if gpt_present(bs) {
                        4
                    } else {
                        5
                    }
                }
                2 => 6,
                _ => 7,
            };
        }
    }
    display.draw(9);
}
