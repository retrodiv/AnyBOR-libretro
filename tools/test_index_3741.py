"""Check the script heap and sprite name indexes of the 3741 engine.

Both indexes run in every profile of the 3741 engine and must return what the
original list scans return, in the original order. The sprite loader has two
profile-selected name scans (before build 3610 the first match decides; from
3610 every match is visited), and both take their candidates from the same
index, so the checks below pin the profile boundaries of the loader (3609 and
3610), the registration boundary of allocscript (3629), and that no other
profile condition exists in the sprite map, the sprite name write, the script
heap or the functions that allocate on it. A condition added to any of those
places later has to give its profile the original scan. The sprite index
follows a script that rewrites the file name of a loaded sprite.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import unittest

from test_index_7142 import HEAP_HARNESS, SPRITE_HARNESS, between, compile_and_run
from test_index_3842 import (enclosing_functions, function_body, matching_brace, profile_words_in,
                             PROFILE_WORDS)

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = SOURCE / 'src/engines/3741'

SPRITE_START = '#define OBOR_SPR_BUCKETS 4096'
SPRITE_END = '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n'
HEAP_START = 'typedef struct\n{\n    void *key;'
HEAP_END = '    return List_GetNodeByValue(&scriptheap, key);\n}\n'
# every function whose behavior the indexes stand in for
SPRITE_FUNCTIONS = ('void freesprites()', 'void prepare_sprite_map(size_t size)', 'void cachesprite(int index, int load)')
HEAP_FUNCTIONS = ('HRESULT system_free(', 'void _freeheapnode(void* ptr)', 'void Script_Global_Init()',
                  'void Script_Global_Clear()', 'HRESULT openbor_array(', 'HRESULT openbor_allocscreen(',
                  'HRESULT openbor_loadsprite(')
LOADER = 'int loadsprite(char *filename'
# the profile builds the loader branches on (A scan before 3610, share rules at 3609) and where allocscript exists
LOADER_BOUNDARIES = [3609, 3610]
ALLOCSCRIPT_FIRST = 3629
HEAP_ALLOCATORS = ('array', 'free', 'allocscreen', 'loadsprite')
A_HEAD = re.compile(r'for\(i = obor_spr_ok \? obor_spr_head\[obor_spr_hash\(filename\)\] : 0; '
                    r'obor_spr_ok \? i >= 0 : i < \(ptrdiff_t\)sprites_loaded; '
                    r'i = obor_spr_ok \? obor_spr_next\[i\] : i \+ 1\)')
B_HEAD = re.compile(r'for\(i = obor_spr_ok \? obor_spr_head\[obor_spr_hash\(filename\)\] : 0; '
                    r'obor_profile_build >= 3610 && \(obor_spr_ok \? i >= 0 : i < \(ptrdiff_t\)sprites_loaded\); '
                    r'i = obor_spr_ok \? obor_spr_next\[i\] : i \+ 1\) \{')
CAPACITY = re.compile(r'obor_profile_sprite_map_capacity')
KNOWN_HEAP = re.compile(r'obor_profile_build >= 3629')
DECL = 'int obor_spr_ok = filename && obor_spr_sync();'


def read(rel):
    return (ENGINE / rel).read_text(encoding='utf-8', errors='surrogateescape')


def profile_numbers(text):
    """Build numbers compared with obor_profile_build in a piece of source."""
    return sorted({int(n) for n in re.findall(r'obor_profile_build\s*(?:<=|>=|==|!=|<|>)\s*(\d+)', text)})


def profiles():
    pin = json.loads((SOURCE / 'src/pin.json').read_text())
    return [p['build'] for p in pin['profiles'] if p['engine'] == '3741']


def loop_head(engine, which):
    loader = function_body(engine, LOADER)
    match = (A_HEAD if which == 'A' else B_HEAD).search(loader)
    if not match:
        raise AssertionError('loop head not found: ' + which)
    return DECL + '\n' + match.group(0) + ('\n{' if which == 'A' else '')


class Index3741Tests(unittest.TestCase):
    def test_engine_serves_every_profile_of_the_index(self):
        names = profiles()
        self.assertEqual(len(names), 109)
        self.assertEqual((names[0], names[-1]), ('3500', '3742'))
        self.assertEqual(sorted(names, key=int), names)
        # the boundaries below fall inside the served range, with a profile on each side
        for boundary in LOADER_BOUNDARIES + [ALLOCSCRIPT_FIRST]:
            self.assertTrue(any(int(n) < boundary for n in names))
            self.assertTrue(any(int(n) >= boundary for n in names))
        self.assertIn('3609', names)
        self.assertIn('3611', names)
        self.assertNotIn('3610', names)

    def test_profile_conditions_of_the_loader_are_exactly_its_known_boundaries(self):
        engine = read('openbor.c')
        loader = function_body(engine, LOADER)
        self.assertEqual(profile_numbers(loader), LOADER_BOUNDARIES)
        # boundary control: a boundary moved or added in the loader is reported
        moved = loader.replace('obor_profile_build < 3610', 'obor_profile_build < 3611', 1)
        self.assertNotEqual(profile_numbers(moved), LOADER_BOUNDARIES)
        extra = loader.replace('toshare = NULL;\n', 'toshare = NULL;\n\tif(obor_profile_build >= 3700) { }\n', 1)
        self.assertNotEqual(profile_numbers(extra), LOADER_BOUNDARIES)
        # the other functions of the sprite map have no condition, and neither has the index
        self.assertEqual(profile_words_in(engine, SPRITE_FUNCTIONS, CAPACITY), [])
        self.assertNotIn('obor_profile', between(engine, SPRITE_START, SPRITE_END))
        self.assertIn(DECL, engine)
        # prepare_sprite_map selects its growth through a helper by profile; it never reads a name
        helper = function_body(engine, 'static size_t obor_profile_sprite_map_capacity(size_t size, int capacity)')
        self.assertEqual(profile_numbers(helper), [3609])
        self.assertNotIn('filename', helper)

    def test_both_scans_of_the_loader_take_their_candidates_from_the_index(self):
        engine = read('openbor.c')
        loader = function_body(engine, LOADER)
        self.assertEqual(len(A_HEAD.findall(loader)), 1 + len(B_HEAD.findall(loader)) - 1 + 0)
        a, b = A_HEAD.search(loader), B_HEAD.search(loader)
        self.assertLess(loader.index(DECL), a.start())
        self.assertLess(a.start(), b.start())
        # the first scan is the one gated to builds before 3610, the second to builds from 3610
        gate = loader.rindex('if(obor_profile_build < 3610)', 0, a.start())
        self.assertLess(gate, a.start())
        self.assertEqual(loader.count('stricmp('), 2)
        self.assertEqual(loader.count('obor_spr_hash('), 2)
        # the fallback scan stays the loop of the original for a missing name
        self.assertEqual(loader.count('i < (ptrdiff_t)sprites_loaded'), 2)

    def test_the_sprite_loader_compares_names_as_the_original_does(self):
        engine = read('openbor.c')
        loader = function_body(engine, LOADER)
        self.assertIn('stricmp(sprite_map[i].node->filename, filename) != 0) continue;', loader)
        self.assertIn('if(stricmp(sprite_map[i].node->filename, filename) == 0) {', loader)
        self.assertEqual((SOURCE / 'src/port/libretro/libretroport.h').read_text().count('#define stricmp strcasecmp'), 1)
        self.assertIn('tolower((unsigned char)*name)', between(engine, SPRITE_START, SPRITE_END))

    def test_profile_conditions_of_the_engine_are_outside_the_indexed_zones(self):
        engine, script = read('openbor.c'), read('openborscript.c')
        # _freeheapnode reads the owner name only for allocscript, from its first build
        freeing = function_body(script, 'void _freeheapnode(void* ptr)')
        self.assertEqual(profile_numbers(freeing), [ALLOCSCRIPT_FIRST])
        self.assertNotIn('openbor_array', freeing)
        self.assertNotIn('obor_profile', between(script, HEAP_START, HEAP_END))
        held = {}
        for name, text in (('openbor.c', engine), ('openborscript.c', script)):
            for function in enclosing_functions(text, PROFILE_WORDS):
                held.setdefault(function, []).append(name)
        zone = set(SPRITE_FUNCTIONS + HEAP_FUNCTIONS)
        zone_names = {z.split('(')[0].split()[-1].lstrip('*') for z in zone}
        # inside the zone only _freeheapnode (3629) and prepare_sprite_map (its growth helper, 3609) hold a condition
        self.assertEqual(sorted(set(held) & zone_names), ['_freeheapnode', 'prepare_sprite_map'])
        # the in-place sprite name write has no profile condition
        helper = function_body(script, 'static int obor_script_sprite_filename(s_sprite_list *node, const char *filename)')
        self.assertNotIn('obor_profile', helper)

    def test_a_profile_condition_in_a_replaced_heap_function_is_detected(self):
        script = read('openborscript.c')
        mutated = script.replace('\tList_Init(&scriptheap);\n', '\tList_Init(&scriptheap);\n'
                                 '\tif(obor_profile_build >= 3741u) { }\n', 1)
        self.assertNotEqual(mutated, script)
        self.assertEqual(profile_words_in(mutated, HEAP_FUNCTIONS, KNOWN_HEAP), ['void Script_Global_Init()'])
        self.assertEqual(profile_words_in(script, HEAP_FUNCTIONS, KNOWN_HEAP), [])

    def test_the_allocating_script_functions_are_registered_as_the_profiles_have_them(self):
        script = read('openborscript.c')
        registry = function_body(script, 'void Script_LoadSystemFunctions()')
        available = function_body(script, 'static int obor_script_function_available(void *functionRef)')
        for name in HEAP_ALLOCATORS:
            self.assertIn('"%s");' % name, registry)
            self.assertNotIn('openbor_%s' % name, available)
            self.assertNotIn('system_%s' % name, available)
        # allocscript is the one allocator with a boundary: its first build
        self.assertIn('if(functionRef == (void*)openbor_allocscript) return obor_profile_build >= %d;' % ALLOCSCRIPT_FIRST, available)
        self.assertRegex(registry, r'if\(obor_script_function_available\(\(void\*\)openbor_allocscript\)\)\s*'
                                   r'List_InsertAfter\(&theFunctionList,\s*\(void\*\)openbor_allocscript, "allocscript"\);')
        self.assertEqual([p for p in profiles() if int(p) >= ALLOCSCRIPT_FIRST][0], '3629')
        self.assertEqual([p for p in profiles() if int(p) < ALLOCSCRIPT_FIRST][-1], '3626')
        # the openanigif allocator does not exist in this engine
        self.assertNotIn('openanigif', script)
        # control: a registration that depends on a profile would be an unlisted boundary
        mutated = available.replace('    return 1;\n}', '    if(functionRef == (void*)openbor_loadsprite) return obor_profile_build >= 3700;\n    return 1;\n}')
        self.assertIn('openbor_loadsprite', mutated)
        self.assertIn('openbor_loadsprite', function_body(mutated + '\n', 'static int obor_script_function_available(void *functionRef)'))

    def test_only_one_script_helper_changes_a_sprite_name_in_place_and_it_reports_it(self):
        writers = re.compile(r'(strcpy|strncpy|strcat|strncat|memcpy|memmove|sprintf|snprintf|strlcpy)\s*\(\s*[^,;]*?'
                             r'(node\s*->\s*filename|curr\s*->\s*filename|sprite_list\s*->\s*filename)')
        offenders = []
        for path in sorted(ENGINE.rglob('*.c')):
            text = path.read_text(encoding='utf-8', errors='surrogateescape')
            offenders += [path.name + ': ' + m.group(0)[:60] for m in writers.finditer(text)]
        # the constructor copies into a fresh allocation before the entry exists
        self.assertEqual(offenders, ['openbor.c: memcpy(curr->filename'])
        script = read('openborscript.c')
        self.assertNotIn('changeanimationproperty', script)
        # the only assignment of a node name: the helper, called by the two spritea 'file' blocks
        self.assertEqual(len(re.findall(r'node\s*->\s*filename\s*=[^=]', script)), 1)
        self.assertEqual(script.count('obor_script_sprite_filename(sprite_map[i].node,'), 2)
        helper = function_body(script, 'static int obor_script_sprite_filename(s_sprite_list *node, const char *filename)')
        self.assertLess(helper.index('node->filename = replacement;'), helper.index('obor_spr_invalidate();'))
        self.assertLess(helper.index('obor_spr_invalidate();'), helper.index('return 1;'))
        self.assertEqual(script.count('obor_spr_invalidate();'), 1)
        # the early returns write nothing, so they report nothing
        self.assertNotIn('obor_spr_invalidate', helper[:helper.index('free(node->filename);')])
        # controls: a helper that does not report, or reports before the write, is not accepted
        silent = helper.replace('obor_spr_invalidate();', '')
        self.assertNotIn('obor_spr_invalidate', silent)
        early = helper.replace('    obor_spr_invalidate();   /* the sprite name index follows the new name */\n', '').replace(
            '    free(node->filename);', '    obor_spr_invalidate();\n    free(node->filename);')
        self.assertGreater(early.index('node->filename = replacement;'), early.index('obor_spr_invalidate();'))
        # the engine reads node names in the readers and the loaders only
        uses = sorted(re.sub(r'\s+', ' ', m.group(0)).strip()
                      for m in re.finditer(r'[^\n]*node\)?\s*->\s*filename[^\n]*', script)
                      if not m.group(0).lstrip().startswith('//'))
        self.assertEqual(len(uses), 4, uses)
        # freesprites clears the index through the map, as the map is cleared
        freeing = function_body(read('openbor.c'), 'void freesprites()')
        self.assertIn('sprites_loaded = 0;', freeing)

    def test_the_script_heap_is_only_touched_in_the_script_file(self):
        others = [p.name for p in ENGINE.rglob('*') if p.is_file() and p.suffix in ('.c', '.h', '.inc')
                  and p.name != 'openborscript.c'
                  and 'scriptheap' in p.read_text(encoding='utf-8', errors='surrogateescape')]
        self.assertEqual(others, [])
        script = read('openborscript.c')
        self.assertEqual(script.count('List_InsertAfter(&scriptheap'), 4)
        self.assertEqual(script.count('List_Remove(&scriptheap)'), 1)
        self.assertEqual(script.count('List_Clear(&scriptheap)'), 1)
        self.assertEqual(script.count('List_GetNodeByValue(&scriptheap'), 1)    # only the index fallback
        self.assertNotIn('List_Solidify(&scriptheap', script)
        self.assertNotIn('List_Copy(&scriptheap', script)
        self.assertNotIn('List_GotoLast', script)

    def test_sprite_name_index_returns_the_scan_candidates_in_scan_order_for_both_scans(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        for which, build in (('A', 3500), ('A', 3609), ('B', 3610), ('B', 3742)):
            head = loop_head(engine, which)
            source = SPRITE_HARNESS.replace('INDEX_CODE', 'static int obor_profile_build __attribute__((unused)) = %d;\n' % build + code).replace(
                'LOOP_HEAD', head)
            result = compile_and_run(self, source, 'sprite_index_3741_%s%d' % (which, build))
            self.assertEqual(result['status'], 'PASS', (which, build))
            self.assertGreater(result['checks'], 13000)
            self.assertGreater(result['renames'], 500)

    def test_sprite_index_guards_fail_their_controls(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        for which, build in (('A', 3609), ('B', 3610)):
            head = loop_head(engine, which)
            source = SPRITE_HARNESS.replace('INDEX_CODE', 'static int obor_profile_build __attribute__((unused)) = %d;\n' % build + code).replace(
                'LOOP_HEAD', head)
            controls = {
                'silent': source.replace('obor_spr_invalidate();\n                    renames++;', 'renames++;'),
                'noresync': source.replace('if(obor_spr_stale || obor_spr_n > sprites_loaded)', 'if(obor_spr_stale)'),
                'nofold': source.replace('tolower((unsigned char)*name)', '(unsigned char)*name'),
            }
            for name, mutated in controls.items():
                self.assertNotEqual(mutated, source, name)
                try:
                    status = compile_and_run(self, mutated, 'sprite_index_3741_%s_%s' % (which, name),
                                             expect_failure=True)['status']
                except IndexError:
                    status = 'SANITIZER'
                self.assertIn(status, ('MISMATCH', 'SANITIZER'), (which, name))

    def test_the_second_scan_is_gated_by_its_profile_and_a_missing_gate_is_detected(self):
        engine = read('openbor.c')
        loader = function_body(engine, LOADER)
        self.assertIn('obor_profile_build >= 3610 && (obor_spr_ok', loader)
        gateless = loader.replace('obor_profile_build >= 3610 && (obor_spr_ok', '(obor_spr_ok', 1)
        self.assertIsNone(B_HEAD.search(gateless))

    def test_heap_index_keeps_the_original_insertion_and_covers_every_site(self):
        script = read('openborscript.c')
        array = '\tList_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), NULL);\n'
        self.assertEqual(script.count(array), 1)
        self.assertEqual(script.count('"openbor_array"'), 1)    # the shutdown dump label
        self.assertRegex(script[script.index(array):][:300], r'obor_heap_index_add\(\(void\*\)\(\(\*pretvar\)->ptrVal\)')
        for call in ('List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_allocscreen");',
                     'List_InsertAfter(&scriptheap, (void*)((*pretvar)->ptrVal), "openbor_loadsprite");',
                     'List_InsertAfter(&scriptheap, (void*)ns, "openbor_allocscript");'):
            self.assertEqual(script.count(call), 1)
            self.assertRegex(script[script.index(call):][:400], r'obor_heap_index_add\(')
        self.assertEqual(script.count('obor_heap_index_add('), 5)    # definition and the four sites
        self.assertEqual(script.count('obor_heap_index_clear();'), 2)    # Script_Global_Init and _Clear

    def test_unnamed_heap_nodes_are_arrays_for_every_reader_of_the_node_name(self):
        script = read('openborscript.c')
        freeing = function_body(script, 'void _freeheapnode(void* ptr)')
        # a node without a name reaches free(), as an array node did: the named branch and the
        # hand-over of a loaded sprite or an allocated screen to the sprite queue test the owner first
        self.assertEqual(len(re.findall(r'owner &&\s', freeing)), 2)
        self.assertRegex(freeing, r'if\(owner && \(strcmp\(owner, "openbor_loadsprite"\) == 0 \|\|\s*'
                                  r'strcmp\(owner, "openbor_allocscreen"\) == 0\)\)\s*\{\s*'
                                  r'spriteq_release_after_draw\(ptr, NULL\);\s*return;\s*\}\s*free\(ptr\);')
        self.assertIn('printf("%s\\n", List_GetName(&scriptheap) ? List_GetName(&scriptheap) : "openbor_array");', script)
        self.assertEqual(script.count('List_GetName(&scriptheap)'), 3)
        # size(), get() and set() accept a handle only when its node is an array: the unnamed one
        capacity = function_body(script, 'static size_t obor_array_capacity(const ScriptVariant *handle)')
        self.assertIn('node = obor_heap_index_find(handle->ptrVal);', capacity)
        self.assertIn('if(!node || node->name) return 0;', capacity)
        self.assertNotIn('"openbor_array"', capacity)
        self.assertIn('if(obor_heap_index_goto(varlist[0]->ptrVal))', script)

    def test_script_heap_index_finds_each_node_and_keeps_the_list_order_of_the_original(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        lists = ENGINE / 'source/scriptlib'
        extra = ['-I' + str(lists), '-I' + str(ENGINE / 'source/gamelib'), '-I' + str(ENGINE / 'source'),
                 str(lists / 'List.c')]
        # the lookup that does not move the cursor must agree with the list scan, found or not
        checked = HEAP_HARNESS.replace(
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
        result = compile_and_run(self, checked.replace('INDEX_CODE', code), 'heap_index_3741', extra=extra)
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['frees'], 10000)
        controls = {
            'nofallback': code.replace('    return List_Includes(&scriptheap, (void *)key);\n}\n', '    return 0;\n}\n'),
            'nofind': code.replace('    return List_GetNodeByValue(&scriptheap, key);\n}\n', '    return NULL;\n}\n'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, code, name)
            result = compile_and_run(self, checked.replace('INDEX_CODE', mutated), 'heap_index_3741_' + name,
                                     extra=extra, expect_failure=True)
            self.assertIn(result['status'], ('MISSED', 'FIND'), name)

    def test_a_reused_address_replaces_its_old_index_entry(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        self.assertIn('obor_heap_index[old].node = node;', code)
        self.assertIn('node && node->value == key', code)


if __name__ == '__main__':
    unittest.main()
