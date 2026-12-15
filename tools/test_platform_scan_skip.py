"""Check the platform scan shortcut of every engine.

While no loaded animation has platform data, the scans of the entity list for a
platform return NULL without running. Each engine's own scans are compiled with
and without the shortcut and must answer alike, and the source must keep the
count in step with the only places that create and release platform data.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

from native_sanitizers import sanitizer_environment

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINES = ('3400', '3741', '3842', '4086', '4432', '6391', '7142', '7533', '8028')
SCANS = ('check_platform_between', 'check_platform_above', 'check_platform_below',
         'check_platform_above_entity', 'check_platform_below_entity', 'check_platform')
# The oldest engines have no entity-relative scans.
CLASSIC = ('3400', '3741', '3842')
GUARD = ' || platform_animation_count == 0'


def read(path):
    return path.read_text(encoding='utf-8', errors='surrogateescape')


def engine_source(build):
    return read(SOURCE / 'src/engines' / build / 'openbor.c')


def function(text, name):
    found = list(re.finditer(r'(?m)^(?:int|entity ?\*) ?' + name + r'\([^;]*?$', text))
    if len(found) != 1:
        raise AssertionError('%s defined %d times' % (name, len(found)))
    end = re.compile(r'(?m)^\}').search(text, found[0].end()).end()
    return text[found[0].start():end]


def scans(build, text):
    names = [n for n in SCANS if not (build in CLASSIC and n.endswith('_entity'))]
    return {n: function(text, n) for n in names}


def helpers(text, bodies):
    """The engine's own per-profile helpers that testplatform and the scans call."""
    pending, found = list(bodies), {}
    while pending:
        for name in re.findall(r'\b(obor_\w+)\(', pending.pop()):
            if name in found:
                continue
            match = list(re.finditer(r'(?m)^static [\w ]*?\b' + name + r'\([^;]*?$', text))
            if len(match) != 1:
                raise AssertionError('%s defined %d times' % (name, len(match)))
            end = re.compile(r'(?m)^\}').search(text, match[0].end()).end()
            found[name] = text[match[0].start():end]
            pending.append(found[name])
    return '\n\n'.join(reversed(list(found.values())))


def profile_numbers(build):
    pin = json.loads(read(SOURCE / 'src/pin.json'))
    numbers = {int(re.match(r'\d+', p['build']).group()) for p in pin['profiles']
               if p['engine'] == build}
    return [0] + sorted(numbers)


HARNESS = r'''
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#ifndef MIN_INT
#define MIN_INT ((int)0x80000000)
#endif
#define T_WALKOFF 2.0
#define T_MAX_CHECK_ALTITUDE 9999999.0
enum { PLATFORM_X, PLATFORM_Z, PLATFORM_UPPERLEFT, PLATFORM_LOWERLEFT,
       PLATFORM_UPPERRIGHT, PLATFORM_LOWERRIGHT, PLATFORM_DEPTH, PLATFORM_HEIGHT };
typedef struct { float x, y, z; } s_axis;
typedef struct { float (*platform)[8]; s_axis size; } s_anim;
typedef struct entity {
    int exists, animpos;
    float x, z, a, base;
    s_axis position;
    s_anim *animation;
    struct { s_axis size; } modeldata;
} entity;
static unsigned obor_profile_build;
static int level_storage, *level = &level_storage;
#define ENTITIES 24
#define ANIMATIONS 6
static entity slots[ENTITIES], *ent_list[ENTITIES];
static int ent_max = ENTITIES;
static int platform_animation_count;
/* the original entity counter of the 3691-3709 builds, on the 3741 engine */
static int numPlatforms;

HELPERS

GUARDED

ORIGINAL

static unsigned seed = 2463534242u;
static unsigned next(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static float pick(int low, int high) { return (float)(low + (int)(next() % (unsigned)(high - low + 1))); }

int main(void)
{
    static const unsigned profiles[] = { PROFILES };
    static float table[ANIMATIONS][2][8];
    static s_anim anims[ANIMATIONS];
    long compared = 0, found = 0, empty_scenes = 0, stale = 0;
    for(int round = 0; round < 6000; ++round)
    {
        obor_profile_build = profiles[round % (sizeof(profiles) / sizeof(*profiles))];
        int with_platforms = round % 3 != 0;
        numPlatforms = (int)(next() % 3);
        platform_animation_count = 0;
        for(int a = 0; a < ANIMATIONS; ++a)
        {
            anims[a].platform = NULL;
            anims[a].size.y = pick(0, 20);
            if(!with_platforms || (a & 1)) continue;
            for(int f = 0; f < 2; ++f)
            {
                table[a][f][PLATFORM_X] = pick(-4, 4);
                table[a][f][PLATFORM_Z] = pick(-4, 4);
                table[a][f][PLATFORM_UPPERLEFT] = table[a][f][PLATFORM_LOWERLEFT] = pick(-40, -10);
                table[a][f][PLATFORM_UPPERRIGHT] = table[a][f][PLATFORM_LOWERRIGHT] = pick(10, 40);
                table[a][f][PLATFORM_DEPTH] = pick(8, 40);
                table[a][f][PLATFORM_HEIGHT] = pick(0, 40);
            }
            anims[a].platform = table[a];
            ++platform_animation_count;
        }
        if(!platform_animation_count) ++empty_scenes;
        for(int i = 0; i < ENTITIES; ++i)
        {
            entity *e = &slots[i];
            ent_list[i] = e;
            e->exists = next() % 8 != 0;
            e->animpos = (int)(next() % 2);
            e->x = e->position.x = pick(0, 120);
            e->z = e->position.z = pick(180, 220);
            e->a = e->position.y = e->base = pick(0, 60);
            e->modeldata.size.y = pick(0, 30);
            e->animation = next() % 16 ? &anims[next() % ANIMATIONS] : NULL;
        }
        for(int probe = 0; probe < 8; ++probe)
        {
            float x = pick(0, 120), z = pick(180, 220), low = pick(0, 60), high = low + pick(0, 40);
            entity *who = &slots[next() % ENTITIES];
            if(!who->animation) who->animation = &anims[0];
COMPARISONS
        }
    }
    printf("{\"compared\":%ld,\"found\":%ld,\"empty_scenes\":%ld,\"stale\":%ld}\n",
           compared, found, empty_scenes, stale);
    return 0;
}
'''


def harness(build, definitions):
    names = list(definitions)
    original = definitions
    guarded = '\n\n'.join(original[n] for n in names)
    plain = guarded.replace(GUARD, '')
    for name in names + ['testplatform']:
        plain = re.sub(r'\b%s\(' % name, 'original_%s(' % name, plain)
    calls = {
        'check_platform_between': 'x, z, low, high, who',
        'check_platform_above': 'x, z, low, who',
        'check_platform_below': 'x, z, low, who',
        'check_platform_above_entity': 'who',
        'check_platform_below_entity': 'who',
        'check_platform': 'x, z, who',
    }
    compare = []
    for name in names:
        compare.append('''            {
                entity *got = %(n)s(%(a)s), *want = original_%(n)s(%(a)s);
                int counted = platform_animation_count;
                if(got != want) { printf("%(n)s differs in round %%d\\n", round); return 1; }
                ++compared;
                found += want != NULL;
                /* a count that misses the loaded platforms must be noticed */
                platform_animation_count = 0;
                stale += %(n)s(%(a)s) != want;
                platform_animation_count = counted;
            }''' % {'n': name, 'a': calls[name]})
    return (HARNESS.replace('PROFILES', ', '.join('%du' % n for n in profile_numbers(build)))
            .replace('COMPARISONS', '\n'.join(compare)), guarded, plain)


class PlatformScanSkipTests(unittest.TestCase):
    def test_platform_data_is_counted_where_it_is_created_and_released(self):
        for build in ENGINES:
            with self.subTest(engine=build):
                text = engine_source(build)
                self.assertEqual(len(re.findall(r'(?m)^static int platform_animation_count = 0;', text)), 1)
                self.assertEqual(text.count('platform_animation_count++;'), 1)
                self.assertEqual(text.count('platform_animation_count--;'), 1)
                # one non-NULL store of an animation's platform data, followed by the count
                store = r'(?:\ba|animation)->platform\s*=(?!=)\s*(?!\s|NULL\b)'
                self.assertEqual(len(re.findall(store, text)), 1)
                created = re.search(store, text).start()
                self.assertLess(created, text.index('platform_animation_count++;'))
                self.assertLess(text.index('platform_animation_count++;') - created, 400)
                self.assertRegex(text, r'anim->platform = NULL;\s*platform_animation_count--;')
                for path in (SOURCE / 'src/engines' / build).rglob('*.c'):
                    if path.name != 'openbor.c':
                        self.assertNotRegex(read(path), store, str(path))

    def test_every_scan_is_skipped_and_testplatform_needs_platform_data(self):
        for build in ENGINES:
            with self.subTest(engine=build):
                text = engine_source(build)
                for name, body in scans(build, text).items():
                    self.assertEqual(body.count(GUARD), 1, name)
                    self.assertEqual(body.count('testplatform('), 1, name)
                self.assertEqual(len(re.findall(r'(?m)^entity ?\* ?check_platform\w*\([^;]*?$', text)),
                                 len(scans(build, text)))
                self.assertRegex(function(text, 'testplatform'),
                                 r'if\(!plat->animation \|\| !plat->animation->platform \|\|')

    def test_scans_answer_as_without_the_shortcut(self):
        compiler = shlex.split(os.environ.get('HOST_CC', os.environ.get('CC', 'cc')))
        sanitize = [] if os.environ.get('OBOR_TEST_NO_SANITIZER') else [
            '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
        for build in ENGINES:
            with self.subTest(engine=build):
                text = engine_source(build)
                program, guarded, plain = harness(build, scans(build, text))
                test = function(text, 'testplatform')
                support = helpers(text, [test] + list(scans(build, text).values()))
                program = (program.replace('HELPERS', support).replace('GUARDED', test + '\n\n' + guarded)
                           .replace('ORIGINAL', test.replace('int testplatform(', 'int original_testplatform(')
                                    + '\n\n' + plain))
                with tempfile.TemporaryDirectory(prefix='platform-skip-') as folder:
                    work = Path(folder)
                    (work / 'scan.c').write_text(program, errors='surrogateescape')
                    built = subprocess.run(
                        compiler + ['-std=gnu99', '-O1', '-g', *sanitize, str(work / 'scan.c'),
                                    '-o', str(work / 'scan')],
                        capture_output=True, text=True, timeout=120)
                    self.assertEqual(built.returncode, 0, built.stderr)
                    run = subprocess.run([str(work / 'scan')], capture_output=True, text=True,
                                         timeout=60, env=sanitizer_environment())
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                    result = json.loads(run.stdout.strip().splitlines()[-1])
                    self.assertGreater(result['found'], 100)
                    self.assertGreater(result['empty_scenes'], 100)
                    self.assertGreater(result['stale'], 100)


if __name__ == '__main__':
    unittest.main()
