#!/usr/bin/env python3
"""Names in a script list: lookups against a plain array, through growth and removal.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 Vanni Brutto
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
LIST = ROOT/'src/engines/8028/source/scriptlib'

# what List.h needs of the engine's headers
STUBS = {
    'types.h': '#include <stdint.h>\ntypedef int32_t s32; typedef uint32_t u32;\n',
    'globals.h': '#include <assert.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n',
}

PROGRAM = r'''
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "List.h"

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
    assert((node ? (size_t)node->value : 0) == id);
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

int main(void)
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
    return 0;
}
'''


class ListNameTests(unittest.TestCase):
    def test_names(self):
        with tempfile.TemporaryDirectory() as work:
            probe = Path(work)/'probe'
            (Path(work)/'probe.c').write_text(PROGRAM, encoding='utf-8')
            for name, text in STUBS.items():
                (Path(work)/name).write_text(text, encoding='utf-8')
            built = subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu99', '-O1', '-w',
                                    '-I' + work, '-I%s' % LIST, str(Path(work)/'probe.c'), str(LIST/'List.c'), '-o', str(probe)],
                                   text=True, capture_output=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(probe)], text=True, capture_output=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
