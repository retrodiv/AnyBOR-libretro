/* AnyBOR modification record: 2026-12-14.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Look up the multiply blend table in place and test keyed rows eight pixels
 * at a time, on the targets where each was measured; the drawn pixels are
 * unchanged.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/7142.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.chronocrash.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c) 2004 - 2014 OpenBOR Team
 */

#include <stdio.h>
#include <string.h>
#include "types.h"

#if OBOR_MULTIPLY_LUT
static __attribute__((noinline)) void putscreenx8p32_multiply(unsigned char *sp, u32 *dp, const u32 *remap, const unsigned char *tbl,
    int key, int cw, int ch, int sw, int dw)
{
    int i;
    if(key) // color key, should be slower
    {
        // blend
        do
        {
            i = cw - 1;
            do
            {
                if(!sp[i])
                {
                    continue;
                }
                dp[i] = multiply32_lut(tbl, remap[sp[i]], dp[i]);
            }
            while(i--);
            sp += sw;
            dp += dw;
        }
        while(--ch);
    }
    else // without colorkey
    {
        // blend
        do
        {
            i = cw - 1;
            do
            {
                dp[i] = multiply32_lut(tbl, remap[sp[i]], dp[i]);
            }
            while(i--);
            sp += sw;
            dp += dw;
        }
        while(--ch);
    }
}
#endif

#if defined(__GNUC__) && !defined(__APPLE__) && (defined(__aarch64__) || (defined(__x86_64__) && !defined(__clang__)))
/* Keyed copy for rows of at least eight pixels: eight source pixels are tested
   as one word, so a fully transparent group costs one test. Pixels are written
   in the same right to left order as by the plain loop. */
static __attribute__((noinline)) void putscreenx8p32_keyed_wide(const unsigned char *sp, u32 *dp, const u32 *remap,
                                      int cw, int ch, int sw, int dw)
{
    do
    {
        int n = cw;
        do
        {
            unsigned long long word;
            n -= 8;
            memcpy(&word, sp + n, 8);
            if(word)
            {
                if(sp[n + 7]) dp[n + 7] = remap[sp[n + 7]];
                if(sp[n + 6]) dp[n + 6] = remap[sp[n + 6]];
                if(sp[n + 5]) dp[n + 5] = remap[sp[n + 5]];
                if(sp[n + 4]) dp[n + 4] = remap[sp[n + 4]];
                if(sp[n + 3]) dp[n + 3] = remap[sp[n + 3]];
                if(sp[n + 2]) dp[n + 2] = remap[sp[n + 2]];
                if(sp[n + 1]) dp[n + 1] = remap[sp[n + 1]];
                if(sp[n + 0]) dp[n + 0] = remap[sp[n + 0]];
            }
        }
        while(n >= 8);
        while(n > 0)
        {
            n--;
            if(sp[n]) dp[n] = remap[sp[n]];
        }
        sp += sw;
        dp += dw;
    }
    while(--ch);
}
#endif

