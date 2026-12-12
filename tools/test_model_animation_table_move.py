"""Check that a grown model animation table repoints every holder.

The complete prepared reserve helper runs with a subclass that shares its
parent's table, by-value entity copies, an unrelated table and an absent one,
under AddressSanitizer. A control without the repointing reads the released
table through an entity copy.
SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import unittest

from test_historical_player import function
from test_model_constructor_ownership import run_native

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', HERE.parent))
HOLDER_NAMES = ('models_cached', 'ent_list_size', 'ent_list')


def holder_declarations(source, helper):
    """Return the native global definitions of the holders the helper visits."""
    declarations = []
    for name in HOLDER_NAMES:
        if not re.search(r'\b' + name + r'\b', helper):
            continue
        found = re.findall(r'(?m)^[ \t]*(?:unsigned\s+int|uint64_t|int|entity\s*\*+)[ \t]*'
                           + name + r'\b[^;\n]*;', source)
        if len(found) != 1:
            raise ValueError('One native holder definition required: ' + name)
        declarations.append(found[0].strip())
    return '\n'.join(declarations)


def program(engine, *, repoint=True):
    source = (engine / 'openbor.c').read_text(encoding='latin1')
    reserve = function(source, 'model_animation_reserve')
    if not repoint:
        if reserve.count('animation == previous)') != 2:
            raise ValueError('Two native holder comparisons required')
        reserve = reserve.replace('animation == previous)', 'animation == previous && 0)')
    holders = holder_declarations(source, reserve)
    fixed = re.search(r'\bent_list\s*\[\s*MAX_ENTS\s*\]', holders) is not None
    values = dict(CONFIG='#include "config.h"' if (engine / 'config.h').is_file() else '',
                  HOLDERS=holders, RESERVE=reserve, FIXED_ENTITY_LIST='1' if fixed else '0')
    text = (HERE / 'model_animation_table_move.c.in').read_text()
    for key, value in values.items():
        text = text.replace('@' + key + '@', value)
    return text


class ModelAnimationTableMoveTests(unittest.TestCase):
    def test_every_holder_follows_a_grown_table_in_each_engine(self):
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        for row in pin['engines']:
            engine = ROOT / 'src/engines' / row['build']
            with self.subTest(engine=row['build']):
                result = run_native(engine, program(engine))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                value = json.loads(result.stdout)
                self.assertEqual(value['status'], 'PASS')
                self.assertGreater(value['checks'], 200)

    def test_omitting_the_repointing_reads_the_released_table(self):
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        engine = ROOT / 'src/engines' / pin['engines'][-1]['build']
        result = run_native(engine, program(engine, repoint=False))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('heap-use-after-free', result.stderr)


if __name__ == '__main__':
    unittest.main()
