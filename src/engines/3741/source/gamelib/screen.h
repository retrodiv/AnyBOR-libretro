/* AnyBOR modification record: 2026-10-21.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Declare when the original builds' zoom composition can run, including
 * windows that miss the screen.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/3741.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.LavaLit.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c) 2004 - 2011 OpenBOR Team
 */

#ifndef SCREEN_H
#define SCREEN_H
#include "types.h"
#include "globals.h"
s_screen * allocscreen(int width, int height, int pixelformat);
void freescreen(s_screen **screen);
void copyscreen(s_screen * dest, s_screen * src);
void copyscreen_o(s_screen * dest, s_screen * src, int x, int y);

void clearscreen(s_screen * s);
void scalescreen(s_screen * dest, s_screen * src);

void copyscreen_trans(s_screen * dest, s_screen * src, int x, int y);
void copyscreen_remap(s_screen * dest, s_screen * src, int x, int y, unsigned char* remap);
void blendscreen(s_screen * dest, s_screen * src, int x, int y, unsigned char* lut);
void putscreen(s_screen* dest, s_screen* src, int x, int y, s_drawmethod* drawmethod);
void zoomscreen(s_screen* dest, s_screen* src, int centerx, int centery, int scalex, int scaley);

/* Whether the original builds' zoom composition can run: positive scales, or a
 * window that misses the screen, which the original zoomscreen leaves before it
 * touches memory whatever the sign of the scales. */
static inline int obor_zoom_composes(int width, int height, int centerx, int centery, int scalex, int scaley)
{
    long long w, h, left, top;
    if(scalex > 0 && scaley > 0) return 1;
    if(!scalex || !scaley) return 0;
    w = width * 256LL / scalex; h = height * 256LL / scaley;
    left = (w >> 1) - centerx; top = (h >> 1) - centery;
    if(left < -2147483647LL - 1 || left > 2147483647LL || top < -2147483647LL - 1 || top > 2147483647LL) return 0;
    return left >= width || left + ((w * scalex) >> 8) < 0 || top >= height;
}

//------------------------------16

void putscreenx8p16(s_screen * dest, s_screen * src, int x, int y, int key, u16* remap, u16(*blendfp)(u16,u16));
void blendscreen16(s_screen * dest, s_screen * src, int x, int y, int key, u16(*blendfp)(u16, u16));
void scalescreen16(s_screen * dest, s_screen * src);


//------------------------------24

void putscreenx8p24(s_screen * dest, s_screen * src, int x, int y, int key, unsigned char* remap, u32(*blendfp)(u32,u32));
void blendscreen24(s_screen * dest, s_screen * src, int x, int y, int key, u32(*blendfp)(u32, u32));


//------------------------------32

void putscreenx8p32(s_screen * dest, s_screen * src, int x, int y, int key, u32* remap, u32(*blendfp)(u32,u32));
void blendscreen32(s_screen * dest, s_screen * src, int x, int y, int key, u32(*blendfp)(u32, u32));
void scalescreen32(s_screen * dest, s_screen * src);


#endif

