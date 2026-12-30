#!/usr/bin/env python3
"""Names in a script list, in every engine: lookups against a plain array.

Random insertions, removals and lookups, through growth of the table and down to
an empty list. Nodes of the same name are found in the order they were added.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 Vanni Brutto
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINES = ('3400', '3741', '3842', '4086', '4432', '6391', '7142', '7533', '8028')

# what List.h and List.c need of the engine's headers
STUBS = {
    'types.h': '#include <stdint.h>\ntypedef int32_t s32; typedef uint32_t u32;\n',
    'globals.h': '#include <assert.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n',
    'depends.h': '#include <stdint.h>\n#include <stdlib.h>\n#include <string.h>\n',
}

PROGRAM = r'''
#undef NDEBUG
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "List.h"

/* services of the engines which select behaviour by build */
uint32_t obor_profile_build;
void *obor_profile_malloc_named(const char *name, size_t bytes) { (void)name; return malloc(bytes); }

/* the reference: every named entry in the order it was added */
static struct { char name[16]; size_t id; } entries[4096];
static size_t used, next_id = 1;
static unsigned seed = 1;

static unsigned rnd(void)
{
    seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
    return seed;
}

static void check(List *list, const char *name)
{
    size_t i, id = 0;
    Node *node = List_GetNodeByName(list, name);
    for (i = 0; i < used && !id; i++)
        if (!strcmp(entries[i].name, name)) id = entries[i].id;
    /* before build 3101 the lookup walks the list itself, in list order */
    if (obor_profile_build < 3101) {
        assert(!node == !id);
    } else {
        assert((node ? (size_t)node->value : 0) == id);
    }
    assert(!node || !strcmp(node->name, name));
}

static void drop(List *list)
{
    size_t i, id = (size_t)List_Retrieve(list);
    for (i = 0; i < used && entries[i].id != id; i++) {}
    if (i < used) {
        memmove(entries + i, entries + i + 1, (used - i - 1) * sizeof(*entries));
        used--;
    }
    List_Remove(list);
}

static void rounds(void)
{
    int round, op, k;
    for (round = 0; round < 300; round++) {
        List list;
        const int names = 1 + rnd() % (round % 10 ? 40 : 600);
        List_Init(&list);
        used = 0;
        check(&list, "n0");
        for (op = 0; op < 1500; op++) {
            char name[16];
            sprintf(name, "n%u", rnd() % names);
            switch (rnd() % (op < 750 ? 5 : 7)) {
            case 0: case 1:
                if (rnd() % 9) {
                    strcpy(entries[used].name, name);
                    entries[used++].id = next_id;
                    if (rnd() % 2) List_InsertAfter(&list, (void *)next_id++, name);
                    else List_InsertBefore(&list, (void *)next_id++, name);
                } else {
                    List_InsertAfter(&list, (void *)next_id++, NULL);
                }
                break;
            case 2:
                if (list.size && list.current) {
                    if (rnd() % 2) List_GotoNext(&list);
                    else List_GotoPrevious(&list);
                }
                break;
            case 3:
                check(&list, name);
                break;
            default:
                if (list.size && list.current) drop(&list);
                break;
            }
        }
        for (k = 0; k < names; k++) {
            char name[16];
            sprintf(name, "n%d", k);
            check(&list, name);
        }
        /* down to the last one: nothing is lost on the way */
        List_GotoFirst(&list);
        while (list.size && list.current) {
            drop(&list);
            if (used) check(&list, entries[rnd() % used].name);
        }
        check(&list, "n0");
        List_Clear(&list);
    }
}

int main(void)
{
    obor_profile_build = 3400;      /* the index */
    rounds();
    obor_profile_build = 3020;      /* the walk of the early builds */
    rounds();
    return 0;
}
'''


class ListNameTests(unittest.TestCase):
    def test_names(self):
        for engine in ENGINES:
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as work:
                source = ROOT/'src/engines'/engine/'source/scriptlib'
                probe = Path(work)/'probe'
                (Path(work)/'probe.c').write_text(PROGRAM, encoding='utf-8')
                for name, text in STUBS.items():
                    (Path(work)/name).write_text(text, encoding='utf-8')
                built = subprocess.run(
                    [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu99', '-O1', '-w',
                     '-I' + work, '-I%s' % source, str(Path(work)/'probe.c'), str(source/'List.c'),
                     '-o', str(probe)], text=True, capture_output=True)
                self.assertEqual(built.returncode, 0, built.stderr)
                result = subprocess.run([str(probe)], text=True, capture_output=True, timeout=300)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
