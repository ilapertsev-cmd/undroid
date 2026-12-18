// SPDX-License-Identifier: GPL-2.0+
#include <dm.h>
#include <init.h>
#include <video.h>
#include <linux/libfdt.h>
#include <asm/unaligned.h>
#include "hardware.h"

#define WIDTH 720
#define HEIGHT PANEL_HEIGHT
#define PITCH (736 * 4)
#define FRAME (PITCH * HEIGHT)

static int display_probe(struct udevice *dev)
{
    struct video_uc_plat *plat = dev_get_uclass_plat(dev);
    struct video_priv *priv = dev_get_uclass_priv(dev);
    const void *fdt = (void *)get_prev_bl_fdt_addr();
    const u8 *tag;
    int chosen, len;
    u64 base;

    if (phone_hardware()) {
        chosen = fdt_path_offset(fdt, "/chosen");
        if (chosen < 0)
            return -ENODEV;
        /* Kernel mtkfb.c: tag_videolfb is a little-endian LK struct,
         * not the usual big-endian DT cells. Reject a missing panel. */
        tag = fdt_getprop(fdt, chosen, "atag,videolfb", &len);
        if (tag && len >= 20 && get_unaligned_le32(tag + 8) == 1) {
            if (get_unaligned_le32(tag + 16) < FRAME)
                return -ERANGE;
            base = get_unaligned_le64(tag);
        } else {
#ifdef CONFIG_TARGET_UOAD_DANDELION
            /* Later LK versions emit separate big-endian cells. */
            const char *keys[] = {"fb_base_h", "fb_base_l", "islcmfound", "vramSize",
                                  "islcm_inited"};
            u32 cells[5];
            for (int i = 0; i < 5; ++i) {
                char name[48];
                snprintf(name, sizeof(name), "atag,videolfb-%s", keys[i]);
                tag = fdt_getprop(fdt, chosen, name, &len);
                if (!tag || len != 4)
                    return -ENODEV;
                cells[i] = get_unaligned_be32(tag);
            }
            /* The shipping DT overlay has a dummy framebuffer address
             * and islcm_inited=0 until LK actually starts the panel. */
            if (cells[0] || cells[2] != 1 || cells[3] < FRAME || cells[4] != 1)
                return -ERANGE;
            base = cells[1];
#else
            return -ENODEV;
#endif
        }
        if (base < 0x50000000 || base > 0xc0000000ULL - FRAME || (base & 63))
            return -ERANGE;
#ifdef CONFIG_TARGET_UOAD_DANDELION
        /* Never accept the overlay placeholder or overwrite the initrd. */
        if (base == 0x5e605000 || (base < 0x52000000 && base + FRAME > 0x51b00000))
            return -ERANGE;
#endif
    } else {
        /* Off-screen GOP test surface, outside the 128 MiB U-Boot pool. */
        if ((ulong)fdt < 0x40000000 || (ulong)fdt > 0x4ff00000 ||
            fdt_check_header(fdt) || fdt_node_check_compatible(fdt, 0, "linux,dummy-virt"))
            return -ENODEV;
        int mem = fdt_node_offset_by_prop_value(fdt, -1, "device_type", "memory", 7);
        const fdt64_t *reg = fdt_getprop(fdt, mem, "reg", &len);
        if (!reg || len != 16 || get_unaligned_be64(reg) != 0x40000000 ||
            get_unaligned_be64(reg + 1) < 0x10000000)
            return -ENODEV;
        base = 0x4c000000;
    }
    plat->base = base;
    plat->size = FRAME;
    priv->xsize = WIDTH;
    priv->ysize = HEIGHT;
    priv->line_length = PITCH;
    priv->bpix = VIDEO_BPP32;
    priv->format = VIDEO_X8R8G8B8;
    video_set_flush_dcache(dev, true);
    return 0;
}

static const struct udevice_id video_ids[] = {
    { .compatible = "uoad,lk-display" }, {}
};
U_BOOT_DRIVER(p1m_display) = {
    .name = "p1m_display", .id = UCLASS_VIDEO, .of_match = video_ids,
    .probe = display_probe,
};
