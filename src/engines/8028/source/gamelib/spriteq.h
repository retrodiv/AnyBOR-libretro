/* AnyBOR modification record: 2026-12-11.
 * Port maintained by retrodiv <retrodiv@proton.me>.
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> (original contributions).
 * These contributions are licensed under BSD-3-Clause; see LICENSE at the root.
 * Upstream code retains its original license and notices.
 * Declare the deferred release of script sprite and screen handles that the
 * drawing queue still refers to.
 * Existing changes recorded here; this is not their implementation date.
 * See MODIFICATIONS.md and docs/modifications/8028.md
 * at the source repository root. Original notices follow below.
 */

/*
 * OpenBOR - http://www.chronocrash.com
 * -----------------------------------------------------------------------
 * All rights reserved, see LICENSE in OpenBOR root for details.
 *
 * Copyright (c)  OpenBOR Team
 */

#ifndef	SPRITEQ_H
#define	SPRITEQ_H


#define			SFX_NONE		0
#define			SFX_REMAP		1
#define			SFX_BLEND		2
#define			SFX_SPECIAL		3

// Max layer values, used at debug performance menu
#define			LAYER_Z_LIMIT_MAX		1410065407
#define			LAYER_Z_LIMIT_BOX_MAX		0x540BE3FF



extern int  pixelformat;
// Sprite queueing and sorting
void spriteq_add_sprite(int x, int y, int z, int id, s_drawmethod *pdrawmethod, int sortid);
void spriteq_add_frame(int x, int y, int z, s_sprite *frame, s_drawmethod *pdrawmethod, int sortid);
void spriteq_add_dot(int sx, int sy, int z, int colour, s_drawmethod *pdrawmethod);
void spriteq_add_line(int sx, int sy, int ex, int ey, int z, int colour, s_drawmethod *pdrawmethod);
void spriteq_add_box(int x, int y, int width, int height, int z, int colour, s_drawmethod *pdrawmethod);
void spriteq_add_screen(int x, int y, int z, s_screen *ps, s_drawmethod *pdrawmethod, int sortid);
void spriteq_add_callback(int x, int y, int z, int sortid, void (*cb)(s_screen *screen, int x, int y, void *arg), void *arg);
void spriteq_draw(s_screen *screen, int newonly, int minz, int maxz, int dx, int dy);

// Quantity readouts.
int spriteq_get_sprite_count();
int spriteq_get_sprite_max();

void spriteq_lock();
void spriteq_unlock();
int  spriteq_islocked();

void spriteq_clear();

// Release script images once the queue no longer draws them.
void spriteq_release_after_draw(void *object, void *companion);
void spriteq_release_pending(int force);


#endif
