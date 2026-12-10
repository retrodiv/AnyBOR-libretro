/*
 * fab/fab_fx.c - Procedural pixel effects of scroll pieces: sea, floating
 * debris and dawn sky.
 * Part of fab.c: #included by it, not compiled on its own.
 *
 * Original implementation, written from a description of how each effect
 * looks and from the data its textures carry (fab/README.md, "fx lines"),
 * not from any shader code. The three kinds:
 *
 *   1 sea      a tile that slides sideways (parameter 0) while a flow texture
 *              bends it: the texture's red and blue channels say how far and
 *              in which direction a texel is pushed, green is its phase.
 *   2 debris   a sprite that bobs with the waves: the flow texture marks the
 *              texels that sway (blue is the strength), red 1 / green 0 marks
 *              the part under the water, which is not drawn.
 *   3 sky      a night sky with a moon, a day sky and a sun cross-faded by the
 *              dawn parameter.
 *
 * Every effect draws the pieces' texels with point sampling (pixel art)
 * except the day and sun layers of the sky, which are smooth gradients.
 *
 * These three are samples of what the hook allows: an effect is a function
 * that draws a piece's rectangle into the 32-bit screen from the piece's
 * images and its parameter list ("fx" line, fab_scroll_set_effect_param).
 * To add an effect of your own, write fab_fx_draw_<name>() like the ones
 * below, give it the next kind number in fab_sc_fx() and document its
 * parameters in fab/README.md. Everything that tunes an effect is a
 * parameter the scroll file must give: an "fx" line with too few is refused
 * when the file is loaded (fab_scroll.c), so nothing is assumed here.
 */


/* ------------------------------------------------------------ helpers */

#define FAB_FX_WAVE_TABLE_SIZE 1024

static float fab_fx_wave_table[FAB_FX_WAVE_TABLE_SIZE + 1];
static int fab_fx_wave_table_ready;

static const float FAB_FX_TWO_PI = 6.28318531f;

/* floor() of a float as an int, without the library call: the effects need
   one per texel. Equal to (int)floorf(value) for every value in int range. */
static int fab_fx_floor_to_int(float value)
{
    const int truncated = (int)value;

    return truncated - (value < (float)truncated);
}

/* sin() of an angle in radians from a table with linear interpolation: the
   effects need a few million per frame and need no more than 1/1024 of a turn */
static float fab_fx_wave(float radians)
{
    float turns, position, fraction;
    int index;

    if(!fab_fx_wave_table_ready)
    {
        int i;

        for(i = 0; i <= FAB_FX_WAVE_TABLE_SIZE; i++)
        {
            fab_fx_wave_table[i] = sinf(FAB_FX_TWO_PI * (float)i / FAB_FX_WAVE_TABLE_SIZE);
        }
        fab_fx_wave_table_ready = 1;
    }
    turns = radians * (1.0f / FAB_FX_TWO_PI);
    turns -= floorf(turns);
    position = turns * FAB_FX_WAVE_TABLE_SIZE;
    index = (int)position;
    fraction = position - (float)index;
    return fab_fx_wave_table[index] + (fab_fx_wave_table[index + 1] - fab_fx_wave_table[index]) * fraction;
}

/* a coordinate wrapped into [0, size): "repeat" addressing. The common case,
   a coordinate at most one image away, avoids the division. */
static int fab_fx_wrap(int value, int size)
{
    if(value >= 0 && value < size)
    {
        return value;
    }
    if(value >= size && value < 2 * size)
    {
        return value - size;
    }
    value %= size;
    return value < 0 ? value + size : value;
}

/* a coordinate limited to [0, size - 1]: "clamp" addressing */
static int fab_fx_clamp_int(int value, int size)
{
    return value < 0 ? 0 : (value >= size ? size - 1 : value);
}

/* a value limited to [0, 1] */
static float fab_fx_saturate(float value)
{
    return value < 0.0f ? 0.0f : (value > 1.0f ? 1.0f : value);
}

