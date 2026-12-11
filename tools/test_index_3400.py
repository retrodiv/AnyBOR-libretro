"""Check the script heap and sprite name indexes of the 3400 engine.

Both indexes run in every profile of the 3400 engine and must return what the
original list scans return, in the original order. The 3400 sprite map keeps
the file name in each entry (no node) and entries made for another offset
share the name buffer of the first entry, so a script that rewrites a name in
place renames every sharer. The sprite loader has one name scan and no profile
condition; the checks below pin that, the profile in which a script can rewrite
a sprite name (3350 on), the builds that create script arrays (3428 on, with the
array header from 3429) and that no other profile condition exists in the sprite
map, the sprite name write, the script heap or the functions that allocate on
it. A condition added to any of those places later has to give its profile the
original scan.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import unittest

from test_index_7142 import HEAP_HARNESS, between, compile_and_run
from test_index_3842 import enclosing_functions, function_body, profile_words_in, PROFILE_WORDS

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = SOURCE / 'src/engines/3400'

SPRITE_START = '#define OBOR_SPR_BUCKETS 4096'
SPRITE_END = '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n'
HEAP_START = 'typedef struct\n{\n    void *key;'
HEAP_END = '    return List_GetNodeByValue(&scriptheap, key);\n}\n'
# every function whose behavior the indexes stand in for
SPRITE_FUNCTIONS = ('void freesprites()', 'void prepare_sprite_map(size_t size)')
HEAP_FUNCTIONS = ('HRESULT system_free(', 'void Script_Global_Init()', 'void Script_Global_Clear()',
                  'HRESULT openbor_allocscreen(', 'HRESULT openbor_loadsprite(')
LOADER = 'int loadsprite(char *filename'
CAPACITY = 'static size_t obor_array_capacity(const ScriptVariant *handle)'
# first build with the array functions, and with the array header that size() reads
ARRAY_FIRST, ARRAY_HEADER = 3428, 3429
# first build in which changeentityproperty knows the spritea subproperties (the in-place name write)
SPRITEA_FIRST = 3350
PREPARE_BOUNDARIES = [3039, 3071, 3122]
LOADER_HEAD = re.compile(r'int obor_spr_ok = filename && obor_spr_sync\(\);\n\n'
                         r'\ti = obor_spr_ok \? obor_spr_head\[obor_spr_hash\(filename\)\] : 0;\n'
                         r'\tfor\(; obor_spr_ok \? i >= 0 : i < \(ptrdiff_t\)sprites_loaded; '
                         r'i = obor_spr_ok \? obor_spr_next\[i\] : i \+ 1\) \{')
PROFILE_NUMBER = re.compile(r'obor_profile_build\s*(?:<=|>=|==|!=|<|>)\s*(\d+)')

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
typedef struct { char *filename; int ofsx, ofsy; } s_sprite_map;
static s_sprite_map *sprite_map;
static unsigned int sprites_loaded;
INDEX_CODE
static unsigned rng = 4242;
static unsigned next_random(void) { rng = rng * 1103515245u + 12345u; return rng >> 8; }
/* the candidates of one lookup, through the loop head of loadsprite() */
static int lookup(char *filename, ptrdiff_t *out)
{
    ptrdiff_t i;
    int count = 0;
    LOOP_HEAD
        if(sprite_map != NULL) {
            if(stricmp(sprite_map[i].filename, filename) == 0) {
                out[count++] = i;
            }
        }
    }
    return count;
}
/* the original scan (an entry without a name would have crashed it: none is made here except
   through the control of the missing name) */
static int scan(char *filename, ptrdiff_t *out)
{
    ptrdiff_t i;
    int count = 0;
    for(i = 0; i < (ptrdiff_t)sprites_loaded; i++) {
        if(sprite_map != NULL && sprite_map[i].filename) {
            if(stricmp(sprite_map[i].filename, filename) == 0) {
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
    static char *buffers[N];
    static size_t sizes[N];
    size_t nbuf = 0, capacity = 0;
    char name[64];
    long checks = 0, renames = 0, shared = 0, first = 0;
    int round;
    /* no name: nothing is hashed, with and without loaded sprites */
    {
        ptrdiff_t dummy[1];
        if(lookup(NULL, dummy) != 0) { printf("{\"status\":\"NULL_NAME\"}\n"); return 1; }
    }
    for(round = 0; round < 3; round++) {
        uint64_t k, target = round == 1 ? N / 3 : N;
        size_t j;
        for(j = 0; j < nbuf; j++) free(buffers[j]);
        nbuf = 0;
        sprites_loaded = 0;  /* the map is cleared between rounds, and filled again past the old count */
        for(k = 0; k < target; k++) {
            int na, nb, j2, id = (int)(next_random() % NAMES);
            unsigned variant = next_random();
            snprintf(name, sizeof(name), "data/chars/Hero%d/Frame%d.png", id % 97, id);
            for(j2 = 0; name[j2]; j2++)
                if((variant >> (j2 % 24)) & 1) name[j2] = (char)toupper((unsigned char)name[j2]);
            if(sprites_loaded && next_random() % 5 == 0) {
                /* a script rewrites the name in place: every entry sharing the buffer follows */
                uint64_t victim = next_random() % sprites_loaded;
                size_t slot;
                for(slot = 0; slot < nbuf; slot++)
                    if(buffers[slot] == sprite_map[victim].filename) break;
                if(slot < nbuf && strlen(name) < sizes[slot]) {
                    strcpy(sprite_map[victim].filename, name);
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
            if(na && a[0] != b[0]) { printf("{\"status\":\"FIRST\"}\n"); return 1; }
            first += na > 0;
            checks++;
            if(sprites_loaded + 1 > capacity) {
                capacity = capacity ? capacity * 2 : 256;
                sprite_map = realloc(sprite_map, capacity * sizeof(*sprite_map));
            }
            if(na && next_random() % 3 == 0) {
                /* loadsprite(): another offset of a loaded name shares the buffer of the first entry */
                sprite_map[sprites_loaded].filename = sprite_map[a[0]].filename;
                shared++;
            } else if(next_random() % 17 == 0) {
                sprite_map[sprites_loaded].filename = NULL;   /* an entry that cannot be found */
            } else {
                buffers[nbuf] = malloc(80);
                sizes[nbuf] = 80;
                strcpy(buffers[nbuf], name);
                sprite_map[sprites_loaded].filename = buffers[nbuf++];
            }
            sprite_map[sprites_loaded].ofsx = (int)k;
            sprites_loaded++;
        }
    }
    {
        size_t j;
        for(j = 0; j < nbuf; j++) free(buffers[j]);
    }
    free(sprite_map);
    printf("{\"status\":\"PASS\",\"checks\":%ld,\"renames\":%ld,\"shared\":%ld,\"found\":%ld}\n", checks, renames, shared, first);
    return 0;
}
'''


def read(rel):
    return (ENGINE / rel).read_text(encoding='utf-8', errors='surrogateescape')


def profile_numbers(text):
    """Build numbers compared with obor_profile_build in a piece of source."""
    return sorted({int(n) for n in PROFILE_NUMBER.findall(text)})


def profiles():
    pin = json.loads((SOURCE / 'src/pin.json').read_text())
    return [p['build'] for p in pin['profiles'] if p['engine'] == '3400']


def loop_head(engine):
    match = LOADER_HEAD.search(function_body(engine, LOADER))
    if not match:
        raise AssertionError('loop head not found')
    return match.group(0)


def namespace_cases(script, which):
    """Builds that each property namespace of changeentityproperty/getentityproperty serves."""
    start = script.index('obor_%s_property_namespace(void) {' % which)
    body = script[start:script.index('\n}\n', start)]
    cases, served = [], {}
    for line in body.split('\n'):
        match = re.match(r'\s*case (\d+)u:', line)
        if match:
            cases.append(int(match.group(1)))
            continue
        match = re.match(r'\s*return &obor_%s_property_namespace_(\d+)_table;' % which, line)
        if match:
            served[int(match.group(1))] = cases
            cases = []
    return served


def namespace_has(script, which, namespace, word):
    names = re.search(r'obor_%s_property_namespace_%d_names\[\]\s*=\s*\{([^}]*)\}' % (which, namespace), script)
    return '"%s"' % word in names.group(1)


class Index3400Tests(unittest.TestCase):
    def test_engine_serves_every_profile_of_the_index(self):
        names = profiles()
        self.assertEqual(len(names), 84)
        self.assertEqual((names[0], names[-1]), ('3020', '3482'))
        self.assertEqual(sorted(names, key=int), names)
        # the boundaries below fall inside the served range, with a profile on each side
        for boundary in (SPRITEA_FIRST, ARRAY_FIRST, ARRAY_HEADER):
            self.assertTrue(any(int(n) < boundary for n in names))
            self.assertTrue(any(int(n) >= boundary for n in names))
        for build in ('3342', '3350', '3427', '3428', '3431'):
            self.assertIn(build, names)
        self.assertNotIn('3429', names)

    def test_the_sprite_loader_has_no_profile_condition_and_one_scan(self):
        engine = read('openbor.c')
        loader = function_body(engine, LOADER)
        self.assertEqual(profile_numbers(loader), [])
        # a condition added to the loader is reported
        extra = loader.replace('s_sprite_list *curr = NULL, *head = NULL;\n',
                               's_sprite_list *curr = NULL, *head = NULL;\n\tif(obor_profile_build >= 3400) { }\n', 1)
        self.assertEqual(profile_numbers(extra), [3400])
        self.assertEqual(loader.count('stricmp('), 1)
        self.assertEqual(loader.count('obor_spr_hash('), 1)
        self.assertEqual(loader.count('i < (ptrdiff_t)sprites_loaded'), 1)    # the fallback scan stays
        self.assertIn('int obor_spr_ok = filename && obor_spr_sync();', loader)
        # the scan stops at its first name match in every profile: both branches return
        match = loader[loader.index('if(stricmp(sprite_map[i].filename, filename) == 0) {'):]
        self.assertIn('if(sprite_map[i].ofsx == ofsx && sprite_map[i].ofsy == ofsy) return i;', match)
        self.assertIn('return sprites_loaded-1;', match[:match.index('bitmap = loadbitmap(filename, packfile, bmpformat);\n\tif(bitmap == NULL)')])
        # the other functions of the sprite map have no condition, and neither has the index
        self.assertEqual(profile_words_in(engine, SPRITE_FUNCTIONS), [])
        self.assertNotIn('obor_profile', between(engine, SPRITE_START, SPRITE_END))
        # the sizing helper depends on the profile but reads no name
        helper = function_body(engine, 'static void obor_prepare_sprite_map(size_t loaded)')
        self.assertEqual(profile_numbers(helper), PREPARE_BOUNDARIES)
        self.assertNotIn('filename', helper)

    def test_the_sprite_loader_compares_names_as_the_original_does(self):
        engine = read('openbor.c')
        self.assertIn('if(stricmp(sprite_map[i].filename, filename) == 0) {', function_body(engine, LOADER))
        self.assertEqual((SOURCE / 'src/port/libretro/libretroport.h').read_text().count('#define stricmp strcasecmp'), 1)
        self.assertIn('tolower((unsigned char)*name)', between(engine, SPRITE_START, SPRITE_END))

    def test_profile_conditions_of_the_engine_are_outside_the_indexed_zones(self):
        engine, script = read('openbor.c'), read('openborscript.c')
        self.assertNotIn('obor_profile', between(script, HEAP_START, HEAP_END))
        held = {}
        for name, text in (('openbor.c', engine), ('openborscript.c', script)):
            for function in enclosing_functions(text, PROFILE_WORDS):
                held.setdefault(function, []).append(name)
        zone = set(SPRITE_FUNCTIONS + HEAP_FUNCTIONS + (LOADER, CAPACITY, 'HRESULT openbor_array('))
        zone_names = {z.split('(')[0].split()[-1].lstrip('*') for z in zone}
        # inside the zone the loader and Script_Global_Init name the allocation policy, openbor_array and
        # obor_array_capacity hold the array boundaries (3428, 3429), and nothing else holds a condition
        self.assertEqual(sorted(set(held) & zone_names),
                         ['Script_Global_Init', 'loadsprite', 'obor_array_capacity', 'openbor_array'])
        for signature in ('void Script_Global_Init()', LOADER):
            body = function_body(script if 'Script' in signature else engine, signature)
            self.assertEqual(profile_numbers(body), [])
        self.assertEqual(profile_numbers(function_body(script, 'HRESULT openbor_array(')), [ARRAY_FIRST, ARRAY_HEADER])
        self.assertEqual(profile_numbers(function_body(script, CAPACITY)), [ARRAY_HEADER])
        # the in-place sprite name write has no profile condition
        helper = function_body(script, 'static int obor_script_sprite_name_store(char *destination, int key)')
        self.assertNotIn('obor_profile', helper)

    def test_a_profile_condition_in_a_replaced_heap_function_is_detected(self):
        script = read('openborscript.c')
        mutated = script.replace('\tList_Init(&scriptheap);\n', '\tList_Init(&scriptheap);\n'
                                 '\tif(obor_profile_build >= 3400u) { }\n', 1)
        self.assertNotEqual(mutated, script)
        ignore = re.compile(r'obor_profile_malloc_named')
        self.assertEqual(profile_words_in(mutated, HEAP_FUNCTIONS, ignore), ['void Script_Global_Init()'])
        self.assertEqual(profile_words_in(script, HEAP_FUNCTIONS, ignore), [])

    def test_the_allocating_script_functions_are_registered_as_the_profiles_have_them(self):
        script = read('openborscript.c')
        registry = function_body(script, 'void Script_LoadSystemFunctions()')
        naming = function_body(script, 'const char* Script_GetFunctionName(void* functionRef)')
        for name, function in (('free', 'system_free'), ('allocscreen', 'openbor_allocscreen'),
                               ('loadsprite', 'openbor_loadsprite')):
            self.assertIn('(void*)%s, "%s");' % (function, name), registry)
            self.assertIn('functionRef==((void*)%s)) return "%s";' % (function, name), naming)
            self.assertNotIn('obor_profile_build >= %d && functionRef==((void*)%s)' % (ARRAY_FIRST, function), naming)
        # array(), get() and set() from 3428, size() from 3429: the same builds in the registry and the names
        self.assertRegex(registry, r'if\(obor_profile_build >= 3428\)\s*\{\s*'
                                   r'List_InsertAfter\(&theFunctionList, \(void\*\)openbor_array, "array"\);\s*'
                                   r'if\(obor_profile_build >= 3429\)\s*'
                                   r'List_InsertAfter\(&theFunctionList, \(void\*\)openbor_size, "size"\);\s*'
                                   r'List_InsertAfter\(&theFunctionList, \(void\*\)openbor_get, "get"\);\s*'
                                   r'List_InsertAfter\(&theFunctionList, \(void\*\)openbor_set, "set"\);')
        for name, build in (('array', 3428), ('size', 3429), ('get', 3428), ('set', 3428)):
            self.assertIn('obor_profile_build >= %d && functionRef==((void*)openbor_%s)) return "%s";' % (build, name, name), naming)
        # the engine has neither allocscript nor openanigif
        self.assertNotIn('openanigif', script)
        self.assertNotIn('openbor_allocscript', script)
        # control: a loader registration that depends on a profile would be an unlisted boundary
        mutated = registry.replace('(void*)openbor_loadsprite, "loadsprite");',
                                   '(void*)openbor_loadsprite, "loadsprite"); if(obor_profile_build >= 3700) { }')
        self.assertNotEqual(mutated, registry)
        self.assertNotRegex(registry, r'obor_profile_build[^\n]*\n[^\n]*openbor_loadsprite')

    def test_array_functions_before_their_first_build_never_reach_the_heap(self):
        script = read('openborscript.c')
        for signature, guard in (('HRESULT openbor_array(', 'obor_profile_build < 3428 ||'),
                                 ('HRESULT openbor_get(', 'obor_profile_build < 3428 ||'),
                                 ('HRESULT openbor_set(', 'obor_profile_build < 3428 ||'),
                                 ('HRESULT openbor_size(', 'obor_profile_build < 3429 ||')):
            body = function_body(script, signature)
            self.assertIn(guard, body)
            # the guard is tested before the array handle is looked up or an array is allocated
            probe = 'obor_array_capacity(' if signature != 'HRESULT openbor_array(' else 'malloc('
            self.assertLess(body.index(guard), body.index(probe), signature)
        # control: without the guard a profile before 3428 would reach the heap lookup
        body = function_body(script, 'HRESULT openbor_get(')
        self.assertNotIn('obor_array_capacity(', body.replace(body[body.index('obor_profile_build < 3428'):body.index('goto get_error;')], ''))
        # the header offset follows 3429 in the creator and in the handle check
        self.assertIn('offset = obor_profile_build >= 3429 ? 1 : 0;', function_body(script, 'HRESULT openbor_array('))
        self.assertIn('offset = obor_profile_build >= 3429 ? 1 : 0;', function_body(script, CAPACITY))

    def test_sprite_names_are_rewritten_in_place_by_one_helper_only_from_build_3350(self):
        script = read('openborscript.c')
        writers = re.compile(r'(strcpy|strncpy|strcat|strncat|memcpy|memmove|sprintf|snprintf|strlcpy)\s*\(\s*[^,;]*?'
                             r'(sprite_map\s*\[[^\]]*\]\s*\.\s*filename|curr\s*->\s*filename|sprite_list\s*->\s*filename)')
        offenders = []
        for path in sorted(ENGINE.rglob('*.c')):
            text = path.read_text(encoding='utf-8', errors='surrogateescape')
            offenders += [path.name + ': ' + m.group(0)[:60] for m in writers.finditer(text)]
        # the constructor copies into a fresh allocation before the entry exists
        self.assertEqual(offenders, ['openbor.c: memcpy(curr->filename'])
        self.assertEqual(len(re.findall(r'(?:sprite_map\[[^\]]*\]|curr)\.?\s*(?:->)?\s*filename\s*=[^=]', script)), 0)
        # the one writer is the bounded store, called once, from the file case, and it reports the rename
        self.assertEqual(script.count('obor_script_sprite_name_store('), 2)    # definition and call
        self.assertEqual(script.count('obor_spr_invalidate();'), 1)
        call = '                if(!obor_script_sprite_name_store(sprite_map[i].filename, varlist[5]->strVal)) break;\n'
        self.assertEqual(script.count(call), 1)
        after = script[script.index(call) + len(call):][:200]
        self.assertTrue(after.lstrip().startswith('obor_spr_invalidate();'))
        self.assertIn('case _cep_spritea_file:', script[:script.index(call)][-400:])
        # a store that fails writes nothing and reports nothing: the report follows the early break
        self.assertLess(script.index(call), script.index('obor_spr_invalidate();'))
        # the changeentityproperty subproperty only exists from 3350: the namespaces that serve builds
        # before it do not list spritea, those from 3350 on do
        served = namespace_cases(script, 'set')
        before = [n for n, builds in served.items() if any(b < SPRITEA_FIRST for b in builds)]
        after_ = [n for n, builds in served.items() if any(b >= SPRITEA_FIRST for b in builds)]
        self.assertTrue(before and after_)
        self.assertFalse(set(before) & set(after_))
        for namespace in before:
            self.assertFalse(namespace_has(script, 'set', namespace, 'spritea'), namespace)
        for namespace in after_:
            self.assertTrue(namespace_has(script, 'set', namespace, 'spritea'), namespace)
        self.assertIn(3342, served[max(before)])
        self.assertIn(3350, served[min(after_)])
        # control: a table that listed spritea before 3350 is detected
        mutated = script.replace('obor_set_property_namespace_4_names[] = {', 'obor_set_property_namespace_4_names[] = {"spritea",', 1)
        self.assertTrue(namespace_has(mutated, 'set', 4, 'spritea'))
        self.assertFalse(namespace_has(script, 'set', 4, 'spritea'))
        # the report cannot be dropped: a store without it is not accepted
        silent = script.replace(after.lstrip()[:len('obor_spr_invalidate();')], '', 1)
        self.assertEqual(silent.count('obor_spr_invalidate();'), 0)
        # freesprites clears the index through the map: the count falls to zero
        self.assertIn('sprites_loaded = 0;', function_body(read('openbor.c'), 'void freesprites()'))

    def test_the_script_heap_is_only_touched_in_the_script_file(self):
        others = [p.name for p in ENGINE.rglob('*') if p.is_file() and p.suffix in ('.c', '.h', '.inc')
                  and p.name != 'openborscript.c'
                  and 'scriptheap' in p.read_text(encoding='utf-8', errors='surrogateescape')]
        self.assertEqual(others, [])
        script = read('openborscript.c')
        self.assertEqual(script.count('List_InsertAfter(&scriptheap'), 3)
        self.assertEqual(script.count('List_Remove(&scriptheap)'), 1)
        self.assertEqual(script.count('List_Clear(&scriptheap)'), 1)
        self.assertEqual(script.count('List_GetNodeByValue(&scriptheap'), 1)    # only the index fallback
        self.assertNotIn('List_Solidify(&scriptheap', script)
        self.assertNotIn('List_Copy(&scriptheap', script)
        self.assertNotIn('List_GotoLast', script)
        # heap entries are released with free(): no per-type disposal reads the node name
        self.assertNotIn('_freeheapnode', script)
        self.assertEqual(script.count('free(List_Retrieve(&scriptheap));'), 2)

    def test_sprite_name_index_returns_the_scan_candidates_in_scan_order(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', loop_head(engine))
        result = compile_and_run(self, source, 'sprite_index_3400')
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['checks'], 13000)
        self.assertGreater(result['renames'], 500)
        self.assertGreater(result['shared'], 500)
        self.assertGreater(result['found'], 2000)

    def test_sprite_index_guards_fail_their_controls(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', loop_head(engine))
        controls = {
            'silent': source.replace('obor_spr_invalidate();\n                    renames++;', 'renames++;'),
            'noresync': source.replace('if(obor_spr_stale || obor_spr_n > sprites_loaded)', 'if(obor_spr_stale)'),
            'nofold': source.replace('tolower((unsigned char)*name)', '(unsigned char)*name'),
            'unordered': source.replace('obor_spr_next[obor_spr_tail[b]] = (int)i;', 'obor_spr_next[i] = obor_spr_head[b]; obor_spr_head[b] = (int)i; continue;'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, source, name)
            try:
                status = compile_and_run(self, mutated, 'sprite_index_3400_' + name, expect_failure=True)['status']
            except IndexError:
                status = 'SANITIZER'
            self.assertIn(status, ('MISMATCH', 'FIRST', 'SANITIZER'), name)

    def test_heap_index_keeps_the_original_insertion_and_covers_every_site(self):
        script = read('openborscript.c')
        array = '    List_InsertAfter(&scriptheap, (void*)array, NULL);\n'
        self.assertEqual(script.count(array), 1)
        self.assertEqual(script.count('"openbor_array"'), 1)    # the shutdown dump label
        self.assertRegex(script[script.index(array):][:200], r'obor_heap_index_add\(\(void\*\)array, List_GetCurrentNode')
        for call in ('List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_allocscreen");',
                     'List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_loadsprite");'):
            self.assertEqual(script.count(call), 1)
            self.assertRegex(script[script.index(call):][:200], r'obor_heap_index_add\(')
        self.assertEqual(script.count('obor_heap_index_add('), 4)    # definition and the three sites
        self.assertEqual(script.count('obor_heap_index_clear();'), 2)    # Script_Global_Init and _Clear

    def test_unnamed_heap_nodes_are_arrays_for_every_reader_of_the_node_name(self):
        script = read('openborscript.c')
        # the shutdown dump prints the name an array node had
        self.assertIn('printf("%s\\n", List_GetName(&scriptheap) ? List_GetName(&scriptheap) : "openbor_array");', script)
        # free() reads it too, to hand a loaded sprite or an allocated screen to the sprite queue;
        # an unnamed (array) node has no owner there and its payload is freed at once
        self.assertEqual(script.count('List_GetName(&scriptheap)'), 3)
        self.assertRegex(script, r'const char \*owner = List_GetName\(&scriptheap\);\s*'
                                 r'if\(owner && \(strcmp\(owner, "openbor_loadsprite"\) == 0 \|\|\s*'
                                 r'strcmp\(owner, "openbor_allocscreen"\) == 0\)\)\s*'
                                 r'spriteq_release_after_draw\(List_Retrieve\(&scriptheap\), NULL\);\s*'
                                 r'else\s*free\(List_Retrieve\(&scriptheap\)\);')
        # size(), get() and set() accept a handle only when its node is an array: the unnamed one
        capacity = function_body(script, CAPACITY)
        self.assertIn('node = obor_heap_index_find(handle->ptrVal);', capacity)
        self.assertIn('if(!node || node->name) return 0;', capacity)
        self.assertNotIn('"openbor_array"', capacity)
        self.assertIn('if(obor_heap_index_goto(varlist[0]->ptrVal))', script)
        # the shutdown dump frees the payload whatever the node name
        self.assertEqual(function_body(script, 'void Script_Global_Clear()').count('free(List_Retrieve(&scriptheap));'), 1)

    def test_script_heap_index_finds_each_node_and_keeps_the_list_order_of_the_original(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        lists = ENGINE / 'source/scriptlib'
        extra = ['-fcommon', '-I' + str(lists), '-I' + str(ENGINE / 'source/gamelib'), '-I' + str(ENGINE / 'source'),
                 str(lists / 'List.c')]
        # the list code of this engine names its allocations through the profile policy
        stubs = ('uint32_t obor_profile_build = 3482;\n'
                 'void *obor_profile_malloc_named(const char *name, size_t bytes) { (void)name; return malloc(bytes); }\n'
                 'static List scriptheap;')
        # the lookup that does not move the cursor must agree with the list scan, found or not
        checked = HEAP_HARNESS.replace('static List scriptheap;', stubs, 1).replace(
            '            List_Remove(&origheap);\n            List_Remove(&scriptheap);\n            free(live[k]);',
            '            {\n'
            '                Node *cursor = scriptheap.current, *found = obor_heap_index_find(live[k]);\n'
            '                if(found != List_GetNodeByValue(&scriptheap, live[k]) || found->value != live[k] ||\n'
            '                   scriptheap.current != cursor) {\n'
            '                    printf("{\\"status\\":\\"FIND\\",\\"step\\":%d}\\n", step);\n'
            '                    return 1;\n'
            '                }\n'
            '            }\n'
            '            List_Remove(&origheap);\n            List_Remove(&scriptheap);\n            free(live[k]);', 1)
        checked = checked.replace('        if(step % 13 == 0 && !same_order()) {',
                                  '        if(step % 11 == 0 && obor_heap_index_find(&step) != NULL) {\n'
                                  '            printf("{\\"status\\":\\"FIND_FALSE\\"}\\n");\n            return 1;\n        }\n'
                                  '        if(step % 13 == 0 && !same_order()) {', 1)
        self.assertIn('obor_heap_index_find(live[k])', checked)
        result = compile_and_run(self, checked.replace('INDEX_CODE', code), 'heap_index_3400', extra=extra)
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['frees'], 10000)
        controls = {
            'nofallback': code.replace('    return List_Includes(&scriptheap, (void *)key);\n}\n', '    return 0;\n}\n'),
            'nofind': code.replace('    return List_GetNodeByValue(&scriptheap, key);\n}\n', '    return NULL;\n}\n'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, code, name)
            result = compile_and_run(self, checked.replace('INDEX_CODE', mutated), 'heap_index_3400_' + name,
                                     extra=extra, expect_failure=True)
            self.assertIn(result['status'], ('MISSED', 'FIND'), name)

    def test_a_reused_address_replaces_its_old_index_entry(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        self.assertIn('obor_heap_index[old].node = node;', code)
        self.assertIn('node && node->value == key', code)


if __name__ == '__main__':
    unittest.main()
