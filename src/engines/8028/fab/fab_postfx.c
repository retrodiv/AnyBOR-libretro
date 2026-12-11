/*
 * fab/fab_postfx.c - Screen effects on the finished 32-bit frame: colour
 * grading (3D lookup table and curves), bloom, anamorphic flare, the
 * cinematic look (vignette, letterbox, photo filter, lo-fi palette), a final
 * grading table with a static vignette, grayscale and the dissolve to black.
 * Also the small engine services that sit beside them (quit, rumble).
 * Part of fab.c: #included by it, not compiled on its own.
 *
 * The chain, applied once per frame by fab_postfx_apply() in this order:
 *
 *   frame -> grade (lookup table) -> bloom (+ flare) -> cinematic look
 *         -> final grade table + vignette -> grayscale -> curves -> dissolve
 *
 * The working frame is 8-bit RGB (3 bytes per pixel); the screen is RGBA.
 */

/* ======================================================= state: grading */

static int fab_grade_enabled = 0;              /* fab_grade_enable(on) */
static int fab_grade_curves_enabled = 0;       /* fab_grade_enable(on, curves) */
static int fab_grade_table_size = 0;           /* N of the N x N x N table */
static int fab_grade_curves_loaded = 0;        /* a curves file was given */
static int fab_grade_depth_split = 0;          /* fab_grade_set_split_z: depth above which the HUD is not graded */
static int fab_grade_depth_split_is_set = 0;
static unsigned char *fab_grade_table = NULL;  /* N^3 RGB, blue slowest, red fastest */
static unsigned char fab_grade_curves[3][256]; /* one 256-entry curve per channel */

/* ========================================================= state: bloom */

static double fab_bloom_intensity = 0.0, fab_bloom_threshold = 0.5, fab_bloom_spread = 2.5;
static double fab_bloom_second_blur_widening = 1.25;   /* the second blur's spread over the first's; set by fab_bloom_set */

/* the anamorphic lens flare added to the bloom */
static double fab_flare_intensity = 0.0, fab_flare_threshold = 0.3, fab_flare_saturation = 0.75, fab_flare_stretch = 2.5;
static double fab_flare_tint[4] = {0.4, 0.4, 0.8, 0.75};   /* r, g, b, and a multiplier on the intensity */

static unsigned char *fab_graded_frame = NULL;  /* the working frame, RGB, kept between frames to avoid reallocating */

/* =============================================== state: cinematic look */

static int fab_cinematic_vignette_on = 0, fab_cinematic_letterbox_on = 0;
static double fab_cinematic_darkness = 0, fab_cinematic_sharpness = 0, fab_cinematic_contrast = 0;
static double fab_cinematic_red_weight = 1;    /* how much of the red channel the vignette's contrast keeps (the others are 1) */
static double fab_cinematic_photo_density = 0; /* strength of the photo filter; <= 0.01 = off */
static double fab_cinematic_aspect = 16.0 / 9.0;
static double fab_cinematic_centre_x = 0.71, fab_cinematic_centre_y = 0.5;   /* the vignette's centre, 0..1 of the screen (y up) */
static double fab_cinematic_filter_colour[3] = {1.0, 0.5, 0.2};              /* the photo filter's tint */
static double fab_cinematic_palette_amount = 0;
static unsigned char *fab_cinematic_palette = NULL;   /* 16^3 RGB, blue slowest */

/* ========================================= state: dissolve and grayscale */

static double fab_dissolve_fade = 0, fab_dissolve_time = 0;
static double fab_dissolve_jaggedness = 0.4;   /* how far the noise bends the edge, as a fraction of the screen width */
static double fab_dissolve_smear_width = 0.08; /* width of the smeared band right of the edge, as a fraction of the width */
static double fab_dissolve_smear_stretch = 0.15; /* how far the smear reaches back to the edge: its source moves this fraction of the screen width per unit of u */
static unsigned char *fab_dissolve_noise = NULL;      /* 512 x 512 bytes, top row first */
static double fab_grayscale_amount = 0;               /* 0 = off, 1 = fully gray */

/* ===================================== state: final table and vignette */

static unsigned char *fab_final_table = NULL;         /* N^3 RGB applied after the bloom, or NULL */
static int fab_final_table_size = 0;
static int fab_vignette_on = 0;
static double fab_vignette_centre[2];                 /* x, y in 0..1 */
static double fab_vignette_shape[4];                  /* sharpness, darkness, contrast term, edge term (already scaled) */
static double fab_vignette_keep[3];                   /* per channel: the value contrast pivots around */

/* Direct-mapped caches of graded colours: pixel art has few colours per
   frame, so most lookups of the 3D table are answered from here. The key is
   the packed RGB with a marker bit (so that black does not match an empty
   slot); the slot is a hash of the key. Cleared when a table is loaded. */
#define FAB_GRADE_CACHE_SIZE 65536
static unsigned int fab_grade_cache_key[FAB_GRADE_CACHE_SIZE];
static unsigned char fab_grade_cache_value[FAB_GRADE_CACHE_SIZE][3];
static unsigned int fab_final_cache_key[FAB_GRADE_CACHE_SIZE];
static unsigned char fab_final_cache_value[FAB_GRADE_CACHE_SIZE][3];

static void fab_lookup_table_trilinear(const unsigned char *table, int size, const unsigned char *rgb, unsigned char *out);

/* ======================================================== activity tests */

/* true when the grading table is loaded and switched on */
static int fab_postfx_grading(void)
{
    return fab_grade_enabled && fab_grade_table;
}

/* true when the engine must call fab_postfx_apply() this frame: the grading,
   the grayscale, or a dissolve (which also runs in a level without grading) */
int fab_postfx_active(void)
{
    return fab_postfx_grading() || fab_grayscale_amount > 0 || (fab_dissolve_fade > 0 && fab_dissolve_noise);
}

/* the depth (z) above which sprites, such as the HUD, are drawn after the
   effects instead of before them; the engine's HUD depth unless a script set one */
int fab_postfx_split(void)
{
    return fab_grade_depth_split_is_set ? fab_grade_depth_split : HUD_Z;
}

/* ======================================================== table loading */

/* The side N of an N x N x N RGB table of `length` bytes, or 0 when the
   length is not such a table (N from 2 to 256). */
static int fab_table_side_for_length(size_t length)
{
    int side;

    for(side = 2; side <= 256 && (size_t)side * side * side * 3 < length; side++)
    {
    }
    return (size_t)side * side * side * 3 == length ? side : 0;
}

/*
 * fab_grade_load(table_path [, curves_path]): load the colour grading table
 * (an N x N x N RGB file, blue slowest, red fastest, 3 bytes per entry) and,
 * optionally, a curves file (768 bytes: the red, green and blue curve of 256
 * entries each, applied last). Also turns the lens flare off, so that every
 * level starts without one. Returns 1 when the table is loaded, else 0.
 */
