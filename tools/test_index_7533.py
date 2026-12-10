"""Check the script heap and sprite name indexes of the 7533 engine.

Both indexes run in every profile of the 7533 engine and must return what the
original list scans return, in the original order. The engine has no profile
condition in the sprite loader, the sprite map or the script heap, so one
index serves every profile; the checks below pin that, so that a profile
condition added there later has to give its profile the original scan. The
sprite index follows a script that rewrites the file name of a loaded sprite.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import unittest

from test_index_7142 import HEAP_HARNESS, SPRITE_HARNESS, between, compile_and_run

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = SOURCE / 'src/engines/7533'

PROFILES = ['7369', '7391', '7420', '7530', '7533', '7555', '7556', '7612', '7735']
SPRITE_START = '#define OBOR_SPR_BUCKETS 4096'
SPRITE_END = '    obor_spr_n = sprites_loaded;\n    return 1;\n}\n'
HEAP_START = 'typedef struct\n{\n    void *key;'
HEAP_END = '    return List_Includes(&scriptheap, (void *)key);\n}\n'
# every function whose behavior the indexes stand in for
SPRITE_FUNCTIONS = ('int loadsprite(char *filename', 'void freesprites()', 'void prepare_sprite_map(size_t size)',
                    'void cachesprite(int index, int load)')
HEAP_FUNCTIONS = ('HRESULT system_free(', 'void _freeheapnode(void *ptr)', 'void Script_Global_Init()',
                  'void Script_Global_Clear()', 'HRESULT openbor_array(', 'HRESULT openbor_allocscreen(',
                  'HRESULT openbor_loadsprite(', 'HRESULT openbor_openanigif(', 'HRESULT openbor_allocscript(')
PROFILE_WORDS = re.compile(r'obor_profile|obor_master_revision|obor_build|OBOR_PROFILE')


def read(rel):
    return (ENGINE / rel).read_text(encoding='utf-8', errors='surrogateescape')


def function_body(text, signature):
    """From the definition line to the closing brace in column 0."""
    matches = [m.start() for m in re.finditer(r'(?m)^' + re.escape(signature), text)]
    if len(matches) != 1:
        raise AssertionError('definition not unique: ' + signature)
    start = matches[0]
    return text[start:text.index('\n}\n', start) + 3]


def profile_words_in(text, signatures):
    return [s for s in signatures if PROFILE_WORDS.search(function_body(text, s))]


class Index7533Tests(unittest.TestCase):
    def test_engine_serves_every_profile_of_the_index(self):
        pin = json.loads((SOURCE / 'src/pin.json').read_text())
        profiles = [p['build'] for p in pin['profiles'] if p['engine'] == '7533']
        self.assertEqual(profiles, PROFILES)

    def test_no_profile_condition_in_the_functions_the_indexes_replace(self):
        engine, script = read('openbor.c'), read('openborscript.c')
        self.assertEqual(profile_words_in(engine, SPRITE_FUNCTIONS), [])
        self.assertEqual(profile_words_in(script, HEAP_FUNCTIONS), [])
        self.assertNotIn('obor_profile', between(engine, SPRITE_START, SPRITE_END))
        self.assertNotIn('obor_profile', between(script, HEAP_START, HEAP_END))
        self.assertIn('int obor_spr_ok = filename && obor_spr_sync();', engine)

    def test_a_profile_condition_in_a_replaced_function_is_detected(self):
        # boundary control: a condition added to the loader (as a build
        # boundary of a profile would) is reported, so that its profile must
        # then keep the original scan
        engine = read('openbor.c')
        mutated = engine.replace('    s_sprite_list *curr = NULL, *head = NULL, *toshare = NULL;\n',
                                 '    s_sprite_list *curr = NULL, *head = NULL, *toshare = NULL;\n'
                                 '    if(obor_profile_build >= 7555u) { }\n', 1)
        self.assertNotEqual(mutated, engine)
        self.assertEqual(profile_words_in(mutated, SPRITE_FUNCTIONS), ['int loadsprite(char *filename'])

    def test_the_sprite_loader_compares_names_as_the_original_does(self):
        engine = read('openbor.c')
        loader = function_body(engine, 'int loadsprite(char *filename')
        self.assertEqual(loader.count('stricmp('), 1)
        self.assertIn('stricmp(sprite_map[i].node->filename, filename) == 0', loader)
        self.assertEqual(read('source/globals.h').count('#define stricmp strcasecmp'), 2)
        self.assertIn('tolower((unsigned char)*name)', between(engine, SPRITE_START, SPRITE_END))

    def test_only_the_script_name_store_writes_a_sprite_name_in_place(self):
        writers = re.compile(r'(strcpy|strncpy|strcat|strncat|memcpy|memmove|sprintf|snprintf|strlcpy)\s*\([^;]*?'
                             r'(node\s*->\s*filename|curr\s*->\s*filename|sprite_list\s*->\s*filename)')
        offenders = []
        for path in sorted(ENGINE.rglob('*.c')):
            text = path.read_text(encoding='utf-8', errors='surrogateescape')
            offenders += [path.name + ': ' + m.group(0)[:60] for m in writers.finditer(text)]
        # the constructor copies into a fresh allocation before the entry exists
        self.assertEqual(offenders, ['openbor.c: memcpy(curr->filename'])
        script = read('openborscript.c')
        self.assertEqual(script.count('obor_script_sprite_name_store(sprite_map'), 1)
        store = between(script, 'case _ep_spritea_file:\n        {\n                if(paramCount < 6', 'break;\n        }')
        self.assertLess(store.index('obor_script_sprite_name_store('), store.index('obor_spr_invalidate();'))
        self.assertEqual(script.count('obor_spr_invalidate();'), 1)

    def test_the_script_heap_is_only_touched_in_the_script_file(self):
        others = [p.name for p in ENGINE.rglob('*') if p.is_file() and p.suffix in ('.c', '.h', '.inc')
                  and p.name != 'openborscript.c'
                  and 'scriptheap' in p.read_text(encoding='utf-8', errors='surrogateescape')]
        self.assertEqual(others, [])
        script = read('openborscript.c')
        self.assertEqual(script.count('List_InsertAfter(&scriptheap'), 5)
        self.assertEqual(script.count('List_Remove(&scriptheap)'), 1)
        self.assertEqual(script.count('List_Clear(&scriptheap)'), 1)
        self.assertNotIn('List_Solidify(&scriptheap', script)
        self.assertNotIn('List_Copy(&scriptheap', script)

    def test_sprite_name_index_returns_the_scan_candidates_in_scan_order(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        head = between(engine, '    int obor_spr_ok = filename && obor_spr_sync();', ' : i + 1)\n    {')
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', head)
        result = compile_and_run(self, source, 'sprite_index_7533')
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['checks'], 13000)
        self.assertGreater(result['renames'], 500)

    def test_sprite_index_guards_fail_their_controls(self):
        engine = read('openbor.c')
        code = between(engine, SPRITE_START, SPRITE_END)
        head = between(engine, '    int obor_spr_ok = filename && obor_spr_sync();', ' : i + 1)\n    {')
        source = SPRITE_HARNESS.replace('INDEX_CODE', code).replace('LOOP_HEAD', head)
        controls = {
            # without the rename report the index keeps a stale name
            'silent': source.replace('obor_spr_invalidate();\n                    renames++;', 'renames++;'),
            # without the resync the index keeps entries of a cleared map
            'noresync': source.replace('if(obor_spr_stale || obor_spr_n > sprites_loaded)', 'if(obor_spr_stale)'),
            # without case folding the hash splits names the scan equates
            'nofold': source.replace('tolower((unsigned char)*name)', '(unsigned char)*name'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, source, name)
            try:
                status = compile_and_run(self, mutated, 'sprite_index_7533_' + name, expect_failure=True)['status']
            except IndexError:
                status = 'SANITIZER'    # the stale index read beyond the map: no result line, a failed run
            self.assertIn(status, ('MISMATCH', 'SANITIZER'), name)

    def test_heap_index_keeps_the_original_insertion_and_covers_every_site(self):
        script = read('openborscript.c')
        heap = between(script, HEAP_START, HEAP_END)
        self.assertNotIn('obor_profile', heap)
        self.assertNotIn('List_GotoLast', script)
        self.assertEqual(script.count('List_InsertAfter(&scriptheap, (void *)(array), NULL);'), 1)
        body = between(script, 'HRESULT openbor_array(', '\narray_error:')
        self.assertLess(body.index('List_InsertAfter(&scriptheap'), body.index('obor_heap_index_add(array,'))
        for call in ('List_InsertAfter(&scriptheap, (void *)((*pretvar)->ptrVal), "openbor_allocscreen");',
                     'List_InsertAfter(&scriptheap, (void *)spr, "openbor_loadsprite");',
                     'List_InsertAfter(&scriptheap, (void *)info, "openbor_openanigif");',
                     'List_InsertAfter(&scriptheap, (void *)ns, "openbor_allocscript");'):
            self.assertEqual(script.count(call), 1)
            self.assertRegex(script[script.index(call):][:400], r'obor_heap_index_add\(')
        self.assertEqual(script.count('obor_heap_index_clear();'), 2)    # Script_Global_Init and _Clear

    def test_unnamed_heap_nodes_are_arrays_for_every_reader_of_the_node_name(self):
        script = read('openborscript.c')
        freeing = between(script, 'void _freeheapnode(void *ptr)', '    free(ptr);\n}\n')
        self.assertRegex(freeing, r'owner = List_GetName\(&scriptheap\);\s*if\(!owner\)\s*\{\s*'
                                  r'owner = "openbor_array";')
        self.assertIn('printf("%s\\n", List_GetName(&scriptheap) ? List_GetName(&scriptheap) : "openbor_array");', script)
        # the readers of a node name: the type dispatch, the shutdown dump and the owner read in system_free
        self.assertEqual(script.count('List_GetName(&scriptheap)'), 3)
        self.assertIn('if(obor_heap_index_goto(varlist[0]->ptrVal))', script)

    def test_script_heap_index_finds_each_node_and_keeps_the_list_order_of_the_original(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        lists = ENGINE / 'source/scriptlib'
        extra = ['-I' + str(lists), '-I' + str(ENGINE / 'source/gamelib'), '-I' + str(ENGINE / 'source'),
                 str(lists / 'List.c')]
        result = compile_and_run(self, HEAP_HARNESS.replace('INDEX_CODE', code), 'heap_index_7533', extra=extra)
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['frees'], 10000)
        # the list scan fallback is what finds an allocation the index could not record (here 1 in 101)
        controls = {
            'nofallback': code.replace('    return List_Includes(&scriptheap, (void *)key);\n}\n', '    return 0;\n}\n'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, code, name)
            result = compile_and_run(self, HEAP_HARNESS.replace('INDEX_CODE', mutated), 'heap_index_7533_' + name,
                                     extra=extra, expect_failure=True)
            self.assertEqual(result['status'], 'MISSED', name)

    def test_a_reused_address_replaces_its_old_index_entry(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        self.assertIn('obor_heap_index[old].node = node;', code)
        self.assertIn('node && node->value == key', code)


if __name__ == '__main__':
    unittest.main()
