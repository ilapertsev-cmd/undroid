//! Read-only EFI file picker. Keep only the visible page in memory.
use super::*;
use crate::{BROWSER, CHARS, H, InputKey, Pointer, Screen, W};

const ROWS: usize = 10;

#[derive(Clone, Copy)]
struct Entry {
    name: [u16; 256],
    len: usize,
    dir: bool,
}
const EMPTY: Entry = Entry {
    name: [0; 256],
    len: 0,
    dir: false,
};

fn page(dir: &File, skip: usize, rows: &mut [Entry; ROWS]) -> Result<usize> {
    let mut count = 0;
    loop {
        let mut info: file::Info<256> = unsafe { core::mem::zeroed() };
        let mut n = core::mem::size_of_val(&info);
        unsafe {
            ok(((*dir.0).read)(dir.0, &mut n, (&raw mut info).cast()))?;
        }
        if n == 0 {
            break;
        }
        let len = info
            .file_name
            .iter()
            .position(|&v| v == 0)
            .ok_or(Status::VOLUME_CORRUPTED)?;
        let name = &info.file_name[..len];
        if n < 80 + 2 * (len + 1) || name.contains(&92) || name.contains(&47) {
            return Err(Status::VOLUME_CORRUPTED);
        }
        if matches!(name, [] | [46] | [46, 46]) {
            continue;
        }
        if count >= skip {
            if count - skip == ROWS {
                return Ok(ROWS + 1);
            }
            rows[count - skip] = Entry {
                name: info.file_name,
                len,
                dir: info.attribute & file::DIRECTORY != 0,
            };
        }
        count += 1;
    }
    Ok(count.saturating_sub(skip))
}

fn label(screen: &mut Screen, x: usize, y: usize, name: impl Iterator<Item = u16>) {
    for (i, c) in name.take((720 - x) / 16).enumerate() {
        let glyph = match c {
            32..=126 => c - 32,
            1040..=1103 => 95 + c - 1040,
            1025 => 159,
            1105 => 160,
            _ => 31,
        };
        screen.put(CHARS[glyph as usize], x + i * 16, y);
    }
}

fn choose(st: &efi::SystemTable, pointer: &mut Pointer) -> usize {
    loop {
        let mut key = InputKey {
            scan_code: 0,
            unicode_char: 0,
        };
        unsafe {
            if ((*st.con_in).read_key_stroke)(st.con_in, &mut key) == Status::SUCCESS {
                match (key.scan_code, key.unicode_char) {
                    (1, _) => return 11,
                    (2, _) => return 12,
                    (3, _) => return 13,
                    (4, _) => return 14,
                    (23, _) | (_, 27 | 8) => return 10,
                    (_, 13) => return 15,
                    _ => {}
                }
            }
        }
        if let Some((x, y)) = pointer.poll() {
            let (x, y) = (x * 720 / W, y * 1600 / H);
            if (300..1300).contains(&y) {
                return (y - 300) / 100;
            }
            if (1415..1506).contains(&y) && (26..701).contains(&x) {
                return 10 + (x - 26) / 225;
            }
            if y < 200 {
                return 13;
            }
        }
        unsafe {
            ((*st.boot_services).stall)(20000);
        }
    }
}

