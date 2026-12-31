"""Check the 8028 script heap and sprite name indexes and the v4.0 8028-fab profile.

The two indexes run in every profile of the 8028 engine and must return what the
original list scans return, in the original order. The file-cache change and the
script names rumble() and openborvariant("credit_mode") run only in the 8028-fab
profile, which is never selected automatically. The two script names were
contributed by zanac in AnyBOR-libretro pull requests 24 and 29, and the
indexed variable functions of pull request 37.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from native_sanitizers import sanitizer_environment

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = SOURCE / 'src/engines/8028'
FAB_FLAG = 1 << 4


def read(rel):
    return (ENGINE / rel).read_text(encoding='utf-8', errors='surrogateescape')


def between(text, start, end):
    """The text from start up to and including end (both must be unique)."""
    if text.count(start) != 1:
        raise AssertionError('marker not unique: ' + start[:60])
    first = text.index(start)
    last = text.index(end, first)
    return text[first:last + len(end)]


def compile_and_run(test, source, name, extra=(), expect_failure=False):
    cc = shlex.split(os.environ.get('HOST_CC', os.environ.get('CC', 'cc')))
    sanitize = [] if os.environ.get('OBOR_TEST_NO_SANITIZER') else [
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
    with tempfile.TemporaryDirectory(prefix='fab-8028-') as folder:
        work = Path(folder)
        (work / (name + '.c')).write_text(source)
        exe = work / name
        built = subprocess.run(cc + ['-std=gnu99', '-O1', '-g', '-Wall', '-Werror', '-Wno-unused-function',
                                     *sanitize, str(work / (name + '.c')), *extra, '-o', str(exe)],
                               capture_output=True, text=True, timeout=120)
        test.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60,
                             env=sanitizer_environment())
        if expect_failure:
            test.assertNotEqual(run.returncode, 0, run.stdout + run.stderr)
            return json.loads(run.stdout.strip().splitlines()[-1])
        test.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return json.loads(run.stdout.strip().splitlines()[-1])


class FabProfileRegistryTests(unittest.TestCase):
    def test_profile_feature_and_key(self):
        pin = json.loads((SOURCE / 'src/pin.json').read_text())
        profile = next(p for p in pin['profiles'] if p['build'] == '8028-fab')
        self.assertEqual((profile['engine'], profile['revision'], profile['stage']), ('8028', '8028', 'fab'))
        self.assertEqual(profile['features'], ['fab_8028'])
        self.assertFalse(profile['automatic'])
        others = [p['build'] for p in pin['profiles'] if 'fab_8028' in p.get('features', [])]
        self.assertEqual(others, ['8028-fab'])
        header = (SOURCE / 'src/port/libretro/anybor_abi.h').read_text()
        self.assertIn('#define OBOR_PROFILE_FAB_8028 (1u << 4)', header)
        revision = (SOURCE / 'src/port/libretro/anybor_master_revision.h').read_text()
        self.assertIn('obor_profile_features & OBOR_PROFILE_FAB_8028', revision)

    def test_profile_table_row_is_explicit_only(self):
        table = (SOURCE / 'src/glue/anybor_engines.h').read_text()
        rows = re.findall(r'\{ (\d+), "([^"]+)", "[^"]+", (\d+), (\d+), (\d), (\d), (\d), "[^"]*", (\d+)u \}', table)
        fab = [row for row in rows if row[1] == '8028-fab']
        self.assertEqual(len(fab), 1)
        revision, key, engine, until, automatic, tagged, triage, features = fab[0]
        self.assertEqual((engine, automatic, triage, int(features)), ('8028', '0', '0', FAB_FLAG))
        self.assertEqual(tagged, '1')
        self.assertEqual([row[1] for row in rows if int(row[7]) & FAB_FLAG], ['8028-fab'])
        # Every profile of the engine runs the indexes; only this one runs the file cache.
        engine_rows = [row[1] for row in rows if row[2] == '8028']
        self.assertEqual(engine_rows, ['8020', '8023', '8023-ncc-dev', '8025', '8028', '8028-fab'])


class FabHookGatingTests(unittest.TestCase):
    """The file cache and the two script names are selected by obor_profile_is_fab()."""

    def test_only_these_changes_ask_for_the_profile(self):
        users = sorted(str(p.relative_to(ENGINE)) for p in ENGINE.rglob('*.[ch]')
                       if 'obor_profile_is_fab' in p.read_text(errors='surrogateescape'))
        self.assertEqual(users, ['openborscript.c', 'source/gamelib/filecache.c',
                                 'source/openborscript/index.c'])
        self.assertEqual(read('openborscript.c').count('obor_profile_is_fab()'), 2)
        self.assertEqual(read('source/openborscript/index.c').count('obor_profile_is_fab()'), 1)
        self.assertEqual(read('source/gamelib/filecache.c').count('obor_profile_is_fab()'), 3)

    def test_file_cache_changes_are_selected_by_the_profile(self):
        cache = read('source/gamelib/filecache.c')
        self.assertIn('if((obor_profile_is_fab() || filecache_blocked_reader_urgent) && request_read_pakblock >= 0)', cache)
        self.assertRegex(cache, r'request_read_pakblock = -1;\s*if\(\(obor_profile_is_fab\(\) \|\| filecache_blocked_reader_urgent\)\)')
        self.assertIn('((obor_profile_is_fab() || filecache_blocked_reader_urgent) && request_read_pakblock >= 0))', cache)

    def test_rumble_is_registered_in_the_profile_only(self):
        index = read('source/openborscript/index.c')
        self.assertRegex(index, r'if\(obor_profile_is_fab\(\)\)\s*\{\s*List_InsertAfter\(&theFunctionList, '
                                r'\(void \*\)openbor_rumble, "rumble"\);')
        self.assertEqual(index.count('(void *)openbor_rumble, "rumble"'), 1)
        block = between(index, '        List_InsertAfter(&theFunctionList, (void *)openbor_rumble, "rumble");', '\n    }\n')
        for name in ('getglobalvarat', 'setglobalvarat', 'getlocalvarat', 'setlocalvarat', 'hidejointext'):
            entry = 'List_InsertAfter(&theFunctionList, (void *)openbor_%s, "%s");' % (name, name)
            self.assertIn(entry, block)
            self.assertEqual(index.count(entry), 1)
            self.assertIn('return "%s";' % name, index)

    def test_credit_mode_is_outside_the_engine_name_list(self):
        script = read('openborscript.c')
        names = between(script, 'static const char *svlist[] =', '};')
        self.assertNotIn('credit_mode', names)

    def test_the_indexes_have_no_profile_condition(self):
        script = read('openborscript.c')
        heap = between(script, 'typedef struct\n{\n    void *key;', '    return List_Includes(&scriptheap, (void *)key);\n}\n')
        engine = read('openbor.c')
        sprites = between(engine, '#define OBOR_SPR_BUCKETS', '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n')
        for code in (heap, sprites):
            self.assertNotIn('obor_profile', code)
            self.assertNotIn('obor_master_revision', code)
        self.assertIn('int obor_spr_ok = filename && obor_spr_sync();', engine)

    def test_arrays_are_stored_unnamed_and_inserted_after_the_current_node(self):
        script = read('openborscript.c')
        body = between(script, 'HRESULT openbor_array(', '\narray_error:')
        self.assertNotIn('List_GotoLast', script)
        self.assertEqual(script.count('List_InsertAfter(&scriptheap, (void *)(array), NULL);'), 1)
        self.assertNotIn('(void *)(array), "openbor_array")', script)
        self.assertLess(body.index('List_InsertAfter(&scriptheap'), body.index('obor_heap_index_add(array,'))

    def test_unnamed_heap_nodes_are_arrays(self):
        script = read('openborscript.c')
        freeing = between(script, 'void _freeheapnode(void *ptr)', '    free(ptr);\n}\n')
        self.assertRegex(freeing, r'owner = List_GetName\(&scriptheap\);\s*if\(!owner\)\s*\{\s*'
                                  r'owner = "openbor_array";')
        self.assertIn('printf("%s\\n", List_GetName(&scriptheap) ? List_GetName(&scriptheap) : "openbor_array");', script)
        self.assertEqual(script.count('List_GetName(&scriptheap)'), 3)


SPRITE_HARNESS = r'''
#include <ctype.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#define stricmp strcasecmp
typedef struct { char *filename; } s_sprite_list;
typedef struct { s_sprite_list *node; } s_sprite_map;
static s_sprite_map *sprite_map;
static uint64_t sprites_loaded;
INDEX_CODE
static unsigned rng = 12345;
static unsigned next_random(void) { rng = rng * 1103515245u + 12345u; return rng >> 8; }
/* the candidates of one lookup, through the loop of loadsprite() */
static int lookup(char *filename, ptrdiff_t *out)
{
    ptrdiff_t i;
    int count = 0;
    LOOP_HEAD
        if(sprite_map && sprite_map[i].node) {
            if(stricmp(sprite_map[i].node->filename, filename) == 0) {
                out[count++] = i;
            }
        }
    }
    return count;
}
/* the original scan */
static int scan(char *filename, ptrdiff_t *out)
{
    ptrdiff_t i;
    int count = 0;
    for(i = 0; i < (ptrdiff_t)sprites_loaded; i++) {
        if(sprite_map && sprite_map[i].node) {
            if(stricmp(sprite_map[i].node->filename, filename) == 0) {
                out[count++] = i;
            }
        }
    }
    return count;
}
int main(void)
{
    enum { N = 6000, NAMES = 700 };
    static ptrdiff_t a[N], b[N];
    char name[64];
    size_t capacity = 0;
    long checks = 0, renames = 0;
    int round;
    /* no name: nothing is hashed, with and without loaded sprites */
    {
        ptrdiff_t dummy[1];
        if(lookup(NULL, dummy) != 0) { printf("{\"status\":\"NULL_NAME\"}\n"); return 1; }
    }
    for(round = 0; round < 3; round++) {
        uint64_t k, target = round == 1 ? N / 3 : N;
        for(k = 0; k < sprites_loaded; k++) {
            if(sprite_map[k].node) {
                free(sprite_map[k].node->filename);
                free(sprite_map[k].node);
            }
        }
        sprites_loaded = 0;  /* the map is cleared between rounds */
        for(k = 0; k < target; k++) {
            int na, nb, j, id = (int)(next_random() % NAMES);
            unsigned variant = next_random();
            snprintf(name, sizeof(name), "data/chars/Hero%d/Frame%d.png", id % 97, id);
            for(j = 0; name[j]; j++)
                if((variant >> (j % 24)) & 1) name[j] = (char)toupper((unsigned char)name[j]);
            if(sprites_loaded && next_random() % 5 == 0) {
                /* a script rewrites the name of a loaded entry in place */
                uint64_t victim = next_random() % sprites_loaded;
                if(sprite_map[victim].node && strlen(name) <= strlen(sprite_map[victim].node->filename)) {
                    strcpy(sprite_map[victim].node->filename, name);
                    obor_spr_invalidate();
                    renames++;
                }
            }
            na = lookup(name, a);
            nb = scan(name, b);
            if(na != nb || memcmp(a, b, sizeof(*a) * (size_t)na)) {
                printf("{\"status\":\"MISMATCH\",\"name\":\"%s\"}\n", name);
                return 1;
            }
            checks++;
            if(sprites_loaded + 1 > capacity) {
                capacity = capacity ? capacity * 2 : 256;
                sprite_map = realloc(sprite_map, capacity * sizeof(*sprite_map));
            }
            if(next_random() % 17 == 0) {
                sprite_map[sprites_loaded].node = NULL;   /* an entry without a node */
            } else {
                sprite_map[sprites_loaded].node = malloc(sizeof(s_sprite_list));
                sprite_map[sprites_loaded].node->filename = strdup(name);
            }
            sprites_loaded++;
        }
    }
    for(uint64_t k = 0; k < sprites_loaded; k++) {
        if(sprite_map[k].node) {
            free(sprite_map[k].node->filename);
            free(sprite_map[k].node);
        }
    }
    free(sprite_map);
    printf("{\"status\":\"PASS\",\"checks\":%ld,\"renames\":%ld}\n", checks, renames);
    return 0;
}
'''


HEAP_HARNESS = r'''
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "List.h"
#undef printf        /* the engine redirects it to its log */
#undef fprintf
void writeToLogFile(const char *message, ...) { (void)message; }
void *checkAlloc(void *ptr, size_t size, const char *func, const char *file, int line)
{ (void)size; (void)func; (void)file; (void)line; return ptr; }
static List scriptheap;      /* the engine's list, with the index */
static List origheap;        /* the original: arrays named, free() by scan */
INDEX_CODE
static unsigned rng = 777;
static unsigned next_random(void) { rng = rng * 1103515245u + 12345u; return rng >> 8; }
static int same_order(void)
{
    Node *a = scriptheap.first, *b = origheap.first;
    while(a && b) {
        if(a->value != b->value) return 0;
        a = a->next; b = b->next;
    }
    if(a || b) return 0;
    if(!scriptheap.current || !origheap.current) return !scriptheap.current && !origheap.current;
    return scriptheap.current->value == origheap.current->value;
}
int main(void)
{
    enum { LIVE = 700 };
    static void *live[LIVE];
    int count = 0, step;
    long frees = 0;
    List_Init(&scriptheap);
    List_Init(&origheap);
    for(step = 0; step < 60000; step++) {
        unsigned r = next_random();
        int move = (int)(r % 5);
        /* both lists see the same cursor moves */
        if(scriptheap.first) {
            if(move == 0) { List_Reset(&scriptheap); List_Reset(&origheap); }
            else if(move == 1) { List_GotoLast(&scriptheap); List_GotoLast(&origheap); }
            else if(move == 2) { List_GotoNext(&scriptheap); List_GotoNext(&origheap); }
        }
        if(count < LIVE && (count < 32 || next_random() % 3)) {
            void *p = malloc(1 + r % 48);
            int array = next_random() % 2;
            if(array) {
                List_InsertAfter(&origheap, p, "openbor_array");
                List_InsertAfter(&scriptheap, p, NULL);
            } else {
                List_InsertAfter(&origheap, p, "openbor_allocscreen");
                List_InsertAfter(&scriptheap, p, "openbor_allocscreen");
            }
            if(next_random() % 101 != 0) {
                obor_heap_index_add(p, List_GetCurrentNode(&scriptheap));   /* else: not recorded */
            }
            live[count++] = p;
        } else if(count) {
            int k = (int)(r % (unsigned)count);
            if(!List_Includes(&origheap, live[k]) || !obor_heap_index_goto(live[k]) ||
               scriptheap.current->value != live[k] || origheap.current->value != live[k]) {
                printf("{\"status\":\"MISSED\",\"step\":%d}\n", step);
                return 1;
            }
            List_Remove(&origheap);
            List_Remove(&scriptheap);
            free(live[k]);
            live[k] = live[--count];
            frees++;
        }
        if(step % 7 == 0) {
            int unknown;
            if(obor_heap_index_goto(&unknown) || List_Includes(&origheap, &unknown)) {
                printf("{\"status\":\"FALSE_MATCH\",\"step\":%d}\n", step);
                return 1;
            }
        }
        if(step % 13 == 0 && !same_order()) {
            printf("{\"status\":\"ORDER\",\"step\":%d}\n", step);
            return 1;
        }
    }
    if(!same_order()) { printf("{\"status\":\"ORDER\"}\n"); return 1; }
    while(count) {
        void *p = live[--count];
        if(!obor_heap_index_goto(p) || !List_Includes(&origheap, p)) return 1;
        List_Remove(&origheap);
        List_Remove(&scriptheap);
        free(p);
    }
    if(obor_heap_index_used) { printf("{\"status\":\"LEFT\"}\n"); return 1; }
    obor_heap_index_clear();
    List_Clear(&scriptheap);
    List_Clear(&origheap);
    printf("{\"status\":\"PASS\",\"frees\":%ld}\n", frees);
    return 0;
}
'''


SCRIPT_HARNESS = r'''
#include <limits.h>
#include <stddef.h>
#include <stdio.h>
#include <strings.h>
#define stricmp strcasecmp
#define MAX_PLAYERS 4
#define VT_INTEGER 1
#define VT_STR 3
#define SYSTEM_PROPERTY_THE_END 200
typedef int LONG;
typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x) < 0)
typedef struct { int vt; LONG lVal; const char *strVal; } ScriptVariant;
static int fab, obor_system_type, obor_coins_per_credit;
static int obor_profile_is_fab(void) { return fab; }
static const char *StrCache_Get(const char *s) { return s; }
static void ScriptVariant_ChangeType(ScriptVariant *v, int type) { v->vt = type; }
static HRESULT ScriptVariant_IntegerValue(ScriptVariant *v, LONG *out)
{ if(v->vt != VT_INTEGER) return E_FAIL; *out = v->lVal; return S_OK; }
static int calls, last_port, last_ratio, last_msec;
/* The vibration setting and Rumble option, as OBOR_RUMBLE reads them. */
static int setting = 1;
#define OBOR_RUMBLE(p) (setting)
static void control_rumble(int port, int ratio, int msec)
{ calls++; last_port = port; last_ratio = ratio; last_msec = msec; }
RUMBLE_CODE
static int map_name(ScriptVariant **varlist)
{
NAME_CODE
    return 0;
}
static int get_value(ScriptVariant *var, int index)
{
VALUE_CODE
    return 0;
}
static int failures;
#define CHECK(x) do { if(!(x)) { failures++; fprintf(stderr, "line %d\n", __LINE__); } } while(0)
int main(void)
{
    ScriptVariant player = { VT_INTEGER, 0, NULL }, msec = { VT_INTEGER, 0, NULL }, ret;
    ScriptVariant text = { VT_STR, 0, "x" };
    ScriptVariant *args[2] = { &player, &msec }, *pret;
    int cases[][3] = { { 0, 1, 1 }, { 3, 250, 1 }, { -1, 250, 0 }, { 4, 250, 0 }, { 1, 0, 0 }, { 1, -5, 0 } };
    unsigned i;
    for(i = 0; i < sizeof(cases) / sizeof(*cases); i++) {
        player.lVal = cases[i][0]; msec.lVal = cases[i][1]; calls = 0; pret = &ret;
        CHECK(openbor_rumble(args, &pret, 2) == S_OK && ret.vt == VT_INTEGER);
        CHECK(ret.lVal == cases[i][2] && calls == cases[i][2]);
        if(calls) CHECK(last_port == cases[i][0] && last_ratio == 1 && last_msec == cases[i][1]);
    }
    /* A player whose vibration is off gets none; the request is still valid. */
    setting = 0; calls = 0; pret = &ret; player.lVal = 0; msec.lVal = 250;
    CHECK(openbor_rumble(args, &pret, 2) == S_OK && ret.lVal == 1 && !calls);
    setting = 1;
    calls = 0; pret = &ret;
    CHECK(openbor_rumble(args, &pret, 1) == E_FAIL && !pret && !calls);
    args[1] = &text; pret = &ret;
    CHECK(openbor_rumble(args, &pret, 2) == E_FAIL && !pret && !calls);

    for(fab = 0; fab < 2; fab++) {
        ScriptVariant name = { VT_STR, 0, "Credit_Mode" }, other = { VT_STR, 0, "count_players" };
        ScriptVariant *first[1] = { &name }, *second[1] = { &other };
        CHECK(map_name(first) == fab);
        CHECK(fab ? name.vt == VT_INTEGER && name.lVal == SYSTEM_PROPERTY_THE_END : name.vt == VT_STR);
        CHECK(!map_name(second) && other.vt == VT_STR);
        obor_system_type = 0; obor_coins_per_credit = 1;
        CHECK(get_value(&ret, SYSTEM_PROPERTY_THE_END) == fab);
        if(fab) {
            CHECK(ret.lVal == 0);
            obor_system_type = 1; obor_coins_per_credit = 0;
            CHECK(get_value(&ret, SYSTEM_PROPERTY_THE_END) && ret.lVal == 1);
            obor_coins_per_credit = -4;
            CHECK(get_value(&ret, SYSTEM_PROPERTY_THE_END) && ret.lVal == 2);
            obor_coins_per_credit = 3;
            CHECK(get_value(&ret, SYSTEM_PROPERTY_THE_END) && ret.lVal == 2);
        }
        CHECK(!get_value(&ret, SYSTEM_PROPERTY_THE_END - 1));
    }
    printf("{\"status\":\"%s\"}\n", failures ? "FAIL" : "PASS");
    return failures != 0;
}
'''


class ScriptFunctionTests(unittest.TestCase):
    def test_rumble_and_credit_mode(self):
        script = read('openborscript.c')
        rumble = between(script, 'HRESULT openbor_rumble(', '    return S_OK;\n}\n')
        name = between(script, 'if(obor_profile_is_fab() && varlist[0]->vt == VT_STR', 'return 1;\n    }')
        value = between(script, 'if(index == SYSTEM_PROPERTY_THE_END && obor_profile_is_fab())', 'return 1;\n    }')
        source = SCRIPT_HARNESS.replace('RUMBLE_CODE', rumble).replace('NAME_CODE', name).replace('VALUE_CODE', value)
        self.assertEqual(compile_and_run(self, source, 'fab_script')['status'], 'PASS')


INDEXED_HARNESS = r'''
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { VT_EMPTY, VT_INTEGER, VT_DECIMAL, VT_STR, VT_PTR, VT_INTEGER64, VT_UINTEGER64 };
typedef char CHAR;
typedef int32_t LONG;
typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x) < 0)
#define MAX_SCRIPT_STRING_LENGTH 511
#define SCRIPT_VARIANT_CONVERSION_BUFFER_LENGTH 512
#define NAME_MAX_TEST 512
typedef struct { int vt; LONG lVal; long long llVal; unsigned long long ullVal;
                 double dblVal; void *ptrVal; int strVal; } ScriptVariant;
typedef struct { const CHAR *string; size_t length; } ScriptVariantStringView;
typedef struct { char name[NAME_MAX_TEST]; ScriptVariant value; int used; } Varlist;
static char strings[2][NAME_MAX_TEST];      /* 0: the name, 1: what the script's + makes */
static struct { char *str; int len; } strcache[2] = {{strings[0], 0}, {strings[1], 0}};
static int strcache_size = 2, additions;
static char *StrCache_Get(int index) { return strings[index]; }
static void ScriptVariant_ChangeType(ScriptVariant *v, int type) { v->vt = type; }
static void ScriptVariant_Clear(ScriptVariant *v) { v->vt = VT_EMPTY; }
static void ScriptVariant_Copy(ScriptVariant *to, ScriptVariant *from) { *to = *from; }
/* the engine's own text of a value */
STRING_VIEW
static void add_text(char *out, ScriptVariant *name, ScriptVariant *index)
{
    char conversion[SCRIPT_VARIANT_CONVERSION_BUFFER_LENGTH];
    ScriptVariantStringView view;
    strcpy(out, strings[name->strVal]);
    if(!FAILED(ScriptVariant_GetStringView(index, conversion, sizeof(conversion), &view)))
        strncat(out, view.string, view.length);
}
static ScriptVariant *ScriptVariant_Add(ScriptVariant *name, ScriptVariant *index)
{
    static ScriptVariant joined = { VT_STR, 0, 0, 0, 0, NULL, 1 };
    additions++;
    add_text(strings[1], name, index);
    return &joined;
}
/* one variable */
static ScriptVariant *Varlist_GetByName(Varlist *vars, char *name)
{ return vars->used && !strcmp(vars->name, name) ? &vars->value : NULL; }
static int Varlist_SetByName(Varlist *vars, char *name, ScriptVariant *value)
{ strcpy(vars->name, name); vars->value = *value; vars->used = 1; return 1; }
static Varlist global_var_list, locals;
static struct { Varlist *varlist; } script = { &locals }, *pcurrentscript = &script;
VARS_CODE
static int failures;
#define CHECK(x) do { if(!(x)) { failures++; fprintf(stderr, "line %d\n", __LINE__); } } while(0)
static void check_name(ScriptVariant *index)
{
    ScriptVariant name = { VT_STR, 0, 0, 0, 0, NULL, 0 }, value = { VT_INTEGER, 42, 0, 0, 0, NULL, 0 }, ret;
    ScriptVariant *get[2] = { &name, index }, *set[3] = { &name, index, &value }, *pret;
    char expected[NAME_MAX_TEST];
    int long_way;
    add_text(expected, &name, index);
    long_way = strlen(expected) >= 128;
    memset(&global_var_list, 0, sizeof(global_var_list));
    memset(&locals, 0, sizeof(locals));
    additions = 0;
    pret = &ret; CHECK(openbor_getglobalvarat(get, &pret, 2) == S_OK && ret.vt == VT_EMPTY);
    pret = &ret; CHECK(openbor_setglobalvarat(set, &pret, 3) == S_OK && ret.vt == VT_INTEGER && ret.lVal == 1);
    CHECK(!strcmp(global_var_list.name, expected) && !locals.used);
    pret = &ret; CHECK(openbor_getglobalvarat(get, &pret, 2) == S_OK && ret.vt == VT_INTEGER && ret.lVal == 42);
    pret = &ret; CHECK(openbor_getlocalvarat(get, &pret, 2) == S_OK && ret.vt == VT_EMPTY);
    value.lVal = 7;
    pret = &ret; CHECK(openbor_setlocalvarat(set, &pret, 3) == S_OK && !strcmp(locals.name, expected));
    pret = &ret; CHECK(openbor_getlocalvarat(get, &pret, 2) == S_OK && ret.lVal == 7);
    CHECK(global_var_list.value.lVal == 42);
    CHECK(additions == (long_way ? 6 : 0));
}
int main(void)
{
    static const LONG numbers[] = { 0, 1, 9, 10, 123, -1, -10, INT32_MAX, INT32_MIN };
    ScriptVariant name = { VT_STR, 0, 0, 0, 0, NULL, 0 }, index = { VT_INTEGER, 0, 0, 0, 0, NULL, 0 }, ret;
    ScriptVariant *args[3] = { &name, &index, &index }, *pret;
    unsigned i, length;
    for(length = 0; length < 200; length++) {
        memset(strings[0], 'n', length); strings[0][length] = 0;
        strcache[0].len = (int)length;
        for(i = 0; i < sizeof(numbers) / sizeof(*numbers); i++) {
            index.vt = VT_INTEGER; index.lVal = numbers[i];
            check_name(&index);
        }
        index.vt = VT_PTR;
        index.ptrVal = &index; check_name(&index);
        index.ptrVal = (void *)UINTPTR_MAX; check_name(&index);
        index.ptrVal = NULL; check_name(&index);
        index.vt = VT_DECIMAL; index.dblVal = 1.5; check_name(&index);
        index.vt = VT_INTEGER64; index.llVal = INT64_MIN; check_name(&index);
        index.vt = VT_UINTEGER64; index.ullVal = UINT64_MAX; check_name(&index);
        index.vt = VT_EMPTY; check_name(&index);
    }
    /* what they refuse: another count of arguments, a name that is no string */
    index.vt = VT_INTEGER; index.lVal = 1; strcpy(strings[0], "n"); strcache[0].len = 1;
    pret = &ret; CHECK(openbor_getglobalvarat(args, &pret, 1) == E_FAIL && !pret);
    pret = &ret; CHECK(openbor_getglobalvarat(args, &pret, 3) == E_FAIL && !pret);
    pret = &ret; CHECK(openbor_setglobalvarat(args, &pret, 2) == E_FAIL && !pret);
    pret = &ret; CHECK(openbor_setlocalvarat(args, &pret, 4) == E_FAIL && !pret);
    name.vt = VT_INTEGER;
    pret = &ret; CHECK(openbor_getlocalvarat(args, &pret, 2) == E_FAIL && !pret);
    pret = &ret; CHECK(openbor_setlocalvarat(args, &pret, 3) == E_FAIL && !pret);
    printf("{\"status\":\"%s\"}\n", failures ? "FAIL" : "PASS");
    return failures != 0;
}
'''


JOIN_HARNESS = r'''
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if(!(x)) { printf("FAIL line %d\n", __LINE__); return 1; } } while(0)
#define MAX_PLAYERS 4
typedef long LONG;
typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x) < 0)
#define VT_INTEGER 1
#define VT_STR 3
typedef struct { int vt; LONG lVal; } ScriptVariant;
static HRESULT ScriptVariant_IntegerValue(ScriptVariant *v, LONG *out)
{ if(v->vt != VT_INTEGER) return E_FAIL; *out = v->lVal; return S_OK; }
static void ScriptVariant_ChangeType(ScriptVariant *v, int type) { v->vt = type; }
static char obor_join_text_hidden[MAX_PLAYERS];
static struct { int credits, hasplayed; } player[MAX_PLAYERS];
static int credits, noshare, nojoin, obor_system_type, obor_allow_credits, arcade_free, _time, texts;
static struct { int game_speed; } global_config = { 200 };
static struct { int shiftpos[MAX_PLAYERS]; } videomodes;
static struct { int windowpos; } savedata;
static int pnameJ[MAX_PLAYERS][7];
static const char *last;
static void font_printf(int x, int y, int font, int layer, const char *format, ...)
{ (void)x; (void)y; (void)font; (void)layer; texts++; last = format; }
#define Tr(s) (s)
#define OBOR_CREDIT_TEXT "Credit %i"
static int obor_arcade_can_join(int i) { (void)i; return 1; }
static int obor_arcade_free(void) { return arcade_free; }
static int obor_arcade_waiting_credits(int i) { (void)i; return 2; }
static const char *obor_arcade_insert(int pool) { (void)pool; return "INSERT COIN"; }
HIDE_CODE
static void draw(int i)
{
    if(0) { }
JOIN_CODE
}
int main(void)
{
    static const char *wanted[] = { "Credit %i", "Please Wait", "Press Start", "%s", "GAME OVER" };
    int seen[5] = { 0 }, state, i, k, slots[][3] = { { 0, 1, 1 }, { 3, 7, 1 }, { 3, 0, 1 }, { 1, -2, 1 }, { -1, 1, 0 }, { 4, 1, 0 } };
    char expected[MAX_PLAYERS] = { 0 };
    ScriptVariant who = { VT_INTEGER, 0 }, hide = { VT_INTEGER, 0 }, text = { VT_STR, 0 }, ret = { 0, 0 };
    ScriptVariant *args[2] = { &who, &hide }, *pret;

    for(k = 0; k < (int)(sizeof(slots) / sizeof(*slots)); k++) {
        who.lVal = slots[k][0]; hide.lVal = slots[k][1]; pret = &ret;
        CHECK(openbor_hidejointext(args, &pret, 2) == S_OK && ret.vt == VT_INTEGER && ret.lVal == slots[k][2]);
        if(slots[k][2]) expected[slots[k][0]] = slots[k][1] != 0;
        CHECK(!memcmp(obor_join_text_hidden, expected, sizeof(expected)));
    }
    pret = &ret; CHECK(openbor_hidejointext(args, &pret, 1) == E_FAIL && !pret);
    pret = &ret; CHECK(openbor_hidejointext(args, &pret, 3) == E_FAIL && !pret);
    args[1] = &text; pret = &ret; CHECK(openbor_hidejointext(args, &pret, 2) == E_FAIL && !pret);
    CHECK(!memcmp(obor_join_text_hidden, expected, sizeof(expected)));

    /* every way the engine reaches a join text, with the blink on and off */
    for(state = 0; state < 1024; state++) {
        credits = state & 1; player[2].credits = (state >> 1) & 1; player[2].hasplayed = (state >> 2) & 1;
        noshare = (state >> 3) & 1; nojoin = (state >> 4) & 1; obor_system_type = (state >> 5) & 1;
        obor_allow_credits = (state >> 6) & 1; arcade_free = (state >> 7) & 1;
        _time = ((state >> 8) & 3) * 150;
        obor_join_text_hidden[2] = 1; texts = 0; draw(2); CHECK(!texts);
        obor_join_text_hidden[2] = 0; texts = 0; draw(2); CHECK(texts <= 1);
        for(i = 0; texts && i < 5; i++) if(!strcmp(last, wanted[i])) seen[i] = 1;
    }
    for(i = 0; i < 5; i++) CHECK(seen[i]);
    puts("{\"status\": \"PASS\"}");
    return 0;
}
'''


class HideJoinTextTests(unittest.TestCase):
    def test_a_hidden_slot_gets_no_join_text_and_the_others_keep_theirs(self):
        engine, script = read('openbor.c'), read('openborscript.c')
        status = between(engine, 'void predrawstatus()', '    }// end of for')
        start = status.index('        else if(obor_join_text_hidden[i])')
        # after the HUD of a player in the game and the character choice
        self.assertLess(status.index('else if(player[i].joining && player[i].name[0])'), start)
        hide = between(script, 'HRESULT openbor_hidejointext(', '    return S_OK;\n}\n')
        source = JOIN_HARNESS.replace('HIDE_CODE', hide).replace('JOIN_CODE', status[start:status.rindex('    }// end of for')])
        self.assertEqual(compile_and_run(self, source, 'fab_join_text')['status'], 'PASS')

    def test_a_new_game_shows_the_text_again(self):
        game = between(read('openbor.c'), 'void playgame(int *players,  unsigned which_set, int useSavedGame)', '\n}\n')
        self.assertIn('memset(obor_join_text_hidden, 0, sizeof(obor_join_text_hidden));', game)


class IndexedVariableTests(unittest.TestCase):
    def test_they_use_the_variable_of_the_name_and_index_joined_by_the_script(self):
        script = read('openborscript.c')
        code = between(script, 'static char *obor_name_at(', 'HRESULT system_clearlocalvar(').rsplit('\n', 1)[0]
        code = code.replace('        printf(', '        if(0) printf(')
        variant = read('source/scriptlib/ScriptVariant.c')
        view = between(variant, 'HRESULT ScriptVariant_GetStringView(', '\n}\n')
        source = INDEXED_HARNESS.replace('STRING_VIEW', view).replace('VARS_CODE', code)
        self.assertEqual(compile_and_run(self, source, 'indexed')['status'], 'PASS')


class IndexEquivalenceTests(unittest.TestCase):
    def test_sprite_name_index_returns_the_scan_candidates_in_scan_order(self):
        engine = read('openbor.c')
        code = between(engine, '#define OBOR_SPR_BUCKETS 4096', '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n')
        head = between(engine, '    int obor_spr_ok = filename && obor_spr_sync();', ' : i + 1) {')
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', head)
        result = compile_and_run(self, source, 'sprite_index')
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['checks'], 13000)
        self.assertGreater(result['renames'], 500)

    def test_without_the_rename_report_the_index_diverges_from_the_scan(self):
        engine = read('openbor.c')
        code = between(engine, '#define OBOR_SPR_BUCKETS 4096', '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n')
        head = between(engine, '    int obor_spr_ok = filename && obor_spr_sync();', ' : i + 1) {')
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', head)
        silent = source.replace('obor_spr_invalidate();\n                    renames++;', 'renames++;')
        self.assertNotEqual(silent, source)
        self.assertEqual(compile_and_run(self, silent, 'sprite_index_silent', expect_failure=True)['status'], 'MISMATCH')

    def test_a_rewritten_sprite_name_reaches_the_index(self):
        script = read('openborscript.c')
        store = between(script, 'case _ep_spritea_file:\n        {\n                if(paramCount < 6', 'break;\n        }')
        self.assertLess(store.index('obor_script_sprite_name_store('), store.index('obor_spr_invalidate();'))
        self.assertEqual(script.count('obor_spr_invalidate();'), 1)

    def test_script_heap_index_finds_each_node_and_keeps_the_list_order_of_the_original(self):
        script = read('openborscript.c')
        code = between(script, 'typedef struct\n{\n    void *key;', '    return List_Includes(&scriptheap, (void *)key);\n}\n')
        source = HEAP_HARNESS.replace('INDEX_CODE', code)
        lists = ENGINE / 'source/scriptlib'
        result = compile_and_run(self, source, 'heap_index',
                                 extra=['-I' + str(lists), '-I' + str(ENGINE / 'source/gamelib'), '-I' + str(ENGINE / 'source'),
                                        str(lists / 'List.c')])
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['frees'], 10000)


if __name__ == '__main__':
    unittest.main()
