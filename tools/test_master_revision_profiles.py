"""Check the master-revision profiles at their native C boundaries.

The shared 8028 engine carries three behaviors that differ in earlier master
builds: the layer type names (before 8023), the animation property names
(before 8025) and the sprite queue order (before 8028). Each contract is
compiled from the shipped source and run at the build where it changes, with a
control on each side. The controller branch follows the earlier behavior.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = ROOT / 'src/engines/8028'
NCC = 1 << 3  # OBOR_PROFILE_NCC_8023, checked against anybor_abi.h below
PROFILES = (('8020', 8020, 0), ('8021', 8021, 0), ('8022', 8022, 0), ('8023', 8023, 0),
            ('8024', 8024, 0), ('8025', 8025, 0), ('8027', 8027, 0), ('8028', 8028, 0),
            ('unset', 0, 0), ('8023-ncc-dev', 8023, NCC))


def text(path):
    return (ENGINE / path).read_bytes().decode('utf-8', 'surrogateescape')


def between(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


def enum_containing(source, name):
    for match in re.finditer(r'(?s)(?:typedef\s+)?enum\s*\w*\s*\{[^}]*\}\s*\w*\s*;', source):
        if name in match.group(0):
            return match.group(0)
    raise AssertionError('Missing native enumeration containing ' + name)


def run(program):
    with tempfile.TemporaryDirectory(prefix='anybor-master-revision-') as temp:
        work = Path(temp)
        (work / 'probe.c').write_text(program)
        subprocess.run(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
            '-std=gnu99', '-g', '-O1', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
            '-I' + str(ROOT / 'src/port/libretro'), '-I' + str(ROOT / 'src/glue'),
            str(work / 'probe.c'), '-o', str(work / 'probe')], check=True, timeout=60)
        return subprocess.run([str(work / 'probe')], check=True, timeout=20,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout


def profile_rows(output):
    rows = {}
    for line in output.splitlines():
        if line.startswith('R:'):
            _, profile, key, value = line.split(':')
            rows.setdefault(profile, {})[key] = int(value)
    return rows


MAPPER = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "anybor_abi.h"
typedef int HRESULT;
#define VT_STR 1
#define VT_INTEGER 2
typedef struct { int vt; int strVal; long lVal; } ScriptVariant;
static const char *g_name;
static const char *StrCache_Get(int index) { (void)index; return g_name; }
static void ScriptVariant_ChangeType(ScriptVariant *v, int type) { v->vt = type; }
static int searchList(const char *list[], const char *value, int length)
{
    for (int i = 0; i < length; ++i) if (list[i] && !strcmp(list[i], value)) return i;
    return -1;
}
uint32_t obor_profile_build, obor_profile_features;
#include "anybor_master_revision.h"
ENUMS
MACRO
FUNCTION
static const struct { const char *name; uint32_t build, features; } profiles[] = { PROFILES };
static void probe(const char *label, const char *name, int slot)
{
    ScriptVariant v[3] = {{0, 0, -1}, {0, 0, -1}, {0, 0, -1}};
    ScriptVariant *varlist[3] = {&v[0], &v[1], &v[2]};
    g_name = name;
    v[slot].vt = VT_STR;
    int ok = CALL;
    printf("R:%s:%s:%d\n", label, name, ok ? (int)v[slot].lVal : -1);
}
int main(void)
{
    for (unsigned p = 0; p < sizeof profiles / sizeof *profiles; ++p) {
        obor_profile_build = profiles[p].build;
        obor_profile_features = profiles[p].features;
        NAMES
    }
    return 0;
}
'''


def mapper_program(enums, function, call, names, slot):
    macro = between(text('source/openborscript/scriptcommon.h'), '#define MAPSTRINGS', '\n}\n') + '\n}\n'
    table = ', '.join('{"%s", %d, %d}' % row for row in PROFILES)
    calls = '\n        '.join('probe(profiles[p].name, "%s", %d);' % (name, slot) for name in names)
    return (MAPPER.replace('ENUMS', enums).replace('MACRO', macro).replace('FUNCTION', function)
            .replace('PROFILES', table).replace('CALL', call).replace('NAMES', calls))


class MasterRevisionProfileTests(unittest.TestCase):
    def test_feature_bit_matches_the_runtime_header(self):
        header = (ROOT / 'src/glue/anybor_abi.h').read_text()
        self.assertRegex(header, r'#define\s+OBOR_PROFILE_NCC_8023\s+\(1u\s*<<\s*3\)')

    def test_layer_type_list_gains_screen_at_8023(self):
        source = text('openborscript.c')
        function = between(source, 'int mapstrings_layerproperty(', '\nHRESULT _getlayerproperty')
        enums = enum_containing(source, '_glt_the_end') + enum_containing(source, '_glp_the_end')
        output = run(mapper_program(enums, function, 'mapstrings_layerproperty(varlist, 3)',
                                    ('screen', 'water', 'generic'), 0))
        rows = profile_rows(output)
        for label, build, features in PROFILES:
            old = features == NCC or 0 < build < 8023
            with self.subTest(profile=label):
                self.assertEqual(rows[label]['generic'], 4)
                self.assertEqual(rows[label]['water'], 7 if old else 8)
                self.assertEqual(rows[label]['screen'], -1 if old else 7)

    def test_animation_property_list_gains_subject_to_gravity_at_8025(self):
        source = text('source/openborscript/animation.c')
        function = between(source, 'int mapstrings_animation_property(', '\n}\n') + '\n}\n'
        enums = enum_containing(text('source/openborscript/animation.h'), '_ANIMATION_PROP_END')
        names = ('sub_entity_spawn', 'sub_entity_unsummon', 'subject_to_gravity', 'sync')
        output = run(mapper_program(enums, function, 'mapstrings_animation_property(varlist, 2)', names, 1))
        rows = profile_rows(output)
        proplist = re.search(r'static const char\* proplist\[\]\s*=\s*\{(.*?)\};', function, re.S).group(1)
        current = re.findall(r'"([^"]+)"', proplist)
        for label, build, features in PROFILES:
            old = features == NCC or 0 < build < 8025
            with self.subTest(profile=label):
                self.assertEqual(rows[label]['sub_entity_spawn'], current.index('sub_entity_spawn'))
                if old:
                    # The joined name matches nothing; the property after it is absent.
                    for name in ('sub_entity_unsummon', 'subject_to_gravity', 'sync'):
                        self.assertEqual(rows[label][name], -1, name)
                else:
                    for name in ('sub_entity_unsummon', 'subject_to_gravity', 'sync'):
                        self.assertEqual(rows[label][name], current.index(name), name)

    def test_sprite_queue_is_stable_from_8028_and_selection_sorted_before(self):
        source = text('source/gamelib/spriteq.c')
        functions = between(source, 'static void spriteq_sort_legacy()', '\nvoid ')
        program = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "anybor_abi.h"
typedef struct { int x, y, z, sortid, seq; } qstruct;
#define MAXQSPRITES 64
#define SPRITEQ_INSERTION_SORT_THRESHOLD 32
static qstruct queue[MAXQSPRITES];
static qstruct *order[MAXQSPRITES];
static qstruct *sort_scratch[MAXQSPRITES];
static int spritequeue_len;
uint32_t obor_profile_build, obor_profile_features;
#include "anybor_master_revision.h"
FUNCTIONS
static const struct { const char *name; uint32_t build, features; } profiles[] = { PROFILES };
int main(void)
{
    static const int keys[][2] = {{1,0},{0,0},{1,0},{0,0},{1,0},{0,0},{2,0},{0,0}};
    for (unsigned p = 0; p < sizeof profiles / sizeof *profiles; ++p) {
        obor_profile_build = profiles[p].build;
        obor_profile_features = profiles[p].features;
        spritequeue_len = sizeof keys / sizeof *keys;
        for (int i = 0; i < spritequeue_len; ++i) {
            queue[i] = (qstruct){0, 0, keys[i][0], keys[i][1], i};
            order[i] = &queue[i];
        }
        spriteq_sort();
        printf("S:%s:", profiles[p].name);
        for (int i = 0; i < spritequeue_len; ++i) printf("%d", order[i]->seq);
        printf("\n");
    }
    return 0;
}
'''
        table = ', '.join('{"%s", %d, %d}' % row for row in PROFILES)
        output = run(program.replace('FUNCTIONS', functions).replace('PROFILES', table))
        orders = {}
        for line in output.splitlines():
            if line.startswith('S:'):
                _, label, order = line.split(':')
                orders[label] = order
        stable = '13570246'
        # Result of the original two-ended selection sort on this input, derived
        # by hand from the 8020 source; equal keys do not keep submission order.
        legacy = '71534026'
        self.assertNotEqual(legacy, stable, 'The control input must distinguish the two sorts')
        for label, build, features in PROFILES:
            with self.subTest(profile=label):
                old = features == NCC or 0 < build < 8028
                self.assertEqual(orders[label], legacy if old else stable)


if __name__ == '__main__':
    unittest.main()
