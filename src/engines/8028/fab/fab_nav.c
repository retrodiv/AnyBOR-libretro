/*
 * fab/fab_nav.c - Navigation map: walkable area, floor height, ray casts, paths.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* ========================================================= navigation map */

/*
 * File format (the "walk map"):
 *
 *   grid <x0> <z0> <cell> <columns>
 *   col <index> <n> <z0> <z1> <y0> <y1> [...]    n intervals of column index
 *   patch <name> <box|disc> <cx> <cz> <a> <b> <cos> <sin> <ylo> <yhi> <on>
 *   end
 *
 * Column i covers x0 + i cell ... x0 + (i + 1) cell; an interval is walkable
 * from z0 to z1 (cell centres, extended by half a cell) with the floor
 * height going linearly from y0 to y1. A patch removes the floor points
 * inside it (box: |local x| <= a, |local z| <= b in the frame rotated by
 * (cos, sin) about Y; disc: radius a) whose height is in [ylo, yhi].
 */

typedef struct
{
    float z0, z1, y0, y1;
} fab_nav_iv;

typedef struct
{
    char name[128];
    int box, on;
    float cx, cz, a, b, c, s, ylo, yhi;
} fab_nav_patch_t;

typedef struct
{
    char path[256];
    float x0, z0, cell;
    int ncols;
    int *first;             /* first interval of column i, ncols + 1 entries */
    fab_nav_iv *iv;
    int niv;
    fab_nav_patch_t *patch;
    int npatch;
} fab_nav_map;

#define FAB_NAV_MAX 16
static fab_nav_map *fab_navs[FAB_NAV_MAX + 1];

static void fab_nav_free_map(fab_nav_map *m)
{
    if(!m)
    {
        return;
    }
    free(m->first);
    free(m->iv);
    free(m->patch);
    free(m);
}

/* Reads a whole pak file into memory (NUL terminated). */
static char *fab_read_file(const char *path, size_t *len)
{
    int h = openpackfile(path, packfile);
    int size;
    char *buf;

    if(h < 0)
    {
        return NULL;
    }
    size = seekpackfile(h, 0, SEEK_END);
    seekpackfile(h, 0, SEEK_SET);
    buf = malloc(size + 1);
    if(!buf)
    {
        closepackfile(h);
        return NULL;
    }
    if(readpackfile(h, buf, size) != size)
    {
        free(buf);
        closepackfile(h);
        return NULL;
    }
    closepackfile(h);
    buf[size] = 0;
    if(len)
    {
        *len = size;
    }
    return buf;
}

