/*
 * fab/fab_scroll.c - Scrolling background layers and emitters.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* ===================================================== scrolling background */

/*
 * Endless scrolling backgrounds: layers of
 * sprites moved every frame by dt x v (per layer of a recycler) and
 * recycled to the right when they leave the camera on the left. The file
 * (pipeline/scroll_build.py):
 *
 *   level <x0> <top>         game x of the level picture's column 0, y + z of row 0
 *   image <n> <file>
 *   layer <index> <owner> <pad> "<path>"
 *   recycler <index> <active> <margin> <n> <layer> <v> ... "<path>"
 *   piece <layer> <image> <col> <row> <depth> <blend> <order> <group> <x> <half width> <on> "<path>"
 *   uv <px per second> "<path>"   the pieces at or below the path (listed
 *                            before) scroll their image left at that speed,
 *                            wrapping (a material whose texture offset moves
 *                            with _Time, e.g. scrolling windows)
 *   emitter <owner> <x> <y> <z> <depth> <dx> <dy> <dz> <ux> <uy> <uz> <vx> <vy> <vz> <radius> <rate>
 *           <life> <speed> <width> <length> <alpha min> <alpha max> "<path>"
 *   end
 *
 * An emitter is a particle system shown with its owner recycler: particles
 * start on the disc of the radius around (x, y, z) (axes u, v), fly along
 * d at the speed for the lifetime, and are drawn as white streaks (alpha
 * between the two values) of the length back along d, at the depth.
 *
 * col, row: image top-left in level pixels at rest; x, half width: world
 * units (FAB_SC_PPU pixels each). A piece is drawn when it is on and its
 * layer's owner recycler (if any) is active. group 0 is queued below the
 * level's bglayers (z MIN_INT, negative sort ids in file order), 1 at its
 * depth (sorted with the entities), 2 below the fglayers (FRONTPANEL_Z).
 *
 * The images are RGBA PNGs drawn by the core itself (sprite queue
 * callbacks, 32-bit screens): per-pixel alpha, blend 1 additive, 2 multiply
 * (the image is the multiplier). The engine's sprites are 8-bit indexed.
 */

#define FAB_SC_PPU 20.0f
#define FAB_SC_CAMW 32.0f       /* CameraManager.WORLD_CAMERA_WIDTH */
#define FAB_SC_MAXV 32

typedef struct
{
    int w, h;
    unsigned char *px;          /* RGBA */
} fab_sc_image;

/* the most parameters an "fx" line can give */
#define FAB_FX_MAX_PARAMS 32

typedef struct
{
    int layer, img, col, row, depth, blend, group, on, w, h;
    float x0, hw, dx, alpha, alpha0;
    char *path;
    int anim, nfr, *fr;         /* animated piece: anim index, frames (image, col, row; image -1 hidden) */
    int u;                      /* texture offset in px, wrapped (a scrolling material) */
    float uspeed, uacc;         /* "uv" line: px per second, accumulated */
    int effect_kind, effect_image;   /* "fx" line: procedural effect (1 sea, 2 floating debris, 3 sky) and its second image */
    unsigned char *texel_class;      /* debris: per sprite texel, how the water affects it (FAB_FX_DRY ...) */
    unsigned char *sky_pixels;       /* sky: the rendered sky (RGB, piece-local), redrawn when the dawn changes */
    float effect_params[FAB_FX_MAX_PARAMS];   /* the effect's parameters, see fab/README.md ("fx lines") */
    int effect_param_count;          /* how many the "fx" line gave (the loader checks it is the full set for the effect) */
    float sky_rendered_dawn;         /* sky: the dawn value the cached sky was rendered for */
} fab_sc_piece;

static void fab_fx_classify_debris_texels(fab_sc_piece *piece);
static void fab_sc_fx(s_screen *scr, int x, int y, void *arg);

typedef struct
{
    int layer, nfr, fps, frame;
    char *path;
} fab_sc_anim;

typedef struct
{
    int owner, pad;
    float off, ox, oy;          /* recycler motion; script offset (fab_scroll_set_offset) */
    char *path;
} fab_sc_layer;

typedef struct
{
    int active, active0, margin, n;
    int layer[FAB_SC_MAXV];
    float v[FAB_SC_MAXV];
    char *path;
} fab_sc_rec;

#define FAB_SC_MAXP 256

typedef struct
{
    float x, y, z, a, t;
} fab_sc_particle;

typedef struct
{
    int owner, depth, n;
    float x, y, z, d[3], u[3], v[3], radius, rate, life, speed, width, length, amin, amax, acc;
    fab_sc_particle p[FAB_SC_MAXP];
} fab_sc_emitter;

