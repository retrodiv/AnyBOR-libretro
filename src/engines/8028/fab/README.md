# FAB: native script extensions for the OpenBOR engine

FAB is a set of C functions that OpenBOR scripts can call. They exist for
script-driven mods: mods whose logic (AI, physics, camera, effects) runs in
OpenBOR script every frame, where the interpreter is too slow for work such
as path finding or per-pixel effects. Every function is generic: nothing in
it depends on a particular game, and a mod uses only what it calls.

They are meant for script-heavy mods, where the game logic is OpenBOR script
and the interpreter is the bottleneck.

## Visual inspiration and implementation

The graphical extensions in FAB were inspired by the visual style of a
well-known Western-themed video game, using gameplay footage as a visual
reference for the appearance and behaviour of its effects.

The graphical effect implementations were written independently from
scratch in C, without using the original game's source code, shaders or
disassembled code. The visual reference informed the desired appearance,
rather than providing an implementation.

FAB exposes reusable, configurable graphical functions for OpenBOR mods.
Mod authors can supply their own parameters, textures, lookup tables and
other effect inputs to create different visual styles.

The provenance and licensing of any assets supplied by a mod are separate
from the implementation of the FAB module.

## What changes for existing mods

Nothing:

* every function is named `fab_*`, a prefix no stock builtin uses, so no
  existing script calls them;
* the engine hooks below do nothing until a script calls the matching
  function (the camera, the post effects, the scrolling backgrounds and the
  profiler are off by default);
* the one change that applies to every mod, skipping the platform scans,
  returns exactly what the scans would return (see below).

The module is compiled into every build of the 8028 engine, but it is only
reachable in the `8028-fab` profile: the functions are registered, and the
engine hooks act, only when `obor_profile_is_fab()` is true. In every other
profile the engine behaves as the stock one.

## Files and hooks

* `fab.c`: the module's entry point; `#include`d at the end of `openborscript.c` (it
  uses the script variant and array internals) and in turn includes the parts:
  `fab_helpers.c` (argument and return helpers), `fab_profiler.c`, `fab_nav.c`
  (navigation map), `fab_camera.c` (camera override), `fab_postfx.c` (screen effects),
  `fab_fx.c` (procedural pixel effects of scroll pieces), `fab_scroll.c`
  (scrolling backgrounds) and `fab_register.c` (the builtin list).
* `fab_prof.h`: the profiler's hooks for the interpreter.
* Hooks in stock files, all guarded by the profile (or inactive until a
  `fab_*` function is called):
  * `source/openborscript/index.c`: `fab_register_functions()` adds the
    functions to the builtin list (`Script_LoadSystemFunctions`);
  * `source/scriptlib/Interpreter.c`: profiler enter/leave around function
    calls (`FAB_PROF_ENTER` / `FAB_PROF_LEAVE`, empty while it is off);
  * `source/scriptlib/ImportCache.c`: names of imported script functions,
    for the profiler's report;
  * `openbor.c`: `fab_camera_apply()` after `update_scroller()`; the post
    effects split the final `spriteq_draw()` in two; the platform counter;
  * `source/gamelib/spriteq.c` / `.h`: a queue entry that calls a C function
    at its place in the depth order (`spriteq_add_callback`), used by the
    scrolling backgrounds; the entry keeps its size, the function pointer
    is stored in its existing parameter array.

## Choosing this engine

A pak that calls `fab_*` functions needs the engine that contains this module
(in AnyBOR, the `8028-fab` profile).

## Engine change: no platform scans without platforms

`check_edge()` (called from `check_gravity()` for every entity on the
ground, every frame) runs four `checkbase()` and four
`check_platform_between()`, each a scan of the whole entity list: eight
O(entities) scans per entity, O(entities²) per frame. A mod with many
entities and no `platform` in any model pays all of it for nothing. In
the `8028-fab` profile, model loading counts the animations that get platform data (the
only place `animation->platform` is allocated); while the count is 0 every
`check_platform*()` returns NULL at once, which is exactly what the scan
would find. Mods that use platforms are unaffected.

