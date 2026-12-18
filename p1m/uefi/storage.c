// SPDX-License-Identifier: GPL-2.0+
#include <blk.h>
#include <dm.h>
#include <dm/device-internal.h>
#include <dm/root.h>
#include <asm/io.h>
#include <asm/unaligned.h>
#include <time.h>
#include "hardware.h"

/* Inherit the selected eMMC card from LK, without switching partitions,
 * changing clocks, enabling DMA or issuing any persistent write commands. */
#define MSDC0 0x11230000
#define CFG (MSDC0 + 0x00)
#define IRQ (MSDC0 + 0x0c)
#define FIFO (MSDC0 + 0x14)
#define RX (MSDC0 + 0x1c)
#define CMD (MSDC0 + 0x34)
#define ARG (MSDC0 + 0x38)
#define BUSY (MSDC0 + 0x3c)
#define BLOCKS (MSDC0 + 0x50)
#define CMD_READY (1U << 8)
#define COMPLETE (1U << 12)
#define ERRORS ((3U << 9) | (3U << 14))

static int receive(bool ext_csd, u32 sector, u8 *dst)
{
    u32 cfg = readl(CFG);
    if (cfg == ~0U || (cfg & 0x81) != 0x81 || (readl(BUSY) & 3) || (readl(FIFO) & 0xff00ff))
        return -EBUSY;
    writel(cfg | 8, CFG);
    writel(ERRORS | CMD_READY | COMPLETE, IRQ);
    writel(1, BLOCKS);
    writel(sector, ARG);
    /* Single-block, 512 bytes, R1. CMD8 SEND_EXT_CSD or CMD17 READ_SINGLE_BLOCK. */
    writel((512U << 16) | (1 << 11) | (1 << 7) | (ext_csd ? 8 : 17), CMD);
    ulong start = get_timer(0);
    int result = -ETIMEDOUT;
    unsigned int bytes = 0;
    do {
        u32 status = readl(IRQ);
        if (status & ERRORS) {
            result = -EIO;
            break;
        }
        if (status & CMD_READY) {
            u32 available = readl(FIFO) & 255;
            while (available >= 4 && bytes < 512) {
                put_unaligned_le32(readl(RX), dst + bytes);
                available -= 4;
                bytes += 4;
            }
            if (bytes == 512 && (status & COMPLETE)) {
                result = 0;
                break;
            }
        }
    } while (get_timer(start) < 100);
    writel(ERRORS | CMD_READY | COMPLETE, IRQ);
    if (!(readl(BUSY) & 3))
        writel(cfg, CFG);
    return result;
}

static ulong read_sectors(struct udevice *dev, lbaint_t start, lbaint_t count, void *buf)
{
    struct blk_desc *desc = dev_get_uclass_plat(dev);
    if (start >= desc->lba || count > desc->lba - start)
        return -ERANGE;
    for (lbaint_t i = 0; i < count; i++)
        if (receive(false, start + i, (u8 *)buf + i*512))
            return i;
    return count;
}

static const struct blk_ops ro_ops = { .read = read_sectors };
U_BOOT_DRIVER(uoad_emmc) = {
    .name = "uoad_emmc", .id = UCLASS_BLK, .ops = &ro_ops,
};

void phone_storage(void)
{
    struct udevice *dev;
    u8 ext[512];
    if (receive(true, 0, ext) || (ext[179] & 7) || ext[192] < 5 || ext[192] > 8)
        return;
    u32 sectors = get_unaligned_le32(ext + 212);
    if (sectors < 0x800000 || sectors > 0x10000000)
        return;
    if (blk_create_devicef(dm_root(), "uoad_emmc", "emmc", UCLASS_BLKMAP,
                           -1, 512, sectors, &dev))
        return;
    if (device_probe(dev))
        device_unbind(dev);
}