static struct
{
    char path[256];
    int nimg, nlayer, nrec, npiece, nemit, nanim, ok;
    fab_sc_anim *anim;
    float x0, top;              /* "level <x0> <top>": game x of column 0, y + z of row 0 */
    float time;                 /* seconds since the file was loaded (time of the fx) */
    fab_sc_emitter *emit;
    fab_sc_image *img;
    fab_sc_layer *layer;
    fab_sc_rec *rec;
    fab_sc_piece *piece;
} fab_sc;

static void fab_fx_free(void);

static void fab_sc_free(void)
{
    int i;

    for(i = 0; i < fab_sc.nimg; i++)
    {
        free(fab_sc.img[i].px);
    }
    for(i = 0; i < fab_sc.nlayer; i++)
    {
        free(fab_sc.layer[i].path);
    }
    for(i = 0; i < fab_sc.nrec; i++)
    {
        free(fab_sc.rec[i].path);
    }
    for(i = 0; i < fab_sc.npiece; i++)
    {
        free(fab_sc.piece[i].path);
        free(fab_sc.piece[i].fr);
        free(fab_sc.piece[i].texel_class);
        free(fab_sc.piece[i].sky_pixels);
    }
    for(i = 0; i < fab_sc.nanim; i++)
    {
        free(fab_sc.anim[i].path);
    }
    free(fab_sc.anim);
    free(fab_sc.img);
    free(fab_sc.layer);
    free(fab_sc.rec);
    free(fab_sc.piece);
    free(fab_sc.emit);
    memset(&fab_sc, 0, sizeof(fab_sc));
    fab_fx_free();
}

/* the quoted tail of a line ("<path>"), or "" */
static char *fab_sc_quoted(const char *line)
{
    const char *a = strchr(line, '"'), *b;
    char *r;

    if(!a || !(b = strrchr(line, '"')) || b <= a)
    {
        return strdup("");
    }
    r = malloc(b - a);
    memcpy(r, a + 1, b - a - 1);
    r[b - a - 1] = 0;
    return r;
}

static void fab_sc_reset(void)
{
    int i;

    for(i = 0; i < fab_sc.nlayer; i++)
    {
        fab_sc.layer[i].off = 0;
        fab_sc.layer[i].ox = 0;
        fab_sc.layer[i].oy = 0;
    }
    for(i = 0; i < fab_sc.nrec; i++)
    {
        fab_sc.rec[i].active = fab_sc.rec[i].active0;
    }
    for(i = 0; i < fab_sc.nemit; i++)
    {
        fab_sc.emit[i].n = 0;
        fab_sc.emit[i].acc = 0;
    }
    for(i = 0; i < fab_sc.nanim; i++)
    {
        fab_sc.anim[i].frame = 0;
    }
    fab_sc.time = 0;
}

/* an RGBA PNG of the pak */
static int fab_sc_load_png(const char *file, fab_sc_image *im)
{
    size_t len;
    char *buf = fab_read_file(file, &len);
    png_image pi;

    if(!buf)
    {
        return 0;
    }
    memset(&pi, 0, sizeof(pi));
    pi.version = PNG_IMAGE_VERSION;
    if(!png_image_begin_read_from_memory(&pi, buf, len))
    {
        free(buf);
        return 0;
    }
    pi.format = PNG_FORMAT_RGBA;
    im->w = pi.width;
    im->h = pi.height;
    im->px = malloc(PNG_IMAGE_SIZE(pi));
    if(!im->px || !png_image_finish_read(&pi, NULL, im->px, 0, NULL))
    {
        free(im->px);
        im->px = NULL;
        png_image_free(&pi);
        free(buf);
        return 0;
    }
    free(buf);
    return 1;
}