Measured on a test level with many entities (headless, in-game fights):
about 18 fps before, 120-150 fps after.

## Using them from a script

```c
void main()
{
    void out = array(2);
    int h = fab_nav_load("data/levels/street/walkmap.txt");

    /* first corner of the path from the hero to the exit */
    if (fab_nav_find_path(h, hx, hz, exitx, exitz, 0.0, out))
    {
        /* walk toward (get(out, 0), get(out, 1)) */
    }
    free(out);
}
```

Arrays passed as `out` are filled by the function (the caller allocates
and frees them); a function that cannot do its work returns 0 and leaves
the game running.

## Functions

### Profiler

| Function | Description |
| --- | --- |
| `fab_profiler_enable(on)` | `1`: reset the counters and start; `0`: stop |
| `fab_profiler_report(n)` | print to the log the `n` functions (script or native) with the most self time: self ms, total ms, calls, µs per call |

While the profiler is on, a native function that fails (the interpreter's
"Script function 'x' returned an exception") also prints the script call
stack, outermost first (`script stack (fab_profiler_enable): a > b > c`).

Script functions are named from the import cache (`script@<address>` for
functions of the calling script itself).

### Navigation map

A free walkable area as z intervals per x column, with a floor height per
interval (linear: slopes, stairs) and named patches that remove parts of it
(obstacles that appear or go away). File format:

```
grid <x0> <z0> <cell> <columns>
col <index> <n> <z0> <z1> <y0> <y1> [...]      n intervals of column index
patch <name> <box|disc> <cx> <cz> <a> <b> <cos> <sin> <ylo> <yhi> <on>
end
```

Column `i` covers `x0 + i·cell … x0 + (i+1)·cell`; an interval is walkable
from `z0` to `z1` (cell centres ± half a cell), floor `y0 → y1`. A box patch
covers `|u| ≤ a, |w| ≤ b` in the frame rotated by `(cos, sin)` about Y, a
disc patch the radius `a`; either removes the floor points whose height is
in `[ylo, yhi]` while it is on. Units are whatever the mod uses.

| Function | Description |
| --- | --- |
| `fab_nav_load(path)` | load a map from the pak; returns a handle (the same one for the same path), 0 on error |
| `fab_nav_unload(h)` | forget a map (patches back to their file state on the next load) |
| `fab_nav_nearest_point(h, x, y, z, maxd, climb, out)` | nearest walkable point within `maxd`; distance = plan distance plus the height difference beyond `climb`; writes `out[0..2]` = x, y, z; returns 1 or 0 |
| `fab_nav_floor_height(h, x, y, z)` | floor height under (x, z): the highest at most 1 above `y`; `y` when there is none |
| `fab_nav_trace_line(h, ax, az, bx, bz, y, step, out)` | march from a to b in `step` units; returns 1 when the way is blocked; `out[0..1]` = last walkable point (b when clear) |
| `fab_nav_set_patch(h, name, on)` | switch every patch of that name; returns 1 if found |
| `fab_nav_find_path(h, ax, az, bx, bz, y, out [, by])` | the first corner of a shortest walkable path from a to b, as a navigation agent follows it: A* on the map's cells (8 neighbours) within 20 units around both points, then the farthest path cell seen in a straight line from a. A point off the map is first moved to its nearest walkable point; an answer equal to a itself (a point on the edge of two columns) is never given. Writes `out[0..1]`; returns 1 when a path exists (out = b itself when the way is clear), 0 when there is none (out = b). With `by`, b stands on the floor at height `by` (a balcony over the floor a stands on, reached by its stairs): the search keeps two floors per cell and ends on b's floor (within 1.5 units of `by`). The answer is cached while a and b stay in their cells |

### Camera

| Function | Description |
| --- | --- |
| `fab_camera_override(on, x, y)` | `1`: the engine's scroll position is set to (x, y) pixels every frame, after the engine's own scrolling; the level position follows x, so `at` spawns still work; `0`: back to the engine's scrolling |