static fab_nav_map *fab_nav_parse(const char *path)
{
    size_t len;
    char *buf = fab_read_file(path, &len), *line, *next, *tok, *save;
    fab_nav_map *m;
    int pass, col, n, k, cap_iv = 0, cap_p = 0, last = -1;
    int *count = NULL;

    if(!buf)
    {
        printf("fab_nav_load: cannot open %s\n", path);
        return NULL;
    }
    m = calloc(1, sizeof(*m));
    strncpy(m->path, path, sizeof(m->path) - 1);
    /* two passes: sizes, then data */
    for(pass = 0; pass < 2; pass++)
    {
        char *copy = strdup(buf);

        m->niv = 0;
        m->npatch = 0;
        for(line = copy; line && *line; line = next)
        {
            next = strpbrk(line, "\r\n");
            if(next)
            {
                *next++ = 0;
                while(*next == '\r' || *next == '\n')
                {
                    next++;
                }
            }
            tok = strtok_r(line, " \t", &save);
            if(!tok || tok[0] == '#')
            {
                continue;
            }
            if(!strcmp(tok, "grid"))
            {
                m->x0 = atof(strtok_r(NULL, " \t", &save));
                m->z0 = atof(strtok_r(NULL, " \t", &save));
                m->cell = atof(strtok_r(NULL, " \t", &save));
                m->ncols = atoi(strtok_r(NULL, " \t", &save));
                if(pass == 0)
                {
                    count = calloc(m->ncols + 1, sizeof(int));
                }
            }
            else if(!strcmp(tok, "col") && count)
            {
                col = atoi(strtok_r(NULL, " \t", &save));
                n = atoi(strtok_r(NULL, " \t", &save));
                if(col < 0 || col >= m->ncols)
                {
                    continue;
                }
                if(pass == 0)
                {
                    count[col] = n;
                    m->niv += n;
                    continue;
                }
                for(k = 0; k < n; k++)
                {
                    fab_nav_iv *v = &m->iv[m->first[col] + k];

                    v->z0 = atof(strtok_r(NULL, " \t", &save));
                    v->z1 = atof(strtok_r(NULL, " \t", &save));
                    v->y0 = atof(strtok_r(NULL, " \t", &save));
                    v->y1 = atof(strtok_r(NULL, " \t", &save));
                }
            }
            else if(!strcmp(tok, "patch"))
            {
                if(pass == 0)
                {
                    m->npatch++;
                    continue;
                }
                {
                    fab_nav_patch_t *p = &m->patch[m->npatch++];

                    strncpy(p->name, strtok_r(NULL, " \t", &save), sizeof(p->name) - 1);
                    p->box = !strcmp(strtok_r(NULL, " \t", &save), "box");
                    p->cx = atof(strtok_r(NULL, " \t", &save));
                    p->cz = atof(strtok_r(NULL, " \t", &save));
                    p->a = atof(strtok_r(NULL, " \t", &save));
                    p->b = atof(strtok_r(NULL, " \t", &save));
                    p->c = atof(strtok_r(NULL, " \t", &save));
                    p->s = atof(strtok_r(NULL, " \t", &save));
                    p->ylo = atof(strtok_r(NULL, " \t", &save));
                    p->yhi = atof(strtok_r(NULL, " \t", &save));
                    p->on = atoi(strtok_r(NULL, " \t", &save));
                }
            }
        }
        free(copy);
        if(pass == 0)
        {
            if(!count)
            {
                break;
            }
            m->first = calloc(m->ncols + 1, sizeof(int));
            for(col = 0; col < m->ncols; col++)
            {
                m->first[col + 1] = m->first[col] + count[col];
            }
            m->iv = calloc(m->niv ? m->niv : 1, sizeof(fab_nav_iv));
            m->patch = calloc(m->npatch ? m->npatch : 1, sizeof(fab_nav_patch_t));
        }
    }
    (void)cap_iv;
    (void)cap_p;
    (void)last;
    free(count);
    free(buf);
    if(!m->first)
    {
        fab_nav_free_map(m);
        printf("fab_nav_load: no grid in %s\n", path);
        return NULL;
    }
    printf("fab_nav_load: %s: %d columns, %d intervals, %d patches\n", path, m->ncols, m->niv, m->npatch);
    return m;
}

static fab_nav_map *fab_nav_get(ScriptVariant **v, int n)
{
    LONG h;

    if(!fab_arg_long(v, 0, n, &h) || h < 1 || h > FAB_NAV_MAX)
    {
        return NULL;
    }
    return fab_navs[h];
}

static int fab_nav_patched(const fab_nav_map *m, float x, float y, float z)
{
    int i;

    for(i = 0; i < m->npatch; i++)
    {
        const fab_nav_patch_t *p = &m->patch[i];
        float dx, dz;

        if(!p->on || y < p->ylo || y > p->yhi)
        {
            continue;
        }
        dx = x - p->cx;
        dz = z - p->cz;
        if(p->box)
        {
            float u = dx * p->c + dz * p->s, w = -dx * p->s + dz * p->c;

            if(fabsf(u) <= p->a && fabsf(w) <= p->b)
            {
                return 1;
            }
        }
        else if(dx * dx + dz * dz <= p->a * p->a)
        {
            return 1;
        }
    }
    return 0;
}