/* the four bytes (r, g, b, a) of the texel at (x, y), which must be inside the image */
static const unsigned char *fab_fx_texel(const fab_sc_image *image, int x, int y)
{
    return image->px + ((size_t)y * image->w + x) * 4;
}

/* the first byte of screen row `screen_y` at column `left` (32-bit screen) */
static unsigned char *fab_fx_screen_pixel(s_screen *screen, int left, int screen_y)
{
    return (unsigned char *)screen->data + ((size_t)screen_y * screen->width + left) * 4;
}

/* one byte of the flow texture as -1..1 (0 -> -1, 255 -> +1) */
static float fab_fx_signed_unit(unsigned char byte)
{
    return byte * (1.0f / 127.5f) - 1.0f;
}

/* ---------------------------------------------------------------- sea */

/* Per flow-texture byte values the sea needs, computed for the strengths the
   piece asks for (they are redone only when those change): the sideways and
   vertical push (red and blue, in pixels at full strength) and the wave phase
   (green). */
static float fab_fx_sea_push_x[256], fab_fx_sea_push_y[256], fab_fx_sea_phase[256];
static float fab_fx_sea_tables_push_x = -1.0f, fab_fx_sea_tables_push_y = -1.0f;

static void fab_fx_prepare_sea_tables(float strength_x, float strength_y)
{
    int byte;

    if(fab_fx_sea_tables_push_x == strength_x && fab_fx_sea_tables_push_y == strength_y)
    {
        return;
    }
    for(byte = 0; byte < 256; byte++)
    {
        fab_fx_sea_push_x[byte] = fab_fx_signed_unit((unsigned char)byte) * strength_x;
        fab_fx_sea_push_y[byte] = fab_fx_signed_unit((unsigned char)byte) * strength_y;
        fab_fx_sea_phase[byte] = byte * (FAB_FX_TWO_PI / 255.0f);
    }
    fab_fx_sea_tables_push_x = strength_x;
    fab_fx_sea_tables_push_y = strength_y;
}

/* Sea: every screen pixel takes the tile texel at its own position, slid
   sideways by the piece's offset and pushed by a travelling wave whose
   strength and direction come from the flow texture. Opaque.
   Parameters: 0 slide (fraction of the tile width), 1 wave speed (radians per
   second), 2 sideways push at full strength (pixels), 3 vertical push (pixels),
   4 phase added per screen pixel of x, 5 speed of the vertical wave relative to
   the sideways one, 6 its phase offset. 7 parameters. */
static void fab_fx_draw_sea(s_screen *screen, int origin_x, int origin_y, const fab_sc_piece *piece, int left, int top, int right, int bottom)
{
    const fab_sc_image *tile = &fab_sc.img[piece->img], *flow = &fab_sc.img[piece->effect_image];
    const float wave_clock = fab_sc.time * piece->effect_params[1];
    const float phase_per_pixel = piece->effect_params[4];
    const float vertical_speed = piece->effect_params[5], vertical_offset = piece->effect_params[6];
    const int slide = fab_fx_floor_to_int(piece->effect_params[0] * tile->w);
    int screen_x, screen_y;

    fab_fx_prepare_sea_tables(piece->effect_params[2], piece->effect_params[3]);
    for(screen_y = top; screen_y < bottom; screen_y++)
    {
        unsigned char *out = fab_fx_screen_pixel(screen, left, screen_y);
        const int local_y = screen_y - origin_y;
        const int flow_row = fab_fx_wrap(local_y, flow->h);

        for(screen_x = left; screen_x < right; screen_x++, out += 4)
        {
            const int local_x = screen_x - origin_x;
            const unsigned char *flow_texel = fab_fx_texel(flow, fab_fx_wrap(local_x, flow->w), flow_row);
            /* the wave travels with the screen x, so neighbouring pieces stay in step */
            const float phase = wave_clock + fab_fx_sea_phase[flow_texel[1]] + (float)screen_x * phase_per_pixel;
            const float push_x = fab_fx_sea_push_x[flow_texel[0]] * fab_fx_wave(phase);
            const float push_y = fab_fx_sea_push_y[flow_texel[2]] * fab_fx_wave(phase * vertical_speed + vertical_offset);
            const int tile_x = fab_fx_wrap(local_x + slide + fab_fx_floor_to_int(push_x), tile->w);
            const int tile_y = fab_fx_wrap(local_y + fab_fx_floor_to_int(push_y), tile->h);
            const unsigned char *tile_texel = fab_fx_texel(tile, tile_x, tile_y);

            out[0] = tile_texel[0];
            out[1] = tile_texel[1];
            out[2] = tile_texel[2];
        }
    }
}