static int fab_sc_parse(const char *path)
{
    size_t len;
    char *buf = fab_read_file(path, &len), *line, *next;
    int pass;

    if(!buf)
    {
        printf("fab_scroll_load: cannot open %s\n", path);
        return 0;
    }
    for(pass = 0; pass < 2; pass++)
    {
        int ni = 0, nl = 0, nr = 0, np = 0, ne = 0, na = 0;
        char *copy = strdup(buf);

        for(line = copy; line && *line; line = next)
        {
            char kw[16] = "";

            next = strpbrk(line, "\r\n");
            if(next)
            {
                *next++ = 0;
                while(*next == '\r' || *next == '\n')
                {
                    next++;
                }
            }
            if(sscanf(line, "%15s", kw) != 1 || kw[0] == '#')
            {
                continue;
            }
            if(!strcmp(kw, "level"))
            {
                if(pass == 1)
                {
                    sscanf(line, "level %f %f", &fab_sc.x0, &fab_sc.top);
                }
            }
            else if(!strcmp(kw, "image"))
            {
                int n;
                char file[256];

                if(sscanf(line, "image %d %255s", &n, file) == 2)
                {
                    if(pass == 0)
                    {
                        if(n + 1 > ni)
                        {
                            ni = n + 1;
                        }
                    }
                    else if(n >= 0 && n < fab_sc.nimg)
                    {
                        if(!fab_sc_load_png(file, &fab_sc.img[n]))
                        {
                            printf("fab_scroll_load: cannot load %s\n", file);
                        }
                    }
                }
            }
            else if(!strcmp(kw, "layer"))
            {
                if(pass == 1)
                {
                    fab_sc_layer *l = &fab_sc.layer[nl];

                    sscanf(line, "layer %*d %d %d", &l->owner, &l->pad);
                    l->path = fab_sc_quoted(line);
                }
                nl++;
            }
            else if(!strcmp(kw, "recycler"))
            {
                if(pass == 1)
                {
                    fab_sc_rec *r = &fab_sc.rec[nr];
                    char *p = line;
                    int k, used;

                    sscanf(p, "recycler %*d %d %d %d%n", &r->active0, &r->margin, &r->n, &used);
                    p += used;
                    if(r->n > FAB_SC_MAXV)
                    {
                        r->n = FAB_SC_MAXV;
                    }
                    for(k = 0; k < r->n; k++)
                    {
                        sscanf(p, "%d %f%n", &r->layer[k], &r->v[k], &used);
                        p += used;
                    }
                    r->path = fab_sc_quoted(line);
                }
                nr++;
            }
            else if(!strcmp(kw, "emitter"))
            {
                if(pass == 1)
                {
                    fab_sc_emitter *e = &fab_sc.emit[ne];

                    sscanf(line, "emitter %d %f %f %f %d %f %f %f %f %f %f %f %f %f %f %f %f %f %f %f %f %f",
                           &e->owner, &e->x, &e->y, &e->z, &e->depth, &e->d[0], &e->d[1], &e->d[2], &e->u[0],
                           &e->u[1], &e->u[2], &e->v[0], &e->v[1], &e->v[2], &e->radius, &e->rate, &e->life,
                           &e->speed, &e->width, &e->length, &e->amin, &e->amax);
                }
                ne++;
            }
            else if(!strcmp(kw, "piece"))
            {
                if(pass == 1)
                {
                    fab_sc_piece *q = &fab_sc.piece[np];
                    int order;

                    q->alpha = 1;
                    q->anim = -1;
                    sscanf(line, "piece %d %d %d %d %d %d %d %d %f %f %d %f", &q->layer, &q->img, &q->col, &q->row,
                           &q->depth, &q->blend, &order, &q->group, &q->x0, &q->hw, &q->on, &q->alpha);
                    q->path = fab_sc_quoted(line);
                }
                np++;
            }
            else if(!strcmp(kw, "fx"))
            {
                /* fx <kind> <second image> <p0> ... : the previous piece is drawn by a procedural effect */
                if(pass == 1 && np > 0)
                {
                    fab_sc_piece *q = &fab_sc.piece[np - 1];
                    char *p = line;
                    int k, used;

                    if(sscanf(p, "fx %d %d%n", &q->effect_kind, &q->effect_image, &used) == 2)
                    {
                        p += used;
                        for(k = 0; k < FAB_FX_MAX_PARAMS && sscanf(p, "%f%n", &q->effect_params[k], &used) == 1; k++)
                        {
                            p += used;
                        }
                        q->effect_param_count = k;
                    }
                    else
                    {
                        q->effect_kind = 0;
                    }
                }
            }
            else if(!strcmp(kw, "uv"))
            {
                float sp = 0;

                if(pass == 1 && sscanf(line, "uv %f", &sp) == 1)
                {
                    char *path = fab_sc_quoted(line);
                    size_t ln = strlen(path);
                    int k;

                    for(k = 0; k < np; k++)
                    {
                        const char *pp = fab_sc.piece[k].path;

                        if(pp && !strncmp(pp, path, ln) && (pp[ln] == 0 || pp[ln] == '/'))
                        {
                            fab_sc.piece[k].uspeed = sp;
                        }
                    }
                    free(path);
                }
            }
            else if(!strcmp(kw, "anim"))
            {
                if(pass == 1)
                {
                    fab_sc_anim *an = &fab_sc.anim[na];

                    sscanf(line, "anim %*d %d %d %d", &an->layer, &an->nfr, &an->fps);
                    an->path = fab_sc_quoted(line);
                }
                na++;
            }
            else if(!strcmp(kw, "apiece"))
            {
                if(pass == 1)
                {
                    fab_sc_piece *q = &fab_sc.piece[np];
                    int order, used, k;
                    char *p = line, tok[64];

                    q->alpha = 1;
                    sscanf(p, "apiece %d %d %d %d %d %d%n", &q->anim, &q->depth, &q->blend, &order, &q->group, &q->on,
                           &used);
                    p += used;
                    if(q->anim < 0 || q->anim >= na)
                    {
                        q->anim = 0;
                    }
                    q->nfr = 0;
                    q->fr = NULL;
                    q->path = fab_sc_quoted(line);
                    /* frames up to the quoted path */
                    for(k = 0; sscanf(p, " %63s%n", tok, &used) == 1 && tok[0] != '"'; k++)
                    {
                        int im = -1, c = 0, r = 0;

                        p += used;
                        if(strcmp(tok, "-"))
                        {
                            sscanf(tok, "%d:%d:%d", &im, &c, &r);
                        }
                        q->fr = realloc(q->fr, sizeof(int) * 3 * (k + 1));
                        q->fr[k * 3] = im;
                        q->fr[k * 3 + 1] = c;
                        q->fr[k * 3 + 2] = r;
                        q->nfr = k + 1;
                    }
                    q->img = q->nfr ? q->fr[0] : -1;
                    q->col = q->nfr ? q->fr[1] : 0;
                    q->row = q->nfr ? q->fr[2] : 0;
                }
                np++;
            }
        }
        free(copy);
        if(pass == 0)
        {
            fab_sc.nimg = ni;
            fab_sc.nlayer = nl;
            fab_sc.nrec = nr;
            fab_sc.npiece = np;
            fab_sc.nemit = ne;
            fab_sc.emit = calloc(ne ? ne : 1, sizeof(*fab_sc.emit));
            fab_sc.nanim = na;
            fab_sc.anim = calloc(na ? na : 1, sizeof(*fab_sc.anim));
            fab_sc.img = calloc(ni ? ni : 1, sizeof(*fab_sc.img));
            fab_sc.layer = calloc(nl ? nl : 1, sizeof(*fab_sc.layer));
            fab_sc.rec = calloc(nr ? nr : 1, sizeof(*fab_sc.rec));
            fab_sc.piece = calloc(np ? np : 1, sizeof(*fab_sc.piece));
        }
    }
    free(buf);
    {
        int i;

        for(i = 0; i < fab_sc.npiece; i++)
        {
            fab_sc_piece *q = &fab_sc.piece[i];
            fab_sc_image *im = (q->img >= 0 && q->img < fab_sc.nimg) ? &fab_sc.img[q->img] : NULL;

            q->alpha0 = q->alpha;
            if(q->fr)
            {
                int k;

                q->layer = fab_sc.anim[q->anim].layer;
                for(k = 0; k < q->nfr; k++)
                {
                    int n = q->fr[k * 3];

                    if(n >= 0 && (n >= fab_sc.nimg || !fab_sc.img[n].px))
                    {
                        q->fr[k * 3] = -1;
                    }
                }
            }
            if(q->layer < 0 || q->layer >= fab_sc.nlayer)
            {
                q->layer = 0;
            }
            if(!q->fr && (!im || !im->px))
            {
                q->on = 0;
                q->img = -1;
            }
            q->w = im ? im->w : 0;
            q->h = im ? im->h : 0;
            if(q->effect_kind && (q->effect_image < 0 || q->effect_image >= fab_sc.nimg || !fab_sc.img[q->effect_image].px))
            {
                q->effect_kind = 0;
            }
            if(q->effect_kind)
            {
                /* every parameter an effect reads must be on the line: nothing is assumed */
                const int needed = q->effect_kind == 1 ? 7 : (q->effect_kind == 2 ? 18 : (q->effect_kind == 3 ? 3 : 0));

                if(q->effect_param_count < needed)
                {
                    printf("fab_scroll_load: an fx line of kind %d needs %d parameters, got %d; drawn plainly\n", q->effect_kind, needed, q->effect_param_count);
                    q->effect_kind = 0;
                }
            }
            if(q->effect_kind == 3)
            {
                /* the sky: effect_params[1], effect_params[2] the images of _Day and _Sun */
                int di = (int)q->effect_params[1], si = (int)q->effect_params[2];

                if(di < 0 || di >= fab_sc.nimg || !fab_sc.img[di].px || si < 0 || si >= fab_sc.nimg
                   || !fab_sc.img[si].px)
                {
                    q->effect_kind = 0;
                }
                q->sky_rendered_dawn = -1;
            }
            if(q->effect_kind == 2)
            {
                /* debris: effect_params[2..3] is the drawn rectangle; [4..9] maps its pixel
                   centres to sprite pixels. A matrix that cannot be inverted (determinant 0)
                   maps everything to one line, so the piece is drawn plainly instead. */
                const float determinant = q->effect_params[10] * q->effect_params[14] - q->effect_params[11] * q->effect_params[13];

                q->w = (int)q->effect_params[2];
                q->h = (int)q->effect_params[3];
                if(determinant == 0)
                {
                    q->effect_kind = 0;
                }
                else
                {
                    fab_fx_classify_debris_texels(q);
                }
            }
        }
    }
    strncpy(fab_sc.path, path, sizeof(fab_sc.path) - 1);
    fab_sc.ok = 1;
    return 1;
}