### Game

| Function | Description |
| --- | --- |
| `fab_quit_game()` | quits the game (a main menu's QUIT): the engine shuts down as on exit (save file, logs), then the frontend closes the core (`RETRO_ENVIRONMENT_SHUTDOWN`); never returns |
| `fab_pad_rumble(port, msec)` | the pad of player `port` (0-3) vibrates for `msec` milliseconds through the libretro rumble interface, when the player's rumble option is on; a later call replaces a running one; `msec` 0 stops it |

### Post effects

A colour grade and a bloom applied to the 32-bit screen of a running level
(not during the pause menu). The sprite queue is drawn in two parts: what
lies below the split z is drawn, graded, then the rest (HUD, script texts)
is drawn on top unchanged. Nothing happens until a script enables it, so
other mods are not affected.

| Function | Description |
| --- | --- |
| `fab_grade_load(lut, curves)` | `lut`: a file of N³ RGB bytes (any N up to 256), node (r, g, b) at byte `((b·N + g)·N + r)·3`, looked up trilinearly before the bloom (results cached per colour); `curves`: an optional file of 3 × 256 bytes (R, G, B tables) applied after the bloom, `""` for none. Returns 1 on success |
| `fab_grade_enable(on, curves)` | enable / disable; `curves` 0 skips the tables (e.g. a scene where the game disables its curves) |
| `fab_bloom_set(intensity, threshold, spread, widening)` | bloom (high quality, 2 blur iterations, additive): 4×4 max to a quarter-size image, [1, 2, 1] tent, `max(c − threshold, 0)`, two cumulative 9-tap blurs combined with max, tent, two bilinear 2× upsamples, `+ intensity ·` the result. Intensity 0 turns it off; `spread` is the blur's tap distance (2.5 is the engine's high quality setting), `widening` how much wider the second blur is than the first (1.25) |
| `fab_flare_set(intensity, threshold, saturation, r, g, b, a, stretch)` | the bloom's anamorphic lens flare: horizontal streaks of the parts brighter than `threshold`, desaturated by `saturation`, stretched by `stretch`, tinted by (r, g, b) × a × intensity and added to the bloom. Intensity 0 turns it off; `fab_grade_load` turns it off too |
| `fab_grade_load_final(lut)` | a second N³ table applied after the bloom and the target time look (same format as `fab_grade_load`); `""` clears it |
| `fab_vignette_set(on, cx, cy, sharp, dark, contrast, kr, kg, kb, edge)` | contrast vignette after the post table, static weights per pixel; `on` 0 turns it off |
| `fab_grade_set_split_z(z)` | sprite-queue z where the grading stops (default `HUD_Z`) |
| `fab_cinematic_set(vig, darkness, sharpness, contrast, red, density, box, aspect, cx, cy, fr, fg, fb)` | a "target time" look after the bloom: a contrast vignette (`vig` 1; `darkness`, `sharpness`, `contrast`, `red` its red coefficient) centred at (`cx`, `cy`) (0..1 of the screen, y up), black letterbox bars to `aspect` (`box` 1), a photo filter tinted (`fr`, `fg`, `fb`) at `density` (above 0.01) and the `fab_cinematic_load_palette` palette with it. All of the first eight 0 turns it off. All 13 arguments are required |
| `fab_cinematic_load_palette(lut, amount)` | the palette used by `fab_cinematic_set`: a 16³ RGB file (same node order as `fab_grade_load`), point sampled, mixed in by `amount` (0..1, required) |
| `fab_dissolve_set(fade, time, noise, jagged, smear, stretch)` | a dissolve to black over the graded frame: a jagged edge sweeps from the left to the right as `fade` (0..1) grows; left of the edge the frame is black, just right of it the picture is smeared sideways, then it is normal. The edge is bent by a noise table (`noise`: 512 × 512 bytes, top row first, loaded once; `""` keeps the loaded one) that drifts with `time` (seconds). `jagged` is how far the noise bends the edge, `smear` the width of the smeared band, `stretch` how far the smear reaches back to the edge, all as fractions of the screen width. `fade` 1 is all black, 0 turns it off; returns 1 when the noise table is loaded. All six arguments are required |
| `fab_grayscale_set(amount)` | grayscale after the grading and the bloom: `rgb = lerp(rgb, 0.299 r + 0.587 g + 0.114 b, amount)`, below the z split; works with the grading off (the frame is then only greyed); 0 = off |

