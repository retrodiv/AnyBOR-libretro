/*
 * FAB_EXT - native script extensions of the AnyBOR 8025-fab engine
 * ============================================================
 *
 * Generic helpers in C for script-driven OpenBOR mods, usable by any mod.
 * Compiled only into the
 * 8025-fab engine (-DFAB_EXT); every function name starts with "fab_" so no
 * existing mod is affected. This file is #included at the end of
 * openborscript.c (it uses the script variant and array internals);
 * fab_register_functions() is called by Script_LoadSystemFunctions().
 *
 * Reference: src/engines/8025/fab/README.md.
 *
 *   Profiler
 *     fab_profiler_enable(on)                 1: reset and start, 0: stop
 *     fab_profiler_report(n)             log the n script/native functions with
 *                                     the most self time
 *   Navigation map (free walkable area: z intervals per x column)
 *     fab_nav_load(path)              handle (cached per path) or 0
 *     fab_nav_unload(h)                 forget a map (the next load re-reads it)
 *     fab_nav_nearest_point(h, x, y, z, maxd, climb, out)
 *                                     nearest walkable point (out[0..2]); 1/0
 *     fab_nav_floor_height(h, x, y, z)       floor height under (x, z) at most 1
 *                                     above y; y when none
 *     fab_nav_trace_line(h, ax, az, bx, bz, y, step, out)
 *                                     march a -> b: 1 when blocked, out[0..1]
 *                                     = last walkable point (b when clear)
 *     fab_nav_set_patch(h, name, on)      switch a named patch
 *   Camera
 *     fab_camera_override(on, x, y)            1: the engine's scroll is replaced by
 *                                     (x, y) every frame (level position
 *                                     follows x, so spawns "at" still work);
 *                                     0: back to the engine's scrolling
 *   Post effects (32-bit screens; what is queued below the split z is
 *   graded, the rest - HUD, texts - is drawn on top unchanged)
 *     fab_grade_load(lut, curves)    a colour LUT file (N^3 RGB bytes, node
 *                                     (r,g,b) at ((b*N + g)*N + r)*3) applied
 *                                     before the bloom, and an optional
 *                                     per-channel table (3 x 256 bytes, R G B)
 *                                     applied after it ("" = none); 1/0
 *     fab_grade_enable(on, curves)          enable; curves 0 skips the table
 *     fab_bloom_set(intensity, threshold[, spread])
 *                                     Bloom (high quality,
 *                                     2 blur iterations, spread 2.5 by
 *                                     default, Add); intensity 0 = off
 *     fab_flare_set(intensity, threshold, saturation, r, g, b, a, stretch)
 *                                     the Bloom's anamorphic lens flare
 *                                     (lensflareMode Anamorphic: horizontal
 *                                     streaks of the bright parts, tinted by
 *                                     flareColorA x a x intensity, added to
 *                                     the bloom); intensity 0 = off;
 *                                     fab_grade_load turns it off
 *     fab_grade_set_split_z(z)            sprite-queue z where the grading stops
 *                                     (default HUD_Z)
 *     fab_cinematic_set(vig, darkness, sharpness, contrast, red, density, box, aspect)
 *                                     the duel's bullet time after the bloom
 *                                     : contrast vignette
 *                                     (vig 1, centre (0.71, 0.5), green/blue
 *                                     coeff 1, edge 0), letterbox
 *                                     (box 1, black, aspect), photo filter
 *                                     colour (1, 0.5, 0.2) at
 *                                     density (> 0.01), and the lo-fi palette
 *                                     with it; all 0 = off
 *   fab_pad_rumble(port, msec)            the pad of port vibrates msec ms (Input_PLAYER.
 *                                     VibrateGamepad), when its rumble option is on
 *     fab_cinematic_load_palette(lut, amount)    the lo-fi palette table: a 16^3 RGB file
 *                                     (node order as above), point sampled
 */

#include <time.h>
#include <math.h>
#include "fab/fab_prof.h"

#include "png.h"

/* The modules (one translation unit with openborscript.c: they share its internals) */
#include "fab/fab_helpers.c"
#include "fab/fab_profiler.c"
#include "fab/fab_nav.c"
#include "fab/fab_camera.c"
#include "fab/fab_postfx.c"
#include "fab/fab_scroll.c"
#include "fab/fab_fx.c"
#include "fab/fab_register.c"