//with remap, work only under 8bit pixel format
void putscreenx8p32(s_screen *dest, s_screen *src, int x, int y, int key, u32 *remap, u32(*blendfp)(u32, u32))
{
    unsigned char *sp = src->data;
    u32 *dp = (u32 *)dest->data;
    int i;
    int sw = src->width;
    int sh = src->height;
    int dw = dest->width;
    int cw = sw, ch = sh;
    int sox, soy;
    int xmin = useclip ? clipx1 : 0,
        xmax = useclip ? clipx2 : dest->width,
        ymin = useclip ? clipy1 : 0,
        ymax = useclip ? clipy2 : dest->height;

    // Copy anything at all?
    if(x >= xmax)
    {
        return;
    }
    if(sw + x <= xmin)
    {
        return;
    }
    if(y >= ymax)
    {
        return;
    }
    if(sh + y <= ymin)
    {
        return;
    }

    sox = 0;
    soy = 0;

    // Clip?
    if(x < xmin)
    {
        sox = xmin - x;
        cw -= sox;
    }
    if(y < ymin)
    {
        soy = ymin - y;
        ch -= soy;
    }

    if(x + sw > xmax)
    {
        cw -= (x + sw) - xmax;
    }
    if(y + sh > ymax)
    {
        ch -= (y + sh) - ymax;
    }

    if(x < xmin)
    {
        x = xmin;
    }
    if(y < ymin)
    {
        y = ymin;
    }

    sp += (soy * sw + sox);
    dp += (y * dw + x);

    if(!remap)
    {
        remap = (u32 *)src->palette;
    }

    if(!remap)
    {
        return;
    }

#if OBOR_MULTIPLY_LUT
    if(blendfp == blend_multiply32 && blendtables[BLEND_MULTIPLY])
    {
        putscreenx8p32_multiply(sp, dp, remap, blendtables[BLEND_MULTIPLY], key, cw, ch, sw, dw);
        return;
    }
#endif

#if defined(__GNUC__) && !defined(__APPLE__) && (defined(__aarch64__) || (defined(__x86_64__) && !defined(__clang__)))
    if(!blendfp && key && cw >= 8)
    {
        putscreenx8p32_keyed_wide(sp, dp, remap, cw, ch, sw, dw);
        return;
    }
#endif

    if(blendfp)
    {
        if(key) // color key, should be slower
        {
            // blend
            do
            {
                i = cw - 1;
                do
                {
                    if(!sp[i])
                    {
                        continue;
                    }
                    dp[i] = blendfp(remap[sp[i]], dp[i]);
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
        else // without colorkey
        {
            // blend
            do
            {
                i = cw - 1;
                do
                {
                    dp[i] = blendfp(remap[sp[i]], dp[i]);
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
    }
    else //without blend
    {
        if(key) // with color key
        {
            // Copy data
            do
            {
                i = cw - 1;
                do
                {
                    if(!sp[i])
                    {
                        continue;
                    }
                    dp[i] = remap[sp[i]];
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
        else // without colorkey
        {
            // Copy data
            do
            {
                //u32pcpy(dp, sp, remap, cw);
                i = cw - 1;
                do
                {
                    dp[i] = remap[sp[i]];
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
    }
}

#if OBOR_MULTIPLY_LUT
static __attribute__((noinline)) void blendscreen32_multiply(u32 *sp, u32 *dp, const unsigned char *tbl,
    int key, int cw, int ch, int sw, int dw)
{
    int i;
    if(key) // with colour key
    {
        // Copy data
        do
        {
            i = cw - 1;
            do
            {
                if(sp[i] == 0)
                {
                    continue;
                }
                dp[i] = multiply32_lut(tbl, sp[i], dp[i]);
            }
            while(i--);
            sp += sw;
            dp += dw;
        }
        while(--ch);
    }
    else //without colour key
    {
        // Copy data
        do
        {
            i = cw - 1;
            do
            {
                dp[i] = multiply32_lut(tbl, sp[i], dp[i]);
            }
            while(i--);
            sp += sw;
            dp += dw;
        }
        while(--ch);
    }
}
#endif

//32 to 32
void blendscreen32(s_screen *dest, s_screen *src, int x, int y, int key, u32(*blendfp)(u32, u32))
{
    u32 *sp = (u32 *)src->data;
    u32 *dp = (u32 *)dest->data;
    int i;
    int sw = src->width;
    int sh = src->height;
    int dw = dest->width;
    int cw = sw, ch = sh;
    int sox, soy;
    int xmin = useclip ? clipx1 : 0,
        xmax = useclip ? clipx2 : dest->width,
        ymin = useclip ? clipy1 : 0,
        ymax = useclip ? clipy2 : dest->height;

    // Copy anything at all?
    if(x >= xmax)
    {
        return;
    }
    if(sw + x <= xmin)
    {
        return;
    }
    if(y >= ymax)
    {
        return;
    }
    if(sh + y <= ymin)
    {
        return;
    }

    sox = 0;
    soy = 0;

    // Clip?
    if(x < xmin)
    {
        sox = xmin - x;
        cw -= sox;
    }
    if(y < ymin)
    {
        soy = ymin - y;
        ch -= soy;
    }

    if(x + sw > xmax)
    {
        cw -= (x + sw) - xmax;
    }
    if(y + sh > ymax)
    {
        ch -= (y + sh) - ymax;
    }

    if(x < xmin)
    {
        x = xmin;
    }
    if(y < ymin)
    {
        y = ymin;
    }

    sp += (soy * sw + sox);
    dp += (y * dw + x);

#if OBOR_MULTIPLY_LUT
    if(blendfp == blend_multiply32 && blendtables[BLEND_MULTIPLY])
    {
        blendscreen32_multiply(sp, dp, blendtables[BLEND_MULTIPLY], key, cw, ch, sw, dw);
        return;
    }
#endif

    if(blendfp)
    {
        if(key) // with colour key
        {
            // Copy data
            do
            {
                i = cw - 1;
                do
                {
                    if(sp[i] == 0)
                    {
                        continue;
                    }
                    dp[i] = blendfp(sp[i], dp[i]);
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
        else //without colour key
        {
            // Copy data
            do
            {
                i = cw - 1;
                do
                {
                    dp[i] = blendfp(sp[i], dp[i]);
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
    }
    else // without blend
    {
        if(key) // with colour key
        {
            // Copy data
            do
            {
                i = cw - 1;
                do
                {
                    if(sp[i] == 0)
                    {
                        continue;
                    }
                    dp[i] = sp[i];
                }
                while(i--);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
        else //without colour key
        {
            // Copy data
            do
            {
                memcpy(dp, sp, cw << 2);
                sp += sw;
                dp += dw;
            }
            while(--ch);
        }
    }

}

// Scale screen
void scalescreen32(s_screen *dest, s_screen *src)
{
    int sw, sh;
    int dw, dh;
    int dx, dy;
    u32 *sp;
    u32 *dp;
    u32 *lineptr;
    unsigned int xstep, ystep, xpos, ypos;
    int pixelformat = src->pixelformat;

    //if(dest->pixelformat!=pixelformat || pixelformat!=PIXEL_16) return;
    if(dest->pixelformat != pixelformat)
    {
        return;
    }

    if(src == NULL || dest == NULL)
    {
        return;
    }
    sp = (u32 *)src->data;
    dp = (u32 *)dest->data;

    sw = src->width;
    sh = src->height;
    dw = dest->width;
    dh = dest->height;

    xstep = (sw << 16) / dw;
    ystep = (sh << 16) / dh;

    ypos = 0;
    for(dy = 0; dy < dh; dy++)
    {
        lineptr = sp + ((ypos >> 16) * sw);
        ypos += ystep;
        xpos = 0;
        for(dx = 0; dx < dw; dx++)
        {
            *dp = lineptr[xpos >> 16];
            ++dp;
            xpos += xstep;
        }
    }
}
