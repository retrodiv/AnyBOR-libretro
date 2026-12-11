"""Check the script heap and sprite name indexes of the 4086 engine.

Both indexes run in every profile of the 4086 engine and must return what the
original list scans return, in the original order. Profile conditions exist
elsewhere in this engine (the script registry, the property readers), so the
checks below pin where they are not: no profile condition in the sprite loader,
the sprite map, the sprite name write, the script heap or the registration of
the functions that allocate on it. A condition added to any of those places
later has to give its profile the original scan. The sprite index follows a
script that rewrites the file name of a loaded sprite.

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
ENGINE = SOURCE / 'src/engines/4086'

PROFILES = ['3968', '3970', '3978', '3984', '3993', '3994', '4011', '4046', '4051', '4054', '4055', '4077', '4079', '4080', '4082', '4085', '4086', '4088', '4097', '4107', '4111', '4129', '4153', '4161', '4183', '4213']
HEAP_ALLOCATORS = ('array', 'free', 'allocscreen', 'loadsprite', 'openanigif', 'allocscript')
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


def reports_after_write(block):
    write = 'memmove(destination, source, length + 1);'
    return block.count(write) == 1 and 'obor_spr_invalidate();' in block and \
        block.index(write) < block.index('obor_spr_invalidate();')


def profile_words_in(text, signatures, ignore=None):
    found = []
    for s in signatures:
        body = function_body(text, s)
        if ignore is not None:
            body = ignore.sub('', body)
        if PROFILE_WORDS.search(body):
            found.append(s)
    return found


def profile_words_in_between(text, start, end):
    first = text.index(start)
    return [m.group(0) for m in PROFILE_WORDS.finditer(text[first:text.index(end, first)])]


def enclosing_functions(text, pattern):
    """Names of the top-level functions (definition in column 0) whose body matches pattern."""
    lines = text.split('\n')
    current, found = None, set()
    definition = re.compile(r'^[A-Za-z_][\w\s\*]*?\b(\w+)\s*\([^;]*$')
    for line in lines:
        if line and not line[0] in ' \t#/{}*' and definition.match(line):
            current = definition.match(line).group(1)
        if current and pattern.search(line) and not line.lstrip().startswith(('#', '//', '*', '/*')):
            found.add(current)
    return found


def matching_brace(text, start):
    depth = 0
    for position in range(start, len(text)):
        if text[position] == '{':
            depth += 1
        elif text[position] == '}':
            depth -= 1
            if depth == 0:
                return position
    raise AssertionError('unbalanced braces')


def conditional_registrations(registry):
    """Script function names registered under an if() on the profile build or features."""
    names = []
    for match in re.finditer(r'if\((?:[^\n]*)(?:obor_profile|obor_master|has_)[^\n]*\)\s*', registry):
        rest = registry[match.end():]
        if rest.startswith('{'):
            span = registry[match.end():matching_brace(registry, match.end()) + 1]
        else:
            span = rest[:rest.index(';') + 1]
        names += re.findall(r'\(void \*\)\w+,\s*"(\w+)"', span)
    return names


class Index4086Tests(unittest.TestCase):
    def test_engine_serves_every_profile_of_the_index(self):
        pin = json.loads((SOURCE / 'src/pin.json').read_text())
        profiles = [p['build'] for p in pin['profiles'] if p['engine'] == '4086']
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
                                 '    if(obor_profile_build >= 4411u) { }\n', 1)
        self.assertNotEqual(mutated, engine)
        self.assertEqual(profile_words_in(mutated, SPRITE_FUNCTIONS), ['int loadsprite(char *filename'])
        # the heap functions tolerate no profile condition at all
        script = read('openborscript.c')
        mutated = script.replace('    List_Init(&scriptheap);\n', '    List_Init(&scriptheap);\n'
                                 '    if(obor_profile_build >= 4411u) { }\n', 1)
        self.assertNotEqual(mutated, script)
        self.assertEqual(profile_words_in(mutated, HEAP_FUNCTIONS), ['void Script_Global_Init()'])

    def test_profile_conditions_of_the_engine_are_outside_the_indexed_zones(self):
        # every profile condition of the two files, with the function that holds it
        engine, script = read('openbor.c'), read('openborscript.c')
        held = {}
        for name, text in (('openbor.c', engine), ('openborscript.c', script)):
            for function in enclosing_functions(text, PROFILE_WORDS):
                held.setdefault(function, []).append(name)
        zone = set(SPRITE_FUNCTIONS + HEAP_FUNCTIONS)
        zone_names = {z.split('(')[0].split()[-1].lstrip('*') for z in zone}
        self.assertEqual(sorted(set(held) & zone_names), [])
        # the in-place sprite name write has no profile condition
        self.assertEqual(profile_words_in_between(script, 'case _ep_spritea_file:\n        {\n                if(paramCount < 6', 'break;'), [])

    def test_the_allocating_script_functions_are_registered_for_every_profile(self):
        registry = function_body(read('openborscript.c'), 'void Script_LoadSystemFunctions()')
        conditional = conditional_registrations(registry)
        # the functions of the heap and the sprite name are registered with no profile condition
        self.assertEqual(sorted(set(conditional) & set(HEAP_ALLOCATORS)), [])
        for name in HEAP_ALLOCATORS:
            self.assertIn('"%s");' % name, registry)
        # the registrations that depend on a profile: the control that the detector sees one
        self.assertIn('getanimationproperty', conditional)
        self.assertIn('changeanimationproperty', conditional)
        mutated = registry.replace('    List_InsertAfter(&theFunctionList,\n                     (void *)openbor_loadsprite, "loadsprite");',
                                   '    if(obor_profile_build >= 4411)\n    List_InsertAfter(&theFunctionList,\n'
                                   '                     (void *)openbor_loadsprite, "loadsprite");', 1)
        self.assertNotEqual(mutated, registry)
        self.assertIn('loadsprite', conditional_registrations(mutated))

    def test_the_profile_registered_functions_leave_sprites_and_the_heap_alone(self):
        # the functions a profile build range registers or replaces never write a sprite name,
        # append to the map or touch the script heap
        script = read('openborscript.c')
        registry = function_body(script, 'void Script_LoadSystemFunctions()')
        names = set()
        for match in re.finditer(r'if\((?:[^\n]*)(?:obor_profile|obor_master|has_)[^\n]*\)\s*', registry):
            rest = registry[match.end():]
            span = registry[match.end():matching_brace(registry, match.end()) + 1] if rest.startswith('{') \
                else rest[:rest.index(';') + 1]
            names.update(re.findall(r'\(void \*\)(\w+),', span))
        # the animation property pair writes sprite names through the forward implementation:
        # it has its own test below
        names -= {'openbor_getanimationproperty', 'openbor_changeanimationproperty'}
        self.assertIn('openbor_checkholeindex', names)
        checked = 0
        for name in sorted(names):
            definitions = [m.start() for m in re.finditer(
                r'(?m)^(?:static )?HRESULT ' + name + r'\([^;{]*\)\s*\n\{', script)]
            if not definitions:
                continue
            self.assertEqual(len(definitions), 1, name)
            body = script[definitions[0]:script.index('\n}\n', definitions[0]) + 3]
            checked += 1
            for word in ('scriptheap', 'sprite_map', 'sprites_loaded', 'loadsprite(', '->filename'):
                self.assertNotIn(word, body, name)
        self.assertGreater(checked, 10)
        engine = read('openbor.c')
        cache = function_body(engine, 'void cachesprite(int index, int load)')
        self.assertNotIn('->filename =', cache)
        self.assertNotIn('sprites_loaded =', cache)
        self.assertNotIn('sprites_loaded++', cache)

    def test_the_sprite_loader_compares_names_as_the_original_does(self):
        engine = read('openbor.c')
        loader = function_body(engine, 'int loadsprite(char *filename')
        self.assertEqual(loader.count('stricmp('), 1)
        self.assertIn('stricmp(sprite_map[i].node->filename, filename) == 0', loader)
        self.assertEqual((SOURCE / 'src/port/libretro/libretroport.h').read_text().count('#define stricmp strcasecmp'), 1)
        self.assertIn('tolower((unsigned char)*name)', between(engine, SPRITE_START, SPRITE_END))

    def test_only_two_script_writers_change_a_sprite_name_in_place_and_both_report_it(self):
        writers = re.compile(r'(strcpy|strncpy|strcat|strncat|memcpy|memmove|sprintf|snprintf|strlcpy)\s*\([^;]*?'
                             r'(node\s*->\s*filename|curr\s*->\s*filename|sprite_list\s*->\s*filename)')
        offenders = []
        for path in sorted(ENGINE.rglob('*.c')):
            text = path.read_text(encoding='utf-8', errors='surrogateescape')
            offenders += [path.name + ': ' + m.group(0)[:60] for m in writers.finditer(text)]
        # the constructor copies into a fresh allocation before the entry exists
        self.assertEqual(offenders, ['openbor.c: memcpy(curr->filename'])
        script = read('openborscript.c')
        # every use of a sprite node name in the script file: three readers, the bounded store
        # of changeentityproperty and the forward animation property pointer that the write below uses
        uses = sorted(re.sub(r'\s+', ' ', m.group(0)).strip()
                      for m in re.finditer(r'[^\n]*node\)?\s*->\s*filename[^\n]*', script)
                      if not m.group(0).lstrip().startswith('//'))
        self.assertEqual(len(uses), 5, uses)
        self.assertEqual(script.count('obor_script_sprite_name_store(sprite_map'), 1)
        store = between(script, 'case _ep_spritea_file:\n        {\n                if(paramCount < 6', 'break;\n        }')
        self.assertLess(store.index('obor_script_sprite_name_store('), store.index('obor_spr_invalidate();'))
        animation = between(script, 'case obor_forward__PROP_SPRITEA_FILE:\n                            if(OBOR_ANIMATION_ARG(value_index)->vt != VT_PTR',
                            '                            break;\n                        case obor_forward__PROP_SPRITEA_OFFSETX:')
        self.assertTrue(reports_after_write(animation))
        self.assertEqual(script.count('obor_spr_invalidate();'), 2)
        # controls: a write without the report, or a report before the write, is not accepted
        self.assertFalse(reports_after_write(animation.replace('obor_spr_invalidate();', '')))
        self.assertFalse(reports_after_write(animation.replace('memmove(destination, source, length + 1);',
                                                               'obor_spr_invalidate();memmove(destination, source, length + 1);')
                                                      .replace('                                obor_spr_invalidate(); //AnyBOR', '                                //AnyBOR')))

    def test_the_animation_name_writer_is_reached_from_the_profiles_that_register_it(self):
        # changeanimationproperty exists from 4172, as a reader until 4179 and as the writer from 4180;
        # the profiles of the engine on each side of those boundaries
        registry = function_body(read('openborscript.c'), 'void Script_LoadSystemFunctions()')
        match = re.search(r'if\(obor_profile_build >= (\d+)\)\s*List_InsertAfter\(&theFunctionList, '
                          r'obor_profile_build < (\d+) \?\s*\(void \*\)openbor_getanimationproperty : '
                          r'\(void \*\)openbor_changeanimationproperty,\s*"changeanimationproperty"\);', registry)
        self.assertIsNotNone(match)
        first, writer = int(match.group(1)), int(match.group(2))
        self.assertEqual((first, writer), (4172, 4180))
        writers = [p for p in PROFILES if int(p) >= writer]
        readers = [p for p in PROFILES if first <= int(p) < writer]
        self.assertEqual(writers, ['4183', '4213'])
        self.assertEqual(readers, [])
        self.assertEqual([p for p in PROFILES if int(p) < first][-2:], ['4153', '4161'])
        # boundary control: a writer outside that range would be found by the same pattern
        mutated = registry.replace('obor_profile_build < 4180 ?', 'obor_profile_build < 4161 ?', 1)
        self.assertNotEqual(mutated, registry)
        self.assertIsNone(re.search(r'obor_profile_build < 4180 \?', mutated))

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
        result = compile_and_run(self, source, 'sprite_index_4086')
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
                status = compile_and_run(self, mutated, 'sprite_index_4086_' + name, expect_failure=True)['status']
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
        result = compile_and_run(self, HEAP_HARNESS.replace('INDEX_CODE', code), 'heap_index_4086', extra=extra)
        self.assertEqual(result['status'], 'PASS')
        self.assertGreater(result['frees'], 10000)
        # the list scan fallback is what finds an allocation the index could not record (here 1 in 101)
        controls = {
            'nofallback': code.replace('    return List_Includes(&scriptheap, (void *)key);\n}\n', '    return 0;\n}\n'),
        }
        for name, mutated in controls.items():
            self.assertNotEqual(mutated, code, name)
            result = compile_and_run(self, HEAP_HARNESS.replace('INDEX_CODE', mutated), 'heap_index_4086_' + name,
                                     extra=extra, expect_failure=True)
            self.assertEqual(result['status'], 'MISSED', name)

    def test_a_reused_address_replaces_its_old_index_entry(self):
        script = read('openborscript.c')
        code = between(script, HEAP_START, HEAP_END)
        self.assertIn('obor_heap_index[old].node = node;', code)
        self.assertIn('node && node->value == key', code)


if __name__ == '__main__':
    unittest.main()
