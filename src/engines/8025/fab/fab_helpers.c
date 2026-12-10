/*
 * fab/fab_helpers.c - Script argument and return helpers shared by every module.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* ================================================================ helpers */

static int fab_arg_double(ScriptVariant **v, int i, int n, DOUBLE *out)
{
    if(i >= n || !v[i])
    {
        return 0;
    }
    return SUCCEEDED(ScriptVariant_DecimalValue(v[i], out));
}

static int fab_arg_long(ScriptVariant **v, int i, int n, LONG *out)
{
    if(i >= n || !v[i])
    {
        return 0;
    }
    return SUCCEEDED(ScriptVariant_IntegerValue(v[i], out));
}

static const char *fab_arg_str(ScriptVariant **v, int i, int n)
{
    if(i >= n || !v[i] || v[i]->vt != VT_STR)
    {
        return NULL;
    }
    return StrCache_Get(v[i]->strVal);
}

static Varlist *fab_arg_array(ScriptVariant **v, int i, int n)
{
    Varlist *a;

    if(i >= n || !v[i] || v[i]->vt != VT_PTR)
    {
        return NULL;
    }
    a = (Varlist *)v[i]->ptrVal;
    if(!a || a->magic != varlist_magic)
    {
        return NULL;
    }
    return a;
}

static void fab_array_set_double(Varlist *a, int index, double value)
{
    ScriptVariant tmp;

    ScriptVariant_Init(&tmp);
    ScriptVariant_ChangeType(&tmp, VT_DECIMAL);
    tmp.dblVal = value;
    Varlist_SetByIndex(a, index, &tmp);
}

static void fab_ret_long(ScriptVariant **pretvar, LONG value)
{
    ScriptVariant_ChangeType(*pretvar, VT_INTEGER);
    (*pretvar)->lVal = value;
}

static void fab_ret_double(ScriptVariant **pretvar, double value)
{
    ScriptVariant_ChangeType(*pretvar, VT_DECIMAL);
    (*pretvar)->dblVal = value;
}
