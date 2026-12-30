#!/usr/bin/env python3
"""A coin in an arcade machine waits for the engine; elsewhere a press lasts one frame.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 Vanni Brutto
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
PORT = ROOT/'src/port/libretro/libretroport.c'

PROGRAM = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define OBOR_RUNTIME
#define OBOR_BTN_CREDIT 13
static unsigned char obor_pad[4][16];
static int obor_allow_credits = 1, obor_system_type;
STORAGE
FUNCTIONS

/* a frame of the host: every button is reported; the engine reads or not */
static int frame(int player, int down, int engine)
{
    obor_set_button(player, OBOR_BTN_CREDIT, down);
    return engine ? obor_credit_take(player) : 0;
}

static int drain(int player)
{
    int coins = 0, i;
    for (i = 0; i < 200; i++) coins += frame(player, 0, 1);
    return coins;
}

int main(void)
{
    unsigned char saved_pad[sizeof(obor_pad)], saved[sizeof(credit_presses)];
    int machine, i, coins;
    for (machine = -1; machine <= 1; machine++) {
        obor_system_type = machine;
        /* read at once: one credit however long the button is held */
        for (coins = 0, i = 0; i < 20; i++) coins += frame(1, i < 10, 1);
        assert(coins == 1);
        /* pressed and released while the engine does not read */
        for (i = 0; i < 20; i++) frame(1, i >= 5 && i < 9, 0);
        assert(drain(1) == (machine ? 1 : 0));
        /* two coins in the same gap, and still held at its end */
        for (i = 0; i < 20; i++) frame(1, (i >= 5 && i < 9) || i >= 12, 0);
        for (coins = 0, i = 0; i < 20; i++) coins += frame(1, i < 5, 1);
        assert(coins == (machine ? 2 : 0));
        assert(!drain(0) && !drain(2) && !drain(3));
    }
    obor_system_type = 1;
    /* what a savestate holds, restored: the waiting coins come back */
    frame(2, 1, 0); frame(2, 0, 0); frame(2, 1, 0);
    memcpy(saved_pad, obor_pad, sizeof(obor_pad));
    memcpy(saved, credit_presses, sizeof(credit_presses));
    assert(drain(2) == 2);
    memcpy(obor_pad, saved_pad, sizeof(obor_pad));
    memcpy(credit_presses, saved, sizeof(credit_presses));
    assert(!frame(2, 1, 0));            /* still held: not a new coin */
    assert(drain(2) == 2);
    /* option off: nothing waits, neither new presses nor earlier ones */
    frame(3, 1, 0); frame(3, 0, 0);
    obor_allow_credits = 0;
    for (i = 0; i < 20; i++) assert(!frame(3, i & 1, 1));
    frame(3, 0, 0);
    obor_allow_credits = 1;
    assert(!drain(3));
    /* bounded */
    for (i = 0; i < 1000; i++) frame(0, i & 1, 0);
    for (coins = 0, i = 0; i < 1000; i++) coins += frame(0, 0, 1);
    assert(coins == 99);
    return 0;
}
'''


def function(source, name):
    match = re.search(r'^(?:int|void) %s\([^)]*\)\n\{.*?^\}\n' % name, source, re.M | re.S)
    assert match, name
    return match.group(0)


class CreditPressTests(unittest.TestCase):
    def test_presses(self):
        source = PORT.read_text(encoding='utf-8')
        # Outside the runtime section, so a savestate holds the count.
        storage = re.search(r'^static unsigned char credit_presses\[4\];', source, re.M)
        self.assertIsNotNone(storage)
        program = PROGRAM.replace('STORAGE', storage.group(0)).replace(
            'FUNCTIONS', function(source, 'obor_credit_take') + function(source, 'obor_set_button'))
        with tempfile.TemporaryDirectory() as work:
            probe = Path(work)/'probe'
            (Path(work)/'probe.c').write_text(program, encoding='utf-8')
            built = subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu99', '-Wall', '-Werror',
                                    str(Path(work)/'probe.c'), '-o', str(probe)], text=True, capture_output=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            result = subprocess.run([str(probe)], text=True, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
