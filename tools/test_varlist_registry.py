#!/usr/bin/env python3
"""Check the script collection registry (anybor_varlist_ownership.inc).

The registry is compiled as it is, with a small Varlist record and stubbed
engine services, and driven against a reference model: every registered
collection is found, an unknown address is not, a released one is not found
again, and the rest stay reachable whatever order the searches moved the
chains into. A found collection is moved to the front of its chain.
Contributed by zanac in AnyBOR-libretro pull request 28.

SPDX-License-Identifier: BSD-3-Clause
"""
import os
from pathlib import Path
import unittest

from test_fab_8028 import compile_and_run

SOURCE = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
REGISTRY = SOURCE / 'src/port/libretro/anybor_varlist_ownership.inc'

HARNESS = r'''
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct Varlist
{
    int magic;
    void *list;
    void *vars;
    struct Varlist *obor_owner_next;
    size_t obor_owners;
    int obor_dispose_pending;
} Varlist;
typedef struct entity { Varlist *obor_varlist_owned; void *varlist; } entity;
enum { varlist_magic = 0x74736c76 };
static int exits, cleared;
static void borExit(int code) { (void)code; exits++; }
static void Varlist_Clear(Varlist *table) { table->magic = 0; cleared++; }

#include "anybor_varlist_ownership.inc"

enum { COUNT = 30000 };
static Varlist *tables[COUNT];
static unsigned char live[COUNT];
static uint32_t seed = 12345;
static uint32_t next_random(void) { seed = seed * 1664525u + 1013904223u; return seed >> 8; }

static size_t chain_position(const Varlist *table)
{
    uintptr_t address = (uintptr_t)table;
    uint64_t mixed = (uint64_t)(address >> 4) * UINT64_C(0x9E3779B97F4A7C15);
    const Varlist *node = obor_varlist_buckets[(size_t)(mixed >> (64 - OBOR_VARLIST_BUCKET_BITS))];
    size_t position = 0;
    while(node && node != table) { node = node->obor_owner_next; position++; }
    return node ? position : (size_t)-1;
}

static int check_all(void)
{
    int i, bad = 0;
    for(i = 0; i < COUNT; i++)
    {
        Varlist *found = obor_varlist_find(tables[i]);
        if(live[i] ? found != tables[i] : found != NULL) bad++;
    }
    return bad;
}

int main(void)
{
    int i, bad = 0, moved = 0, deep = 0, round;
    Varlist outsider = {0};
    obor_varlist_reset();
    for(i = 0; i < COUNT; i++)
    {
        tables[i] = calloc(1, sizeof(Varlist));
        tables[i]->magic = varlist_magic;
        obor_varlist_register(tables[i]);
        live[i] = 1;
    }
    bad += check_all();
    /* a found collection is at the front of its chain afterwards */
    for(i = 0; i < COUNT; i += 7)
    {
        if(chain_position(tables[i]) > 0) deep++;
        if(obor_varlist_find(tables[i]) != tables[i]) bad++;
        if(chain_position(tables[i]) == 0) moved++;
        else bad++;
    }
    bad += check_all();
    if(obor_varlist_find(&outsider) || obor_varlist_find(NULL)) bad++;
    /* releases from anywhere in the chains, searches in between */
    for(round = 0; round < 3; round++)
    {
        for(i = 0; i < COUNT / 4; i++)
        {
            int k = (int)(next_random() % COUNT);
            if(next_random() % 3 == 0) (void)obor_varlist_find(tables[next_random() % COUNT]);
            if(!live[k]) continue;
            if(next_random() % 5 == 0)
            {
                /* a second owner keeps it until the last release */
                obor_varlist_retain(tables[k]);
                obor_varlist_release(tables[k], 1);
                if(obor_varlist_find(tables[k]) != tables[k]) bad++;
            }
            obor_varlist_release(tables[k], 1);
            live[k] = 0;
        }
        {
            int j;
            for(j = 0; j < COUNT; j++)
                if(live[j] && obor_varlist_find(tables[j]) != tables[j]) bad++;
        }
    }
    {
        int alive = 0, registered = 0;
        size_t b;
        for(i = 0; i < COUNT; i++) alive += live[i];
        for(b = 0; b < OBOR_VARLIST_BUCKETS; b++)
        {
            const Varlist *node = obor_varlist_buckets[b];
            while(node) { registered++; node = node->obor_owner_next; }
        }
        if(alive != registered || cleared != COUNT - alive || exits) bad++;
        for(i = 0; i < COUNT; i++) if(live[i]) obor_varlist_release(tables[i], 1);
        for(b = 0; b < OBOR_VARLIST_BUCKETS; b++) if(obor_varlist_buckets[b]) bad++;
    }
    printf("{\"status\":\"%s\",\"moved\":%d,\"deep\":%d}\n", bad ? "FAIL" : "PASS", moved > 0, deep > 0);
    return bad != 0;
}
'''


class VarlistRegistryTests(unittest.TestCase):
    def test_every_collection_stays_reachable_and_found_ones_move_to_the_front(self):
        result = compile_and_run(self, HARNESS, 'varlist_registry',
                                 extra=['-I' + str(REGISTRY.parent)])
        self.assertEqual(result, {'status': 'PASS', 'moved': 1, 'deep': 1})

    def test_the_search_moves_the_found_collection_to_the_front(self):
        text = REGISTRY.read_text(encoding='utf-8')
        self.assertIn('found->obor_owner_next = *head;', text)
        self.assertIn('*head = found;', text)


if __name__ == '__main__':
    unittest.main()