static float fab_nav_iv_y(const fab_nav_iv *v, float z)
{
    if(v->z1 - v->z0 < 0.001f)
    {
        return v->y0;
    }
    if(z < v->z0)
    {
        z = v->z0;
    }
    if(z > v->z1)
    {
        z = v->z1;
    }
    return v->y0 + (v->y1 - v->y0) * (z - v->z0) / (v->z1 - v->z0);
}

static int fab_nav_col(const fab_nav_map *m, float x)
{
    return (int)floorf((x - m->x0) / m->cell);
}

/*
 * Nearest point of column c to (y, z): distance^2 = dz^2 + (|dy| - climb)+^2
 * (a slope is followed in plan, another floor is far). Patched points are
 * skipped by stepping out of the patch along z.
 */
static int fab_nav_col_nearest(const fab_nav_map *m, int c, float y, float z, float climb,
                               float *bd, float *bz, float *by)
{
    int k, found = 0;
    float x, h = m->cell * 0.5f;

    if(c < 0 || c >= m->ncols)
    {
        return 0;
    }
    x = m->x0 + (c + 0.5f) * m->cell;
    for(k = m->first[c]; k < m->first[c + 1]; k++)
    {
        const fab_nav_iv *v = &m->iv[k];
        float z0 = v->z0 - h, z1 = v->z1 + h, pz = z, py, e, d;

        if(pz < z0)
        {
            pz = z0;
        }
        if(pz > z1)
        {
            pz = z1;
        }
        if(m->npatch && fab_nav_patched(m, x, fab_nav_iv_y(v, pz), pz))
        {
            float a = pz, b = pz;
            int ok = 0;

            while(a >= z0 || b <= z1)
            {
                a -= m->cell;
                b += m->cell;
                if(a >= z0 && !fab_nav_patched(m, x, fab_nav_iv_y(v, a), a))
                {
                    pz = a;
                    ok = 1;
                    break;
                }
                if(b <= z1 && !fab_nav_patched(m, x, fab_nav_iv_y(v, b), b))
                {
                    pz = b;
                    ok = 1;
                    break;
                }
            }
            if(!ok)
            {
                continue;
            }
        }
        py = fab_nav_iv_y(v, pz);
        e = fabsf(py - y) - climb;
        if(e < 0)
        {
            e = 0;
        }
        d = (pz - z) * (pz - z) + e * e;
        if(!found || d < *bd)
        {
            *bd = d;
            *bz = pz;
            *by = py;
            found = 1;
        }
    }
    return found;
}

static int fab_nav_sample_pt(const fab_nav_map *m, float x, float y, float z, float maxd, float climb,
                             float *ox, float *oy, float *oz)
{
    int c = fab_nav_col(m, x), k, side, kmax = (int)floorf(maxd / m->cell) + 1, found = 0;
    float best = maxd * maxd, d, pz, py, cx, dx;

    for(k = 0; k <= kmax; k++)
    {
        dx = (k - 1) * m->cell;
        if(k > 0 && found && dx * dx >= best)
        {
            break;
        }
        for(side = -1; side <= 1; side += 2)
        {
            if(k == 0 && side > 0)
            {
                continue;
            }
            if(!fab_nav_col_nearest(m, c + k * side, y, z, climb, &d, &pz, &py))
            {
                continue;
            }
            cx = (k == 0) ? x : m->x0 + (c + k * side + 0.5f) * m->cell - side * m->cell * 0.5f;
            d += (cx - x) * (cx - x);
            if(d <= best)
            {
                best = d;
                *ox = cx;
                *oy = py;
                *oz = pz;
                found = 1;
            }
        }
    }
    return found;
}

static int fab_nav_floor_at(const fab_nav_map *m, float x, float y, float z, float *out)
{
    int c = fab_nav_col(m, x), k, found = 0;
    float h = m->cell * 0.5f, best = -1e9f;

    if(c < 0 || c >= m->ncols)
    {
        return 0;
    }
    for(k = m->first[c]; k < m->first[c + 1]; k++)
    {
        const fab_nav_iv *v = &m->iv[k];
        float fy;

        if(z < v->z0 - h || z > v->z1 + h)
        {
            continue;
        }
        fy = fab_nav_iv_y(v, z);
        if(fy <= y + 1.0f && fy > best)
        {
            best = fy;
            found = 1;
        }
    }
    if(found)
    {
        *out = best;
    }
    return found;
}