HRESULT fab_grade_load(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *table_path = fab_arg_str(varlist, 0, paramCount), *curves_path = fab_arg_str(varlist, 1, paramCount);
    size_t length = 0;
    char *contents;
    int side;

    fab_ret_long(pretvar, 0);
    fab_flare_intensity = 0.0;
    if(!table_path)
    {
        return S_OK;
    }
    contents = fab_read_file(table_path, &length);
    if(!contents)
    {
        printf("fab_grade_load: cannot open %s\n", table_path);
        return S_OK;
    }
    side = fab_table_side_for_length(length);
    if(!side)
    {
        printf("fab_grade_load: %s is not an N^3 RGB table (%d bytes)\n", table_path, (int)length);
        free(contents);
        return S_OK;
    }
    free(fab_grade_table);
    fab_grade_table = (unsigned char *)contents;
    memset(fab_grade_cache_key, 0, sizeof(fab_grade_cache_key));
    fab_grade_table_size = side;
    fab_grade_curves_loaded = 0;
    if(curves_path && curves_path[0])
    {
        contents = fab_read_file(curves_path, &length);
        if(contents && length == 768)
        {
            memcpy(fab_grade_curves, contents, 768);
            fab_grade_curves_loaded = 1;
        }
        else
        {
            printf("fab_grade_load: bad curves file %s\n", curves_path);
        }
        free(contents);
    }
    fab_ret_long(pretvar, 1);
    return S_OK;
}

/* fab_grade_enable(on [, curves]): switch the grading on or off; with curves
   0 the table is applied but the curves file is skipped (default 1) */
HRESULT fab_grade_enable(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG on = 0, curves = 1;

    fab_arg_long(varlist, 0, paramCount, &on);
    fab_arg_long(varlist, 1, paramCount, &curves);
    fab_grade_enabled = on ? 1 : 0;
    fab_grade_curves_enabled = curves ? 1 : 0;
    *pretvar = NULL;
    return S_OK;
}

/* fab_grade_set_split_z(z): the depth above which sprites are drawn after the effects */
HRESULT fab_grade_set_split_z(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG depth = 0;

    if(fab_arg_long(varlist, 0, paramCount, &depth))
    {
        fab_grade_depth_split = (int)depth;
        fab_grade_depth_split_is_set = 1;
    }
    *pretvar = NULL;
    return S_OK;
}

/* ===================================================== script functions */

/* fab_bloom_set(intensity, threshold, spread, widening): the bloom; intensity 0 = off.
   `threshold` 0..1 is the brightness above which a pixel glows, `spread` the
   blur's tap distance (the engine's high quality setting is 2.5), `widening`
   how much wider the second blur is than the first (1.25). All four are required. */
HRESULT fab_bloom_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    DOUBLE intensity = 0, threshold = 0, spread = 0, widening = 0;

    if(!fab_require_args("fab_bloom_set", paramCount, 4))
    {
        return E_FAIL;
    }

    fab_arg_double(varlist, 0, paramCount, &intensity);
    fab_arg_double(varlist, 1, paramCount, &threshold);
    fab_arg_double(varlist, 2, paramCount, &spread);
    fab_arg_double(varlist, 3, paramCount, &widening);
    fab_bloom_intensity = intensity;
    fab_bloom_threshold = threshold;
    fab_bloom_spread = spread;
    fab_bloom_second_blur_widening = widening;
    *pretvar = NULL;
    return S_OK;
}

/* fab_flare_set(intensity, threshold, saturation, r, g, b, a, stretch): the
   anamorphic flare; every argument after the intensity keeps its previous
   value when left out */
HRESULT fab_flare_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    DOUBLE value = 0;
    int channel;

    fab_arg_double(varlist, 0, paramCount, &value);
    fab_flare_intensity = value;
    if(paramCount > 1 && fab_arg_double(varlist, 1, paramCount, &value))
    {
        fab_flare_threshold = value;
    }
    if(paramCount > 2 && fab_arg_double(varlist, 2, paramCount, &value))
    {
        fab_flare_saturation = value;
    }
    for(channel = 0; channel < 4; channel++)
    {
        if(paramCount > 3 + channel && fab_arg_double(varlist, 3 + channel, paramCount, &value))
        {
            fab_flare_tint[channel] = value;
        }
    }
    if(paramCount > 7 && fab_arg_double(varlist, 7, paramCount, &value))
    {
        fab_flare_stretch = value;
    }
    *pretvar = NULL;
    return S_OK;
}

/* fab_quit_game(): quit the game as the main menu's QUIT does: the engine
   shuts down (its save, the logs) and the frontend closes the core; never returns */
HRESULT fab_quit_game(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    *pretvar = NULL;
    borShutdown(0, "");
    return S_OK;
}

/* fab_pad_rumble(port, milliseconds): the pad of the player port vibrates for
   that long, when its rumble option is on */
HRESULT fab_pad_rumble(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG port = 0, milliseconds = 0;

    fab_arg_long(varlist, 0, paramCount, &port);
    fab_arg_long(varlist, 1, paramCount, &milliseconds);
    if(port >= 0 && port < MAX_PLAYERS && savedata.joyrumble[port])
    {
        control_rumble((int)port, 1, (int)milliseconds);
    }
    *pretvar = NULL;
    return S_OK;
}

/* ============================================================ flare */

/*
 * The anamorphic flare: streaks of light across the bright parts of the
 * image, added to the bloom. It works on the quarter-size image (before the
 * bloom's threshold): the part above the flare threshold, its saturation
 * scaled (lerp(luminance, colour, saturation)), tinted by the flare colour
 * times its alpha times the intensity, then stretched horizontally by five box
 * blurs whose widths are `stretch` x {1, 2, 4, 2, 2} quarter-size texels x 4.
 * The result is added to the bloom image, which the bloom intensity then scales.
 */

/* one horizontal box blur of radius `radius` over an RGB image of ints
   (clamped edges, running sum); `scratch` is a same-size buffer */
static void fab_flare_blur_horizontal(int *values, int width, int height, int radius, int *scratch)
{
    const int window = 2 * radius + 1;
    int x, y, channel, offset;

    for(y = 0; y < height; y++)
    {
        for(channel = 0; channel < 3; channel++)
        {
            int sum = 0;

            for(offset = -radius; offset <= radius; offset++)
            {
                const int clamped_x = offset < 0 ? 0 : (offset >= width ? width - 1 : offset);

                sum += values[(y * width + clamped_x) * 3 + channel];
            }
            for(x = 0; x < width; x++)
            {
                int leaving_x = x - radius, entering_x = x + radius + 1;

                scratch[(y * width + x) * 3 + channel] = sum / window;
                leaving_x = leaving_x < 0 ? 0 : (leaving_x >= width ? width - 1 : leaving_x);
                entering_x = entering_x < 0 ? 0 : (entering_x >= width ? width - 1 : entering_x);
                sum += values[(y * width + entering_x) * 3 + channel] - values[(y * width + leaving_x) * 3 + channel];
            }
        }
    }
    memcpy(values, scratch, (size_t)width * height * 3 * sizeof(int));
}

