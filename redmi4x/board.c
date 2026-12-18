// SPDX-License-Identifier: GPL-2.0+
/* MSM8940, after lk2nd extlinux. The incoming DT is separate from DM's DT. */
#include <dm.h>
#include <env.h>
#include <hang.h>
#include <init.h>
#include <serial.h>
#include <time.h>
#include <video.h>
#include <asm/io.h>
#include <asm/armv8/mmu.h>
#include <asm/unaligned.h>
#include <linux/libfdt.h>

DECLARE_GLOBAL_DATA_PTR;
#define DEVICE (PTE_BLOCK_MEMTYPE(MT_DEVICE_NGNRNE) | PTE_BLOCK_PXN | PTE_BLOCK_UXN)
static struct mm_region regions[] = {
    { .virt=0x01000000, .phys=0x01000000, .size=0x200000, .attrs=DEVICE },
    { .virt=0x09000000, .phys=0x09000000, .size=0x200000, .attrs=DEVICE },
    { .virt=0x80000000, .phys=0x80000000, .size=0x03200000,
      .attrs=PTE_BLOCK_MEMTYPE(MT_NORMAL) | PTE_BLOCK_INNER_SHARE },
    { .virt=0x83200000, .phys=0x83200000, .size=0x4ce00000,
      .attrs=PTE_BLOCK_MEMTYPE(MT_NORMAL_NC) | PTE_BLOCK_PXN | PTE_BLOCK_UXN },
    { 0 }
};
struct mm_region *mem_map = regions;

static const void *handoff(void)
{
    const void *dt = (void *)get_prev_bl_fdt_addr();
    if ((ulong)dt != 0x83000000 || fdt_check_header(dt) ||
        fdt_totalsize(dt) > 0x200000 || fdt_node_check_compatible(dt, 0, "xiaomi,santoni"))
        return NULL;
    return dt;
}

int dram_init(void)
{
    if (!handoff())
        return -EINVAL;
    gd->ram_size = 0x03000000;
    return 0;
}

static bool emulated(void)
{
    const void *dt = handoff();
    return dt && !fdt_node_check_compatible(dt, 0, "uoad,qemu-test");
}

void reset_cpu(void)
{
    if (emulated())
        asm volatile("movz x0,#9; movk x0,#0x8400,lsl #16; hvc #0" ::: "x0","memory");
    else
        asm volatile("movz x0,#9; movk x0,#0x8400,lsl #16; smc #0" ::: "x0","memory");
    hang();
}

static int pending;
static bool ready;
static int poll_key(void)
{
    static bool armed, down;
    static ulong when, last;
    if (!ready || get_timer(last) < 20)
        return 0;
    last = get_timer(0);
    /* lk2nd target/msm8952: MSM8940 uses MSM8937 TLMM GPIO 91, active low. */
    bool pressed = !(readl(0x0105b004) & 1);
    if (!armed) {
        armed = !pressed;
    } else if (pressed != down) {
        down = pressed;
        if (pressed)
            when = last;
        else {
            ulong ms = get_timer(when);
            return ms >= 1600 ? 't' : ms >= 600 ? '\r' : ms >= 40 ? 'j' : 0;
        }
    }
    return 0;
}

static int put(struct udevice *dev, const char ch)
{
    if (emulated())
        writel(ch, 0x09000000);
    return 0;
}
static int available(struct udevice *dev, bool input)
{
    if (!input)
        return 0;
    if (emulated())
        return !(readl(0x09000018) & 16);
    if (!pending)
        pending = poll_key();
    return pending != 0;
}
static int get(struct udevice *dev)
{
    if (!available(dev, true))
        return -EAGAIN;
    int key = pending;
    pending = 0;
    return emulated() ? readl(0x09000000) & 255 : key;
}
static const struct dm_serial_ops ops = {
    .putc=put, .getc=get, .pending=available,
};
static const struct udevice_id keys[] = {{.compatible="uoad,keys"}, {}};
U_BOOT_DRIVER(santoni_keys) = {
    .name="santoni_keys", .id=UCLASS_SERIAL, .of_match=keys,
    .ops=&ops, .flags=DM_FLAG_PRE_RELOC,
};

static u32 cell(const void *dt, int node, const char *name)
{
    int len;
    const fdt32_t *p = fdt_getprop(dt, node, name, &len);
    return p && len == 4 ? fdt32_to_cpu(*p) : 0;
}

static int display_probe(struct udevice *dev)
{
    struct video_uc_plat *plat = dev_get_uclass_plat(dev);
    struct video_priv *priv = dev_get_uclass_priv(dev);
    const void *dt = handoff();
    if (!dt)
        return -EINVAL;
    int n = fdt_node_offset_by_compatible(dt, -1, "simple-framebuffer");
    if (n < 0 || fdt_parent_offset(dt,n) != fdt_path_offset(dt,"/chosen") ||
        fdt_node_check_compatible(dt,0,"qcom,msm8940") ||
        fdt_stringlist_search(dt,n,"format","x8r8g8b8") != 0 ||
        fdt_stringlist_search(dt,n,"status","okay") != 0 ||
        cell(dt,n,"width") != 720 || cell(dt,n,"height") != 1280)
        return -ENODEV;
    int mem = fdt_node_offset_by_phandle(dt,cell(dt,n,"memory-region"));
    int len, mlen;
    if (mem < 0 || fdt_parent_offset(dt,mem) != fdt_path_offset(dt,"/reserved-memory") ||
        !fdt_getprop(dt,mem,"no-map",&len))
        return -EINVAL;
    const fdt64_t *reg = fdt_getprop(dt,n,"reg",&len);
    const void *reserved = fdt_getprop(dt,mem,"reg",&mlen);
    if (!reg || !reserved || len != 16 || mlen != 16 || memcmp(reg,reserved,16))
        return -EINVAL;
    u64 base = get_unaligned_be64(reg);
    u32 pitch = cell(dt,n,"stride");
    if (pitch < 2880 || pitch > 4096 || (pitch & 3) || (base & 3) ||
        get_unaligned_be64(reg+1) != pitch*1280 ||
        base < 0x83200000 || base > 0xd0000000ULL-pitch*1280)
        return -ERANGE;
    plat->base = base;
    plat->size = pitch*1280;
    priv->xsize = 720;
    priv->ysize = 1280;
    priv->line_length = pitch;
    priv->bpix = VIDEO_BPP32;
    priv->format = VIDEO_X8R8G8B8;
    video_set_flush_dcache(dev,true);
    return 0;
}
static const struct udevice_id panels[] = {{.compatible="uoad,simplefb"}, {}};
U_BOOT_DRIVER(santoni_display) = {
    .name="santoni_display", .id=UCLASS_VIDEO, .of_match=panels, .probe=display_probe,
};
extern const unsigned char app_start[], app_end[];
int board_late_init(void)
{
    ready = handoff() && !emulated();
    env_set_hex("app",(ulong)app_start);
    env_set_hex("appsize",app_end-app_start);
    return 0;
}
