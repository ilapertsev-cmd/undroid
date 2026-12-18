// SPDX-License-Identifier: GPL-2.0+
#include <config.h>
#include <dm.h>
#include <env.h>
#include <hang.h>
#include <init.h>
#include <serial.h>
#include <asm/io.h>
#include <asm/armv8/mmu.h>
#include <asm/system.h>
#include <linux/libfdt.h>
#include <linux/delay.h>
#include "hardware.h"

DECLARE_GLOBAL_DATA_PTR;

void reset_cpu(void)
{
    if (phone_hardware()) {
#ifdef CONFIG_TARGET_UOAD_DANDELION
        /* MT6765 DT specifies PSCI 1.0 via SMC. */
        asm volatile("movz x0, #9; movk x0, #0x8400, lsl #16; smc #0"
                     ::: "x0", "memory");
#else
        /* MT6735 TOPRGU: kick watchdog, then trigger software reset. */
        writel(0x1971, 0x10212008);
        /* Clear dual, IRQ, auto-restart and enable; request external reset. */
        writel((readl(0x10212000) & 0x00ffffa6) | 0x22000004, 0x10212000);
        udelay(100);
        writel(0x1209, 0x10212014);
#endif
    } else {
        /* virt with virtualization disabled uses the PSCI HVC conduit. */
        asm volatile("movz x0, #9; movk x0, #0x8400, lsl #16; hvc #0"
                     ::: "x0", "memory");
    }
    hang();
}

/* Restrict allocations below the previous loader's FDT. */
static struct mm_region regions[] = {
    { .virt = 0x09000000, .phys = 0x09000000, .size = 0x00200000,
      .attrs = PTE_BLOCK_MEMTYPE(MT_DEVICE_NGNRNE) | PTE_BLOCK_PXN | PTE_BLOCK_UXN },
    { .virt = 0x10000000, .phys = 0x10000000, .size = 0x00400000,
      .attrs = PTE_BLOCK_MEMTYPE(MT_DEVICE_NGNRNE) | PTE_BLOCK_PXN | PTE_BLOCK_UXN },
    { .virt = 0x11000000, .phys = 0x11000000, .size = 0x00400000,
      .attrs = PTE_BLOCK_MEMTYPE(MT_DEVICE_NGNRNE) | PTE_BLOCK_PXN | PTE_BLOCK_UXN },
    { .virt = 0x40000000, .phys = 0x40000000, .size = 0x10000000,
      .attrs = PTE_BLOCK_MEMTYPE(MT_NORMAL) | PTE_BLOCK_INNER_SHARE },
    /* Outside the allocator. Only touch the framebuffer described by LK. */
    { .virt = 0x50000000, .phys = 0x50000000, .size = 0x70000000,
      .attrs = PTE_BLOCK_MEMTYPE(MT_NORMAL_NC) | PTE_BLOCK_PXN | PTE_BLOCK_UXN },
    { 0 }
};
struct mm_region *mem_map = regions;

int dram_init(void)
{
    gd->ram_size = IS_ENABLED(CONFIG_TARGET_UOAD_DANDELION) ? 0x06000000 : 0x08000000;
    return 0;
}

bool phone_hardware(void)
{
    ulong addr = get_prev_bl_fdt_addr();
    const void *fdt = (void *)addr;
    return addr >= 0x40000000 && addr <= 0x4ff00000 &&
        !fdt_check_header(fdt) &&
        !fdt_node_check_compatible(fdt, 0, PHONE_SOC);
}

/* Do not change the UART clocks, pinmux or baud rate established by LK. */
static int console_probe(struct udevice *dev)
{
    ulong addr = get_prev_bl_fdt_addr();
    const void *fdt = (void *)addr;
    ulong *base = dev_get_priv(dev);

    if (addr < 0x40000000 || addr > 0x4ff00000 || fdt_check_header(fdt))
        return -EINVAL;
    if (!fdt_node_check_compatible(fdt, 0, "linux,dummy-virt"))
        *base = 0x09000000;
    else if (phone_hardware())
        *base = 0x11002000;
    else
        return -ENODEV;
    return 0;
}

static int uart_put(struct udevice *dev, const char ch)
{
    ulong base = *(ulong *)dev_get_priv(dev);
    for (int i = 0; i < 10000; ++i) {
        if (base == 0x09000000 ? !(readl(base + 0x18) & 32) :
                                 (readl(base + 0x14) & 32)) {
            writel(ch, base);
            break;
        }
    }
    return 0;
}

static int pending_key;
static bool inputs_ready;

static int uart_pending(struct udevice *dev, bool input)
{
    ulong base = *(ulong *)dev_get_priv(dev);
    if (!input)
        return 0;
    if (inputs_ready && !pending_key)
        pending_key = phone_poll();
    if (pending_key)
        return 1;
    return base == 0x09000000 ? !(readl(base + 0x18) & 16) :
                                  (readl(base + 0x14) & 1);
}

static int uart_get(struct udevice *dev)
{
    if (!uart_pending(dev, true))
        return -EAGAIN;
    if (pending_key) {
        int key = pending_key;
        pending_key = 0;
        return key;
    }
    return readl(*(ulong *)dev_get_priv(dev)) & 255;
}

static const struct dm_serial_ops ops = {
    .putc = uart_put, .getc = uart_get, .pending = uart_pending,
};
static const struct udevice_id matches[] = {
    { .compatible = "uoad,inherited-console" }, {}
};
U_BOOT_DRIVER(p1m_console) = {
    .name = "p1m_console", .id = UCLASS_SERIAL, .of_match = matches,
    .probe = console_probe, .ops = &ops, .priv_auto = sizeof(ulong),
    .flags = DM_FLAG_PRE_RELOC,
};

extern const unsigned char app_start[], app_end[];
int board_late_init(void)
{
    if (phone_hardware()) {
#ifndef CONFIG_TARGET_UOAD_DANDELION
        /* MT6735M clock gates: write-one-to-clear power-down bits only.
         * Preserve LK PLLs, bus dividers and voltage selection. */
        writel(1U << 16, 0x10000044); /* INFRA_KP */
        writel((1U << 24) | (1U << 13), 0x10002010); /* I2C1, MSDC0 */
        udelay(100);
        if (!(readl(0x10002018) & (1U << 13)))
            phone_storage();
#else
        /* MT6765: don't reconfigure eMMC power, mux or clocks. Only use
         * an already clocked host inherited from LK (IFR3 and IFR5). */
        if (!(readl(0x10001094) & (1U << 2)) &&
            !(readl(0x100010c8) & ((1U << 9) | (1U << 7) | 1)))
            phone_storage();
#endif
        inputs_ready = true;
    }
    env_set_hex("app", (ulong)app_start);
    env_set_hex("appsize", app_end - app_start);
    return 0;
}