/* add the flare made from `source` (the quarter-size RGB image) to `bloom` (same size) */
static void fab_flare_add(const unsigned char *source, unsigned char *bloom, int width, int height)
{
    /* the stretch passes: each blur's width as a multiple of the stretch setting */
    static const int pass_width_multiple[5] = {1, 2, 4, 2, 2};
    const int threshold = (int)(fab_flare_threshold * 255 + 0.5);
    const double gain = fab_flare_tint[3] * fab_flare_intensity;
    int *streak, *scratch;
    int pixel, pass;

    streak = malloc((size_t)width * height * 3 * sizeof(int));
    scratch = malloc((size_t)width * height * 3 * sizeof(int));
    if(!streak || !scratch)
    {
        free(streak);
        free(scratch);
        return;
    }
    /* the bright part of each pixel, desaturated and tinted, in 24.8 fixed point */
    for(pixel = 0; pixel < width * height; pixel++)
    {
        const unsigned char *rgb = source + pixel * 3;
        const int red = rgb[0] > threshold ? rgb[0] - threshold : 0;
        const int green = rgb[1] > threshold ? rgb[1] - threshold : 0;
        const int blue = rgb[2] > threshold ? rgb[2] - threshold : 0;
        const double luminance = 0.299 * red + 0.587 * green + 0.114 * blue;

        streak[pixel * 3 + 0] = (int)((luminance + (red - luminance) * fab_flare_saturation) * fab_flare_tint[0] * gain * 256);
        streak[pixel * 3 + 1] = (int)((luminance + (green - luminance) * fab_flare_saturation) * fab_flare_tint[1] * gain * 256);
        streak[pixel * 3 + 2] = (int)((luminance + (blue - luminance) * fab_flare_saturation) * fab_flare_tint[2] * gain * 256);
    }
    for(pass = 0; pass < 5; pass++)
    {
        const int radius = (int)(fab_flare_stretch * pass_width_multiple[pass] * 4 * width / 160.0 + 0.5);

        fab_flare_blur_horizontal(streak, width, height, radius < 1 ? 1 : radius, scratch);
    }
    for(pixel = 0; pixel < width * height * 3; pixel++)
    {
        const int sum = bloom[pixel] + (streak[pixel] >> 8);

        bloom[pixel] = (unsigned char)(sum > 255 ? 255 : (sum < 0 ? 0 : sum));
    }
    free(streak);
    free(scratch);
}

/* ====================================================== cinematic look */

/*
 * fab_cinematic_set(vignette, darkness, sharpness, contrast, red, density, letterbox, aspect, centre_x, centre_y, filter_r, filter_g, filter_b)
 *
 * The "target time" look, applied after the bloom: a contrast
 * vignette (vignette 1) around the given centre, a letterbox (letterbox 1,
 * black bars for the given aspect ratio), a photo filter in the tint
 * (filter_r, filter_g, filter_b) (density above 0.01) and the lo-fi palette
 * (fab_cinematic_load_palette) with the filter. The first eight all zero = off.
 * centre_x and centre_y are 0..1 of the screen (y up). All 13 arguments are
 * required: nothing is assumed.
 */
HRESULT fab_cinematic_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG vignette = 0, letterbox = 0;
    DOUBLE darkness = 0, sharpness = 0, contrast = 0, red = 0, density = 0, aspect = 0;
    DOUBLE centre_x = 0, centre_y = 0, filter_r = 0, filter_g = 0, filter_b = 0;

    if(!fab_require_args("fab_cinematic_set", paramCount, 13))
    {
        return E_FAIL;
    }

    fab_arg_long(varlist, 0, paramCount, &vignette);
    fab_arg_double(varlist, 1, paramCount, &darkness);
    fab_arg_double(varlist, 2, paramCount, &sharpness);
    fab_arg_double(varlist, 3, paramCount, &contrast);
    fab_arg_double(varlist, 4, paramCount, &red);
    fab_arg_double(varlist, 5, paramCount, &density);
    fab_arg_long(varlist, 6, paramCount, &letterbox);
    fab_arg_double(varlist, 7, paramCount, &aspect);
    fab_arg_double(varlist, 8, paramCount, &centre_x);
    fab_arg_double(varlist, 9, paramCount, &centre_y);
    fab_arg_double(varlist, 10, paramCount, &filter_r);
    fab_arg_double(varlist, 11, paramCount, &filter_g);
    fab_arg_double(varlist, 12, paramCount, &filter_b);
    fab_cinematic_vignette_on = vignette ? 1 : 0;
    fab_cinematic_darkness = darkness;
    fab_cinematic_sharpness = sharpness;
    fab_cinematic_contrast = contrast;
    fab_cinematic_red_weight = red;
    fab_cinematic_photo_density = density;
    fab_cinematic_letterbox_on = letterbox ? 1 : 0;
    fab_cinematic_aspect = aspect > 0 ? aspect : 16.0 / 9.0;   /* a zero aspect would divide by zero: 16:9 */
    fab_cinematic_centre_x = centre_x;
    fab_cinematic_centre_y = centre_y;
    fab_cinematic_filter_colour[0] = filter_r;
    fab_cinematic_filter_colour[1] = filter_g;
    fab_cinematic_filter_colour[2] = filter_b;
    *pretvar = NULL;
    return S_OK;
}

/* fab_cinematic_load_palette(path, amount): the lo-fi palette, a 16 x 16 x 16
   RGB table (blue slowest) mixed in by `amount` (0..1, required); returns 1 when loaded */
HRESULT fab_cinematic_load_palette(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    DOUBLE amount = 0;
    size_t length = 0;
    char *contents;

    if(!fab_require_args("fab_cinematic_load_palette", paramCount, 2))
    {
        return E_FAIL;
    }
    fab_arg_double(varlist, 1, paramCount, &amount);
    fab_ret_long(pretvar, 0);
    if(!path)
    {
        return S_OK;
    }
    contents = fab_read_file(path, &length);
    if(!contents || length != 16 * 16 * 16 * 3)
    {
        printf("fab_cinematic_load_palette: %s is not a 16^3 RGB table\n", path);
        free(contents);
        return S_OK;
    }
    free(fab_cinematic_palette);
    fab_cinematic_palette = (unsigned char *)contents;
    fab_cinematic_palette_amount = amount;
    fab_ret_long(pretvar, 1);
    return S_OK;
}

