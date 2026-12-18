/* SPDX-License-Identifier: GPL-2.0+ */
#pragma once
bool phone_hardware(void);
int phone_poll(void);
void phone_storage(void);
#ifdef CONFIG_TARGET_UOAD_DANDELION
#define PHONE_SOC "mediatek,MT6765"
#define PANEL_HEIGHT 1600
#else
#define PHONE_SOC "mediatek,MT6735M"
#define PANEL_HEIGHT 1280
#endif