pub fn browse(
    st: &efi::SystemTable,
    parent: Handle,
    screen: &mut Screen,
    pointer: &mut Pointer,
    external: bool,
) -> Result<bool> {
    let bs = unsafe { &*st.boot_services };
    let image = protocol::<loaded_image::Protocol>(bs, parent, loaded_image::PROTOCOL_GUID)?;
    let own = unsafe { (*image).device_handle };
    let mut raw = null_mut();
    let mut n = 0;
    unsafe {
        ok((bs.locate_handle_buffer)(
            efi::BY_PROTOCOL,
            &mut fs::PROTOCOL_GUID.clone(),
            null_mut(),
            &mut n,
            &mut raw,
        ))?;
    }
    let mut volumes = [null_mut(); 16];
    volumes[0] = own;
    let mut total = 1;
    for i in 0..n {
        let device = unsafe { *raw.add(i) };
        if device != own && total < volumes.len() {
            volumes[total] = device;
            total += 1;
        }
    }
    unsafe {
        (bs.free_pool)(raw.cast());
    }
    let mut volume = external as usize;
    if volume >= total {
        return Err(Status::NO_MEDIA);
    }
    let mut path = [0u16; 256];
    let (mut len, mut skip, mut focus) = (0, 0, 0);
    let mut confirm = false;
    loop {
        let device = volumes[volume];
        let dir = if len == 0 {
            File::volume(bs, device)?
        } else {
            File::volume(bs, device)?.open_name(&mut path[..=len])?
        };
        let mut rows = [EMPTY; ROWS];
        let count = page(&dir, skip, &mut rows)?;
        drop(dir);
        let visible = count.min(ROWS);
        focus = focus.min(visible.saturating_sub(1));
        screen.put(BROWSER, 0, 0);
        label(
            screen,
            32,
            220,
            [
                70,
                83,
                48 + (volume / 10) as u16,
                48 + (volume % 10) as u16,
                58,
            ]
            .into_iter()
            .chain(path[..len].iter().copied()),
        );
        for (i, e) in rows[..visible].iter().enumerate() {
            let y = 330 + i * 100;
            if i == focus {
                label(screen, 32, y, ">".encode_utf16());
            }
            label(
                screen,
                64,
                y,
                if e.dir { "[+] " } else { "    " }
                    .encode_utf16()
                    .chain(e.name[..e.len].iter().copied()),
            );
        }
        let note = if confirm {
            "Запустить EFI? Нажмите ещё раз"
        } else if count == 0 {
            "Пустая папка"
        } else if count > ROWS {
            "Есть ещё файлы  >"
        } else {
            ""
        };
        label(screen, 32, 1320, note.encode_utf16());
        if confirm && visible > 0 {
            let e = &rows[focus];
            screen.put(BROWSER, 0, 0);
            label(screen, 32, 260, "Запустить файл EFI?".encode_utf16());
            for (i, line) in e.name[..e.len].chunks(40).enumerate() {
                label(screen, 32, 340 + i * 44, line.iter().copied());
            }
            label(
                screen,
                32,
                800,
                "Enter или касание для запуска".encode_utf16(),
            );
            label(screen, 32, 860, "Esc или Назад для отмены".encode_utf16());
        }
        screen.show();
        let mut action = choose(st, pointer);
        if confirm {
            action = if action < ROWS || action == 15 {
                15
            } else {
                10
            };
        }
        let was_confirm = core::mem::take(&mut confirm);
        match action {
            10 if was_confirm => continue,
            10 if len == 0 => return Ok(false),
            10 => {
                len = path[..len].iter().rposition(|&c| c == 92).unwrap_or(0);
                path[len] = 0;
                skip = 0;
                focus = 0;
            }
            11 if focus > 0 => focus -= 1,
            11 if skip >= ROWS => {
                skip -= ROWS;
                focus = ROWS - 1;
            }
            12 if focus + 1 < visible => focus += 1,
            12 if count > ROWS => {
                skip += ROWS;
                focus = 0;
            }
            13 | 14 => {
                volume = (volume + if action == 13 { 1 } else { total - 1 }) % total;
                len = 0;
                path[0] = 0;
                skip = 0;
                focus = 0;
            }
            0..=9 | 15 if visible > 0 => {
                let i = if action == 15 { focus } else { action };
                if i >= visible {
                    continue;
                }
                let e = &rows[i];
                let selected = focus == i;
                focus = i;
                let name = &e.name[..e.len];
                if !e.dir {
                    if name.len() < 4
                        || !name[name.len() - 4..]
                            .iter()
                            .zip(b".efi")
                            .all(|(&c, &b)| c < 128 && (c as u8).to_ascii_lowercase() == b)
                    {
                        continue;
                    }
                    if !selected || !was_confirm {
                        confirm = true;
                        continue;
                    }
                }
                if len + 1 + e.len >= path.len() {
                    return Err(Status::BAD_BUFFER_SIZE);
                }
                path[len] = 92;
                path[len + 1..len + 1 + e.len].copy_from_slice(name);
                len += 1 + e.len;
                path[len] = 0;
                if !e.dir {
                    File::volume(bs, device)?
                        .open_name(&mut path[..=len])?
                        .check_pe()?;
                    chainload(bs, parent, device, &path[..len])?;
                    return Ok(true);
                }
                skip = 0;
                focus = 0;
            }
            _ => {}
        }
    }
}