/* a value limited to [0, 1] */
static double fab_saturate(double value)
{
    return value < 0 ? 0 : (value > 1 ? 1 : value);
}

/* The contrast vignette's falloff at a distance `distance` from its centre:
   0 at the centre... 1 outside the falloff, smoothed (smoothstep). `sharpness`
   and `darkness` are the already scaled shape terms. */
static double fab_vignette_falloff(double distance, double sharpness, double darkness)
{
    const double t = fab_saturate((distance * (sharpness + darkness) - 0.8) / (sharpness * 0.799 - 0.8));

    return t * t * (3 - 2 * t);
}

/* The cinematic look on the working frame (RGB, width x height): vignette,
   letterbox, photo filter and lo-fi palette, in that order, pixel by pixel. */
static void fab_cinematic_apply(unsigned char *frame, int width, int height)
{
    const int photo_filter_on = fab_cinematic_photo_density > 0.01;
    const double sharpness = fab_cinematic_sharpness * 0.01, darkness = fab_cinematic_darkness * 0.02;
    const double contrast = fab_cinematic_contrast * 0.01, edge = 0.0;
    double pivot[3];
    int first_visible_row = 0, end_visible_row = height;
    int x, y, channel;

    if(!fab_cinematic_vignette_on && !fab_cinematic_letterbox_on && !photo_filter_on)
    {
        return;
    }
    pivot[0] = fab_cinematic_red_weight;
    pivot[1] = 1.0;
    pivot[2] = 1.0;
    if(fab_cinematic_letterbox_on)
    {
        /* the picture keeps the rows inside [bar, 1 - bar] of the height, with
           bar = (height - width / aspect) / 2 / height; the rest is black */
        const double bar = (height - width / fab_cinematic_aspect) / 2.0 / height;

        if(bar > 0)
        {
            first_visible_row = (int)(bar * height + 0.5);
            end_visible_row = height - first_visible_row;
        }
    }
    for(y = 0; y < height; y++)
    {
        const double centre_offset_y = (height - 1 - y + 0.5) / height - fab_cinematic_centre_y;   /* y points up here */

        for(x = 0; x < width; x++)
        {
            unsigned char *pixel = frame + ((size_t)y * width + x) * 3;
            double colour[3];

            if(y < first_visible_row || y >= end_visible_row)
            {
                pixel[0] = pixel[1] = pixel[2] = 0;
                continue;
            }
            for(channel = 0; channel < 3; channel++)
            {
                colour[channel] = pixel[channel] / 255.0;
            }
            if(fab_cinematic_vignette_on)
            {
                const double centre_offset_x = (x + 0.5) / width - fab_cinematic_centre_x;
                const double distance = sqrt(centre_offset_x * centre_offset_x + centre_offset_y * centre_offset_y);
                const double falloff = fab_vignette_falloff(distance, sharpness, darkness);

                for(channel = 0; channel < 3; channel++)
                {
                    colour[channel] = fab_saturate(((colour[channel] - pivot[channel]) * (1 - contrast * (falloff - 1) - edge) + pivot[channel]) * falloff);
                }
            }
            if(photo_filter_on)
            {
                const double *filter_colour = fab_cinematic_filter_colour;
                const double luminance = colour[0] * 0.222 + colour[1] * 0.707 + colour[2] * 0.071;

                for(channel = 0; channel < 3; channel++)
                {
                    /* dark tones take the filter colour, light tones go towards white */
                    double filtered = filter_colour[channel] * fab_saturate(2 * luminance);

                    filtered = filtered + (1 - filtered) * fab_saturate(luminance - 0.5) * 2;
                    colour[channel] = colour[channel] + (filtered - colour[channel]) * fab_saturate(luminance * fab_cinematic_photo_density);
                }
                if(fab_cinematic_palette)
                {
                    const int red = (int)(fab_saturate(colour[0]) * 15 + 0.5);
                    const int green = (int)(fab_saturate(colour[1]) * 15 + 0.5);
                    const int blue = (int)(fab_saturate(colour[2]) * 15 + 0.5);
                    const unsigned char *palette_entry = fab_cinematic_palette + ((blue * 16 + green) * 16 + red) * 3;

                    for(channel = 0; channel < 3; channel++)
                    {
                        colour[channel] = colour[channel] + fab_cinematic_palette_amount * (palette_entry[channel] / 255.0 - colour[channel]);
                    }
                }
            }
            for(channel = 0; channel < 3; channel++)
            {
                pixel[channel] = (unsigned char)(fab_saturate(colour[channel]) * 255 + 0.5);
            }
        }
    }
}

/* ============================================================ grayscale */

/*
 * fab_grayscale_set(amount): fade the image to gray after the grading:
 * luminance = 0.299 r + 0.587 g + 0.114 b, rgb = lerp(rgb, luminance,
 * amount); 0 = off. Works without the grading table.
 */
HRESULT fab_grayscale_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    DOUBLE amount = 0;

    fab_arg_double(varlist, 0, paramCount, &amount);
    fab_grayscale_amount = amount < 0 ? 0 : (amount > 1 ? 1 : amount);
    *pretvar = NULL;
    return S_OK;
}

/* apply the grayscale to the working frame (RGB, width x height), 8.8 fixed point */
static void fab_grayscale_apply(unsigned char *frame, int width, int height)
{
    const int amount = (int)(fab_grayscale_amount * 256 + 0.5);
    const int pixel_count = width * height;
    int pixel;

    if(amount <= 0)
    {
        return;
    }
    for(pixel = 0; pixel < pixel_count; pixel++, frame += 3)
    {
        const int luminance = (299 * frame[0] + 587 * frame[1] + 114 * frame[2] + 500) / 1000;

        frame[0] = (unsigned char)(frame[0] + (((luminance - frame[0]) * amount) >> 8));
        frame[1] = (unsigned char)(frame[1] + (((luminance - frame[1]) * amount) >> 8));
        frame[2] = (unsigned char)(frame[2] + (((luminance - frame[2]) * amount) >> 8));
    }
}

/* ================================================ final table and vignette */

/*
 * fab_grade_load_final(path): a second N x N x N table applied after the
 * bloom and the cinematic look (same format as fab_grade_load); "" clears it.
 * Returns 1 when loaded.
 */
