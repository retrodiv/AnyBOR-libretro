/* AnyBOR modification record: 2026-12-14.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Match drawing-method typedef alignment to packed owning records without
 * changing fields, offsets or sizes. Preserve native integer or floating
 * rotation storage by profile, with unchanged slot size and typed script,
 * parser, mirror, copy and raster access. Bound integer rotation results and
 * initial trigonometric table indices. Declare the in-place multiply blend
 * lookup and the targets that use it.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/4086.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.chronocrash.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c) 2004 - 2014 OpenBOR Team
 */

#ifndef GAMELIB_TYPES_H
#define GAMELIB_TYPES_H

#ifndef TRANSPARENT_IDX
#define		TRANSPARENT_IDX		0x00
#endif

#define	ANYNUMBER		 2

#if SYMBIAN
#pragma pack(4)
#elif DOS || SDL
#pragma pack(push,4)
#endif

#define PIXEL_8          0
#define PIXEL_x8         1
#define PIXEL_16         2
#define PIXEL_32         4


#define BLEND_SCREEN     0
#define BLEND_MULTIPLY   1
#define BLEND_OVERLAY    2
#define BLEND_HARDLIGHT  3
#define BLEND_DODGE      4
#define BLEND_HALF       5

#define MAX_BLENDINGS    6
/*
#define _copy24bitp(pd, ps) (pd)[0] = (ps)[0]; (pd)[1] = (ps)[1]; (pd)[2] = (ps)[2];
#define _copy24bit(pd, v) (pd)[0] = ((unsigned char*)(&(v)))[0]; (pd)[1] = ((unsigned char*)(&(v)))[1]; (pd)[2] = ((unsigned char*)(&(v)))[2];
*/
extern int pixelformat;
extern int screenformat;
// in bitmap.c
extern int pixelbytes[(int)5];

#define PAL_BYTES (screenformat==PIXEL_8?768:(pixelbytes[(int)screenformat]*256))

// Define fixed-size integer types - these used to be in gfxtypes.h
// TODO: use these for throughout the engine where fixed-length types are needed
#if PSP
#include "psptypes.h"
#elif WII
#include "gctypes.h"
#elif ((__STDC_VERSION__ >= 199901L) || (defined(__GNUC__) && (__GNUC__ >= 3))) && (!defined(DC))
#include <stdint.h>
typedef int8_t s8;
typedef uint8_t u8;
typedef int16_t s16;
typedef uint16_t u16;
typedef int32_t s32;
typedef uint32_t u32;
typedef int64_t s64;
typedef uint64_t u64;
#else // MSVC - no C99 support :(
typedef signed char s8;
typedef unsigned char u8;
typedef signed short s16;
typedef unsigned short u16;
typedef signed int s32;
typedef unsigned int u32;
typedef signed long long s64; // FIXME: not sure if this will have the correct length in MSVC 64-bit mode
typedef unsigned long long u64;
#endif

// Define the "bool" type and standard values for "true" and "false"
#if (__STDC_VERSION__ >= 199901L) || (defined(__GNUC__) && (__GNUC__ >= 3))
#include <stdbool.h>
#else // MSVC again... :(
#if !defined(bool)
#define bool s8
#endif
#if !defined(true) && !defined(false)
#define true 1
#define false 0
#endif
#endif

//scr
#define screen_magic ((int)0x726373)

typedef struct
{
    int magic;
    int	width;
    int	height;
    int pixelformat;
#if PSP
    int dummy[3]; //temporary debug values
#endif
    unsigned char *palette;
    unsigned char data[ANYNUMBER];
} s_screen;


typedef struct
{
    int	width;
    int	height;
    int	planar;
    int	banked;		// Still unused
    unsigned char 	*data;
} s_vram;


//bmp
#define bitmap_magic ((int)0x706d62)

typedef struct
{
    int magic;
    int	width;
    int	height;
    int pixelformat;
#if PSP
    int dummy[3]; //temporary debug values
#endif
    unsigned char *palette;
    unsigned char data[ANYNUMBER];
} s_bitmap;

//spr
#define sprite_magic ((int)0x727073)

