// SPDX-License-Identifier: GPL-2.0+
#include <asm/io.h>
#include <time.h>
#include "hardware.h"

/* MT6765 kp@10010000. The dandelion overlay maps bits 0,1 to VOL+,VOL-.
 * Do not probe the vendor-specific touch ICs without a panel identification. */
int phone_poll(void)
{
    static unsigned int held;
    static ulong last, since, watchdog;
    static bool sent, armed;
    if (get_timer(last) < 20)
        return 0;
    last = get_timer(0);
    /* Service TOPRGU only if LK left its watchdog enabled. */
    if (get_timer(watchdog) >= 500) {
        watchdog = last;
        if (readl(0x10007000) & 1)
            writel(0x1971, 0x10007008);
    }
    if (!(readw(0x10010024) & 1))
        return 0;
    unsigned int keys = ~readw(0x10010004) & 3;
    if (!armed) {
        armed = !keys;
        return 0;
    }
    if (keys != held) {
        unsigned int old = held;
        held = keys;
        bool short_press = !sent && get_timer(since) >= 40;
        since = last;
        sent = false;
        if (!keys && short_press && (old == 1 || old == 2))
            return old == 1 ? 'k' : 'j';
    } else if (!sent && keys && get_timer(since) >= 650) {
        sent = true;
        return keys == 1 ? 't' : keys == 2 ? '\r' : 27;
    }
    return 0;
}
