"""Check the faster drawing paths against the pixels of the plain ones.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from native_sanitizers import sanitizer_environment

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))

PROGRAM = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "types.h"
#include "sprite.h"
void putscreenx8p32(s_screen *, s_screen *, int, int, int, u32 *, unsigned (*)(unsigned, unsigned));
void blendscreen32(s_screen *, s_screen *, int, int, int, unsigned (*)(unsigned, unsigned));
void putsprite_x8p32(int, int, int, s_sprite *, s_screen *, unsigned *, unsigned (*)(unsigned, unsigned));
unsigned char *create_multiply32_tbl();
uint32_t obor_profile_build;
float _sinfactors[256];
float sin_table[1024], cos_table[1024];
void *checkAlloc(void *p) { return p; }
void obor_putsprite_inverse(void) {}

/* Not blend_multiply32 itself, so the drawing takes the plain blend path. */
static unsigned plain_multiply(unsigned a, unsigned b) { return blend_multiply32(a, b); }

static uint32_t seed = 2463534242u;
static unsigned r(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static int range(int low, int high) { return low + (int)(r() % (unsigned)(high - low + 1)); }

static s_screen *screen(int w, int h, int bytes) {
    s_screen *s = calloc(1, sizeof(*s) + (size_t)w * h * bytes);
    assert(s);
    s->width = w;
    s->height = h;
    return s;
}

static s_sprite *sprite(int w, int h) {
    s_sprite *s = calloc(1, sizeof(*s) + (size_t)h * 4 + (size_t)h * (w * 3 + 16));
    assert(s);
    s->width = w;
    s->height = h;
    int *lines = (int *)s->data;
    unsigned char *d = (unsigned char *)(lines + h), row[256];
    for(int y = 0; y < h; y++) {
        lines[y] = (int)(d - (unsigned char *)&lines[y]);
        for(int x = 0; x < w; x++) row[x] = r() & 3 ? 1 + r() % 255 : 0;
        for(int x = 0;;) {
            int start = x;
            while(x < w && !row[x]) x++;
            if(x >= w) { *d++ = 0xFF; break; }
            *d++ = x - start;
            start = x;
            while(x < w && row[x]) x++;
            *d++ = x - start;
            memcpy(d, row + start, x - start);
            d += x - start;
        }
    }
    return s;
}

int main(int argc, char **argv) {
    static unsigned remap[256];
    unsigned char *table = create_multiply32_tbl();
    for(int c = 0; c < 3000; c++) {
        /* The cases rotate through every profile of the engine. */
        obor_profile_build = (uint32_t)atoi(argv[1 + c % (argc - 1)]);
        for(int i = 0; i < 256; i++) remap[i] = r();
        blendtables[BLEND_MULTIPLY] = c % 7 ? table : NULL;
        int dw = range(1, 64), dh = range(1, 9), sw = range(1, 70), sh = range(1, 7);
        int x = range(-sw - 1, dw + 1), y = range(-sh - 1, dh + 1), key = r() & 1, flip = r() & 1;
        if(r() & 1) { x = range(-3, 3); y = range(-2, 2); }
        size_t bytes = (size_t)dw * dh * 4;
        s_screen *base = screen(dw, dh, 4), *plain = screen(dw, dh, 4), *fast = screen(dw, dh, 4);
        for(int i = 0; i < dw * dh; i++) ((unsigned *)base->data)[i] = r();
        s_screen *indexed = screen(sw, sh, 1), *direct = screen(sw, sh, 4);
        for(int i = 0; i < sw * sh; i++) {
            ((unsigned char *)indexed->data)[i] = r() & 1 ? 0 : (unsigned char)r();
            ((unsigned *)direct->data)[i] = r() & 1 ? 0 : r();
        }
        indexed->palette = (unsigned char *)remap;
        s_sprite *image = sprite(sw, sh);
        image->palette = (unsigned char *)remap;

        /* Multiply blend: every caller of the in-place lookup. */
        for(int kind = 0; kind < 3; kind++) {
            memcpy(plain->data, base->data, bytes);
            memcpy(fast->data, base->data, bytes);
            if(kind == 0) {
                putscreenx8p32(plain, indexed, x, y, key, remap, plain_multiply);
                putscreenx8p32(fast, indexed, x, y, key, remap, blend_multiply32);
            } else if(kind == 1) {
                blendscreen32(plain, direct, x, y, key, plain_multiply);
                blendscreen32(fast, direct, x, y, key, blend_multiply32);
            } else {
                putsprite_x8p32(x, y, flip, image, plain, remap, plain_multiply);
                putsprite_x8p32(x, y, flip, image, fast, remap, blend_multiply32);
            }
            assert(!memcmp(plain->data, fast->data, bytes));
        }

        /* Keyed copy, against an independent placement model. */
        memcpy(fast->data, base->data, bytes);
        putscreenx8p32(fast, indexed, x, y, 1, remap, NULL);
        for(int dy = 0; dy < dh; dy++) for(int dx = 0; dx < dw; dx++) {
            unsigned expected = ((unsigned *)base->data)[dy * dw + dx];
            int sx = dx - x, sy = dy - y;
            if(sx >= 0 && sx < sw && sy >= 0 && sy < sh) {
                unsigned char pixel = ((unsigned char *)indexed->data)[sy * sw + sx];
                if(pixel) expected = remap[pixel];
            }
            assert(((unsigned *)fast->data)[dy * dw + dx] == expected);
        }
        free(image); free(direct); free(indexed); free(fast); free(plain); free(base);
    }
    free(table);
    return 0;
}
'''

BOX = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "types.h"
void drawbox32(int, int, int, int, unsigned, s_screen *, int);
unsigned char *create_screen32_tbl();
unsigned char *create_multiply32_tbl();
unsigned char *create_overlay32_tbl();
unsigned char *create_hardlight32_tbl();
unsigned char *create_dodge32_tbl();
unsigned char *create_half32_tbl();
uint32_t obor_profile_build;
void *checkAlloc(void *p) { return p; }
static uint32_t seed = 2463534242u;
static unsigned r(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static int range(int low, int high) { return low + (int)(r() % (unsigned)(high - low + 1)); }

int main(int argc, char **argv) {
    enum { W = 97, H = 61 };
    unsigned char *tables[6] = { create_screen32_tbl(), create_multiply32_tbl(), create_overlay32_tbl(),
                                 create_hardlight32_tbl(), create_dodge32_tbl(), create_half32_tbl() };
    size_t bytes = W * H * 4;
    s_screen *s = calloc(1, sizeof(*s) + bytes);
    unsigned *base = malloc(bytes), *out = (unsigned *)s->data;
    s->width = W;
    s->height = H;
    for(int c = 0; c < 3000; c++) {
        obor_profile_build = (uint32_t)atoi(argv[1 + c % (argc - 1)]);
        for(int i = 0; i < 6; i++) blendtables[i] = c % 5 ? tables[i] : NULL;
        /* 7 is past the six blends of the box table: a plain fill, or the
           seventh blend of some profiles. 3400 has no check for it. */
        int mode = c % (OBOR_ENGINE_BUILD > 3400 ? 8 : 7), w = range(1, W + 8), h = range(1, H + 8), x = range(-8, W), y = range(-8, H);
        if(r() & 1) { x = range(-4, 4); y = range(-4, 4); w = range(60, W + 8); h = range(30, H + 8); }
        unsigned colour = r() & 0xFFFFFF;
        /* A screen pixel with its top byte set, where the blends read their
           tables: without them the original arithmetic overflows on it. */
        int dirty = c % 5 && !(OBOR_ENGINE_BUILD == 3400 && obor_profile_build < 3454);
        for(int i = 0; i < W * H; i++) base[i] = out[i] = r() & (dirty ? 0xFFFFFFFF : 0xFFFFFF);
        drawbox32(x, y, w, h, colour, s, mode);
        blend32fp blend = NULL;
        if(mode && mode < 7) blend = blendfunctions32[mode - 1];
#if OBOR_ENGINE_BUILD > 3400
        if(mode == 7) blend = getblendfunction32(mode);
#endif
        for(int dy = 0; dy < H; dy++) for(int dx = 0; dx < W; dx++) {
            unsigned expected = base[dy * W + dx];
            if(dx >= x && dx < x + w && dy >= y && dy < y + h)
                expected = blend ? blend(colour, expected) : colour;
            assert(out[dy * W + dx] == expected);
        }
    }
    for(int i = 0; i < 6; i++) free(tables[i]);
    free(base); free(s);
    return 0;
}
'''

VIDEO = r'''
#include <assert.h>
#include <string.h>
#include <stdlib.h>
enum { PIXEL_32 = 1 };
typedef struct { int pixelformat; unsigned char *data; } screen_t;
static void convert(const screen_t *src, unsigned *fb, int w, int h) {
    if (src->pixelformat == PIXEL_32) {
BLOCK
    }
}
int main(void) {
    for(int n = 0; n <= 67; n++) {
        unsigned *in = malloc((size_t)n * 4 + 4), *out = malloc((size_t)n * 4 + 4);
        assert(in && out);
        for(int i = 0; i < n; i++) in[i] = (unsigned)rand() * 2654435761u;
        out[n] = 0x5a5a5a5au;
        screen_t s = { PIXEL_32, (unsigned char *)in };
        convert(&s, out, n, 1);
        for(int i = 0; i < n; i++) {
            unsigned v = in[i];
            assert(out[i] == (((v & 0xFF) << 16) | (v & 0xFF00) | ((v >> 16) & 0xFF)));
        }
        assert(out[n] == 0x5a5a5a5au);
        free(in); free(out);
    }
    return 0;
}
'''

SANITIZE = '-fsanitize=address,undefined'


class DrawFastPathTests(unittest.TestCase):
    def run_program(self, command, work, arguments=()):
        built = subprocess.run(command, text=True, capture_output=True, timeout=300)
        self.assertEqual(built.returncode, 0, built.stderr[-12000:])
        result = subprocess.run([str(work/'probe'), *arguments], env=sanitizer_environment(),
                                text=True, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr[-12000:])

    def test_every_profile_draws_the_plain_path_pixels(self):
        self.check_engines(PROGRAM, ('screen32.c', 'spritex8p32.c', 'pixelformat.c'))

    def test_every_profile_blends_a_box_as_pixel_by_pixel(self):
        self.check_engines(BOX, ('draw32.c', 'pixelformat.c'))

    def check_engines(self, program, units):
        compiler = shlex.split(os.environ.get('HOST_CC', 'cc'))
        pin = json.loads((ROOT/'src/pin.json').read_text())
        link = ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-Wl,--gc-sections']
        for engine in pin['engines']:
            build = engine['build']
            profiles = [p['build'].split('-')[0] for p in pin['profiles'] if p['engine'] == build]
            self.assertTrue(profiles, build)
            with self.subTest(engine=build), tempfile.TemporaryDirectory(prefix='draw-fast-') as temp:
                work = Path(temp)
                (work/'probe.c').write_text(program)
                source = ROOT/'src/engines'/build/'source'
                flags = ['-std=gnu99', '-O2', '-g', '-fcommon', '-fsigned-char', '-fno-strict-aliasing',
                         '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=' + build, SANITIZE,
                         '-ffunction-sections', '-fdata-sections',
                         '-I', str(source), '-I', str(source/'gamelib'),
                         '-I', str(ROOT/'src/port/libretro')]
                self.run_program([*compiler, *flags, str(work/'probe.c'),
                                  *[str(source/'gamelib'/name) for name in units],
                                  *link, '-lm', '-o', str(work/'probe')], work, profiles)

    def test_video_conversion_of_every_short_length(self):
        compiler = shlex.split(os.environ.get('HOST_CC', 'cc'))
        video = (ROOT/'src/port/libretro/video.c').read_text()
        start = video.index('{\n', video.index('if (src->pixelformat == PIXEL_32) {')) + 2
        block = video[start:video.index('} else if (src->pixelformat == PIXEL_16)', start)]
        with tempfile.TemporaryDirectory(prefix='draw-video-') as temp:
            work = Path(temp)
            (work/'probe.c').write_text(VIDEO.replace('BLOCK', block))
            self.run_program([*compiler, '-std=gnu99', '-O2', '-g', SANITIZE,
                              str(work/'probe.c'), '-o', str(work/'probe')], work)


if __name__ == '__main__':
    unittest.main()
