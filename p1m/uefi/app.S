/* SPDX-License-Identifier: GPL-2.0+ */
.section .rodata.efiapp, "a"
.balign 4096
.global app_start, app_end
app_start:
.incbin "p1m.efi"
app_end:
