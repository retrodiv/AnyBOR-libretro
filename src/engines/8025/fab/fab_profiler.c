/*
 * fab/fab_profiler.c - Script and native function profiler.
 * Part of fab.c: #included by it, not compiled on its own.
 */

/* =============================================================== profiler */

#define FAB_PROF_MAX   4096
#define FAB_PROF_STACK 256

typedef struct
{
    const char *name;
    unsigned long calls;
    double total;           /* inclusive seconds */
    double self;            /* exclusive seconds */
} fab_prof_entry;

typedef struct
{
    int entry;
    double start;
    double child;
} fab_prof_frame;

int fab_prof_on = 0;
static fab_prof_entry fab_prof_tab[FAB_PROF_MAX];
static int fab_prof_count = 0;
static fab_prof_frame fab_prof_stack[FAB_PROF_STACK];
static int fab_prof_depth = 0;
static double fab_prof_t0 = 0;

static double fab_now(void)
{
    struct timespec ts;

    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

/* Function name -> table entry (open addressing on an FNV-1a hash of the text). */
#define FAB_PROF_HASH 8192
static int fab_prof_hash[FAB_PROF_HASH];

static int fab_prof_find(const char *name)
{
    unsigned h = 2166136261u;
    const unsigned char *p;
    int i, k;

    for(p = (const unsigned char *)name; *p; p++)
    {
        h = (h ^ *p) * 16777619u;
    }
    for(i = 0; i < FAB_PROF_HASH; i++)
    {
        k = (h + i) & (FAB_PROF_HASH - 1);
        if(!fab_prof_hash[k])
        {
            if(fab_prof_count >= FAB_PROF_MAX)
            {
                return -1;
            }
            fab_prof_hash[k] = fab_prof_count + 1;
            fab_prof_tab[fab_prof_count].name = strdup(name);
            fab_prof_tab[fab_prof_count].calls = 0;
            fab_prof_tab[fab_prof_count].total = 0;
            fab_prof_tab[fab_prof_count].self = 0;
            return fab_prof_count++;
        }
        if(!strcmp(fab_prof_tab[fab_prof_hash[k] - 1].name, name))
        {
            return fab_prof_hash[k] - 1;
        }
    }
    return -1;
}

/* Call target pointer -> entry (cache in front of the name table). */
#define FAB_PROF_PTRS 8192
static const void *fab_prof_ptr_key[FAB_PROF_PTRS];
static int fab_prof_ptr_val[FAB_PROF_PTRS];

static int fab_prof_entry_of(Interpreter *pi, Instruction *call)
{
    const void *key = (const void *)call->ptheJumpTarget;   /* one union with functionRef */
    unsigned h = (unsigned)(((uintptr_t)key >> 3) * 2654435761u);
    int i, k, e;
    char buf[64];
    const char *name = NULL;

    for(i = 0; i < FAB_PROF_PTRS; i++)
    {
        k = (h + i) & (FAB_PROF_PTRS - 1);
        if(fab_prof_ptr_key[k] == key)
        {
            return fab_prof_ptr_val[k];
        }
        if(!fab_prof_ptr_key[k])
        {
            break;
        }
    }
    /* this engine keeps the jump target and the native function in one
       union: jumpTargetType tells which */
    if(call->jumpTargetType == INSTRUCTION_TARGET_JUMP && call->ptheJumpTarget)
    {
        extern const char *ImportCache_NameOf(const void *target);

        name = ImportCache_NameOf(call->ptheJumpTarget);
        if(!name)
        {
            snprintf(buf, sizeof(buf), "script@%p", key);
            name = buf;
        }
    }
    else if(call->jumpTargetType == INSTRUCTION_TARGET_FUNCTION && call->functionRef && pi && pi->ptheFunctionList)
    {
        if(List_Includes(pi->ptheFunctionList, call->functionRef))
        {
            name = List_GetName(pi->ptheFunctionList);
        }
    }
    if(!name)
    {
        snprintf(buf, sizeof(buf), "native@%p", key);
        name = buf;
    }
    e = fab_prof_find(name);
    if(i < FAB_PROF_PTRS)
    {
        fab_prof_ptr_key[k] = key;
        fab_prof_ptr_val[k] = e;
    }
    return e;
}

void fab_prof_enter_call(void *interpreter, void *callp)
{
    Instruction *call = (Instruction *)callp;
    fab_prof_frame *f;

    if(fab_prof_depth >= FAB_PROF_STACK)
    {
        fab_prof_depth++;
        return;
    }
    f = &fab_prof_stack[fab_prof_depth++];
    f->entry = fab_prof_entry_of((Interpreter *)interpreter, call);
    f->start = fab_now();
    f->child = 0;
}

static void fab_prof_enter(const char *name)
{
    fab_prof_frame *f;

    if(fab_prof_depth >= FAB_PROF_STACK)
    {
        fab_prof_depth++;
        return;
    }
    f = &fab_prof_stack[fab_prof_depth++];
    f->entry = fab_prof_find(name ? name : "?");
    f->start = fab_now();
    f->child = 0;
}

/*
 * Script call stack at a runtime error (printed by the interpreter after a
 * native function failed): the profiler's frames, outermost first. Empty
 * unless fab_profiler_enable(1) is on.
 */
void fab_prof_print_stack(void)
{
    int i, n = fab_prof_depth < FAB_PROF_STACK ? fab_prof_depth : FAB_PROF_STACK;

    if(!fab_prof_on || n <= 0)
    {
        return;
    }
    printf(" script stack (fab_profiler_enable):");
    for(i = 0; i < n; i++)
    {
        printf(" %s%s", i ? "> " : "", fab_prof_stack[i].entry >= 0 ? fab_prof_tab[fab_prof_stack[i].entry].name : "?");
    }
    printf("\n");
}

void fab_prof_leave(void)
{
    fab_prof_frame *f;
    double dt;

    if(fab_prof_depth <= 0)
    {
        return;
    }
    fab_prof_depth--;
    if(fab_prof_depth >= FAB_PROF_STACK)
    {
        return;
    }
    f = &fab_prof_stack[fab_prof_depth];
    dt = fab_now() - f->start;
    if(f->entry >= 0)
    {
        fab_prof_tab[f->entry].calls++;
        fab_prof_tab[f->entry].total += dt;
        fab_prof_tab[f->entry].self += dt - f->child;
    }
    if(fab_prof_depth > 0 && fab_prof_depth - 1 < FAB_PROF_STACK)
    {
        fab_prof_stack[fab_prof_depth - 1].child += dt;
    }
}

//fab_profiler_enable(on)
HRESULT fab_profiler_enable(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG on = 1;

    fab_arg_long(varlist, 0, paramCount, &on);
    if(on)
    {
        int i;

        for(i = 0; i < fab_prof_count; i++)
        {
            free((void *)fab_prof_tab[i].name);
        }
        memset(fab_prof_hash, 0, sizeof(fab_prof_hash));
        memset(fab_prof_ptr_key, 0, sizeof(fab_prof_ptr_key));
        fab_prof_count = 0;
        fab_prof_depth = 0;
        fab_prof_t0 = fab_now();
    }
    fab_prof_on = on ? 1 : 0;
    fab_prof_depth = 0;
    *pretvar = NULL;
    return S_OK;
}

static int fab_prof_cmp(const void *a, const void *b)
{
    double d = ((const fab_prof_entry *)b)->self - ((const fab_prof_entry *)a)->self;

    return d > 0 ? 1 : (d < 0 ? -1 : 0);
}

//fab_profiler_report(n)
HRESULT fab_profiler_report(ScriptVariant **varlist, ScriptVariant **pretvar, int paramCount)
{
    LONG n = 40;
    int i;
    double wall = fab_now() - fab_prof_t0, all = 0;
    fab_prof_entry *copy;

    fab_arg_long(varlist, 0, paramCount, &n);
    copy = malloc(sizeof(*copy) * (fab_prof_count ? fab_prof_count : 1));
    memcpy(copy, fab_prof_tab, sizeof(*copy) * fab_prof_count);
    qsort(copy, fab_prof_count, sizeof(*copy), fab_prof_cmp);
    for(i = 0; i < fab_prof_count; i++)
    {
        all += copy[i].self;
    }
    printf("FAB_EXT profile: %.3f s wall, %.3f s in profiled calls, %d functions\n", wall, all, fab_prof_count);
    printf("FAB_EXT profile: %10s %10s %10s %10s  %s\n", "self ms", "total ms", "calls", "us/call", "function");
    for(i = 0; i < fab_prof_count && i < n; i++)
    {
        printf("FAB_EXT profile: %10.2f %10.2f %10lu %10.2f  %s\n", copy[i].self * 1000.0, copy[i].total * 1000.0,
               copy[i].calls, copy[i].calls ? copy[i].total * 1e6 / copy[i].calls : 0.0, copy[i].name);
    }
    free(copy);
    *pretvar = NULL;
    return S_OK;
}