/* ------------------------------------------------------------- debris */

/* How the flow texture classifies each sprite texel for the debris:
   FAB_FX_DRY       no sway can reach it: the plain sprite texel
   FAB_FX_SUBMERGED the whole neighbourhood is under water: nothing is drawn
   FAB_FX_WAVING    somewhere in between: the wave is evaluated */
enum { FAB_FX_WAVING = 0, FAB_FX_DRY = 1, FAB_FX_SUBMERGED = 2 };

/* the sway never moves a texel further than this many sprite pixels
   (the amplitude in world units over the size of a sprite pixel) */
static int fab_fx_debris_reach(const fab_sc_piece *piece)
{
    const float amplitude = fabsf(piece->effect_params[0]) * piece->effect_params[17];
    const float units_per_pixel = fabsf(piece->effect_params[10]);

    return units_per_pixel > 0.0f ? (int)ceilf(amplitude / units_per_pixel) + 1 : 1;
}

/* Fill the piece's per-texel class table (see the enum above) once, when the
   piece is set up: the draw then runs the wave only where it can matter.
   A texel is looked at together with the `reach` texels on each side of it in
   its row, because that is as far as a sway can bring a texel from. */
static void fab_fx_classify_debris_texels(fab_sc_piece *piece)
{
    const fab_sc_image *sprite = &fab_sc.img[piece->img], *flow = &fab_sc.img[piece->effect_image];
    const int reach = fab_fx_debris_reach(piece);
    int x, y, neighbour_x;

    if(!sprite->px || !flow->px || flow->w != sprite->w || flow->h != sprite->h)
    {
        return;
    }
    piece->texel_class = malloc((size_t)sprite->w * sprite->h);
    if(!piece->texel_class)
    {
        return;
    }
    for(y = 0; y < sprite->h; y++)
    {
        for(x = 0; x < sprite->w; x++)
        {
            int all_dry = 1, all_submerged = 1;

            for(neighbour_x = x - reach; neighbour_x <= x + reach; neighbour_x++)
            {
                const unsigned char *flow_texel = fab_fx_texel(flow, fab_fx_clamp_int(neighbour_x, flow->w), y);

                if(flow_texel[0] || flow_texel[1] || flow_texel[2])
                {
                    all_dry = 0;    /* some data here: it may sway or be under water */
                }
                if(flow_texel[0] != 255 || flow_texel[1])
                {
                    all_submerged = 0;  /* not marked "under water" (red 1.0, green 0) */
                }
            }
            piece->texel_class[(size_t)y * sprite->w + x] = (unsigned char)(all_dry ? FAB_FX_DRY : (all_submerged ? FAB_FX_SUBMERGED : FAB_FX_WAVING));
        }
    }
}

/* premultiplied "one, one minus source alpha" blend of a sprite texel into
   the screen pixel, the texel's alpha scaled by `opacity` */
static void fab_fx_blend_premultiplied(unsigned char *out, const unsigned char *texel, float opacity)
{
    const unsigned alpha = (unsigned)(texel[3] * opacity + 0.5f);

    if(!alpha)
    {
        return;
    }
    out[0] = (unsigned char)((texel[0] * alpha + out[0] * (255 - alpha) + 127) / 255);
    out[1] = (unsigned char)((texel[1] * alpha + out[1] * (255 - alpha) + 127) / 255);
    out[2] = (unsigned char)((texel[2] * alpha + out[2] * (255 - alpha) + 127) / 255);
}