HRESULT fab_grade_load_final(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    size_t length = 0;
    char *contents;
    int side;

    fab_ret_long(pretvar, 0);
    free(fab_final_table);
    fab_final_table = NULL;
    fab_final_table_size = 0;
    if(!path || !path[0])
    {
        return S_OK;
    }
    contents = fab_read_file(path, &length);
    if(!contents)
    {
        printf("fab_grade_load_final: cannot open %s\n", path);
        return S_OK;
    }
    side = fab_table_side_for_length(length);
    if(!side)
    {
        printf("fab_grade_load_final: %s is not an N^3 RGB table (%d bytes)\n", path, (int)length);
        free(contents);
        return S_OK;
    }
    fab_final_table = (unsigned char *)contents;
    fab_final_table_size = side;
    memset(fab_final_cache_key, 0, sizeof(fab_final_cache_key));
    fab_ret_long(pretvar, 1);
    return S_OK;
}

/*
 * fab_vignette_set(on, centre_x, centre_y, sharpness, darkness, contrast, keep_r, keep_g, keep_b, edge)
 *
 * A static contrast vignette applied after the final table. The centre is in
 * 0..1 (y up); sharpness, darkness, contrast and edge shape the falloff; the
 * keep values are the level each channel's contrast pivots around.
 */
HRESULT fab_vignette_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG on = 0;
    DOUBLE argument[9] = {0.5, 0.5, 0, 0, 0, 1, 1, 1, 0};
    int i;

    fab_arg_long(varlist, 0, paramCount, &on);
    for(i = 0; i < 9; i++)
    {
        fab_arg_double(varlist, i + 1, paramCount, &argument[i]);
    }
    fab_vignette_on = on != 0;
    fab_vignette_centre[0] = argument[0];
    fab_vignette_centre[1] = argument[1];
    fab_vignette_shape[0] = argument[2] * 0.01;   /* sharpness */
    fab_vignette_shape[1] = argument[3] * 0.02;   /* darkness */
    fab_vignette_shape[2] = argument[4] * 0.01;   /* contrast */
    fab_vignette_shape[3] = argument[8] * 0.01;   /* edge */
    fab_vignette_keep[0] = argument[5];
    fab_vignette_keep[1] = argument[6];
    fab_vignette_keep[2] = argument[7];
    *pretvar = NULL;
    return S_OK;
}

/* the final table (through its own colour cache), then the static vignette,
   on the working frame (RGB, width x height) */
static void fab_final_apply(unsigned char *frame, int width, int height)
{
    int x, y, channel;

    if(fab_final_table)
    {
        for(y = 0; y < width * height; y++)
        {
            unsigned char *pixel = frame + (size_t)y * 3;
            const unsigned int key = pixel[0] | (pixel[1] << 8) | (pixel[2] << 16) | 0x1000000u;
            const unsigned int slot = (key * 2654435761u) >> 16;

            if(fab_final_cache_key[slot] != key)
            {
                fab_lookup_table_trilinear(fab_final_table, fab_final_table_size, pixel, fab_final_cache_value[slot]);
                fab_final_cache_key[slot] = key;
            }
            pixel[0] = fab_final_cache_value[slot][0];
            pixel[1] = fab_final_cache_value[slot][1];
            pixel[2] = fab_final_cache_value[slot][2];
        }
    }
    if(!fab_vignette_on)
    {
        return;
    }
    /* contrast vignette: distance = |uv - centre| (uv y up);
       falloff = smoothstep(sat((distance (sharpness + darkness) - 0.8) / (sharpness 0.799 - 0.8)));
       out = ((colour - keep) (1 - contrast (falloff - 1) - edge) + keep) falloff */
    for(y = 0; y < height; y++)
    {
        const double offset_y = (height - 1 - y + 0.5) / height - fab_vignette_centre[1];

        for(x = 0; x < width; x++)
        {
            unsigned char *pixel = frame + ((size_t)y * width + x) * 3;
            const double offset_x = (x + 0.5) / width - fab_vignette_centre[0];
            const double distance = sqrt(offset_x * offset_x + offset_y * offset_y);
            const double falloff = fab_vignette_falloff(distance, fab_vignette_shape[0], fab_vignette_shape[1]);
            const double gain = 1 - fab_vignette_shape[2] * (falloff - 1) - fab_vignette_shape[3];

            for(channel = 0; channel < 3; channel++)
            {
                const double value = ((pixel[channel] / 255.0 - fab_vignette_keep[channel]) * gain + fab_vignette_keep[channel]) * falloff;
                const int byte = (int)(value * 255.0 + 0.5);

                pixel[channel] = (unsigned char)(byte < 0 ? 0 : (byte > 255 ? 255 : byte));
            }
        }
    }
}

/* ============================================================== dissolve */

/*
 * fab_dissolve_set(fade, time, noise_path, jaggedness, smear_width, smear_stretch):
 * the dissolve to black (see fab_dissolve_apply). fade 0..1, 0 = off; time in
 * seconds drives the noise's drift. noise_path: 512 x 512 bytes, top row first
 * (loaded once, by the first call that gives a path; "" keeps the loaded one).
 * jaggedness, smear_width and smear_stretch shape the edge, as fractions of
 * the screen width. All six arguments are required. Returns 1 when the noise
 * table is loaded.
 */
HRESULT fab_dissolve_set(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    DOUBLE fade = 0, time = 0, jaggedness = 0, smear_width = 0, smear_stretch = 0;
    const char *noise_path = fab_arg_str(varlist, 2, paramCount);

    if(!fab_require_args("fab_dissolve_set", paramCount, 6))
    {
        return E_FAIL;
    }
    fab_arg_double(varlist, 0, paramCount, &fade);
    fab_arg_double(varlist, 1, paramCount, &time);
    fab_arg_double(varlist, 3, paramCount, &jaggedness);
    fab_arg_double(varlist, 4, paramCount, &smear_width);
    fab_arg_double(varlist, 5, paramCount, &smear_stretch);
    fab_dissolve_fade = fade;
    fab_dissolve_time = time;
    fab_dissolve_jaggedness = jaggedness;
    fab_dissolve_smear_width = smear_width;
    fab_dissolve_smear_stretch = smear_stretch;
    if(noise_path && noise_path[0] && !fab_dissolve_noise)
    {
        size_t length = 0;
        char *contents = fab_read_file(noise_path, &length);

        if(contents && length == 512 * 512)
        {
            fab_dissolve_noise = (unsigned char *)contents;
        }
        else
        {
            printf("fab_dissolve_set: %s is not a 512^2 table\n", noise_path);
            free(contents);
        }
    }
    fab_ret_long(pretvar, fab_dissolve_noise != NULL);
    return S_OK;
}

/* the noise table at normalised coordinates (u right, v up), 0..1: bilinear,
   repeating, on the table's top-row-first layout */