static int fab_nav_on(const fab_nav_map *m, float x, float y, float z)
{
    int c = fab_nav_col(m, x), k;
    float h = m->cell * 0.5f;

    if(c < 0 || c >= m->ncols)
    {
        return 0;
    }
    for(k = m->first[c]; k < m->first[c + 1]; k++)
    {
        const fab_nav_iv *v = &m->iv[k];
        float fy;

        if(z < v->z0 - h || z > v->z1 + h)
        {
            continue;
        }
        fy = fab_nav_iv_y(v, z);
        if(fabsf(fy - y) <= 1.0f && !(m->npatch && fab_nav_patched(m, x, fy, z)))
        {
            return 1;
        }
    }
    return 0;
}

//fab_nav_load(path)
HRESULT fab_nav_load(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    const char *path = fab_arg_str(varlist, 0, paramCount);
    int i, slot = 0;
    fab_nav_map *m;

    if(!path)
    {
        printf("Function requires a path: fab_nav_load(path)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    for(i = 1; i <= FAB_NAV_MAX; i++)
    {
        if(fab_navs[i] && !strcmp(fab_navs[i]->path, path))
        {
            fab_ret_long(pretvar, i);
            return S_OK;
        }
        if(!fab_navs[i] && !slot)
        {
            slot = i;
        }
    }
    if(!slot)
    {
        /* reuse the oldest slot */
        slot = 1;
        fab_nav_free_map(fab_navs[1]);
        fab_navs[1] = NULL;
    }
    m = fab_nav_parse(path);
    fab_navs[slot] = m;
    fab_ret_long(pretvar, m ? slot : 0);
    return S_OK;
}

//fab_nav_unload(h)
HRESULT fab_nav_unload(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG h;

    *pretvar = NULL;
    if(fab_arg_long(varlist, 0, paramCount, &h) && h >= 1 && h <= FAB_NAV_MAX)
    {
        fab_nav_free_map(fab_navs[h]);
        fab_navs[h] = NULL;
    }
    return S_OK;
}

//fab_nav_nearest_point(h, x, y, z, maxd, climb, out)
HRESULT fab_nav_nearest_point(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    fab_nav_map *m = fab_nav_get(varlist, paramCount);
    DOUBLE x, y, z, d, climb;
    Varlist *out = fab_arg_array(varlist, 6, paramCount);
    float ox = 0, oy = 0, oz = 0;

    if(!m || !out || !fab_arg_double(varlist, 1, paramCount, &x) || !fab_arg_double(varlist, 2, paramCount, &y)
       || !fab_arg_double(varlist, 3, paramCount, &z) || !fab_arg_double(varlist, 4, paramCount, &d)
       || !fab_arg_double(varlist, 5, paramCount, &climb))
    {
        printf("Function requires: fab_nav_nearest_point(handle, x, y, z, maxdist, climb, out_array)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    if(!fab_nav_sample_pt(m, x, y, z, d, climb, &ox, &oy, &oz))
    {
        fab_ret_long(pretvar, 0);
        return S_OK;
    }
    fab_array_set_double(out, 0, ox);
    fab_array_set_double(out, 1, oy);
    fab_array_set_double(out, 2, oz);
    fab_ret_long(pretvar, 1);
    return S_OK;
}

//fab_nav_floor_height(h, x, y, z)
HRESULT fab_nav_floor_height(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    fab_nav_map *m = fab_nav_get(varlist, paramCount);
    DOUBLE x, y, z;
    float f;

    if(!m || !fab_arg_double(varlist, 1, paramCount, &x) || !fab_arg_double(varlist, 2, paramCount, &y)
       || !fab_arg_double(varlist, 3, paramCount, &z))
    {
        printf("Function requires: fab_nav_floor_height(handle, x, y, z)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    fab_ret_double(pretvar, fab_nav_floor_at(m, x, y, z, &f) ? f : y);
    return S_OK;
}

//fab_nav_trace_line(h, ax, az, bx, bz, y, step, out)
HRESULT fab_nav_trace_line(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    fab_nav_map *m = fab_nav_get(varlist, paramCount);
    DOUBLE ax, az, bx, bz, y, step;
    Varlist *out = fab_arg_array(varlist, 7, paramCount);
    double len, t, x, z, lx, lz;
    float f;
    int i, n, blocked = 0;

    if(!m || !out || !fab_arg_double(varlist, 1, paramCount, &ax) || !fab_arg_double(varlist, 2, paramCount, &az)
       || !fab_arg_double(varlist, 3, paramCount, &bx) || !fab_arg_double(varlist, 4, paramCount, &bz)
       || !fab_arg_double(varlist, 5, paramCount, &y) || !fab_arg_double(varlist, 6, paramCount, &step) || step <= 0)
    {
        printf("Function requires: fab_nav_trace_line(handle, ax, az, bx, bz, y, step, out_array)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    len = sqrt((bx - ax) * (bx - ax) + (bz - az) * (bz - az));
    lx = ax;
    lz = az;
    n = (int)floor(len / step) + 1;
    for(i = 1; i <= n && len > 0; i++)
    {
        t = i * step / len;
        if(t > 1)
        {
            t = 1;
        }
        x = ax + (bx - ax) * t;
        z = az + (bz - az) * t;
        if(!fab_nav_floor_at(m, x, y, z, &f))
        {
            f = y;
        }
        if(!fab_nav_on(m, x, f, z))
        {
            blocked = 1;
            break;
        }
        lx = x;
        lz = z;
        y = f;
    }
    fab_array_set_double(out, 0, blocked ? lx : bx);
    fab_array_set_double(out, 1, blocked ? lz : bz);
    fab_ret_long(pretvar, blocked);
    return S_OK;
}


/* the segment a -> b on the walk map at about height y (fab_nav_trace_line's test) */
static int fab_nav_clear_y(const fab_nav_map *m, double ax, double az, double bx, double bz, float y, float *ey);

static int fab_nav_clear(const fab_nav_map *m, double ax, double az, double bx, double bz, float y)
{
    float ey;

    return fab_nav_clear_y(m, ax, az, bx, bz, y, &ey);
}

/* the same, with the floor height reached at b in *ey */
static int fab_nav_clear_y(const fab_nav_map *m, double ax, double az, double bx, double bz, float y, float *ey)
{
    double len = sqrt((bx - ax) * (bx - ax) + (bz - az) * (bz - az)), step = m->cell * 0.5, t;
    int i, n = (int)floor(len / step) + 1;
    float f;

    *ey = y;

    for(i = 1; i <= n && len > 0; i++)
    {
        double x, z;

        t = i * step / len;
        if(t > 1)
        {
            t = 1;
        }
        x = ax + (bx - ax) * t;
        z = az + (bz - az) * t;
        if(!fab_nav_floor_at(m, x, y, z, &f))
        {
            f = y;
        }
        if(!fab_nav_on(m, x, f, z))
        {
            return 0;
        }
        y = f;
    }
    *ey = y;
    return 1;
}

#define FAB_NP_MARGIN 20.0

static int fab_nav_path_search(const fab_nav_map *m, double ax, double az, double bx, double bz, float y,
                               int hasby, float by, float *ox, float *oz);

//fab_nav_find_path(h, ax, az, bx, bz, y, out): Utils.GetFirstPathNode - the first
//corner of a shortest walkable path from a to b (A* on the map's cells, 8
//neighbours, within FAB_NP_MARGIN units around both, then the farthest path
//cell seen straight from a; a point off the map first goes back to its
//nearest point); out[0..1]; returns 1 when found (b itself when the way is
//clear), 0 when no path (out = b). The answer is kept while a and b stay in
//their cells.
//fab_nav_find_path(h, ax, az, bx, bz, y, out, by): b is on the floor at height by
//(a balcony over the floor a stands on, reached by its stairs). The search
//then keeps two floors per cell (the ground under the stairs and the stairs)
//and ends on b's floor (within 1.5 u of by).
HRESULT fab_nav_find_path(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    fab_nav_map *m = fab_nav_get(varlist, paramCount);
    DOUBLE ax, az, bx, bz, y, by = 0;
    Varlist *out = fab_arg_array(varlist, 6, paramCount);
    float cell, ey;
    int res, hasby = paramCount > 7 && fab_arg_double(varlist, 7, paramCount, &by);

    if(!m || !out || !fab_arg_double(varlist, 1, paramCount, &ax) || !fab_arg_double(varlist, 2, paramCount, &az)
       || !fab_arg_double(varlist, 3, paramCount, &bx) || !fab_arg_double(varlist, 4, paramCount, &bz)
       || !fab_arg_double(varlist, 5, paramCount, &y))
    {
        printf("Function requires: fab_nav_find_path(handle, ax, az, bx, bz, y, out_array)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    fab_array_set_double(out, 0, bx);
    fab_array_set_double(out, 1, bz);
    if(fab_nav_clear_y(m, ax, az, bx, bz, (float)y, &ey) && (!hasby || fabsf(ey - (float)by) <= 1.5f))
    {
        fab_ret_long(pretvar, 1);
        return S_OK;
    }
    {
        /* a off the map (pushed there): first back to its nearest point */
        float f, ox, oy, oz;

        if(!fab_nav_floor_at(m, (float)ax, (float)y, (float)az, &f))
        {
            f = (float)y;
        }
        if(!fab_nav_on(m, (float)ax, f, (float)az))
        {
            /* (a point on the edge of two columns can be off the map here
               and on it for the sample, which then answers a itself: an
               actor sent to where it stands never moves; search from it) */
            if(fab_nav_sample_pt(m, (float)ax, (float)y, (float)az, 3.0f, 0.5f, &ox, &oy, &oz)
               && (ox - (float)ax) * (ox - (float)ax) + (oz - (float)az) * (oz - (float)az) > 0.0004f)
            {
                fab_array_set_double(out, 0, ox);
                fab_array_set_double(out, 1, oz);
                fab_ret_long(pretvar, 1);
                return S_OK;
            }
        }
    }
    cell = m->cell;
    {
        /* the last answer while a and b stay in their cells */
        static const fab_nav_map *lm = NULL;
        static int la = -1, lb = -1, lr = 0, lh = 0;
        static float lx = 0, lz = 0, lby = 0;
        int ca = (int)floor(ax / cell) * 65536 + (int)floor(az / cell), cb = (int)floor(bx / cell) * 65536 + (int)floor(bz / cell);

        if(lm == m && la == ca && lb == cb && lh == hasby && (!hasby || fabsf(lby - (float)by) < 0.5f))
        {
            fab_array_set_double(out, 0, lx);
            fab_array_set_double(out, 1, lz);
            fab_ret_long(pretvar, lr);
            return S_OK;
        }
        lm = m;
        la = ca;
        lb = cb;
        lh = hasby;
        lby = (float)by;
        res = fab_nav_path_search(m, ax, az, bx, bz, (float)y, hasby, (float)by, &lx, &lz);
        lr = res;
        fab_array_set_double(out, 0, lx);
        fab_array_set_double(out, 1, lz);
        fab_ret_long(pretvar, res);
        return S_OK;
    }
}

/* A* of fab_nav_find_path: 1 and the first corner in (*ox, *oz), or 0 (b) */
static int fab_nav_path_search(const fab_nav_map *m, double ax, double az, double bx, double bz, float y,
                               int hasby, float by, float *ox, float *oz)
{
    /* states: cell * nl + layer; with a target floor two floors per cell */
    int nl = hasby ? 2 : 1, fs = -1;
    float cell = m->cell, x0, z0, *g = NULL, *fl = NULL, *hf = NULL;
    int nx, nz, n, sa, sb, found = 0, *par = NULL, *heap = NULL, hn = 0, hcap, res = 0;
    unsigned char *st = NULL;

    *ox = (float)bx;
    *oz = (float)bz;
    x0 = (float)((ax < bx ? ax : bx) - FAB_NP_MARGIN);
    z0 = (float)((az < bz ? az : bz) - FAB_NP_MARGIN);
    nx = (int)(((ax > bx ? ax : bx) + FAB_NP_MARGIN - x0) / cell) + 1;
    nz = (int)(((az > bz ? az : bz) + FAB_NP_MARGIN - z0) / cell) + 1;
    if(nx < 2 || nz < 2 || (long)nx * nz > 2000000)
    {
        return 0;
    }
    n = nx * nz * nl;
    g = malloc(sizeof(float) * n);
    fl = malloc(sizeof(float) * n);
    par = malloc(sizeof(int) * n);
    hcap = n * 4;
    heap = malloc(sizeof(int) * hcap);
    hf = malloc(sizeof(float) * n);
    st = calloc(n, 1);              /* 0 new, 1 open, 2 closed, 3 blocked */
    if(!g || !fl || !par || !heap || !hf || !st)
    {
        goto done;
    }
#define FAB_NP_X(k) (x0 + (((k) / nl) % nx + 0.5f) * cell)
#define FAB_NP_Z(k) (z0 + (((k) / nl) / nx + 0.5f) * cell)
#define FAB_NP_H(k) (sqrtf((FAB_NP_X(k) - (float)bx) * (FAB_NP_X(k) - (float)bx) + (FAB_NP_Z(k) - (float)bz) * (FAB_NP_Z(k) - (float)bz)))
    sa = ((int)((az - z0) / cell) * nx + (int)((ax - x0) / cell)) * nl;
    sb = (int)((bz - z0) / cell) * nx + (int)((bx - x0) / cell);
    g[sa] = 0;
    fl[sa] = y;
    par[sa] = -1;
    st[sa] = 1;
    hf[sa] = FAB_NP_H(sa);
    heap[hn++] = sa;
    while(hn > 0)
    {
        int cur, k, dx, dz, cx, cz;

        /* pop the open cell of least g + h (binary heap; stale entries skipped) */
        cur = heap[0];
        heap[0] = heap[--hn];
        for(k = 0;;)
        {
            int l = 2 * k + 1, r = l + 1, mn = k, t;

            if(l < hn && hf[heap[l]] < hf[heap[mn]])
            {
                mn = l;
            }
            if(r < hn && hf[heap[r]] < hf[heap[mn]])
            {
                mn = r;
            }
            if(mn == k)
            {
                break;
            }
            t = heap[k];
            heap[k] = heap[mn];
            heap[mn] = t;
            k = mn;
        }
        if(st[cur] == 2)
        {
            continue;
        }
        st[cur] = 2;
        if(cur / nl == sb && (!hasby || fabsf(fl[cur] - by) <= 1.5f))
        {
            found = 1;
            fs = cur;
            break;
        }
        cx = (cur / nl) % nx;
        cz = (cur / nl) / nx;
        for(dz = -1; dz <= 1; dz++)
        {
            for(dx = -1; dx <= 1; dx++)
            {
                int nb, nbc, L, ex = cx + dx, ez = cz + dz;
                float px, pz, f, ng;

                if((!dx && !dz) || ex < 0 || ez < 0 || ex >= nx || ez >= nz)
                {
                    continue;
                }
                nbc = ez * nx + ex;
                if(nl == 1 && st[nbc] >= 2)
                {
                    continue;
                }
                px = FAB_NP_X(nbc * nl);
                pz = FAB_NP_Z(nbc * nl);
                if(!fab_nav_floor_at(m, px, fl[cur], pz, &f))
                {
                    f = fl[cur];
                }
                if(nbc == sb && hasby && fabsf(f - by) > 1.5f && fabsf(fl[cur] - by) <= 1.5f)
                {
                    /* b stands just off its floor's edge: its cell from that floor */
                    f = fl[cur];
                }
                if(!(nbc == sb && (!hasby || fabsf(f - by) <= 1.5f)) && !fab_nav_on(m, px, f, pz))
                {
                    if(nl == 1)
                    {
                        st[nbc] = 3;
                    }
                    continue;
                }
                nb = nbc;
                if(nl > 1)
                {
                    /* the cell's state of this floor, or a free one */
                    nb = -1;
                    for(L = 0; L < nl; L++)
                    {
                        if(st[nbc * nl + L] == 0 || fabsf(fl[nbc * nl + L] - f) <= 1.0f)
                        {
                            nb = nbc * nl + L;
                            break;
                        }
                    }
                    if(nb < 0 || st[nb] >= 2)
                    {
                        continue;
                    }
                }
                ng = g[cur] + cell * ((dx && dz) ? 1.41421356f : 1.0f);
                if(st[nb] == 1 && ng >= g[nb])
                {
                    continue;
                }
                g[nb] = ng;
                fl[nb] = f;
                par[nb] = cur;
                st[nb] = 1;
                hf[nb] = ng + FAB_NP_H(nb);
                if(hn < hcap)
                {
                    /* push (a cell may be in the heap twice: the old entry is
                       popped later and skipped as closed) */
                    int c2 = hn++;

                    heap[c2] = nb;
                    while(c2 > 0 && hf[heap[(c2 - 1) / 2]] > hf[heap[c2]])
                    {
                        int t = heap[c2];

                        heap[c2] = heap[(c2 - 1) / 2];
                        heap[(c2 - 1) / 2] = t;
                        c2 = (c2 - 1) / 2;
                    }
                }
            }
        }
    }
    if(found)
    {
        /* string pulling: the farthest cell of the path seen from a */
        int k, best;
        float ey;

        if(fs < 0)
        {
            fs = sb * nl;
        }
        k = fs;
        best = fs;
        while(k >= 0 && k != sa)
        {
            if(fab_nav_clear_y(m, ax, az, FAB_NP_X(k), FAB_NP_Z(k), y, &ey) && (!hasby || fabsf(ey - fl[k]) <= 1.0f))
            {
                best = k;
                break;
            }
            k = par[k];
        }
        if(best != fs)
        {
            *ox = FAB_NP_X(best);
            *oz = FAB_NP_Z(best);
        }
        else if(k != fs)
        {
            /* nothing seen straight (a starts at a wall): the first step */
            int f1 = fs;

            for(k = fs; k >= 0 && par[k] != sa && par[k] >= 0; k = par[k])
            {
                f1 = par[k];
            }
            *ox = FAB_NP_X(f1);
            *oz = FAB_NP_Z(f1);
        }
        res = 1;
    }
#undef FAB_NP_X
#undef FAB_NP_Z
#undef FAB_NP_H
done:
    free(g);
    free(fl);
    free(par);
    free(heap);
    free(hf);
    free(st);
    return res;
}

//fab_nav_set_patch(h, name, on)
HRESULT fab_nav_set_patch(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    fab_nav_map *m = fab_nav_get(varlist, paramCount);
    const char *name = fab_arg_str(varlist, 1, paramCount);
    LONG on;
    int i, found = 0;

    if(!m || !name || !fab_arg_long(varlist, 2, paramCount, &on))
    {
        printf("Function requires: fab_nav_set_patch(handle, name, on)\n");
        *pretvar = NULL;
        return E_FAIL;
    }
    for(i = 0; i < m->npatch; i++)
    {
        /* "<name>" and its numbered twins "<name>#<k>" (one owner, several obstacles) */
        size_t ln = strlen(name);
        if(!strcmp(m->patch[i].name, name)
           || (!strncmp(m->patch[i].name, name, ln) && m->patch[i].name[ln] == '#'))
        {
            m->patch[i].on = on ? 1 : 0;
            found = 1;
        }
    }
    fab_ret_long(pretvar, found);
    return S_OK;
}