/* Debris: a sprite whose texels sway sideways with the waves. For every
   screen pixel the piece's affine map (effect_params[4..9]) gives the sprite
   texel there; the flow texture says how strongly that texel sways (blue) or
   that it is under water (red 1.0 with green 0), when it has the sprite's size.
   The sway is a sine of time, the texel's blue value and its row.
   Parameters: 0 amplitude, 1 frequency, 2-3 the drawn rectangle, 4-9 the pixel
   to sprite map, 10-15 the sprite to flow-uv map, 16 phase added per sprite row, 17 scale from the amplitude to world units.
   18 parameters. */
static void fab_fx_draw_debris(s_screen *screen, int origin_x, int origin_y, const fab_sc_piece *piece, int left, int top, int right, int bottom)
{
    const fab_sc_image *sprite = &fab_sc.img[piece->img], *flow = &fab_sc.img[piece->effect_image];
    const float *map = piece->effect_params + 4;    /* pixel centre -> sprite pixel: x' = map[0] x + map[1] y + map[2], y' = map[3] x + map[4] y + map[5] */
    const float wave_clock = fab_sc.time * piece->effect_params[1];
    const float amplitude = piece->effect_params[0] * piece->effect_params[17];
    const float phase_per_row = piece->effect_params[16];
    const float units_per_pixel = piece->effect_params[10];
    const int flow_matches_sprite = flow->w == sprite->w && flow->h == sprite->h;
    const float opacity = piece->alpha;
    int screen_x, screen_y;

    for(screen_y = top; screen_y < bottom; screen_y++)
    {
        unsigned char *out = fab_fx_screen_pixel(screen, left, screen_y);
        const float centre_y = (float)(screen_y - origin_y) + 0.5f;

        for(screen_x = left; screen_x < right; screen_x++, out += 4)
        {
            const float centre_x = (float)(screen_x - origin_x) + 0.5f;
            const int sprite_x = fab_fx_floor_to_int(map[0] * centre_x + map[1] * centre_y + map[2]);
            const int sprite_y = fab_fx_floor_to_int(map[3] * centre_x + map[4] * centre_y + map[5]);
            int source_x = sprite_x;
            int texel_class = FAB_FX_WAVING;

            if(sprite_x < 0 || sprite_y < 0 || sprite_x >= sprite->w || sprite_y >= sprite->h)
            {
                continue;   /* outside the sprite */
            }
            if(piece->texel_class)
            {
                texel_class = piece->texel_class[(size_t)sprite_y * sprite->w + sprite_x];
            }
            if(texel_class == FAB_FX_SUBMERGED)
            {
                continue;
            }
            if(texel_class == FAB_FX_WAVING && flow_matches_sprite)
            {
                const unsigned char *flow_texel = fab_fx_texel(flow, sprite_x, sprite_y);

                if(flow_texel[0] == 255 && flow_texel[1] == 0)
                {
                    continue;   /* under water */
                }
                if(flow_texel[2] && units_per_pixel != 0.0f)
                {
                    const float phase = wave_clock + flow_texel[2] * (FAB_FX_TWO_PI / 255.0f) + (float)sprite_y * phase_per_row;
                    const float sway = amplitude * (flow_texel[2] * (1.0f / 255.0f)) * fab_fx_wave(phase);

                    source_x = fab_fx_clamp_int(sprite_x + fab_fx_floor_to_int(sway / units_per_pixel + 0.5f), sprite->w);
                }
            }
            fab_fx_blend_premultiplied(out, fab_fx_texel(sprite, source_x, sprite_y), opacity);
        }
    }
}

/* ---------------------------------------------------------------- sky */

/* Where a smooth (bilinear) sample of an image falls, for one normalised
   coordinate along one axis: the two texels it blends and the weight of the
   second. Computed once per column and once per row of the sky. */
typedef struct
{
    int first, second;
    float weight;
} fab_fx_axis_sample;