/* sprite queue callback: the piece's image at (x, y) of a 32-bit screen */
static void fab_sc_blit(s_screen *scr, int x, int y, void *arg)
{
    fab_sc_piece *q = (fab_sc_piece *)arg;
    fab_sc_image *im;
    int i, j, x0, y0, x1, y1;

    if(!scr || scr->pixelformat != PIXEL_32 || q->img < 0 || q->img >= fab_sc.nimg)
    {
        return;
    }
    im = &fab_sc.img[q->img];
    if(!im->px)
    {
        fprintf(stderr, "fab_sc_blit: image %d not loaded (%s)\n", q->img, q->path);
        return;
    }
    x0 = x < 0 ? 0 : x;
    y0 = y < 0 ? 0 : y;
    x1 = x + im->w > scr->width ? scr->width : x + im->w;
    y1 = y + im->h > scr->height ? scr->height : y + im->h;
    for(j = y0; j < y1; j++)
    {
        const unsigned char *row = im->px + (size_t)(j - y) * im->w * 4;
        const unsigned char *s = row + (size_t)(x0 - x) * 4;
        unsigned char *d = (unsigned char *)scr->data + ((size_t)j * scr->width + x0) * 4;
        int sx = ((x0 - x + q->u) % im->w + im->w) % im->w;

        for(i = x0; i < x1; i++, s += 4, d += 4)
        {
            if(q->u)
            {
                /* the texture wraps (a UV-scrolled material) */
                s = row + (size_t)sx * 4;
                if(++sx == im->w)
                {
                    sx = 0;
                }
            }
            unsigned a = s[3];

            if(q->alpha < 1)
            {
                a = (unsigned)(a * q->alpha + 0.5f);
            }
            if(!a)
            {
                continue;
            }
            if(q->blend == 3)
            {
                /* multiply by lerp(1, colour, alpha) (Particles/Multiply) */
                d[0] = (unsigned char)((d[0] * (255 * 255 - a * (255 - s[0])) + 32512) / 65025);
                d[1] = (unsigned char)((d[1] * (255 * 255 - a * (255 - s[1])) + 32512) / 65025);
                d[2] = (unsigned char)((d[2] * (255 * 255 - a * (255 - s[2])) + 32512) / 65025);
            }
            else if(q->blend == 2)
            {
                d[0] = (unsigned char)((d[0] * s[0] + 127) / 255);
                d[1] = (unsigned char)((d[1] * s[1] + 127) / 255);
                d[2] = (unsigned char)((d[2] * s[2] + 127) / 255);
            }
            else if(q->blend == 1)
            {
                unsigned r = d[0] + (s[0] * a + 127) / 255, g = d[1] + (s[1] * a + 127) / 255,
                         b = d[2] + (s[2] * a + 127) / 255;

                d[0] = r > 255 ? 255 : r;
                d[1] = g > 255 ? 255 : g;
                d[2] = b > 255 ? 255 : b;
            }
            else if(a == 255)
            {
                d[0] = s[0];
                d[1] = s[1];
                d[2] = s[2];
            }
            else
            {
                d[0] = (unsigned char)((s[0] * a + d[0] * (255 - a) + 127) / 255);
                d[1] = (unsigned char)((s[1] * a + d[1] * (255 - a) + 127) / 255);
                d[2] = (unsigned char)((s[2] * a + d[2] * (255 - a) + 127) / 255);
            }
        }
    }
}