Cost: about 3.5 ms per 640×360 frame on the build machine (one thread).

The visual parameters of these functions are controlled by the calling
script. Where arguments are required, a call with too few arguments fails
with a script error. Optional arguments and their defaults are documented
in the function table above.

What stays fixed is the shape of the formulas: the vignette's falloff is
a smoothstep of
`(distance·(sharpness + darkness) − 0.8) / (sharpness·0.799 − 0.8)`, the
filter's luminance weights are 0.222, 0.707 and 0.071, and the bloom's blur
has the tap offsets 0, 1, 2, 3, 5 with the weights 0.225, 0.15, 0.11, 0.075
and 0.0525.

### Scrolling backgrounds

Endless scrolling backgrounds (layers of sprites moving left at their own
speed, each sprite moved to the right again when it leaves the camera on the
left, the "recycler"), drawn by the core: the images are RGBA PNGs blitted
with per-pixel alpha on the 32-bit screen (the engine's own sprites are
8-bit indexed), each at its place in the sprite queue. One scroll file is
loaded at a time.

```
level <x0> <top>                        world x of the level picture's column 0, y + z of its row 0
image <n> <file>                        RGBA PNG of the pak
layer <index> <owner> <pad> "<path>"    owner: the recycler shown with it (-1: always shown)
recycler <index> <active> <margin> <n> <layer> <v> ... "<path>"
piece <layer> <image> <col> <row> <depth> <blend> <order> <group> <x> <half width> <on> [<alpha>] "<path>"
uv <px per second> "<path>"
fx <kind> <image> <p0> ...                the previous piece drawn by a procedural effect
anim <index> <layer> <frames> <fps> "<root>"
apiece <anim> <depth> <blend> <order> <group> <on> <image:col:row | -> ... "<path>"
emitter <owner> <x> <y> <z> <depth> <dx> <dy> <dz> <ux> <uy> <uz> <vx> <vy> <vz> <radius> <rate>
        <life> <speed> <width> <length> <alpha min> <alpha max> "<path>"
end
```

Units: 20 pixels per world unit, y up, screen row = 20 · (top − (y + z)).
Every frame an active recycler moves each of its layers by `dt · v`, then
every piece of the layer whose world x is left of the camera's left edge
− margin − half width − pad moves right by 32 + 2 · margin + half width +
pad (the camera is 32 units wide). A piece is drawn when it is on and its
layer's owner is active (or it has none): group 0 below the level's
bglayers (z `MIN_INT`, file order), group 1 at its depth (sorted with the
entities), group 2 below the fglayers (`FRONTPANEL_Z`); blend 0 alpha, 1
additive, 2 multiply (the image is the multiplier), 3 multiply by
lerp(1, colour, image alpha × piece alpha) (`Particles/Multiply`). An emitter
(shown with its owner) starts `rate` particles per second on the disc of
`radius` around (x, y, z) (axes u, v), moves them along d at `speed` for
`life` seconds and draws each as a white horizontal streak `length` long
back along d, `width` thick, alpha random in [min, max], at its depth.

An animated piece (`apiece`) has one image per frame of its `anim` (a baked
animation clip; `-` hidden): frame 0 is the rest pose, drawn when the piece
is on, the others are drawn as the clip shows them; it is on the anim's
layer. A piece's alpha (default 1) scales its image's alpha.

A `uv <px per second> "<path>"` line (after the pieces) makes the pieces at
or below the path scroll their image left at that speed, wrapping: a
material whose texture offset moves with time (time is the game seconds
of `fab_scroll_update`).