static fab_fx_axis_sample fab_fx_axis(float normalised, int size, int repeat)
{
    const float position = normalised * size - 0.5f;
    const int base = fab_fx_floor_to_int(position);
    fab_fx_axis_sample sample;

    sample.first = repeat ? fab_fx_wrap(base, size) : fab_fx_clamp_int(base, size);
    sample.second = repeat ? fab_fx_wrap(base + 1, size) : fab_fx_clamp_int(base + 1, size);
    sample.weight = position - (float)base;
    return sample;
}

/* the smooth sample of `image` at a column and a row from fab_fx_axis(),
   as r, g, b, a in 0..1 */
static void fab_fx_sample_smooth(const fab_sc_image *image, fab_fx_axis_sample column, fab_fx_axis_sample row, float *rgba)
{
    const unsigned char *top_left = fab_fx_texel(image, column.first, row.first);
    const unsigned char *top_right = fab_fx_texel(image, column.second, row.first);
    const unsigned char *bottom_left = fab_fx_texel(image, column.first, row.second);
    const unsigned char *bottom_right = fab_fx_texel(image, column.second, row.second);
    int channel;

    for(channel = 0; channel < 4; channel++)
    {
        const float top = top_left[channel] * (1.0f - column.weight) + top_right[channel] * column.weight;
        const float bottom = bottom_left[channel] * (1.0f - column.weight) + bottom_right[channel] * column.weight;

        rgba[channel] = (top * (1.0f - row.weight) + bottom * row.weight) * (1.0f / 255.0f);
    }
}

/* a colour channel 0..255 (float) as a byte, limited to the range */
static unsigned char fab_fx_to_byte(float channel)
{
    return (unsigned char)(fab_fx_saturate(channel * (1.0f / 255.0f)) * 255.0f + 0.5f);
}

/* Render the sky into the piece's own buffer: the night sky (repeated tile)
   with the moon over it, cross-faded with the day sky and then the sun by
   the dawn value (effect_params[0], 0 = night, 1 = day, smoothed). The
   buffer is only redrawn when the dawn changes (piece->sky_rendered_dawn is
   the value it was drawn for). The day and sun images are parameters 1 and 2. */
static void fab_fx_render_sky(fab_sc_piece *piece)
{
    const fab_sc_image *night = &fab_sc.img[piece->img], *moon = &fab_sc.img[piece->effect_image];
    const fab_sc_image *day = &fab_sc.img[(int)piece->effect_params[1]], *sun = &fab_sc.img[(int)piece->effect_params[2]];
    const float dawn = fab_fx_saturate(piece->effect_params[0]);
    const float dawn_blend = dawn * dawn * (3.0f - 2.0f * dawn);   /* smoothstep */
    /* the per-column part of the smooth samples and of the moon lookup does not depend on the row */
    fab_fx_axis_sample *day_columns = malloc((size_t)piece->w * 3 * sizeof(fab_fx_axis_sample));
    fab_fx_axis_sample *sun_columns, *moon_columns;
    int x, y;

    if(!day_columns)
    {
        return;
    }
    sun_columns = day_columns + piece->w;
    moon_columns = sun_columns + piece->w;
    for(x = 0; x < piece->w; x++)
    {
        const float u = ((float)x + 0.5f) / piece->w;

        day_columns[x] = fab_fx_axis(u, day->w, 1);
        sun_columns[x] = fab_fx_axis(u, sun->w, 0);
        moon_columns[x].first = fab_fx_clamp_int((int)(u * moon->w), moon->w);
    }
    for(y = 0; y < piece->h; y++)
    {
        const float v = ((float)y + 0.5f) / piece->h;
        const fab_fx_axis_sample day_row = fab_fx_axis(v, day->h, 1), sun_row = fab_fx_axis(v, sun->h, 0);
        const int moon_row = fab_fx_clamp_int((int)(v * moon->h), moon->h);
        const int night_row = fab_fx_wrap(y, night->h);
        unsigned char *out = piece->sky_pixels + (size_t)y * piece->w * 3;

        for(x = 0; x < piece->w; x++, out += 3)
        {
            const unsigned char *star = fab_fx_texel(night, fab_fx_wrap(x, night->w), night_row);
            const unsigned char *moon_texel = fab_fx_texel(moon, moon_columns[x].first, moon_row);
            float day_colour[4], sun_colour[4];
            int channel;

            fab_fx_sample_smooth(day, day_columns[x], day_row, day_colour);
            fab_fx_sample_smooth(sun, sun_columns[x], sun_row, sun_colour);
            for(channel = 0; channel < 3; channel++)
            {
                const float moonlit = star[channel] + (moon_texel[channel] - star[channel]) * (moon_texel[3] * (1.0f / 255.0f));
                float lit = moonlit + (day_colour[channel] * 255.0f - moonlit) * dawn_blend;

                lit += (sun_colour[channel] * 255.0f - lit) * sun_colour[3] * dawn_blend;
                out[channel] = fab_fx_to_byte(lit);
            }
        }
    }
    free(day_columns);
    piece->sky_rendered_dawn = piece->effect_params[0];
}