/* sprite queue callback: the streaks of an emitter (stretched billboards
   along -x or +x: horizontal, length and width in world units). The
   material is a round soft blob: stretched, it
   fades to nothing at the ends and at the edges. Its coverage is
   approximated by (1 - r)^2 of the distance r from the centre (1 at the
   rim): a Gaussian-like blob, a quarter of its peak half way out; a flat
   rectangle made the streaks hard lines that flashed by. */
static void fab_sc_streaks(s_screen *scr, int x, int y, void *arg)
{
    fab_sc_emitter *e = (fab_sc_emitter *)arg;
    int k, i, j, w;

    if(!scr || scr->pixelformat != PIXEL_32)
    {
        return;
    }
    w = (int)(e->width * FAB_SC_PPU + 0.5f);
    if(w < 1)
    {
        w = 1;
    }
    for(k = 0; k < e->n; k++)
    {
        const fab_sc_particle *p = &e->p[k];
        /* the billboard reaches back from the particle, against its motion */
        float xa = p->x, xb = p->x - e->d[0] * e->length;
        int c0 = x + (int)floorf(((xa < xb ? xa : xb) - fab_sc.x0) * FAB_SC_PPU);
        int c1 = x + (int)floorf(((xa < xb ? xb : xa) - fab_sc.x0) * FAB_SC_PPU);
        int r0 = y + (int)floorf((fab_sc.top - (p->y + p->z)) * FAB_SC_PPU - w * 0.5f + 0.5f);
        float pa = p->a, cx = (c0 + c1) * 0.5f, hl = (c1 - c0) * 0.5f, cy = r0 + w * 0.5f, hw = w * 0.5f;

        if(pa <= 0.0f || hl <= 0.0f)
        {
            continue;
        }
        if(c0 < 0)
        {
            c0 = 0;
        }
        if(c1 > scr->width)
        {
            c1 = scr->width;
        }
        for(j = r0; j < r0 + w; j++)
        {
            unsigned char *d;
            float v = (j + 0.5f - cy) / hw;

            if(j < 0 || j >= scr->height)
            {
                continue;
            }
            d = (unsigned char *)scr->data + ((size_t)j * scr->width + c0) * 4;
            for(i = c0; i < c1; i++, d += 4)
            {
                float u = (i + 0.5f - cx) / hl, r2 = u * u + v * v, f;
                unsigned a;

                if(r2 >= 1.0f)
                {
                    continue;
                }
                f = 1.0f - sqrtf(r2);
                f *= f;
                a = (unsigned)(pa * f * 255.0f + 0.5f);
                if(!a)
                {
                    continue;
                }
                d[0] = (unsigned char)((255 * a + d[0] * (255 - a) + 127) / 255);
                d[1] = (unsigned char)((255 * a + d[1] * (255 - a) + 127) / 255);
                d[2] = (unsigned char)((255 * a + d[2] * (255 - a) + 127) / 255);
            }
        }
    }
}