static double fab_dissolve_sample(double u, double v)
{
    const double x = u * 512 - 0.5, y = (1 - v) * 512 - 0.5;
    int x0 = (int)floor(x), y0 = (int)floor(y);
    const double weight_x = x - x0, weight_y = y - y0;
    const int x1 = ((x0 + 1) % 512 + 512) % 512, y1 = ((y0 + 1) % 512 + 512) % 512;

    x0 = (x0 % 512 + 512) % 512;
    y0 = (y0 % 512 + 512) % 512;
    return ((fab_dissolve_noise[y0 * 512 + x0] * (1 - weight_x) + fab_dissolve_noise[y0 * 512 + x1] * weight_x) * (1 - weight_y)
            + (fab_dissolve_noise[y1 * 512 + x0] * (1 - weight_x) + fab_dissolve_noise[y1 * 512 + x1] * weight_x) * weight_y) / 255.0;
}

/*
 * The dissolve, on the 32-bit screen after the grading: a jagged edge sweeps
 * from the left to the right as the fade grows. Left of the edge the frame is
 * black; just right of it the picture is smeared sideways from the edge, then
 * it returns to normal. The edge is bent by the noise table, which drifts with
 * time, so the sweep looks torn rather than straight. Fade 1 is all black.
 */
static void fab_dissolve_apply(unsigned char *frame, int width, int height)
{
    const double jaggedness = fab_dissolve_jaggedness, smear_width = fab_dissolve_smear_width;
    /* the edge's position at noise 0.5: far enough left of the screen at fade 0
       and right of it at fade 1 that the noise (+- jaggedness / 2) and a margin of 0.05 never show it */
    const double edge_base = fab_dissolve_fade * (1.0 + jaggedness + 0.1) - (jaggedness / 2 + 0.05);
    unsigned char *original_row;
    int x, y;

    if(fab_dissolve_fade <= 0 || !fab_dissolve_noise)
    {
        return;
    }
    original_row = malloc((size_t)width * 4);
    if(!original_row)
    {
        return;
    }
    for(y = 0; y < height; y++)
    {
        const double v = (y + 0.5) / height;
        unsigned char *row = frame + (size_t)y * width * 4;

        memcpy(original_row, row, (size_t)width * 4);
        for(x = 0; x < width; x++)
        {
            const double u = (x + 0.5) / width;
            const double noise = fab_dissolve_sample(v * 0.7 + 0.1 * sin(3.0 * fab_dissolve_time + 5.0 * u), u * 0.3 + 0.2 * fab_dissolve_time);
            const double edge = edge_base + (noise - 0.5) * jaggedness;
            unsigned char *pixel = row + (size_t)x * 4;

            if(u < edge)
            {
                pixel[0] = pixel[1] = pixel[2] = 0;
            }
            else if(u < edge + smear_width)
            {
                /* the pixel repeats one from the edge, a little further the deeper it is in the smear */
                int source = (int)(edge * width + 0.5) + (int)((u - edge) * width * fab_dissolve_smear_stretch);

                source = source < 0 ? 0 : (source >= width ? width - 1 : source);
                pixel[0] = original_row[source * 4];
                pixel[1] = original_row[source * 4 + 1];
                pixel[2] = original_row[source * 4 + 2];
            }
        }
    }
    free(original_row);
}

/* ====================================================== grading lookups */

/* The graded colour of an 8-bit RGB colour: the trilinear lookup in the N^3
   table (side `size`, blue slowest), interpolated in 8.8 fixed point. */
static void fab_lookup_table_trilinear(const unsigned char *table, int size, const unsigned char *rgb, unsigned char *out)
{
    const int scaled_red = rgb[0] * (size - 1), scaled_green = rgb[1] * (size - 1), scaled_blue = rgb[2] * (size - 1);
    const int red0 = scaled_red / 255, green0 = scaled_green / 255, blue0 = scaled_blue / 255;
    const int red1 = red0 < size - 1 ? red0 + 1 : red0, green1 = green0 < size - 1 ? green0 + 1 : green0;
    const int blue1 = blue0 < size - 1 ? blue0 + 1 : blue0;
    /* the weight of the upper neighbour on each axis, 0..256 */
    const int red_weight = (scaled_red - red0 * 255) * 256 / 255;
    const int green_weight = (scaled_green - green0 * 255) * 256 / 255;
    const int blue_weight = (scaled_blue - blue0 * 255) * 256 / 255;
    int corner[8];          /* byte offsets of the cube's eight corners, in (blue, green, red) binary order */
    int channel;

    corner[0] = ((blue0 * size + green0) * size + red0) * 3;
    corner[1] = ((blue0 * size + green0) * size + red1) * 3;
    corner[2] = ((blue0 * size + green1) * size + red0) * 3;
    corner[3] = ((blue0 * size + green1) * size + red1) * 3;
    corner[4] = ((blue1 * size + green0) * size + red0) * 3;
    corner[5] = ((blue1 * size + green0) * size + red1) * 3;
    corner[6] = ((blue1 * size + green1) * size + red0) * 3;
    corner[7] = ((blue1 * size + green1) * size + red1) * 3;
    for(channel = 0; channel < 3; channel++)
    {
        /* along red, then green, then blue */
        const int along_red_00 = table[corner[0] + channel] * (256 - red_weight) + table[corner[1] + channel] * red_weight;
        const int along_red_01 = table[corner[2] + channel] * (256 - red_weight) + table[corner[3] + channel] * red_weight;
        const int along_red_10 = table[corner[4] + channel] * (256 - red_weight) + table[corner[5] + channel] * red_weight;
        const int along_red_11 = table[corner[6] + channel] * (256 - red_weight) + table[corner[7] + channel] * red_weight;
        const int along_green_0 = (along_red_00 * (256 - green_weight) + along_red_01 * green_weight) >> 8;
        const int along_green_1 = (along_red_10 * (256 - green_weight) + along_red_11 * green_weight) >> 8;
        const int result = (along_green_0 * (256 - blue_weight) + along_green_1 * blue_weight + (1 << 15)) >> 16;

        out[channel] = (unsigned char)(result > 255 ? 255 : result);
    }
}

/* the graded colour of `rgb` through the grading table, answered from the
   colour cache when this colour was graded before */
static void fab_grade_lookup(const unsigned char *rgb, unsigned char *out)
{
    const unsigned int key = rgb[0] | (rgb[1] << 8) | (rgb[2] << 16) | 0x1000000u;
    const unsigned int slot = (key * 2654435761u) >> 16;

    if(fab_grade_cache_key[slot] == key)
    {
        out[0] = fab_grade_cache_value[slot][0];
        out[1] = fab_grade_cache_value[slot][1];
        out[2] = fab_grade_cache_value[slot][2];
        return;
    }
    fab_lookup_table_trilinear(fab_grade_table, fab_grade_table_size, rgb, out);
    fab_grade_cache_key[slot] = key;
    fab_grade_cache_value[slot][0] = out[0];
    fab_grade_cache_value[slot][1] = out[1];
    fab_grade_cache_value[slot][2] = out[2];
}

