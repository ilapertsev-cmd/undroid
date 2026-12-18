// SPDX-License-Identifier: GPL-2.0+
#include <asm/io.h>
#include <linux/errno.h>
#include <time.h>
#include "hardware.h"

#define KEYPAD_MEM 0x10003004
#define I2C1 0x11008000
#define FT_ADDR 0x38

/* MT6735 I2C1 FIFO, combined write of register index and repeated-start read.
 * The only data written to the FT5446 is the index of the status register. */
static int ft_read(u8 index, u8 *bytes, unsigned int count)
{
    ulong start;
    u16 status;
    if ((readl(0x10002018) & (1U << 24)) || readw(I2C1 + 0x24) || count > 8)
        return -ENODEV;
    writew(0x121, I2C1 + 0x20); /* 13.6 MHz / (2 * 2 * 34) = 100 kHz */
    writew(0x8001, I2C1 + 0x28);
    writew(0, I2C1 + 0x08);     /* polled, no interrupts */
    writew(7, I2C1 + 0x0c);
    writew(1, I2C1 + 0x38);
    writew(FT_ADDR << 1, I2C1 + 4);
    writew(0x3a, I2C1 + 0x10);  /* ACK detection, direction change, RS */
    writew(1, I2C1 + 0x14);
    writew(count, I2C1 + 0x6c);
    writew(2, I2C1 + 0x18);
    writew(index, I2C1);
    writew(1, I2C1 + 0x24);
    start = get_timer(0);
    do {
        status = readw(I2C1 + 0x0c) & 7;
        if (status)
            break;
    } while (get_timer(start) < 5);
    writew(status, I2C1 + 0x0c);
    if (status != 1 || ((readw(I2C1 + 0x30) >> 4) & 15) != count)
        return -EIO;
    for (unsigned int i = 0; i < count; ++i)
        bytes[i] = readw(I2C1);
    return 0;
}

static int touch_key(void)
{
    static bool disabled, pressed;
    u8 p[5];
    if (disabled)
        return 0;
    if (ft_read(2, p, sizeof(p))) {
        disabled = true;
        return 0;
    }
    if (!(p[0] & 15)) {
        pressed = false;
        return 0;
    }
    if (pressed || (p[0] & 15) != 1 || (p[1] >> 6) == 1)
        return 0;
    pressed = true;
    unsigned int x = ((p[1] & 15) << 8) | p[2];
    unsigned int y = ((p[3] & 15) << 8) | p[4];
    if (x >= 720 || y >= 1280)
        return 0;
    x = x * 480 / 720;
    y = y * 856 / 1280;
    if (x >= 28 && x < 452 && y >= 350 && y < 712 && (y-350)%94 < 80)
        return '1' + (y-350)/94;
    return 0;
}

int phone_poll(void)
{
    static ulong last, since, kick;
    static unsigned int held;
    static bool sent;
    if (get_timer(last) < 20)
        return 0;
    last = get_timer(0);
    if (get_timer(kick) >= 500) {
        kick = last;
        if (readl(0x10212000) & 1)
            writel(0x1971, 0x10212008);
    }
    /* P1ma40 kpd-hw-init-map: active low VOL-, VOL+. */
    unsigned int keys = (readl(0x10000048) & (1U << 16)) ? 0 : ~readw(KEYPAD_MEM) & 3;
    if (keys != held) {
        unsigned int old = held;
        held = keys;
        bool short_press = !sent && get_timer(since) >= 40;
        since = last;
        sent = false;
        if (!keys && short_press && (old == 1 || old == 2))
            return old == 1 ? 'j' : 'k';
    } else if (!sent && (keys == 1 || keys == 2) && get_timer(since) >= 700) {
        sent = true;
        return '\r';
    }
    return touch_key();
}