An `fx` line (after a piece) draws that piece with a procedural effect,
per pixel on the 32-bit screen (point sampling, time = the seconds since the
file was loaded). The three kinds below are samples: they show how an effect
is written and are usable as they are, and a mod or an engine build can add
effects of its own.

An effect is one C function in `fab_fx.c` that draws the piece's rectangle
into the screen from its images and its parameter list (up to 32 numbers
on the `fx` line, changed at run time with `fab_scroll_set_effect_param`);
to add one, write `fab_fx_draw_<name>()` like the existing ones, give it the
next kind number in `fab_sc_fx()` and document its parameters here.

A line must give every parameter of its kind (7 for the sea, 18 for the
debris, 3 for the sky); a line with fewer is refused when the file is loaded
and the piece is drawn plainly.

The effects are independently written implementations based on visual
descriptions of their intended appearance and on the data carried by their
input textures. See "Visual inspiration and implementation" above for
further information about the development approach.

| kind | effect | the piece's image | `<image>` (flow texture) | parameters |
| --- | --- | --- | --- | --- |
| 1 | sea: a tile that slides sideways and is bent by a flow texture | the tile (repeat) | the flow texture (repeat, same size) | p0 slide offset as a fraction of the tile width (set by `fab_scroll_set_effect_param`), p1 wave speed in radians per second, p2 sideways push at full flow strength in pixels, p3 vertical push in pixels, p4 wave phase added per screen pixel of x, p5 speed of the vertical wave relative to the sideways one, p6 its phase offset |
| 2 | floating debris: a sprite that sways with the waves | the sprite | the flow texture region (same size, clamped): blue = sway strength, red 1 and green 0 = under the water, not drawn | p0 sway amplitude, p1 sway frequency, p2-3 the drawn rectangle (w, h), p4-9 its pixel centre → image pixel (affine), p10-15 image pixel → uv (affine), p16 wave phase added per sprite row, p17 factor from the amplitude to world units |
| 3 | sky with dawn: a night sky with a moon, a day sky and a sun cross-faded | the night sky (point, repeat) | the moon (point, clamp) | p0 dawn 0..1 (set by `fab_scroll_set_effect_param`), p1 image of the day sky (bilinear, repeat), p2 of the sun (bilinear, clamp) |

The sea's static per-texel terms are computed once; its output is opaque,
the debris' premultiplied. Only the debris' waterline texels run the effect:
those far from any flow data are copied, those under the water are skipped.
The sky (opaque, the piece's alpha blends it) is rendered into a cache when
the dawn value changes.

| Function | Description |
| --- | --- |
| `fab_scroll_load(path)` | load a scroll file (`""` unloads); the same path again resets it (layers back, recyclers to their file state); returns 1 on success |
| `fab_scroll_set_recycler_active(path, on)` | switch a recycler (its object's active state); 1 if found |
| `fab_scroll_set_visible(path, on)` | show / hide every piece at or below that object path; returns the count |
| `fab_scroll_set_offset(path, dx, dy)` | draw a layer moved by (dx, dy) world units (a rigid layer no recycler moves, e.g. a shaking vehicle) |
| `fab_scroll_set_clip_time(root, t)` | the clip of an animated root at t seconds (frame 1 + t · fps, the last one held); t < 0: the rest pose (frame 0); 1 if found |
| `fab_scroll_set_alpha(path, a)` | the opacity (0…1) of every piece at or below that object path (the image's alpha × a); returns the count |
| `fab_scroll_set_texture_shift(path, px)` | the image of every piece at or below that path drawn shifted left by px, wrapping (set by hand; a `uv` line moves it by itself); returns the count |
| `fab_scroll_set_effect_param(path, k, value)` | parameter k of the effect of every fx piece at or below that path (the sea slide offset or the sky dawn: k 0); returns the count |
| `fab_scroll_update(dt, camleft)` | once per frame: move and recycle (camleft: world x of the screen's left edge), then queue the shown pieces |