/* ===================================================== bloom: building blocks */

/* A [1, 2, 1] / 4 separable tent filter over an RGB image (clamped edges,
   one pass each way, rounded to 8 bits each time); `scratch` is a same-size buffer. */
static void fab_bloom_tent(unsigned char *image, int width, int height, unsigned char *scratch)
{
    int x, y, channel;

    for(y = 0; y < height; y++)
    {
        for(x = 0; x < width; x++)
        {
            const int left = x > 0 ? x - 1 : 0, right = x < width - 1 ? x + 1 : x;

            for(channel = 0; channel < 3; channel++)
            {
                scratch[(y * width + x) * 3 + channel] = (unsigned char)((image[(y * width + left) * 3 + channel] + 2 * image[(y * width + x) * 3 + channel]
                                                                           + image[(y * width + right) * 3 + channel] + 2) >> 2);
            }
        }
    }
    for(y = 0; y < height; y++)
    {
        const int above = y > 0 ? y - 1 : 0, below = y < height - 1 ? y + 1 : y;

        for(x = 0; x < width; x++)
        {
            for(channel = 0; channel < 3; channel++)
            {
                image[(y * width + x) * 3 + channel] = (unsigned char)((scratch[(above * width + x) * 3 + channel] + 2 * scratch[(y * width + x) * 3 + channel]
                                                                        + scratch[(below * width + x) * 3 + channel] + 2) >> 2);
            }
        }
    }
}

/* The bloom's blur as one integer kernel: nine bilinear taps at the offsets
   0, +-1, +-2, +-3 and +-5 times `unit` texels, with the weights 0.225, 0.15,
   0.11, 0.075 and 0.0525, folded into per-texel weights `kernel[0 .. 2 * max_radius]`
   (index = offset + max_radius). Returns the radius actually used. */
static int fab_bloom_build_kernel(double unit, double *kernel, int max_radius)
{
    static const double tap_offset[5] = {0, 1, 2, 3, 5}, tap_weight[5] = {0.225, 0.15, 0.11, 0.075, 0.0525};
    int tap, side, radius = 0, i;

    for(i = 0; i <= 2 * max_radius; i++)
    {
        kernel[i] = 0;
    }
    for(tap = 0; tap < 5; tap++)
    {
        for(side = -1; side <= 1; side += 2)
        {
            const double distance = tap_offset[tap] * unit * side;
            int first_texel;
            double fraction;

            if(tap == 0 && side > 0)
            {
                continue;       /* the centre tap is counted once */
            }
            first_texel = (int)floor(distance);
            fraction = distance - first_texel;
            if(first_texel + 1 > max_radius || first_texel < -max_radius)
            {
                continue;
            }
            /* a bilinear tap between two texels is those two texels, weighted */
            kernel[first_texel + max_radius] += tap_weight[tap] * (1 - fraction);
            kernel[first_texel + 1 + max_radius] += tap_weight[tap] * fraction;
            if(abs(first_texel) + 1 > radius)
            {
                radius = abs(first_texel) + 1;
            }
        }
    }
    return radius;
}

/* The bloom's blur of an RGB image: the kernel above vertically into
   `scratch`, then horizontally into `destination` (clamped edges, 16.16 fixed
   point weights). */
static void fab_bloom_blur(unsigned char *source, unsigned char *destination, int width, int height, double unit, unsigned char *scratch)
{
    enum { MAX_RADIUS = 12 };
    double kernel[2 * MAX_RADIUS + 1];
    int tap_offset[2 * MAX_RADIUS + 1], tap_weight[2 * MAX_RADIUS + 1];
    int tap_count = 0, x, y, channel, i;

    fab_bloom_build_kernel(unit, kernel, MAX_RADIUS);
    for(i = 0; i <= 2 * MAX_RADIUS; i++)
    {
        if(kernel[i] > 0)
        {
            tap_offset[tap_count] = i - MAX_RADIUS;
            tap_weight[tap_count] = (int)(kernel[i] * 65536 + 0.5);
            tap_count++;
        }
    }
    for(y = 0; y < height; y++)                        /* vertical pass */
    {
        for(x = 0; x < width; x++)
        {
            for(channel = 0; channel < 3; channel++)
            {
                int sum = 0;

                for(i = 0; i < tap_count; i++)
                {
                    int tap_y = y + tap_offset[i];

                    tap_y = tap_y < 0 ? 0 : (tap_y >= height ? height - 1 : tap_y);
                    sum += tap_weight[i] * source[(tap_y * width + x) * 3 + channel];
                }
                sum = (sum + 32768) >> 16;
                scratch[(y * width + x) * 3 + channel] = (unsigned char)(sum > 255 ? 255 : sum);
            }
        }
    }
    for(y = 0; y < height; y++)                        /* horizontal pass */
    {
        for(x = 0; x < width; x++)
        {
            for(channel = 0; channel < 3; channel++)
            {
                int sum = 0;

                for(i = 0; i < tap_count; i++)
                {
                    int tap_x = x + tap_offset[i];

                    tap_x = tap_x < 0 ? 0 : (tap_x >= width ? width - 1 : tap_x);
                    sum += tap_weight[i] * scratch[(y * width + tap_x) * 3 + channel];
                }
                sum = (sum + 32768) >> 16;
                destination[(y * width + x) * 3 + channel] = (unsigned char)(sum > 255 ? 255 : sum);
            }
        }
    }
}

/* Bilinear 2x upsample of an RGB image (texel centres): output texel 2i takes
   0.75 of source texel i and 0.25 of i - 1, texel 2i + 1 takes 0.75 of i and
   0.25 of i + 1, on both axes. `destination` is 2 * width by 2 * height. */
static void fab_bloom_upsample_2x(const unsigned char *source, int width, int height, unsigned char *destination)
{
    const int out_width = width * 2, out_height = height * 2;
    int x, y, channel;

    for(y = 0; y < out_height; y++)
    {
        const int near_y = y >> 1;
        int far_y = (y & 1) ? near_y + 1 : near_y - 1;

        far_y = far_y < 0 ? 0 : (far_y >= height ? height - 1 : far_y);
        for(x = 0; x < out_width; x++)
        {
            const int near_x = x >> 1;
            int far_x = (x & 1) ? near_x + 1 : near_x - 1;
            const unsigned char *near_near, *far_x_near_y, *near_x_far_y, *far_far;
            unsigned char *out = destination + (y * out_width + x) * 3;

            far_x = far_x < 0 ? 0 : (far_x >= width ? width - 1 : far_x);
            near_near = source + (near_y * width + near_x) * 3;
            far_x_near_y = source + (near_y * width + far_x) * 3;
            near_x_far_y = source + (far_y * width + near_x) * 3;
            far_far = source + (far_y * width + far_x) * 3;
            for(channel = 0; channel < 3; channel++)
            {
                out[channel] = (unsigned char)((9 * near_near[channel] + 3 * far_x_near_y[channel] + 3 * near_x_far_y[channel] + far_far[channel] + 8) >> 4);
            }
        }
    }
}

