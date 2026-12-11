"""Check that a script image freed while it is queued is drawn from intact memory.

A script can free a sprite or screen handle right after queueing it with
drawsprite() or drawscreen(); the engine draws the queue afterwards. The
originals released the memory at once and then drew from released memory,
which only worked while the allocator left the released bytes alone. Every
engine must keep such an object, and the mask a loaded sprite owns, until no
queued entry refers to it, release unqueued handles at once and release what
is still pending when the script engine stops.

The engine's own sprite queue and script heap release function are compiled
with AddressSanitizer; a released object is detected through its poisoned
memory, so the result does not depend on the allocator's reuse of that memory.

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
from sprite_queue_release import (ALLOCATION_CHECK, IMMEDIATE_RELEASE, insert_release_stubs, queue_release_code,
                                  release_stubs)

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))

QUEUE_UNIT = r'''
#include <stdint.h>
#include <stdlib.h>
#include @QUEUE@
uint32_t obor_profile_build = @BUILD@u;
@ALLOCATION_CHECK@
/* what spriteq_draw() reads of a queued image */
const void *harness_queued(int index)
{
    return index < spritequeue_len ? queue[index].frame : NULL;
}
'''

HEAP_UNIT = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sanitizer/asan_interface.h>
#include "types.h"
#include "spriteq.h"

const void *harness_queued(int index);
typedef struct { void *value; const char *name; } Node;
typedef struct { int magic; } Script;
typedef struct { int magic; } anigif_info;
typedef struct { int magic; } Varlist;
typedef struct { void *ptrVal; } ScriptVariant;
typedef long HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#ifndef script_magic
#define script_magic 0x7363
#endif
#ifndef anigif_magic
#define anigif_magic 0x464947
#endif
#ifndef varlist_magic
#define varlist_magic 0x766c
#endif
static Node heap_node;
static int scriptheap, heap_removed;
#define List_GetCurrentNode(list) (&heap_node)
#define List_GetName(list) (heap_node.name)
#define List_Retrieve(list) (heap_node.value)
#define List_Remove(list) (heap_removed++)
#define obor_script_cleanup_active(object) 0
#define obor_heap_index_goto(object) ((object) == heap_node.value)
#define Script_Clear(script, level) abort()
#define anigif_close(info) abort()
#define obor_anigif_stream_close(info) abort()
#define Varlist_Clear(list) abort()
#define obor_varlist_release(list, level) abort()

@RELEASE@

static void heap_free(void *object, const char *owner)
{
    heap_node.value = object;
    heap_node.name = owner;
@CALL@
}

static s_sprite *new_sprite(int with_mask)
{
    s_sprite *sprite = calloc(1, sizeof(s_sprite) + 64);
#ifdef sprite_magic
    sprite->magic = sprite_magic;
#endif
    sprite->width = sprite->height = 8;
    if(with_mask)
    {
        sprite->mask = calloc(1, sizeof(s_sprite) + 64);
#ifdef sprite_magic
        sprite->mask->magic = sprite_magic;
#endif
        sprite->mask->width = sprite->mask->height = 8;
    }
    return sprite;
}

static int released(const void *object)
{
    return __asan_address_is_poisoned(object);
}

#define CHECK(condition, reason) do { if(!(condition)) { \
    printf("{\"status\":\"FAIL\",\"reason\":\"%s\"}\n", reason); return 1; } } while(0)

int main(void)
{
    volatile int width;
    s_sprite *sprite, *mask, *unqueued, *locked;
    s_screen *screen;

    spriteq_unlock();
    spriteq_clear();

    sprite = new_sprite(@MASK_OWNED@);
    mask = sprite->mask;
    spriteq_add_frame(1, 2, 3, sprite, NULL, 0);
    heap_free(sprite, "openbor_loadsprite");
    CHECK(!released(sprite), "queued sprite released before the queue drew it");
    CHECK(!mask || !released(mask), "mask of a queued sprite released before the queue drew it");
    width = ((const s_sprite *)harness_queued(0))->width;
    if(mask) width += ((const s_sprite *)harness_queued(0))->mask->width;
    CHECK(width == (mask ? 16 : 8), "queued sprite changed before the queue drew it");
    spriteq_clear();
    CHECK(released(sprite), "queued sprite kept after the queue was cleared");
    CHECK(!mask || released(mask), "mask kept after its sprite was released");

    screen = calloc(1, sizeof(s_screen) + 64);
    spriteq_add_screen(0, 0, 0, screen, NULL, 0);
    heap_free(screen, "openbor_allocscreen");
    CHECK(!released(screen), "queued screen released before the queue drew it");
    spriteq_clear();
    CHECK(released(screen), "queued screen kept after the queue was cleared");

    unqueued = new_sprite(@MASK_OWNED@);
    mask = unqueued->mask;
    heap_free(unqueued, "openbor_loadsprite");
    CHECK(released(unqueued), "unqueued sprite not released when freed");
    CHECK(!mask || released(mask), "mask of an unqueued sprite not released when freed");

    locked = new_sprite(0);
    spriteq_add_frame(0, 0, 0, locked, NULL, 0);
    spriteq_lock();
    heap_free(locked, "openbor_loadsprite");
    spriteq_clear();
    CHECK(!released(locked), "sprite held by the locked queue released");
    spriteq_unlock();
    spriteq_clear();
    CHECK(released(locked), "sprite kept after the locked queue was released");

    printf("{\"status\":\"PASS\",\"heap_removed\":%d}\n", heap_removed);
    return 0;
}
'''


def function_text(text, pattern):
    """A top-level function from its definition line to its closing brace."""
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise AssertionError('definition not unique: ' + pattern)
    end = re.compile(r'\n\}[ \t]*\r?\n').search(text, matches[0].start())
    return text[matches[0].start():end.end()]


def engines():
    pin = json.loads((SOURCE / 'src/pin.json').read_text())
    return [engine['build'] for engine in pin['engines']]


def release_code(build):
    """The engine's script heap release function and the call that reaches it."""
    text = (SOURCE / 'src/engines' / build / 'openborscript.c').read_text(encoding='latin-1')
    if re.search(r'(?m)^void _freeheapnode\(', text):
        body = function_text(text, r'^void _freeheapnode\(void ?\* ?ptr\)')
        return body, '    _freeheapnode(object);', '->mask' in body
    body = function_text(text, r'^HRESULT system_free\(')
    call = ('    ScriptVariant handle = { object }, *list[1] = { &handle }, *result = NULL;\n'
            '    if(system_free(list, &result, 1) != S_OK) abort();')
    return body, call, False


class QueuedImageReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shlex.split(os.environ.get('HOST_CC', 'cc'))
        version = subprocess.check_output(compiler + ['--version'], text=True, timeout=10)
        warnings = ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        links = ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-no-pie', '-Wl,--gc-sections']
        host = [] if sys.platform == 'darwin' else ['-DLINUX=1']
        temporary = tempfile.TemporaryDirectory(prefix='anybor-queued-image-')
        cls.addClassCleanup(temporary.cleanup)
        work = Path(temporary.name)
        cls.results = {}
        for build in engines():
            root = SOURCE / 'src/engines' / build
            includes = [root / 'source/gamelib', root / 'source', root, SOURCE / 'src/glue',
                        SOURCE / 'src/port/libretro']
            flags = ['-I' + str(path) for path in includes] + [
                '-std=gnu11', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-unused-parameter', '-Wno-unused-value', '-Wno-error=deprecated-declarations',
                '-Wno-error=misleading-indentation', '-Wno-error=sign-compare', *warnings,
                '-O0', '-g', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=' + build, *host, '-fsigned-char',
                '-fcommon', '-ffunction-sections', '-fdata-sections',
                '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
            body, call, mask_owned = release_code(build)
            queue = work / (build + '-queue.c')
            queue.write_text(QUEUE_UNIT.replace('@QUEUE@', json.dumps(str(root / 'source/gamelib/spriteq.c')))
                             .replace('@BUILD@', build).replace('@ALLOCATION_CHECK@', ALLOCATION_CHECK))
            heap = work / (build + '-heap.c')
            heap.write_text(HEAP_UNIT.replace('@RELEASE@', body).replace('@CALL@', call)
                            .replace('@MASK_OWNED@', '1' if mask_owned else '0'), encoding='latin-1')
            binary = work / build
            built = subprocess.run(compiler + flags + [str(queue), str(heap), *links, '-o', str(binary)],
                                   capture_output=True, text=True, timeout=180)
            if built.returncode:
                cls.results[build] = ('build', built.stdout + built.stderr)
                continue
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60,
                                 env=sanitizer_environment())
            cls.results[build] = (run.returncode, run.stdout + run.stderr)

    def test_every_engine_draws_a_freed_queued_image_from_intact_memory(self):
        self.assertEqual(sorted(self.results), sorted(engines()))
        for build in engines():
            with self.subTest(engine=build):
                status, output = self.results[build]
                self.assertEqual(status, 0, output)
                self.assertEqual(json.loads(output.strip().splitlines()[-1])['status'], 'PASS', output)

    def test_engines_that_free_the_mask_release_it_with_its_sprite(self):
        # From 4086 the originals load an optional mask with a script sprite
        # and release it with the sprite; earlier ones load no mask there.
        owners = [build for build in engines() if release_code(build)[2]]
        self.assertEqual(owners, [build for build in engines() if int(build) >= 4086])

    def test_script_shutdown_releases_what_is_still_pending(self):
        for build in engines():
            with self.subTest(engine=build):
                text = (SOURCE / 'src/engines' / build / 'openborscript.c').read_text(encoding='latin-1')
                body = function_text(text, r'^void Script_Global_Clear\(\)')
                self.assertRegex(body, r'List_Clear\(&scriptheap\);\s*spriteq_release_pending\(1\);')

    def test_probes_take_the_release_from_the_queue_or_release_at_once(self):
        # extracted functions compiled with the queue use its own release code
        for build in engines():
            with self.subTest(engine=build):
                queue = (SOURCE / 'src/engines' / build / 'source/gamelib/spriteq.c').read_text(encoding='latin-1')
                code = queue_release_code(queue)
                self.assertTrue(code.startswith(ALLOCATION_CHECK))
                self.assertIn('void spriteq_release_after_draw(void *object, void *companion)', code)
                self.assertIn('void spriteq_release_pending(int force)', code)
                self.assertNotIn('spriteq_clear', code)
                self.assertEqual(release_stubs(code, 'spriteq_release_pending(0);'), '')
        self.assertEqual(queue_release_code('void spriteq_clear()\n{\n}\n'), '')
        with self.assertRaises(ValueError):
            queue_release_code('void spriteq_clear()\n{\n    spriteq_release_pending(0);\n}\n')
        # probes without a queue release at once, only when the release is called
        self.assertEqual(release_stubs('free(ptr);'), '')
        self.assertEqual(release_stubs('spriteq_release_after_draw(ptr, mask);'), IMMEDIATE_RELEASE)
        call = 'static List scriptheap;\nvoid f(void *p) { spriteq_release_after_draw(p, NULL); }\n'
        placed = insert_release_stubs(call, 'void f(')
        self.assertLess(placed.index('void spriteq_release_after_draw('), placed.index('void f('))
        self.assertEqual(insert_release_stubs('void f(void) {}\n', 'absent'), 'void f(void) {}\n')
        with self.assertRaises(ValueError):
            insert_release_stubs(call + call, 'void f(')


if __name__ == '__main__':
    unittest.main()
