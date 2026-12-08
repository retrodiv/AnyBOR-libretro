"""Compare ordinary 6391 high-score insertion and display with original profiles.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""

import json
import os
from pathlib import Path
import re
import unittest

from contract_fixtures import contract_profiles, load_contract_fixture
from test_historical_behavior import native
from test_historical_player import function, rename_identifiers


ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
FIXTURES = Path(__file__).parent / 'fixtures'


class OrdinaryHallOfFameTests(unittest.TestCase):
    def test_ranking_and_display_match_original_profiles(self):
        fixture = load_contract_fixture(FIXTURES / 'profile-6391-ordinary-hall-of-fame.json')
        pin = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        excluded = {*fixture['unbound_profiles'], fixture['separate_score_contract']}
        expected = {int(row['build']) for row in contract_profiles(fixture, pin)
                    if row['engine'] == '6391' and row['build'] not in excluded}
        rows = fixture['sources']
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({row['revision'] for row in rows if row['engine'] == '6391'}, expected)

        engine = ROOT / 'src/engines/6391'
        core = (engine / 'openbor.c').read_text(encoding='utf-8', errors='surrogateescape')
        header = (engine / 'openbor.h').read_text(encoding='utf-8', errors='surrogateescape')
        profile_ids = (engine / 'source/openborscript/profile_ids.h').read_text()
        abi = (ROOT / 'src/glue/anybor_abi.h').read_text()
        limit_headers = '\n'.join((header, (engine / 'source/globals.h').read_text(),
                                   (engine / 'source/savedata.h').read_text()))
        limits = {name: int(re.search(r'^#define\s+' + name + r'\s+(\d+)', limit_headers, re.M)[1])
                  for name in ('MAX_NAME_LEN', 'MAX_BUFFER_LEN', 'MAX_PLAYERS', 'GAME_SPEED')}
        flags = {name: int(re.search(r'^\s*' + name + r'\s*=\s*(0x[0-9a-fA-F]+)', header, re.M)[1], 16)
                 for name in ('FLAG_ESC', 'FLAG_START')}
        definitions = ['#define %s %d' % pair for pair in (limits | flags).items()]
        definitions.append(re.search(r'^#define\s+OBOR_PROFILE_LNS_6330[^\n]*', abi, re.M)[0])

        macros = ('_strmidx', '_colx')
        code = [
            function(header, 'obor_profile_name_width'),
            function(profile_ids, 'obor_profile_uses_legacy_path_sizes'),
            *(function(core, name) for name in ('obor_profile_early_save_layout', 'obor_profile_score_name',
                                               'obor_copy_display_name', 'startup_asset_path')),
            *(re.search(r'^#define\s+' + name + r'\([^\n]*', header, re.M)[0] for name in macros),
            rename_identifiers(function(core, 'hallfame'), {'hallfame': 'candidate_hallfame'}),
        ]
        originals = {}
        for index, key in enumerate(sorted({row['contract'] for row in rows})):
            contract = fixture['contracts'][key]
            self.assertEqual({name: contract['limits'][name] for name in limits if name != 'MAX_BUFFER_LEN'},
                             {name: value for name, value in limits.items() if name != 'MAX_BUFFER_LEN'})
            self.assertEqual(contract['flags'], flags)
            self.assertIn(contract['name_field_bytes'], (limits['MAX_NAME_LEN'], limits['MAX_NAME_LEN'] + 1))
            self.assertIn(contract['path_capacity'], (128, limits['MAX_BUFFER_LEN']))
            name = 'original_hallfame_%d' % index
            score = 'original_early_score' if contract['name_field_bytes'] > limits['MAX_NAME_LEN'] else 'original_modern_score'
            originals[key] = (name, contract)
            code.extend('#undef ' + macro for macro in macros)
            code.extend(contract['macros'][macro] for macro in macros)
            original = rename_identifiers(contract['function'], {'hallfame': name, 'savescore': score,
                                                                  'time': '_time'})
            if 'strncat(tmpBuff, "hiscore", 7)' in original:
                # The original appends seven bytes. The harness limits the folder to the original capacity.
                original = ('#if defined(__GNUC__) && !defined(__clang__)\n'
                            '#pragma GCC diagnostic push\n'
                            '#pragma GCC diagnostic warning "-Wstringop-overflow"\n'
                            '#endif\n' + original +
                            '#if defined(__GNUC__) && !defined(__clang__)\n'
                            '#pragma GCC diagnostic pop\n'
                            '#endif\n')
            code.append(original)
        entries = []
        for row in rows:
            name, contract = originals[row['contract']]
            entries.append('{%du,%du,%du,%s}' % (row['revision'], contract['name_field_bytes'],
                                                 contract['path_capacity'], name))
        template = (FIXTURES / 'ordinary-hall-of-fame.c.in').read_text()
        native(template.replace('@DEFINITIONS@', '\n'.join(definitions)).replace('@FUNCTIONS@', '\n'.join(code))
               .replace('@PROFILES@', ',\n'.join(entries)).replace('@COUNT@', str(len(entries) * 144)))


if __name__ == '__main__':
    unittest.main()
