use crate::{Ui, efi};

const ID: efi::Guid = efi::Guid::from_fields(
    0x939d83d6,
    0x1339,
    0x428e,
    0xb4,
    0xdd,
    &[0x88, 0x71, 0xd4, 0x01, 0xa0, 0xcc],
);
const NAME: [u16; 8] = [117, 110, 100, 114, 111, 105, 100, 0];

// Never persist a boot target, confirmation or running timer.
pub fn encode(ui: &Ui) -> [u8; 5] {
    [
        1,
        ui.theme as u8,
        ui.delay as u8,
        ui.clock as u8,
        ui.help as u8,
    ]
}

pub fn load(rt: &efi::RuntimeServices, ui: &mut Ui) {
    let mut data = [0u8; 5];
    let mut size = data.len();
    let status = unsafe {
        (rt.get_variable)(
            NAME.clone().as_mut_ptr(),
            &mut ID.clone(),
            core::ptr::null_mut(),
            &mut size,
            data.as_mut_ptr().cast(),
        )
    };
    if !status.is_error() && size == data.len() && matches!(data, [1, 0..=2, 0..=2, 0..=1, 0..=1]) {
        ui.theme = data[1] as usize;
        ui.delay = data[2] as usize;
        ui.clock = data[3] != 0;
        ui.help = data[4] != 0;
    }
}

pub fn save(rt: &efi::RuntimeServices, ui: &Ui) -> bool {
    let mut data = encode(ui);
    unsafe {
        !(rt.set_variable)(
            NAME.clone().as_mut_ptr(),
            &mut ID.clone(),
            efi::VARIABLE_NON_VOLATILE | efi::VARIABLE_BOOTSERVICE_ACCESS,
            data.len(),
            data.as_mut_ptr().cast(),
        )
        .is_error()
    }
}
