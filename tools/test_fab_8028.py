"""Check the 8028 script heap and sprite name indexes and the v4.0 8028-fab profile.

The two indexes run in every profile of the 8028 engine and must return what the
original list scans return, in the original order. The file-cache change runs
only in the 8028-fab profile, which is never selected automatically.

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
        # Every profile of the engine runs the indexes; the file-cache change runs in 8028-fab and 8028-dev.
        engine_rows = [row[1] for row in rows if row[2] == '8028']
        self.assertEqual(engine_rows, ['8020', '8023', '8023-ncc-dev', '8025', '8028', '8028-fab'])


class FabHookGatingTests(unittest.TestCase):
    """The file-cache change runs in 8028-fab and 8028-dev, not in the earlier profiles."""

    def test_only_the_file_cache_asks_for_the_profile(self):
        users = sorted(str(p.relative_to(ENGINE)) for p in ENGINE.rglob('*.[ch]')
                       if 'obor_profile_is_fab' in p.read_text(errors='surrogateescape')
                       or 'obor_filecache_serves_blocked_reader' in p.read_text(errors='surrogateescape'))
        self.assertEqual(users, ['source/gamelib/filecache.c'])
        cache = read('source/gamelib/filecache.c')
        self.assertEqual(cache.count('obor_filecache_serves_blocked_reader()'), 3)
        self.assertNotIn('obor_profile_is_fab', cache)

    def test_file_cache_changes_are_selected_by_the_profile(self):
        cache = read('source/gamelib/filecache.c')
        self.assertIn('if(obor_filecache_serves_blocked_reader() && request_read_pakblock >= 0)', cache)
        self.assertRegex(cache, r'request_read_pakblock = -1;\s*if\(obor_filecache_serves_blocked_reader\(\)\)')
        self.assertIn('(obor_filecache_serves_blocked_reader() && request_read_pakblock >= 0))', cache)

    def test_the_blocked_reader_profiles(self):
        """8028-fab, 8028-dev and an unset profile serve the blocked reader;
        8020 to 8025 and the controller branch keep the original cache."""
        harness = r'''
#include <stdint.h>
#include <stdio.h>
uint32_t obor_profile_build, obor_profile_features;
#include "anybor_master_revision.h"
static int on(uint32_t build, uint32_t features)
{
    obor_profile_build = build;
    obor_profile_features = features;
    return obor_filecache_serves_blocked_reader();
}
int main(void)
{
    int ok = on(8028, OBOR_PROFILE_FAB_8028) && on(8028, 0) && on(0, 0)
        && !on(8020, 0) && !on(8023, 0) && !on(8025, 0)
        && !on(8023, OBOR_PROFILE_NCC_8023);
    printf("{\"status\":\"%s\"}\n", ok ? "PASS" : "FAIL");
    return !ok;
}
'''
        result = compile_and_run(self, harness, 'blocked_reader',
                                 extra=['-I' + str(SOURCE / 'src/port/libretro')])
        self.assertEqual(result, {'status': 'PASS'})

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