typedef struct spritestruct
{
    int magic;
    int	centerx;
    int	centery;
    int offsetx;
    int offsety;
    int srcwidth;
    int srcheight;
    int	width;
    int	height;
    int pixelformat;
    struct spritestruct *mask;
    unsigned char *palette;
    int data[ANYNUMBER];
} s_sprite;

struct sprite_list
{
    char *filename;
    s_sprite *sprite;
    int ref;
    struct sprite_list *next;
};
typedef struct sprite_list s_sprite_list;

typedef struct
{
    s_sprite_list *node;
    int  centerx;
    int  centery;
} s_sprite_map;

void set_blendtables(unsigned char *tables[]); // set global blend tables for 8bit mode

typedef unsigned char (*transpixelfunc)(unsigned char *table, unsigned char src, unsigned char dest);
typedef unsigned short (*blend16fp)(unsigned short, unsigned short);
typedef unsigned (*blend32fp)(unsigned, unsigned);

blend16fp getblendfunction16(int alpha);
blend32fp getblendfunction32(int alpha);

extern blend16fp blendfunctions16[MAX_BLENDINGS];
extern blend32fp blendfunctions32[MAX_BLENDINGS];
extern unsigned char *blendtables[MAX_BLENDINGS];

/* In-place multiply lookup, on the targets where it was measured. */
#if defined(__x86_64__) || defined(__aarch64__) || (defined(__riscv) && __riscv_xlen == 64)
#define OBOR_MULTIPLY_LUT 1
#else
#define OBOR_MULTIPLY_LUT 0
#endif

/* Keeps the sprite loops inside putsprite_x8p32() under Clang, which
   stops inlining them once the multiply calls are added. */
/* Sprites skip the lookup on Apple: there the added calls made the flipped
   screen blend about 1.5 times slower. */
#if OBOR_MULTIPLY_LUT && !defined(__APPLE__)
#define OBOR_MULTIPLY_SPRITES 1
#else
#define OBOR_MULTIPLY_SPRITES 0
#endif

#if defined(__clang__) && OBOR_MULTIPLY_SPRITES
#define OBOR_KEEP_INLINE inline __attribute__((always_inline))
#else
#define OBOR_KEEP_INLINE
#endif

/* Multiply blend with its table looked up in place: the same value as
   blend_multiply32() whenever that function reads blendtables[BLEND_MULTIPLY]. */
unsigned blend_multiply32(unsigned color1, unsigned color2);
static inline unsigned multiply32_lut(const unsigned char *tbl, unsigned color1, unsigned color2)
{
    unsigned high = tbl[((color1 & 0xFF0000) >> 8) | ((color2 >> 16) & 0xFF)];
    unsigned mid = tbl[(color1 & 0xFF00) | ((color2 & 0xFF00) >> 8)];
    unsigned low = tbl[((color1 & 0xFF) << 8) | (color2 & 0xFF)];
    return (high << 16) | (mid << 8) | low;
}
extern unsigned channelr, channelg, channelb, tintmode, tintcolor;
extern int usechannel;
extern int useclip, clipx1, clipx2, clipy1, clipy2;
extern blend16fp tint16fp1, tint16fp2;
extern blend32fp tint32fp1, tint32fp2;

unsigned short colour16(unsigned char r, unsigned char g, unsigned char b);
unsigned colour32(unsigned char r, unsigned char g, unsigned char b);

#if 0
void u8revcpy(unsigned char *pa, const unsigned char *pb, unsigned len);
void u8revpcpy(unsigned char *pa, const unsigned char *pb, unsigned char *pp, unsigned len);
void u8pcpy(unsigned char *pa, const unsigned char *pb, unsigned char *pp, unsigned len);

void u16revpcpy(unsigned short *pdest, const unsigned char *psrc, unsigned short *pp, unsigned len);
void u16pcpy(unsigned short *pdest, const unsigned char *psrc, unsigned short *pp, unsigned len);

void u32revpcpy(unsigned *pdest, const unsigned char *psrc, unsigned *pp, unsigned len);
void u32pcpy(unsigned *pdest, const unsigned char *psrc, unsigned *pp, unsigned len);
#endif

