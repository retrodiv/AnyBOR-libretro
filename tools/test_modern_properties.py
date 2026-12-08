"""Check profile-owned property constants, numeric maps and script access.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import sys
import unittest

from contract_fixtures import contract_profiles, contract_revisions, load_contract_fixture
from test_early_jump_walkoff import continued_macro
from test_historical_common_think import ROOT, native_output
from test_historical_player import function, rename_identifiers
from test_modern_legacy_script_routing import combat_snapshot_support


FIXTURE = Path(__file__).with_name('fixtures') / 'modern-property-contracts.json'


def program(data, engine):
    constants = (engine / 'source/openborscript/constants.c').read_text()
    mapper = function(constants, 'mapstrings_transconst')
    selected = [line for line in mapper.splitlines() if re.fullmatch(
        r'\s*ICMPCONST(?:_SINCE)?\((?:ENTITY|MODEL)_PROPERTY_\w+(?:,\s*\d+)?\)\s*', line)]
    if len(selected) < 100:
        raise ValueError('Expected the complete entity/model constant registration chains')
    helpers = [function(constants, 'obor_profile_property_constant')]
    core = (engine / 'openbor.c').read_text()
    helpers.append(combat_snapshot_support(core, ('obor_is_combat_collection', 'obor_entity_set_combat_collection')))
    helpers.append(function((engine / 'source/utils.c').read_text(), 'searchList'))
    maps, entries = [], []
    for family in ('entity', 'model'):
        source = (engine / 'source/openborscript' / (family + '.c')).read_text()
        helpers.append(function(source, 'obor_profile_' + family + '_property_end'))
        if family == 'entity':
            helpers.extend(function(source, name) for name in (
                'mapstrings_entity_property', 'obor_entity_property_native_id', 'obor_legacy_entity_scalar'))
            entries.append(function(source, 'obor_report_legacy_entity_property_usage'))
        maps.append(function(source, family + '_get_property_map'))
        entries.extend(function(source, 'openbor_' + op + '_' + family + '_property')
                       for op in ('get', 'set'))
    addresses = []
    switches = []
    for index, row in enumerate(data['sources']):
        contract = data['contracts'][row['contract']]
        for family, object_name in [('entity', 'actor'), ('model', 'model')]:
            values = []
            for field in contract['field_refs'][family]:
                if not re.fullmatch(r'&acting_object->[A-Za-z0-9_.\[\]]+', field):
                    raise ValueError('Expected one source-owned property field reference')
                # The physical model retains the older unsigned structs too.
                if family == 'model' and field == '&acting_object->guardpoints':
                    field = '&acting_object->profile_guardpoints'
                values.append(field.replace('acting_object->', object_name + '.'))
            addresses.append('static const void *const ' + family + '_fields_' + str(index) +
                             '[] = {' + ','.join(values) + '};')
        switches.append('case ' + str(index) + ': return family ? model_fields_' + str(index) +
                        '[index] : entity_fields_' + str(index) + '[index];')
    variant = (engine / 'source/scriptlib/ScriptVariant.c').read_text()
    common = (engine / 'source/openborscript/common_property.c').read_text()
    parts = dict(HELPERS='\n'.join(helpers), MAPS='\n'.join(maps), ENTRIES='\n'.join(entries),
                 VARIANTS='\n'.join(function(variant, name) for name in
                                    ('ScriptVariant_Clear', 'ScriptVariant_ChangeType',
                                     'ScriptVariant_IntegerValue', 'ScriptVariant_DecimalValue')),
                 COMMON='\n'.join(function(common, name) for name in
                                  ('property_access_get_member', 'property_access_set_member')),
                 MACROS='\n'.join(continued_macro(constants, name) for name in
                                  ('ICMPCONST', 'ICMPCONST_SINCE')),
                 CONSTANT_CHAIN='\n'.join(selected), ADDRESSES='\n'.join(addresses),
                 ADDRESS_SWITCH='\n'.join(switches),
                 PROFILES=','.join(str(row['revision']) + 'u' for row in data['sources']),
                 DIRECT_INDICES=',\n'.join('{' + ','.join(str(value) for value in
                     data['contracts'][row['contract']]['value_indices']) + '}'
                     for row in data['sources']),
                 CONSTANT_QUERIES=','.join(json.dumps(name) for name in data['constant_queries']),
                 VALUE_QUERIES=','.join('{' + str(row['family']) + ',' + json.dumps(row['name']) + '}'
                                        for row in data['value_queries']))
    code = Path(__file__).with_name('modern_property_contract.c.in').read_text()
    for key, value in parts.items():
        code = code.replace('@' + key + '@', value)
    if re.search(r'@[A-Z_]+@', code):
        raise ValueError('Unresolved property contract input')
    return code


class ModernPropertyContracts(unittest.TestCase):
    def test_original_constants_numeric_maps_fields_and_script_boundaries(self):
        data = load_contract_fixture(FIXTURE)
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        expected = dict(status='PASS', profiles=[
            dict(revision=row['revision'], **{key: value for key, value in
                 data['contracts'][row['contract']].items()
                 if key not in ('field_refs', 'value_indices')})
            for row in data['sources']])
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        self.assertEqual(json.loads(native_output(program(data, engine), data, engine_source=engine)), expected)


class ColorsetPropertyContracts(unittest.TestCase):
    def test_colorset_values_and_status_match_own_source(self):
        fixtures = FIXTURE.parent
        data = load_contract_fixture(fixtures / 'profile-colorset-api.json')
        pin = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        expected = {(row['engine'], int(row.get('revision', row['build'])))
                    for row in contract_profiles(data, pin)
                    if row['engine'] in ('7533', '8023') and int(row.get('revision', row['build'])) >= 7470}
        expected.add(('7533', data['nonselectable_control']))
        rows = data['sources']
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({(row['engine'], row['revision']) for row in rows}, expected)
        self.assertTrue(set(data['boundary_controls']) <= {row['revision'] for row in rows})
        entries = ('openbor_get_colorset_property', 'openbor_set_colorset_property')
        helpers = ('ScriptVariant_ChangeType', 'ScriptVariant_Clear', 'ScriptVariant_IntegerValue')
        constants = []
        for name, value in data['enum_values'].items():
            self.assertRegex(name, r'^COLORSET_PROPERTY_[A-Z_]+$')
            self.assertIs(type(value), int)
            constants.append(f'assert({name} == {value});')
        template = (fixtures / 'colorset-api-contract.c.in').read_text()

        for engine in sorted({row['engine'] for row in rows}):
            with self.subTest(engine=engine):
                selected = [row for row in rows if row['engine'] == engine]
                directory = ROOT / 'src/engines' / engine
                script = (directory / 'source/openborscript/colorset.c').read_text(encoding='utf-8', errors='surrogateescape')
                variants = (directory / 'source/scriptlib/ScriptVariant.c').read_text(encoding='utf-8', errors='surrogateescape')
                labels = ('candidate_get_colorset', 'candidate_set_colorset')
                code = [function(variants, name) for name in helpers]
                code.extend(rename_identifiers(function(script, name), dict(zip(entries, labels))) for name in entries)
                groups = {}
                for index, key in enumerate(sorted({row['contract'] for row in selected})):
                    names = tuple(f'original_{index}_{name}' for name in (*helpers, *entries))
                    mapping = dict(zip((*helpers, *entries), names))
                    code.extend(rename_identifiers(data['contracts'][key][name], mapping) for name in (*helpers, *entries))
                    groups[key] = names[-2:]
                cases = ['{%du,%s,%s}' % (row['revision'], *groups[row['contract']]) for row in selected]
                native_code = template.replace('@FUNCTIONS@', '\n'.join(code)).replace('@PROFILES@', ',\n'.join(cases))
                native_code = native_code.replace('@CONSTANT_CHECKS@', '\n'.join(constants))
                native_code = native_code.replace('@COUNT@', str(len(cases) * 144))
                linker = () if sys.platform == 'darwin' else ('-no-pie',)
                self.assertEqual(native_output(native_code, {'engine': engine}, extra_cflags=linker), '')


if __name__ == '__main__':
    unittest.main()