/* Sky: blend the rendered sky (re-rendering it when the dawn changed) into
   the screen with the piece's alpha. */
static void fab_fx_draw_sky(s_screen *screen, int origin_x, int origin_y, fab_sc_piece *piece, int left, int top, int right, int bottom)
{
    const unsigned opacity = piece->alpha >= 1.0f ? 255 : (piece->alpha <= 0.0f ? 0 : (unsigned)(piece->alpha * 255.0f + 0.5f));
    int screen_x, screen_y;

    if(!piece->sky_pixels)
    {
        piece->sky_pixels = calloc((size_t)piece->w * piece->h, 3);
        if(!piece->sky_pixels)
        {
            return;
        }
        piece->sky_rendered_dawn = -1.0f;   /* no dawn value matches: render now */
    }
    if(piece->sky_rendered_dawn != piece->effect_params[0])
    {
        fab_fx_render_sky(piece);
    }
    for(screen_y = top; screen_y < bottom; screen_y++)
    {
        unsigned char *out = fab_fx_screen_pixel(screen, left, screen_y);
        const unsigned char *sky = piece->sky_pixels + ((size_t)(screen_y - origin_y) * piece->w + (left - origin_x)) * 3;

        for(screen_x = left; screen_x < right; screen_x++, out += 4, sky += 3)
        {
            out[0] = (unsigned char)((sky[0] * opacity + out[0] * (255 - opacity) + 127) / 255);
            out[1] = (unsigned char)((sky[1] * opacity + out[1] * (255 - opacity) + 127) / 255);
            out[2] = (unsigned char)((sky[2] * opacity + out[2] * (255 - opacity) + 127) / 255);
        }
    }
}

/* ----------------------------------------------------------- dispatch */

static void fab_fx_free(void)
{
    /* the effects keep their buffers in the pieces, which free them */
}

/* sprite queue callback: draws a piece with its effect, clipped to the
   screen. `x` and `y` are the piece's top left corner on the screen. */
static void fab_sc_fx(s_screen *screen, int x, int y, void *argument)
{
    fab_sc_piece *piece = (fab_sc_piece *)argument;
    int left, top, right, bottom;

    if(!screen || screen->pixelformat != PIXEL_32 || piece->img < 0 || piece->img >= fab_sc.nimg || !fab_sc.img[piece->img].px)
    {
        return;
    }
    left = x < 0 ? 0 : x;
    top = y < 0 ? 0 : y;
    right = x + piece->w > screen->width ? screen->width : x + piece->w;
    bottom = y + piece->h > screen->height ? screen->height : y + piece->h;
    if(left >= right || top >= bottom)
    {
        return;
    }
    if(piece->effect_kind == 1)
    {
        fab_fx_draw_sea(screen, x, y, piece, left, top, right, bottom);
    }
    else if(piece->effect_kind == 2)
    {
        fab_fx_draw_debris(screen, x, y, piece, left, top, right, bottom);
    }
    else if(piece->effect_kind == 3)
    {
        fab_fx_draw_sky(screen, x, y, piece, left, top, right, bottom);
    }
}