/* own generator: the engine's random sequence is left alone */
static unsigned fab_sc_seed = 12345u;

static float fab_sc_rand01(void)
{
    fab_sc_seed = fab_sc_seed * 1664525u + 1013904223u;
    return (float)(fab_sc_seed >> 8) / 16777216.0f;
}

//fab_scroll_load(path): "" unloads
HRESULT fab_scroll_load(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    int i;

    if(!path)
    {
        printf("Function requires a path: fab_scroll_load(path)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    if(fab_sc.ok && !strcmp(fab_sc.path, path))
    {
        /* same file: back to the rest state */
        fab_sc_reset();
        for(i = 0; i < fab_sc.npiece; i++)
        {
            fab_sc.piece[i].dx = 0;
            fab_sc.piece[i].alpha = fab_sc.piece[i].alpha0;
        }
        fab_ret_long(pretvar, 1);
        return S_OK;
    }
    fab_sc_free();
    if(!path[0])
    {
        fab_ret_long(pretvar, 1);
        return S_OK;
    }
    fab_ret_long(pretvar, fab_sc_parse(path));
    fab_sc_reset();
    return S_OK;
}

/* the pieces' "on" flags of the file are reloaded with the file only: they
   change through fab_scroll_set_visible */

//fab_scroll_set_recycler_active(path, on): a recycler (its object's active state)
HRESULT fab_scroll_set_recycler_active(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    LONG on = 0;
    int i, found = 0;

    fab_arg_long(varlist, 1, paramCount, &on);
    for(i = 0; path && i < fab_sc.nrec; i++)
    {
        if(!strcmp(fab_sc.rec[i].path, path))
        {
            fab_sc.rec[i].active = on ? 1 : 0;
            found = 1;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_visible(path, on): every piece at or below that object
HRESULT fab_scroll_set_visible(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    LONG on = 0;
    int i, found = 0;
    size_t ln;

    fab_arg_long(varlist, 1, paramCount, &on);
    if(!path)
    {
        fab_ret_long(pretvar, 0);
        return S_OK;
    }
    ln = strlen(path);
    for(i = 0; i < fab_sc.npiece; i++)
    {
        const char *p = fab_sc.piece[i].path;

        if(!strncmp(p, path, ln) && (p[ln] == 0 || p[ln] == '/'))
        {
            fab_sc.piece[i].on = on ? 1 : 0;
            found++;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_offset(path, dx, dy): a layer drawn moved by (dx, dy) world units
//(y up), e.g. a rigid layer no recycler moves
HRESULT fab_scroll_set_offset(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    DOUBLE dx = 0, dy = 0;
    int i, found = 0;

    fab_arg_double(varlist, 1, paramCount, &dx);
    fab_arg_double(varlist, 2, paramCount, &dy);
    for(i = 0; path && i < fab_sc.nlayer; i++)
    {
        if(!strcmp(fab_sc.layer[i].path, path))
        {
            fab_sc.layer[i].ox = (float)dx;
            fab_sc.layer[i].oy = (float)dy;
            found = 1;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_clip_time(root, t): the clip of an animated root at t seconds (frame
//1 + t x fps, the last one held); t < 0: the rest pose
HRESULT fab_scroll_set_clip_time(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    DOUBLE t = -1;
    int i, found = 0;

    fab_arg_double(varlist, 1, paramCount, &t);
    for(i = 0; path && i < fab_sc.nanim; i++)
    {
        fab_sc_anim *an = &fab_sc.anim[i];

        if(!strcmp(an->path, path))
        {
            an->frame = t < 0 ? 0 : 1 + (int)floor(t * an->fps + 1e-6);
            if(an->frame >= an->nfr)
            {
                an->frame = an->nfr - 1;
            }
            found = 1;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_alpha(path, a): the opacity (0..1) of every piece at or below that
//object path; returns the count
HRESULT fab_scroll_set_alpha(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    DOUBLE a = 1;
    int i, found = 0;
    size_t ln;

    fab_arg_double(varlist, 1, paramCount, &a);
    if(!path)
    {
        fab_ret_long(pretvar, 0);
        return S_OK;
    }
    ln = strlen(path);
    for(i = 0; i < fab_sc.npiece; i++)
    {
        const char *p = fab_sc.piece[i].path;

        if(!strncmp(p, path, ln) && (p[ln] == 0 || p[ln] == '/'))
        {
            fab_sc.piece[i].alpha = a < 0 ? 0 : (a > 1 ? 1 : (float)a);
            found++;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_texture_shift(path, px): the pieces of that path (or below it) drawn with
//their image shifted left by px, wrapping (a material whose texture offset
//scrolls, e.g. scrolling window quads); returns the count
HRESULT fab_scroll_set_texture_shift(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    LONG u = 0;
    int i, found = 0;
    size_t ln;

    fab_arg_long(varlist, 1, paramCount, &u);
    if(!path)
    {
        fab_ret_long(pretvar, 0);
        return S_OK;
    }
    ln = strlen(path);
    for(i = 0; i < fab_sc.npiece; i++)
    {
        const char *p = fab_sc.piece[i].path;

        if(!strncmp(p, path, ln) && (p[ln] == 0 || p[ln] == '/'))
        {
            fab_sc.piece[i].u = (int)u;
            found++;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_set_effect_param(path, k, value): parameter k of the procedural effect of every fx
//piece at or below that path (the sea's _Scroll: k 0); returns the count
HRESULT fab_scroll_set_effect_param(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    LONG k = 0;
    DOUBLE v = 0;
    int i, found = 0;
    size_t ln;

    fab_arg_long(varlist, 1, paramCount, &k);
    fab_arg_double(varlist, 2, paramCount, &v);
    if(!path || k < 0 || k >= FAB_FX_MAX_PARAMS)
    {
        fab_ret_long(pretvar, 0);
        return S_OK;
    }
    ln = strlen(path);
    for(i = 0; i < fab_sc.npiece; i++)
    {
        const char *p = fab_sc.piece[i].path;

        if(fab_sc.piece[i].effect_kind && !strncmp(p, path, ln) && (p[ln] == 0 || p[ln] == '/'))
        {
            fab_sc.piece[i].effect_params[k] = (float)v;
            found++;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}

//fab_scroll_update(dt, camleft): moves and recycles the active recyclers'
//layers (camleft: world x of the screen's left edge), then queues the shown
//pieces; once per frame
HRESULT fab_scroll_update(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    DOUBLE dt = 0, cl = 0;
    int i, k, j;

    *pretvar = NULL;
    if(!fab_sc.ok || !fab_arg_double(varlist, 0, paramCount, &dt) || !fab_arg_double(varlist, 1, paramCount, &cl))
    {
        return S_OK;
    }
    fab_sc.time += (float)dt;
    for(i = 0; i < fab_sc.nrec; i++)
    {
        fab_sc_rec *r = &fab_sc.rec[i];

        if(!r->active)
        {
            continue;
        }
        for(k = 0; k < r->n; k++)
        {
            int li = r->layer[k];
            fab_sc_layer *l;

            if(li < 0 || li >= fab_sc.nlayer)
            {
                continue;
            }
            l = &fab_sc.layer[li];
            l->off += (float)dt * r->v[k];
            /* Layer.Recylce(extraMargin) */
            for(j = 0; j < fab_sc.npiece; j++)
            {
                fab_sc_piece *q = &fab_sc.piece[j];
                float x;

                if(q->layer != li)
                {
                    continue;
                }
                x = q->x0 + l->off + q->dx;
                if(x < (float)cl - r->margin - q->hw - l->pad)
                {
                    q->dx += FAB_SC_CAMW + r->margin * 2 + q->hw + l->pad;
                }
            }
        }
    }
    /* the scrolling materials (uv lines) */
    for(j = 0; j < fab_sc.npiece; j++)
    {
        fab_sc_piece *q = &fab_sc.piece[j];

        if(q->uspeed != 0 && q->img >= 0 && q->img < fab_sc.nimg && fab_sc.img[q->img].w > 0)
        {
            float w = (float)fab_sc.img[q->img].w;

            q->uacc = fmodf(q->uacc + (float)dt * q->uspeed, w);
            if(q->uacc < 0)
            {
                q->uacc += w;
            }
            q->u = (int)q->uacc;
        }
    }
    /* the emitters of the active recyclers: emission, motion, death */
    for(i = 0; i < fab_sc.nemit; i++)
    {
        fab_sc_emitter *e = &fab_sc.emit[i];

        if(e->owner >= 0 && e->owner < fab_sc.nrec && !fab_sc.rec[e->owner].active)
        {
            continue;
        }
        for(k = 0; k < e->n; k++)
        {
            fab_sc_particle *p = &e->p[k];

            p->t += (float)dt;
            if(p->t >= e->life)
            {
                e->p[k--] = e->p[--e->n];
                continue;
            }
            p->x += e->d[0] * e->speed * (float)dt;
            p->y += e->d[1] * e->speed * (float)dt;
            p->z += e->d[2] * e->speed * (float)dt;
        }
        e->acc += (float)dt * e->rate;
        while(e->acc >= 1.0f)
        {
            float r = e->radius * sqrtf(fab_sc_rand01()), th = 6.2831853f * fab_sc_rand01();
            float cu = r * cosf(th), cv = r * sinf(th);
            fab_sc_particle *p;

            e->acc -= 1.0f;
            if(e->n >= FAB_SC_MAXP)
            {
                continue;
            }
            p = &e->p[e->n++];
            p->x = e->x + e->u[0] * cu + e->v[0] * cv;
            p->y = e->y + e->u[1] * cu + e->v[1] * cv;
            p->z = e->z + e->u[2] * cu + e->v[2] * cv;
            p->a = e->amin + (e->amax - e->amin) * fab_sc_rand01();
            p->t = 0;
        }
        /* screen origin of the level: x = -advancex, row of y + z = 0 */
        /* (x, y): screen place of the level picture's top-left */
        spriteq_add_callback((int)floorf(-advancex + 0.5f), (int)floorf(-advancey + 0.5f), e->depth, 0, fab_sc_streaks, e);
    }
    for(j = 0; j < fab_sc.npiece; j++)
    {
        fab_sc_piece *q = &fab_sc.piece[j];
        fab_sc_layer *l = &fab_sc.layer[q->layer];
        int x, y, z, sid;

        if(q->fr)
        {
            /* animated piece: the frame of its clip (0: the rest pose, shown
               when on; the clip's frames show what the clip shows) */
            int f = fab_sc.anim[q->anim].frame;

            if(f >= q->nfr)
            {
                f = q->nfr - 1;
            }
            if(f == 0 && !q->on)
            {
                continue;
            }
            q->img = q->fr[f * 3];
            q->col = q->fr[f * 3 + 1];
            q->row = q->fr[f * 3 + 2];
            if(q->img < 0)
            {
                continue;
            }
            q->w = fab_sc.img[q->img].w;
            q->h = fab_sc.img[q->img].h;
        }
        else if(!q->on)
        {
            continue;
        }
        if(q->img < 0 || q->alpha <= 0 || (l->owner >= 0 && l->owner < fab_sc.nrec && !fab_sc.rec[l->owner].active))
        {
            continue;
        }
        /* truncated as the engine's layers and panels are ((int)(offset -
           advancex)): rounded, a piece snapped half a pixel of camera travel
           apart from the panel beside it, and their seam shimmered while the
           camera crept (the Train's wagon sides) */
        x = (int)(q->col + (l->off + q->dx + l->ox) * FAB_SC_PPU - advancex);
        y = (int)floorf(q->row - l->oy * FAB_SC_PPU - advancey + 0.5f);
        if(x >= videomodes.hRes || x + q->w <= 0 || y >= videomodes.vRes || y + q->h <= 0)
        {
            continue;
        }
        if(q->group == 0)
        {
            z = MIN_INT;
            sid = -1000000 + j;
        }
        else if(q->group == 1)
        {
            /* the sort id keeps pieces of the same depth in file order: with
               0 for all, the queue's sort (not stable) swapped them from one
               frame to the next (the Set's fallen spotlight and its shadow,
               both at depth 562, flickered) */
            z = q->depth;
            sid = j;
        }
        else
        {
            z = FRONTPANEL_Z;
            sid = -1000000 + j;
        }
        spriteq_add_callback(x, y, z, sid, q->effect_kind ? fab_sc_fx : fab_sc_blit, q);
    }
    return S_OK;
}