typedef struct
{
    union
    {
        int amplitude;
        float beginsize;
    };
    union
    {
        float wavelength;
        float endsize;
    };
    int wavetime;
    union
    {
        float wavespeed;
        int	perspective;
    };
    int watermode;
} water_transform;

typedef struct
{
    unsigned char *table;
    void *fp;
    unsigned fillcolor;
    int flag;
    int alpha;
    int remap;
    int flipx;
    int flipy;
    int transbg;
    int fliprotate; // entity only, whether the flip is affected by the entity's facing(not the sprite's flip )
    union
    {
        int rotate;
        float obor_rotate;
    }; // Native integer or floating rotation, without changing its slot.
    int scalex;
    int scaley;
    int shiftx;
    int centerx;   // shift centerx
    int centery;   //shift centery
    int xrepeat;
    int yrepeat;
    int xspan;
    int yspan;
    unsigned channelr;
    unsigned channelg;
    unsigned channelb;
    unsigned tintmode; //tint the sprite with color
    unsigned tintcolor;
    //unsigned clipmode; //0 sprite clip, 1 center,  2 screen clip
    int clipx;
    int clipy;
    int clipw;
    int cliph;
    water_transform water;
} s_drawmethod
#ifdef LIBRETRO
    /* Match packed owning records without changing fields or their offsets. */
    __attribute__((aligned(4)))
#endif
;
extern const s_drawmethod plainmethod;
void drawmethod_global_init(s_drawmethod *drawmethod);

typedef enum
{
    gfx_screen,
    gfx_bitmap,
    gfx_sprite
} gfx_type;


typedef struct
{
    union
    {
        s_screen *screen;
        s_sprite *sprite;
        s_bitmap *bitmap;
        void      *handle;
    };
} gfx_entry;


typedef struct
{
    short hRes;        // Horizontal Resolution
    short vRes;		 // Vertical Resolution
    short hShift;	     // Offset for X-Axis Text
    short vShift;	     // Offset for Y-Axis Text
    short dOffset;	 // Offset for Debug Text
    short shiftpos[4];
    char filter;
    char mode;
    char pixel;
    float hScale;    // Multiplier for X-Axis
    float vScale;    // Multiplier for Y-Axis

} s_videomodes;

#if SYMBIAN
#pragma pack(0)
#elif DOS || SDL
#pragma pack(pop)
#endif

/* Native rotation storage changes independently of its four-byte slot. */
extern u32 obor_profile_build;
static inline double obor_drawmethod_rotation(const s_drawmethod *method)
{
    return obor_profile_build >= 4187 ? (double)method->obor_rotate : (double)method->rotate;
}
static inline int obor_drawmethod_store_rotation(s_drawmethod *method, double rotation)
{
    if(obor_profile_build >= 4187)
    {
        method->obor_rotate = (float)rotation;
        return 1;
    }
    if(!(rotation > -2147483649.0 && rotation < 2147483648.0)) return 0;
    method->rotate = (int)rotation;
    return 1;
}
static inline int obor_drawmethod_rotation_integer(const s_drawmethod *method, int *rotation)
{
    if(obor_profile_build >= 4187)
    {
        double value = (double)method->obor_rotate;
        if(!(value > -2147483649.0 && value < 2147483648.0)) return 0;
        *rotation = (int)value;
    }
    else *rotation = method->rotate;
    return 1;
}
static inline int obor_drawmethod_normalize_rotation(s_drawmethod *method)
{
    int rotation;
    if(!obor_drawmethod_rotation_integer(method, &rotation)) return 0;
    return obor_drawmethod_store_rotation(method, (rotation % 360 + 360) % 360);
}
static inline void obor_drawmethod_mirror_rotation(s_drawmethod *method)
{
    if(obor_profile_build >= 4187) method->obor_rotate = 360 - method->obor_rotate;
    else
    {
        s64 rotation = 360 - (s64)method->rotate;
        if(rotation > 2147483647) rotation -= (s64)4294967296LL;
        method->rotate = (int)rotation;
    }
}
static inline void obor_drawmethod_copy_rotation(s_drawmethod *destination, const s_drawmethod *source)
{
    if(obor_profile_build >= 4187) destination->obor_rotate = source->obor_rotate;
    else destination->rotate = source->rotate;
}

#endif



