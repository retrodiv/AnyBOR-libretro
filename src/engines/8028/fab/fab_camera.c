/*
 * fab/fab_camera.c - Camera override.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* ================================================================= camera */

static int fab_cam_on = 0;
static float fab_cam_x = 0, fab_cam_y = 0;

//fab_camera_override(on, x, y)
HRESULT fab_camera_override(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG on = 0;
    DOUBLE x = 0, y = 0;

    fab_arg_long(varlist, 0, paramCount, &on);
    fab_arg_double(varlist, 1, paramCount, &x);
    fab_arg_double(varlist, 2, paramCount, &y);
    fab_cam_on = on ? 1 : 0;
    fab_cam_x = x;
    fab_cam_y = y;
    *pretvar = NULL;
    return S_OK;
}

/* Called by the engine right after update_scroller(). */
void fab_camera_apply(void)
{
    if(!fab_cam_on || !level)
    {
        return;
    }
    advancex = fab_cam_x;
    advancey = fab_cam_y;
    if(advancex < 0)
    {
        advancex = 0;
    }
    if(advancey < 0)
    {
        advancey = 0;
    }
    level->pos = (int)advancex;
}