/* ========================================================== the chain */

/*
 * Build the bloom of the graded frame and add it to the frame. Steps, on a
 * quarter-size copy (each 4 x 4 block reduced to its maximum): tent filter;
 * subtract the bloom threshold; two cumulative blurs (spread, then spread x
 * 1.25) combined with max; tent filter again; add the flare; upsample 2x twice
 * back to full size; add to the frame scaled by the bloom intensity.
 * `frame` is the working frame (RGB); width and height must be multiples of 4.
 */
static void fab_bloom_apply(unsigned char *frame, int width, int height)
{
    const int quarter_width = width / 4, quarter_height = height / 4;
    const size_t quarter_bytes = (size_t)quarter_width * quarter_height * 3;
    const int threshold = (int)(fab_bloom_threshold * 255 + 0.5);
    unsigned char *quarter = malloc(quarter_bytes), *scratch = malloc(quarter_bytes);
    unsigned char *blur_near = malloc(quarter_bytes), *blur_far = malloc(quarter_bytes);
    unsigned char *half = malloc(quarter_bytes * 4), *full = malloc((size_t)width * height * 3);
    unsigned char *flare_source = NULL;
    int x, y, channel, i;

    if(!quarter || !scratch || !blur_near || !blur_far || !half || !full)
    {
        goto done;
    }
    /* quarter-size copy: the maximum of each 4 x 4 block */
    for(y = 0; y < quarter_height; y++)
    {
        for(x = 0; x < quarter_width; x++)
        {
            for(channel = 0; channel < 3; channel++)
            {
                int brightest = 0, block_x, block_y;

                for(block_y = 0; block_y < 4; block_y++)
                {
                    for(block_x = 0; block_x < 4; block_x++)
                    {
                        const int value = frame[((size_t)(y * 4 + block_y) * width + x * 4 + block_x) * 3 + channel];

                        brightest = value > brightest ? value : brightest;
                    }
                }
                quarter[(y * quarter_width + x) * 3 + channel] = (unsigned char)brightest;
            }
        }
    }
    fab_bloom_tent(quarter, quarter_width, quarter_height, scratch);
    if(fab_flare_intensity > 0)
    {
        /* the flare's source is the quarter image before the bloom's threshold */
        flare_source = malloc(quarter_bytes);
        if(flare_source)
        {
            memcpy(flare_source, quarter, quarter_bytes);
        }
    }
    for(i = 0; i < (int)quarter_bytes; i++)
    {
        quarter[i] = (unsigned char)(quarter[i] > threshold ? quarter[i] - threshold : 0);
    }
    /* two blurs, the second wider; their maximum is the bloom */
    fab_bloom_blur(quarter, blur_near, quarter_width, quarter_height, fab_bloom_spread * quarter_height / 512.0, scratch);
    fab_bloom_blur(blur_near, blur_far, quarter_width, quarter_height, fab_bloom_spread * fab_bloom_second_blur_widening * quarter_height / 512.0, scratch);
    for(i = 0; i < (int)quarter_bytes; i++)
    {
        quarter[i] = blur_near[i] > blur_far[i] ? blur_near[i] : blur_far[i];
    }
    fab_bloom_tent(quarter, quarter_width, quarter_height, scratch);
    if(flare_source)
    {
        fab_flare_add(flare_source, quarter, quarter_width, quarter_height);
    }
    fab_bloom_upsample_2x(quarter, quarter_width, quarter_height, half);
    fab_bloom_upsample_2x(half, quarter_width * 2, quarter_height * 2, full);
    {
        const int intensity = (int)(fab_bloom_intensity * 256 + 0.5);

        for(i = 0; i < width * height * 3; i++)
        {
            const int sum = frame[i] + ((intensity * full[i] + 128) >> 8);

            frame[i] = (unsigned char)(sum > 255 ? 255 : sum);
        }
    }
done:
    free(flare_source);
    free(quarter);
    free(scratch);
    free(blur_near);
    free(blur_far);
    free(half);
    free(full);
}

/*
 * Apply every enabled effect to the finished 32-bit frame, in the chain's
 * order (see the top of this file). Called by the engine once per frame
 * when fab_postfx_active() says there is something to do.
 */
void fab_postfx_apply(s_screen *screen)
{
    const int curves_on = fab_grade_curves_loaded && fab_grade_curves_enabled;
    unsigned char *screen_pixels;
    int width, height, x, y, grading;

    if(!fab_postfx_active() || !screen || screen->pixelformat != PIXEL_32)
    {
        return;
    }
    width = screen->width;
    height = screen->height;
    fab_graded_frame = realloc(fab_graded_frame, (size_t)width * height * 3);
    if(!fab_graded_frame)
    {
        return;
    }
    screen_pixels = screen->data;
    grading = fab_postfx_grading();
    /* the grade: RGBA screen -> RGB working frame */
    for(y = 0; y < height; y++)
    {
        for(x = 0; x < width; x++)
        {
            const unsigned char *source = screen_pixels + ((size_t)y * width + x) * 4;
            unsigned char *destination = fab_graded_frame + ((size_t)y * width + x) * 3;

            if(grading)
            {
                fab_grade_lookup(source, destination);
            }
            else
            {
                destination[0] = source[0];
                destination[1] = source[1];
                destination[2] = source[2];
            }
        }
    }
    if(grading && fab_bloom_intensity > 0 && width % 4 == 0 && height % 4 == 0)
    {
        fab_bloom_apply(fab_graded_frame, width, height);
    }
    fab_cinematic_apply(fab_graded_frame, width, height);
    if(grading)
    {
        fab_final_apply(fab_graded_frame, width, height);
    }
    fab_grayscale_apply(fab_graded_frame, width, height);
    /* the curves, and back to the RGBA screen */
    for(y = 0; y < height; y++)
    {
        for(x = 0; x < width; x++)
        {
            unsigned char *destination = screen_pixels + ((size_t)y * width + x) * 4;
            const unsigned char *source = fab_graded_frame + ((size_t)y * width + x) * 3;

            if(grading && curves_on)
            {
                destination[0] = fab_grade_curves[0][source[0]];
                destination[1] = fab_grade_curves[1][source[1]];
                destination[2] = fab_grade_curves[2][source[2]];
            }
            else
            {
                destination[0] = source[0];
                destination[1] = source[1];
                destination[2] = source[2];
            }
        }
    }
    fab_dissolve_apply(screen_pixels, width, height);
}
