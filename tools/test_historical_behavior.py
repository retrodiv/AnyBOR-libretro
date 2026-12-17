"""Check historical combat and runtime contracts using the actual C bodies.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
from core_service_stubs import stub_core_services
from contract_fixtures import load_contract_fixture, contract_profiles, contract_revisions
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from test_historical_player import function, model_attack_helpers

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines/3842'))


def attack_domain_revisions():
    fixture = load_contract_fixture(Path(__file__).parent /
        'fixtures/profile-attack-domain-contracts.json')
    rows = fixture['sources']
    revisions = [row['revision'] for row in rows]
    if len(revisions) != len(set(revisions)) or not (
            contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= set(revisions)):
        raise ValueError('Own attack-domain profiles and boundary controls required')
    for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
        if profile['engine'] == '3842' and int(profile.get('revision', profile['build'])) not in revisions:
            raise ValueError('Registered profile missing its own attack-domain source')
    for row in rows:
        revision = row['revision']
        if (row['base_slots'] != (16 if revision < 3830 else 20) or
                row['special_slots'] != (6 if revision < 3831 else 10) or
                row['zero_tail'] != (revision < 3831) or
                row['environment_types'] != (revision >= 3830) or
                not re.fullmatch(r'[0-9a-f]{40}', row['commit']) or
                not all(re.fullmatch(r'[0-9a-f]{64}', digest) for digest in row['source_sha256'].values())):
            raise ValueError('Invalid own-source attack-domain contract')
    return revisions


def native(program, include_dirs=(), extra_flags=()):
    with tempfile.TemporaryDirectory(prefix='anybor-historical-behavior-') as temp:
        work = Path(temp)
        source = work / 'probe.c'
        source.write_text(stub_core_services(program))
        includes = [item for directory in include_dirs for item in ('-I', str(directory))]
        subprocess.run(shlex.split(os.environ.get('HOST_CC', 'cc')) + includes + [
            '-std=c11', '-Wall', '-Wextra', '-Werror', '-Wno-error=deprecated-declarations', '-Wno-bitfield-constant-conversion', '-g', *extra_flags,
            '-fsanitize=address,undefined', str(source), '-o', str(work / 'probe')],
            check=True, timeout=60)
        subprocess.run([str(work / 'probe')], check=True, timeout=20, cwd=work,
                       stdout=subprocess.DEVNULL)


def system_variant_methods(source):
    names = ('obor_profile_systemvariant_order', 'obor_systemvariant_legacy_native', 'obor_systemvariant_available',
             'obor_systemvariant_native', 'obor_changesystemvariant_native',
             'mapstrings_systemvariant', 'mapstrings_changesystemvariant',
             'openbor_systemvariant', 'openbor_changesystemvariant')
    optional = {'obor_profile_systemvariant_order', 'obor_systemvariant_legacy_native', 'obor_changesystemvariant_native',
                'mapstrings_changesystemvariant'}
    return '\n'.join(function(source, name) for name in names
                     if name not in optional or re.search(r'\b' + name + r'\s*\([^;{}]*\)\s*\{', source))


class HistoricalBehaviorTests(unittest.TestCase):
    def test_6391_windows_memory_reports(self):
        from test_historical_common_think import native_output

        fixture = Path(__file__).with_name('fixtures') / 'profile-6391-windows-memory-reports.json'
        data = load_contract_fixture(fixture)
        rows = data['sources']
        self.assertEqual([row['revision'] for row in rows],
                         sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines/6391'))
        source = (engine / 'source/ramlib/ram.c').read_text()
        methods = '\n'.join(function(source, name)
                            for name in ('obor_profile_uses_legacy_windows_memory_report',
                                         'getFreeRam', 'setSystemRam', 'getSystemRam'))
        template = Path(__file__).with_name('windows_memory_report_contract.c.in').read_text()
        cases = ',\n        '.join(f'{{{row["revision"]}u, {int(row["legacy_api"])}}}' for row in rows)
        native_output(template.replace('@METHODS@', methods).replace('@CASES@', cases), data,
                      engine_source=engine, extra_cflags=('-fgnu89-inline',))

    def test_classic_entity_declarations_keep_mapper_without_animation_bodies(self):
        from historical_classic_entities import entity_declarations
        source = ('enum _axis_enum { axis };\n'
                  'typedef enum obor_forward_animationprop_enum { animation };\n'
                  'static void unrelated_animation_body(void) {}\n'
                  'enum obor_forward_entityproperty_enum { property };\n'
                  'int mapstrings_entityproperty(void) { return property; }\n'
                  'HRESULT openbor_getanimationproperty(void) {}\n')
        selected = entity_declarations(source)
        self.assertIn('enum _axis_enum', selected)
        self.assertIn('int mapstrings_entityproperty', selected)
        self.assertNotIn('unrelated_animation_body', selected)
        self.assertNotIn('HRESULT openbor_getanimationproperty', selected)

    def test_classic_entity_declarations_refuse_missing_scope_markers(self):
        from historical_classic_entities import entity_declarations
        markers = ('enum _axis_enum', 'typedef enum obor_forward_animationprop_enum',
                   'enum obor_forward_entityproperty_enum',
                   'HRESULT openbor_getanimationproperty(')
        source = '\n'.join(markers)
        for marker in markers:
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                entity_declarations(source.replace(marker, 'missing marker'))

    def test_classic_rush_script_arithmetic_persistence_and_hud(self):
        from historical_classic_rush import rush_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-rush.json')
        contacts = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-attack-cancellation.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        count = len(data['inputs'])*6 + len(data['counter_cases'])*2*(1+len(data['hud_cases'])+3+2)
        actual = [json.loads(line) for line in native_output(rush_program(ROOT, data, contacts), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=count, status='PASS')
                                  for row in data['sources']])

    def test_classic_otg_loading_script_values_and_native_attack_filter(self):
        from historical_classic_otg import otg_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-otg.json')
        contacts = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-attack-cancellation.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        count = 1 + sum(2 * (1 + 2 * (row['value'] == int(row['value']))) for row in data['inputs'])
        actual = [json.loads(line) for line in native_output(otg_program(ROOT, data, contacts), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=count, status='PASS')
                                  for row in data['sources']])

    def test_classic_follow_condition_parser_signedness_and_dispatch(self):
        from historical_classic_follow_condition import follow_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-follow-condition.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(follow_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=len(data['cases'])+1, status='PASS')
                                  for row in data['sources']])

    def test_classic_block_resource_dispatch_and_fractional_storage(self):
        from historical_classic_block_resources import block_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-block-resources.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        count = sum(2 + (row['blocktype'] == int(row['blocktype'])) for row in data['cases'])
        actual = [json.loads(line) for line in native_output(block_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=count, status='PASS')
                                  for row in data['sources']])

    def test_classic_direction_storage_arithmetic_and_retained_routes(self):
        from historical_classic_direction import direction_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-direction.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        self.assertTrue(all(row['whole_routes'] for row in data['sources']
                            if row['revision'] in {int(p.get('revision', p['build'])) for p in registered
                                                   if p['engine'] == data['engine']}))
        actual = [json.loads(line) for line in native_output(direction_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=2*len(data['property_inputs'])+1+
            len(data['bounded_directions'])*(7+row['whole_routes']*(9+len(data['force_modes']))),
            status='PASS') for row in data['sources']])

    def test_classic_periodic_damage_raw_modes_and_services(self):
        from historical_classic_dot_modes import dot_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-dot-modes.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(dot_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=len(data['cases']), status='PASS') for row in data['sources']])

    def test_classic_attack_cancellation_scan_context_and_final_summary(self):
        from historical_classic_attack_cancellation import cancellation_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-attack-cancellation.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(cancellation_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=len(data['cases']), status='PASS') for row in data['sources']])

    def test_classic_attack_response_slots_and_callback_numbers(self):
        from historical_classic_attack_types import response_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-attack-types.json')
        actual = [json.loads(line) for line in native_output(response_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=2*len(data['response_families'])*len(data['symbols'])+1, status='PASS') for row in data['sources']])

    def test_classic_attack_type_values_and_model_defense_offense_aliases(self):
        from historical_classic_attack_types import model_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-attack-types.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(model_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=len(data['symbols']) + 2*len(data['commands']), status='PASS') for row in data['sources']])

    def test_classic_rng_script_registration_and_supplied_conversion_failure(self):
        from historical_classic_rng import rng_script_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-rng-contracts.json')
        actual = [json.loads(line) for line in native_output(rng_script_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=1+row['registered']*
            len(data['script_inputs'])*len(data['script_results'])*3, status='PASS') for row in data['sources']])

    def test_classic_rng_native_lifetime_abi_and_owned_state(self):
        from historical_classic_rng import rng_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-rng-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        registered = contract_profiles(data, profiles,
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        selectable = {int(row.get('revision', row['build'])) for row in profiles
                      if row['engine'] == data['engine']}
        native_sources = []
        for row in data['sources']:
            if 'source_only_rng' in row:
                # This original transition has no corresponding selectable engine profile.
                self.assertEqual(row['source_only_rng'], 'clock_lcg32')
                self.assertFalse(row['clock_libc_generator'])
                self.assertNotIn(row['revision'], selectable)
            else:
                native_sources.append(row)
        runtime = {**data, 'sources': native_sources}
        actual = [json.loads(line) for line in native_output(rng_program(ROOT, runtime), runtime).splitlines()]
        expected = [dict(revision=row['revision'], cases=2+len(data['lcg_vectors'])//2 +
            len(data['outer_clocks']) + 4*row['clock_libc_generator'], status='PASS') for row in native_sources]
        self.assertEqual(actual, expected)

    def test_owned_additive_rng_matches_source_literals_and_replays(self):
        from historical_classic_rng import additive_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-rng-contracts.json')
        self.assertEqual(native_output(additive_program(data), data).strip(),
            'owned_additive literal_vectors=PASS snapshot_replay=PASS')

    def test_android_rng_provider_header_selects_owned_additive_state(self):
        from historical_classic_rng import additive_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-rng-contracts.json')
        self.assertEqual(native_output(additive_program(data, provider_header=True), data).strip(),
            'owned_additive literal_vectors=PASS snapshot_replay=PASS')

    def test_classic_slowmotion_unsigned_history_and_native_script_fields(self):
        from historical_classic_slowmotion import slowmotion_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-slowmotion-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(slowmotion_program(ROOT, data), data).splitlines()]
        expected = [dict(revision=row['revision'], cases=2*len(data['script_inputs']) +
            sum(case['oracles']['legacy' if row['unsigned_storage'] else 'modern'] is not None
                for case in data['cases']), status='PASS') for row in data['sources']]
        self.assertEqual(actual, expected)

    def test_classic_dograb_availability_returns_and_context(self):
        from historical_classic_scripts import dograb_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-dograb-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(dograb_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=1 + 4*len(data['cases'])*row['registered'], status='PASS') for row in data['sources']])

    def test_classic_vault_callers_model_name_and_action_namespaces(self):
        from historical_classic_vault import vault_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-vault-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(vault_program(ROOT, data), data).splitlines()]
        expected = []
        for row in data['sources']:
            count = (8*len(row['action_names']) + 5 + (not row['functions_enabled']) +
                1 + len(data['animation_heights']) + len(data['directions'])*len(data['finish_from_vault']) + 2 +
                len(data['ai_cases']) + len(data['player_cases']) + 2 + (row['native_vault'] >= 162))
            expected.append(dict(revision=row['revision'], cases=count, status='PASS'))
        self.assertEqual(actual, expected)

    def test_classic_animation_ids_in_script_arguments_results_and_locals(self):
        from historical_classic_animation_script_ids import script_id_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-animation-indices.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(script_id_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=58*(row['public_count']+data['script_id_controls']['extra_dynamic_ids'])+8,
            status='PASS') for row in data['sources']])

    def test_classic_animation_index_constants_and_dynamic_vectors(self):
        from historical_classic_animation_indices import animation_index_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-animation-indices.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(animation_index_program(ROOT, data), data).splitlines()]
        expected = []
        for row in data['sources']:
            count = 1 + 5 * len(data['names'])
            for config in data['configurations']:
                count += 1
                for family in data['families']:
                    growth = config.get(family['command'], 0)
                    count += len(row['arrays'][family['pointer']]) + growth + 4 * (growth > 0)
            expected.append(dict(revision=row['revision'], cases=count, status='PASS'))
        self.assertEqual(actual, expected)

    def test_classic_frame_base_presence_and_consumers(self):
        from historical_classic_frame_base import frame_base_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-frame-base-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        for case in data['cases']:
            self.assertEqual(len(case['commands']), len(case['oracles']['legacy']))
            self.assertEqual(len(case['commands']), len(case['oracles']['modern']))
        for case in data['movement_cases']:
            self.assertEqual(len(case['frames']), len(case['modern_active']))
        actual = [json.loads(line) for line in native_output(frame_base_program(ROOT, data), data).splitlines()]
        count = 2 * sum(11 * len(case['commands']) + 1 for case in data['cases'])
        count += 2 * sum(16 * len(case['frames']) + 2 for case in data['movement_cases'])
        self.assertEqual(actual, [dict(revision=r, cases=count, status='PASS') for r in revisions])

    def test_classic_animation_registry_and_diagnostic_names(self):
        from historical_classic_scripts import animation_registry_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-animation-registry-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(animation_registry_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, status='PASS') for r in revisions])

    def test_classic_defense_defaults_and_counter_damage(self):
        from historical_classic_combat import defense_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-defense-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(defense_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=115, status='PASS') for r in revisions])

    def test_classic_import_failures_and_post_reset_calls(self):
        from historical_classic_scripts import program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-script-control-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        control = program(ROOT, data)
        if 'obor_content_import_begin(' in control:
            # Recording services keep the original contract output intact and
            # require every guarded import attempt to release its active scope.
            control = r'''#include <assert.h>
static unsigned active_import, import_attempts;
void obor_content_import_begin(const char *path) {
 assert(path && *path && !active_import);active_import=1;++import_attempts;
}
void obor_content_import_end(void) {assert(active_import==1);active_import=0;}
#define main original_import_contract_main
''' + control + r'''
#undef main
int main(void) {
 int result=original_import_contract_main();assert(!active_import && import_attempts);return result;
}
'''
        actual = [json.loads(line) for line in native_output(control, data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=9, status='PASS') for r in revisions])

    def test_classic_default_shutdown_message_contracts(self):
        from historical_classic_loading import shutdown_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-shutdown-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(shutdown_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=5, status='PASS') for r in revisions])

    def test_classic_3185_embedded_version_label(self):
        from test_historical_common_think import native_output
        engine = ROOT / 'src/engines/3400'
        body = function((engine / 'openbor.c').read_text(), 'openborMain')
        banner = next(line.strip() for line in body.splitlines()
                      if line.strip().startswith('printf("OpenBoR %s, Compile Date:'))
        menu = next(line.strip() for line in body.splitlines()
                    if line.strip().startswith('font_printf(5,3, 2, 0, "OpenBoR %s"'))
        program = r'''
#include <stdint.h>
#include <stdio.h>
#include "openbor.h"
#undef printf

uint32_t obor_profile_build;

static void record(const char *format, const char *label)
{
    (void)format;
    puts(label);
}

static void emit_banner(void)
{
#define printf record
    @BANNER@
#undef printf
}

static void record_menu(int x, int y, int z, int font, const char *format, const char *label)
{
    record(format, label);
}

static void emit_menu(void)
{
#define font_printf record_menu
    @MENU@
#undef font_printf
}

int main(void)
{
    const uint32_t revisions[] = {3184, 3185, 3186, 3400};
    for(unsigned i = 0; i < sizeof(revisions) / sizeof(*revisions); ++i)
    {
        obor_profile_build = revisions[i];
        emit_banner();
        emit_menu();
        record(DEFAULT_SHUTDOWN_MESSAGE);
    }
    return 0;
}
'''.replace('@BANNER@', banner).replace('@MENU@', menu)
        actual = native_output(program, {'engine': '3400'}).splitlines()
        self.assertEqual(actual, ['v3.0 Build 3400'] * 3 + ['v3.0 Build 3173'] * 3
                         + ['v3.0 Build 3400'] * 6)

    def test_classic_text_property_tables_cached_ids_and_valid_fields(self):
        from historical_classic_text import text_property_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-text-property-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(text_property_program(ROOT, data), data).splitlines()]
        missing = {'a', 'time', 'x', 'unknown_text'}
        self.assertEqual(actual, [dict(revision=row['revision'], cases=12*(len(row['properties'])+len(row['fields']))+
            4*len(missing-set(row['properties']))+8, status='PASS') for row in data['sources']])

    def test_classic_system_variable_aliases_indices_and_last_hit_fields(self):
        from historical_classic_system import system_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-system-variant-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(system_program(ROOT, data), data).splitlines()]
        missing = {'lasthity', 'in_enginecreditsscreen', 'synthetic_unknown_system'}
        self.assertEqual(actual, [dict(revision=row['revision'], cases=16*len(row['properties'])+
            4*len(missing-set(row['properties']))+48*len(row['queries'])+8+
            4*int('in_enginecreditsscreen' in row['properties']), status='PASS')
            for row in data['sources']])

    def test_classic_animation_height_loading_and_original_getter_component(self):
        from historical_classic_entities import animation_height_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-animation-height-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(animation_height_program(ROOT, data), data).splitlines()]
        cases = len(data['heights'])*len(data['widths'])*16+2
        self.assertEqual(actual, [dict(revision=row['revision'], cases=cases, status='PASS')
                                 for row in data['sources']])

    def test_classic_animation_query_uses_current_and_callback_actor(self):
        from test_historical_common_think import native_output
        engine = ROOT / 'src/engines/4086'
        source = (engine / 'openborscript.c').read_text()
        core = (engine / 'openbor.c').read_text()
        registry = function(source, 'Script_LoadSystemFunctions')
        registration = re.search(
            r'if\(([^\n]+)\)\s*\{\s*List_InsertAfter\(&theFunctionList,\s*'
            r'\(void \*\)openbor_getanimationproperty, "getanimationproperty"\);',
            registry)
        self.assertIsNotNone(registration)
        actor_scope = re.search(
            r'struct obor_animation_actor_scope\s*\{[^}]+\};\s*'
            r'static struct obor_animation_actor_scope \*obor_animation_actors;',
            core)
        properties = re.search(
            r'^typedef enum animationprop_enum\s*\{[\s\S]+?^\}\s*e_animation_properties;',
            source, re.MULTILINE)
        energy = re.search(r'enum gep_energycost_enum\s*\{[^}]+\};', source)
        self.assertTrue(actor_scope and properties and energy)
        original = {4077, 4079, 4080, 4082, 4085, 4086, 4088, 4097, 4107, 4111, 4129, 4153, 4161}
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        # The forward source family has its own model-animation contract.
        # This contract retains the original current-animation component.
        revisions = [int(p.get('revision', p['build'])) for p in pin['profiles']
                     if p['engine'] == '4086' and int(p.get('revision', p['build'])) <= 4161]
        self.assertTrue(original <= set(revisions))
        parts = dict(ACTOR_SCOPE=actor_scope[0], PROPERTIES=properties[0], ENERGY=energy[0],
                     CURRENT='\n'.join(function(core,name) for name in
                        ('obor_script_animation_owner','obor_script_current_animation')),
                     CALLBACK=function(core, 'execute_onmodelcopy_script'),
                     GETTER=function(source, 'openbor_getanimationproperty'),
                     REGISTRATION=registration[1],
                     PROFILES=','.join('{%du,%d}' % (r, r in original) for r in revisions))
        code = Path(__file__).with_name('animation_query_contract.c.in').read_text()
        for key, value in parts.items():
            code = code.replace('@' + key + '@', value)
        actual = json.loads(native_output(code, {'engine': '4086'}))
        self.assertEqual(actual, dict(available=len(original), callbacks=len(original),
                                      absent=len(revisions)-len(original)))

    def test_classic_terrain_numeric_fields_tuple_writes_and_refusal_routes(self):
        from historical_classic_terrain import terrain_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-terrain-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(terrain_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=543+row['old_hole']+row['old_wall'], status='PASS') for row in data['sources']])

    def test_classic_removed_constant_names_values_and_cached_calls(self):
        from historical_classic_entities import removed_constants_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-removed-constants-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(removed_constants_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=85, status='PASS')
                                 for row in data['sources']])

    def test_classic_preprocessor_empty_arguments_whitespace_and_directive_position(self):
        from historical_classic_preprocessor import check_contract
        check_contract(self, 'profile-classic-preprocessor.json')

    def test_classic_macro_parameter_scope_nested_arguments_and_concatenation(self):
        from historical_classic_preprocessor import check_contract
        check_contract(self, 'profile-classic-macro-scope.json')

    def test_6391_original_preprocessor_token_lengths(self):
        from historical_classic_preprocessor import check_contract
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines/6391'))
        check_contract(self, 'profile-6391-script-text-widths.json', engine_source=engine,
                       early_key='legacy_widths')

    def test_6391_original_script_text_value_lengths(self):
        self.check_6391_script_text_and_music('profile-6391-startup-settings-music.json')

    def test_6391_original_level_music_path_boundaries(self):
        self.check_6391_script_text_and_music('profile-6391-level-music-path-boundary.json')

    def check_6391_script_text_and_music(self, music_fixture):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-script-text-widths.json')
        rows = data['sources']
        self.assertEqual({row['revision'] for row in rows}, contract_revisions(data, data['expected_revisions']))
        music_data = load_contract_fixture(Path(__file__).with_name('fixtures') / music_fixture)
        music_rows = music_data['sources']
        self.assertEqual([row['revision'] for row in music_rows],
                         sorted(contract_revisions(music_data, music_data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        script = (engine / 'openborscript.c').read_text()
        variants = (engine / 'source/scriptlib/ScriptVariant.c').read_text()
        definitions = '\n'.join(function(script, name) for name in (
            'obor_textobj_truncated', 'obor_textobj_store', 'obor_textobj_format', 'openbor_fademusic'))
        game = (engine / 'openbor.c').read_text()
        music = re.search(r'(?ms)^            else if\(level->spawnpoints\[current_spawn\]\.music\[0\]\)\n'
                          r'            (\{.*?^            \})', game)[1]
        definitions += '\nstatic void set_spawn_music(s_level *level, int current_spawn)\n' + music
        conversions = '\n'.join(function(variants, name) for name in (
            'ScriptVariant_IntegerValue', 'ScriptVariant_DecimalValue',
            'ScriptVariant_ToString', 'ScriptVariant_LengthAsString'))
        lexer = (engine / 'source/scriptlib/Lexer.c').read_text()
        conversions += '\n' + function(lexer, 'Token_InitFromPreprocessor')
        utilities = (engine / 'source/utils.c').read_text()
        conversions += '\n' + function(utilities, 'safe_strncpy')
        checks = '\n    '.join('check_text(%du, %d, %d);' % (
            row['revision'], row['token_capacity'], row['value_capacity'])
            for row in rows)
        music_checks = '\n    '.join('check_music(%du, %d, %d, %d, %d);' % (
            row['revision'], row['fade_copy_bytes'], row['stage_copy_bytes'], row['music_cache_width'],
            row.get('stage_parse_bytes', 0))
            for row in music_rows)
        template = Path(__file__).with_name('script_text_width_contract.c.in').read_text()
        music_method = function(game, 'music')
        cache = re.search(r'(?m)^    if\(obor_profile_uses_legacy_path_sizes\(\)\) safe_strncpy\(currentmusic,.*\n'
                          r'    else strncpy\(currentmusic,.*$', music_method)[0]
        command = re.search(r'(?ms)^        case CMD_LEVEL_MUSIC:\n.*?(?=^        case CMD_LEVEL_ALLOWSELECT:)', game)[0]
        previous = re.search(r'(?ms)^                    int previousLoop = musicloop;\n'
                             r'.*?(?=^                    if\(custScenes != NULL\))', game)[0]
        restore = re.search(r'(?ms)^                    if\(stricmp\(previousMusic, currentmusic\) != 0\)\n'
                            r'.*?^                    \}', game)[0]
        code = (template.replace('@FUNCTIONS@', conversions + '\n' + definitions)
                .replace('@MUSIC_CACHE@', cache).replace('@MUSIC_COMMAND@', command)
                .replace('@BEFORE_SCENE@', previous).replace('@AFTER_SCENE@', restore)
                .replace('@CHECKS@', checks).replace('@MUSIC_CHECKS@', music_checks))
        expected = ''.join(f'TEXT {row["revision"]}\n' for row in rows)
        expected += ''.join(f'MUSIC {row["revision"]}\n' for row in music_rows)
        output = native_output(code, data, engine_source=engine)
        # Text past a profile's storage limit is cut and reported, not refused.
        warning = 'Warning: settextobj text of '
        self.assertIn(warning, output)
        self.assertEqual(''.join(line for line in output.splitlines(keepends=True)
                                 if not line.startswith(warning)), expected)

    def test_6391_original_unary_negation(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-unary-negation.json')
        rows = data['sources']
        self.assertEqual({row['revision'] for row in rows}, contract_revisions(data, data['expected_revisions']))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'source/scriptlib/ScriptVariant.c').read_text()
        interpreter = (engine / 'source/scriptlib/Interpreter.c').read_text()
        macro = re.search(r'(?m)^#define UNARYOP\(x\) \\\n[^\n]+', interpreter)[0]
        branch = re.search(r'(?m)^        case NEG:\n            UNARYOP\(ScriptVariant_Neg\);\n            break;',
                           interpreter)[0]
        cases = ',\n'.join('{%du,{%s}}' % (
            row['revision'], ','.join('UINT64_C(0x' + value + ')' for value in row['result_bits']))
            for row in rows)
        values = ','.join(repr(value) for value in data['decimals'])
        template = Path(__file__).with_name('unary_negation_contract.c.in').read_text()
        code = (template.replace('@NEGATION@', function(source, 'ScriptVariant_Neg'))
                .replace('@DISPATCH@', macro).replace('@CASE@', branch)
                .replace('@VALUES@', values).replace('@CONTEXTS@', cases))
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_original_stretch_setting(self):
        from test_historical_common_think import native_output

        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-stretch-setting.json')
        rows = data['sources']
        self.assertEqual({row['revision'] for row in rows}, contract_revisions(data, data['expected_revisions']))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        defaults = function((engine / 'openbor.c').read_text(encoding='latin-1'), 'clearsettings')
        cases = ',\n'.join('{%du,%d}' % (row['revision'], row['stretch']) for row in rows)
        template = Path(__file__).with_name('stretch_setting_contract.c.in').read_text()
        code = template.replace('@DEFAULTS@', defaults).replace('@CONTEXTS@', cases)
        self.assertEqual(native_output(code, data, engine_source=engine, extra_cflags=('-fgnu89-inline',)),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_original_level_mask_and_entity_alias(self):
        self.check_level_mask_and_aliases('profile-6391-level-mask-alias.json')

    def test_6391_original_entity_and_item_display_names(self):
        self.check_level_mask_and_aliases('profile-6391-entity-display-names.json')

    def check_level_mask_and_aliases(self, fixture):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / fixture)
        rows = data['sources']
        self.assertEqual({row['revision'] for row in rows}, contract_revisions(data, data['expected_revisions']))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text()
        level = function(game, 'load_level')
        commands = '\n'.join(re.search(r'(?ms)^        case CMD_LEVEL_' + name + r':\n.*?(?=^        case )', level)[0]
                             for name in ('ALPHAMASK', 'ALIAS', 'ITEMALIAS'))
        utility = function((engine / 'source/utils.c').read_text(), 'safe_strncpy')
        alias = re.search(r'(?ms)^    if\(props->alias\[0\]\)\n.*?^    \}', function(game, 'smartspawn'))[0]
        name_copy = re.search(r'(?m)^            (?:safe_)?strncpy\(e->name, e->modeldata.name,[^;]+;',
                              function(game, 'spawn'))[0]
        counts = re.search(r'(?m)^    level->bossescount\s*= 0;\n    level->numbosses\s*= 0;', level)[0]
        carry_alias = re.search(r'(?ms)^        if\(spawn_entry->item_properties.alias\[0\]\)\n.*?^        \}',
                                function(game, 'initialize_item_carry'))[0]
        drop_alias = re.search(r'(?m)^    strcpy\(p\.alias, e->item_properties->alias\);',
                               function(game, 'drop_item'))[0]
        checks = '\n    '.join('check(%du,%d,%d,%d,%d);' %
                               (row['revision'], row['mask_bytes'], row['alias_bytes'], row['model_name_bytes'],
                                row.get('item_alias_bytes', row['alias_bytes']))
                               for row in rows)
        template = Path(__file__).with_name('level_mask_alias_contract.c.in').read_text()
        code = (template.replace('@NATIVE@', utility + function(game, 'load_layer')).replace('@COUNTS@', counts)
                .replace('@COMMANDS@', commands).replace('@ALIAS@', alias)
                .replace('@MODEL_NAME@', name_copy).replace('@CARRY_ALIAS@', carry_alias)
                .replace('@DROP_ALIAS@', drop_alias).replace('@CHECKS@', checks))
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_script_drawing_and_log_values(self):
        self.check_script_drawing_and_log_values('profile-6391-script-display-text.json')

    def test_6391_script_drawing_and_log_capacity_boundary(self):
        self.check_script_drawing_and_log_values('profile-6391-drawing-log-capacity-boundary.json')

    def check_script_drawing_and_log_values(self, fixture):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / fixture)
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        scripts = (engine / 'openborscript.c').read_text(encoding='latin-1')
        variants = (engine / 'source/scriptlib/ScriptVariant.c').read_text()
        header = (engine / 'source/globals.h').read_text()
        values = {
            'LIMIT': re.search(r'(?m)^#define\s+MAX_BUFFER_LEN\b[^\n]*', header)[0],
            'FORMAT': function(variants, 'ScriptVariant_ToString'),
            'NATIVE': '\n'.join(function(scripts, name) for name in ('obor_script_display_text',
                'openbor_drawstring', 'openbor_drawstringtoscreen', 'openbor_log')),
            'PROFILES': ',\n'.join('{%du,%d,%d}' % (r['revision'], r['text_capacity'], r['integer_bits'])
                for r in rows),
        }
        template = Path(__file__).with_name('script_display_text_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_startup_resource_paths(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-startup-assets.json')
        rows = data['sources']
        self.assertEqual({row['revision'] for row in rows}, contract_revisions(data, data['expected_revisions']))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text()
        main = function(game, 'openborMain')
        for loader, folder, name in data['startup_requests']:
            self.assertIn(f'{loader}(tmpBuff, {folder}, "{name}");', main)
        native = '\n'.join(function(game, name) for name in
                           ('startup_asset_path', 'load_startup_background', 'play_startup_scene'))
        image = function((engine / 'source/gamelib/loadimg.c').read_text(), 'openimage_mode')
        checks = '\n    '.join('check(%du, %d, %d);' %
                               (row['revision'], row['startup_name_bytes'], row['image_stem_bytes'])
                               for row in rows)
        template = Path(__file__).with_name('startup_assets_contract.c.in').read_text()
        code = (template.replace('@STARTUP@', native).replace('@IMAGE@', image).replace('@CHECKS@', checks)
                .replace('@EXTENSIONS@', ', '.join(json.dumps(ext) for ext in data['image_extensions'])))
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_default_configuration_path(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-6391-startup-settings-music.json')
        rows = data['sources']
        self.assertEqual([row['revision'] for row in rows],
                         sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        definitions = ('startup_asset_path', 'default_settings_path', 'saveasdefault', 'loadfromdefault')
        checks = '\n    '.join('check(%du, %du);' % (row['revision'], row['settings_capacity']) for row in rows)
        template = Path(__file__).with_name('default_configuration_path_contract.c.in').read_text()
        code = template.replace('@METHODS@', '\n'.join(function(game, name) for name in definitions))
        code = code.replace('@CHECKS@', checks)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_model_level_and_script_paths(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / 'profile-6391-model-level-paths.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        globals_header = (engine / 'source/globals.h').read_text()
        profile_ids = (engine / 'source/openborscript/profile_ids.h').read_text()
        models = function(game, 'load_models')
        level = function(game, 'load_levelorder')
        level_assets = function(game, 'load_level')
        select = function(game, 'selectplayer')
        model = function(game, 'load_cached_model')
        include = function(game, 'handle_txt_include')
        custom_model = models.index('    if(custModels != NULL')
        custom_level = level.index('    if(custLevels == NULL')
        background = models.index('        if(custBkgrds != NULL)')
        level_background = level_assets.index('                if(!startup_asset_path(bgPath')
        level_loading = level_assets.index('        if(custBkgrds)')
        select_path = select.index('if(!startup_asset_path(string, custBkgrds, "select"))')
        select_background = select.rindex('                if(custBkgrds != NULL)', 0, select_path)
        script = model.index('const size_t capacity = obor_profile_uses_legacy_path_sizes() ? 256')
        values = {
            'LIMIT': re.search(r'(?m)^#define\s+MAX_BUFFER_LEN[^\n]*', globals_header)[0],
            'PATH': function(profile_ids, 'obor_profile_uses_legacy_path_sizes')
                + function(game, 'startup_asset_path')
                + function((engine / 'source/utils.c').read_text(), 'safe_strncpy'),
            'MASK': re.search(r'(?ms)^        case CMD_LEVEL_ALPHAMASK:\n(.*?)^        case ', level_assets)[1],
            'MODEL': models[custom_model:models.index('    // Read file', custom_model)],
            'LEVEL': level[custom_level:level.index('    // Read file', custom_level)],
            'BACKGROUND': models[background:models.index('        standard_palette', background)],
            'LEVEL_BACKGROUND': level_assets[level_background:
                level_assets.index('                bgl->oldtype = BGT_BACKGROUND;', level_background)],
            'LEVEL_LOADING': level_assets[level_loading:level_assets.index('        clearscreen(', level_loading)],
            'SELECT_BACKGROUND': select[select_background:
                select.index('            }\n            if(!music(', select_path)],
            'INCLUDE': re.search(r'(?ms)@filename"\) == 0\)\s*\{(.*?)^    \}', include)[1],
            'CALL_FORMAT': re.search(r'(?ms)^    static const char call_text\[\][^{}]*\{[^{}]+\};', model)[0],
            'CALL': model[script:model.index('                    do  //argument', script)],
            'PROFILES': ',\n'.join('{%du,%d,%d}' %
                   (row['revision'], row['path_capacity'], row['script_capacity']) for row in rows),
        }
        template = Path(__file__).with_name('model_level_paths_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_scene_media_and_menu_paths(self):
        self.check_scene_media_and_menu_paths('profile-6391-scene-menu-paths.json')

    def test_6391_original_scene_and_score_background_paths(self):
        self.check_scene_media_and_menu_paths('profile-6391-scene-resource-paths.json')

    def check_scene_media_and_menu_paths(self, fixture):
        from test_early_jump_walkoff import braced_statement
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / fixture)
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        headers = '\n'.join((engine / name).read_text() for name in
                            ('openbor.h', 'source/globals.h', 'source/savedata.h'))
        profile_ids = (engine / 'source/openborscript/profile_ids.h').read_text()
        gameover = function(game, 'gameover')
        values = {
            'LIMITS': '\n'.join(re.search(r'(?m)^#define\s+' + name + r'\b[^\n]*', headers)[0]
                for name in ('MAX_BUFFER_LEN', 'MAX_ARG_LEN', 'MAX_ARG_COUNT', 'MAX_PLAYERS')),
            'ARGUMENTS': re.search(r'typedef struct ArgList\s*\{[^}]+\}\s*ArgList;', headers)[0],
            'PARSER': function(game, 'ParseArgs') + function((engine / 'source/utils.c').read_text(), 'getNewLineStart'),
            'PATHS': function(profile_ids, 'obor_profile_uses_legacy_path_sizes')
                + function(game, 'startup_asset_path') + function(game, 'scene_media_path'),
            'SCENE': function(game, 'playscene'),
            'GAMEOVER': gameover[gameover.index('    if(custScenes != NULL)'):gameover.index('    while(!done)')],
            'HALLFAME': braced_statement(function(game, 'hallfame'), 'if(hiscorebg)'),
            'COMPLETE': braced_statement(function(game, 'showcomplete'), 'if(completebg)'),
            'UNLOCK': braced_statement(function(game, 'selectplayer'), 'if(unlockbg && obor_bonus())' if 'if(unlockbg && obor_bonus())' in function(game, 'selectplayer') else 'if(unlockbg && bonus)'),
            'PROFILES': ',\n'.join('{%du,%d,{%s}}' % (row['revision'], row['media_capacity'],
                ','.join(map(str, row['resource_capacities']))) for row in rows),
        }
        template = Path(__file__).with_name('scene_menu_paths_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        actual = native_output(code, data, engine_source=engine,
                               extra_cflags=('-Wno-implicit-fallthrough',))
        self.assertEqual(actual, ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_saved_name_and_script_file_paths(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-6391-save-path-boundaries.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        scripts = (engine / 'openborscript.c').read_text(encoding='latin-1')
        globals_header = (engine / 'source/globals.h').read_text()
        profile_ids = (engine / 'source/openborscript/profile_ids.h').read_text()
        utility = (engine / 'source/utils.c').read_text(encoding='latin-1')
        display = function(game, 'load_saved_game')
        opening = function(scripts, 'openbor_openfilestream')
        saving = function(scripts, 'openbor_savefilestream')
        self.assertIn('handle = fopen(path, "rb");', opening)
        self.assertIn('handle = fopen(path, "wb");', saving)
        values = {
            'LIMIT': re.search(r'(?m)^#define\s+MAX_BUFFER_LEN\b[^\n]*', globals_header)[0],
            'PROFILE': function(profile_ids, 'obor_profile_uses_legacy_path_sizes'),
            'NAME_PROVIDER': function(utility, 'getPakName'),
            'SAVED_NAME': re.search(r'getPakName\(name,[^;]+;', display)[0],
            'LABEL': re.search(r'_menutext\(0, col2, -2, [^;]+\bname\);', display)[0],
            'OPEN_PATH': opening[opening.index('const size_t capacity'):opening.index('#ifndef DC')],
            'SAVE_PATH': saving[saving.index('const size_t capacity'):saving.index('    for(i = strlen(path)')],
            'PROFILES': ',\n'.join('{%du,%d,%d,%d}' % (row['revision'], row['display_capacity'],
                row['read_capacity'], row['write_capacity']) for row in rows),
        }
        template = Path(__file__).with_name('save_display_stream_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_host_paths_and_screenshot_names(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / 'profile-6391-host-paths.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        utils = (engine / 'source/utils.c').read_text(encoding='latin-1')
        header = (engine / 'source/globals.h').read_text()
        pak_names = (ROOT / 'src/port/libretro/anybor_pak_name.h').read_text()
        port = (ROOT / 'src/port/libretro/libretroport.h').read_text()
        values = {
            'LIMITS': '\n'.join(re.search(r'(?m)^#define\s+' + name + r'[^\n]*', header + '\n' + port)[0]
                for name in ('MAX_BUFFER_LEN', 'MAX_LABEL_LEN', 'MAX_FILENAME_LEN', 'OBOR_CONTENT_PATH_MAX')),
            'MACROS': '\n'.join(re.findall(r'(?m)^#define ' + name + r'\(buf, name\)[^\n]*', utils)[-1]
                for name in ('COPY_ROOT_PATH', 'COPY_PAKS_PATH')),
            'NAMES': function(pak_names, 'obor_pak_name') + function(utils, 'getPakName'),
            'METHODS': '\n'.join(function(utils, name) for name in ('getBasePath', 'dirExists', 'screenshot')),
            'ROWS': ',\n'.join('{%du,%d,%d}' %
                (row['revision'], row['screenshot_capacity'], row['stem_capacity']) for row in rows),
        }
        template = Path(__file__).with_name('host_paths_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_player_duck_controls(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-player-duck-controls.json')
        rows = data['sources']
        self.assertEqual([row['revision'] for row in rows],
                         sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        player = function(game, 'player_think')
        attack = player.index('    if((pl->playkeys & FLAG_ATTACK) && notinair)')
        start = player.index('    if(PLAYER_MIN_Z != PLAYER_MAX_Z', attack)
        left = player.index('    if((pl->keys & FLAG_MOVELEFT)', start)
        right = player.index('    else if((pl->keys & FLAG_MOVERIGHT)', left)
        release = player.index('    if(!legacy_ducking && (self->ducking & DUCK_ACTIVE))', right)
        values = {
            'PROFILE': re.search(r'(?m)^    const int legacy_ducking = [^;]+;', player)[0],
            'ACTIONS': '\n'.join(function(game, name) for name in ('tryduck', 'tryduckrise', 'doduck')),
            'ATTACK': player[attack:player.index('        if(self->running &&', attack)] + '    }',
            'MOVEMENT': player[start:left],
            'LEFT': player[left:player.index('\n', left)],
            'RIGHT': player[right:player.index('\n', right)],
            'RELEASE': player[release:player.index('    //White Dragon:', release)],
            'CASES': '\n    '.join('check(%du, %d, %d, %d);' % (row['revision'], row['records_ducking'],
                                  row['stateful'], row['clears_edge']) for row in rows),
        }
        template = Path(__file__).with_name('player_duck_controls_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_ai_stance_and_attack_recovery(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-ai-duck-actions.json')
        rows = data['sources']
        self.assertEqual([row['revision'] for row in rows],
                         sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        prepare = function(game, 'normal_prepare')
        start = prepare.index('    if(self->modeldata.chainlength > 1)')
        end = prepare.index('    else // dont have a chain', start)
        motion = function(game, 'common_move')
        turn = re.search(r'(?ms)^\s*if\(self->direction != predir && validanim\(self, ANI_TURN\).*?(?=\n\s*\{)', motion)[0]
        think = function(game, 'common_think')
        gate = re.search(r'(?ms)^    if\([^\n]*ai_check_ducking\(\)[^\n]*\n    \{\s*return;\s*}', think)[0]
        methods = ('set_idle', 'doduck', 'common_preduck', 'common_idle', 'tryduck', 'tryduckrise',
                   'upper_prepare', 'common_try_upper', 'common_try_duckattack', 'normal_attack',
                   'ai_check_ducking', 'common_attack_finish')
        values = {
            'ACTIONS': '\n'.join(function(game, name) for name in methods),
            'THINK_GATE': gate.replace('return;', 'return 1;'),
            'TURN_GATE': turn,
            'PREPARE_GATE': prepare[start:end],
            'CASES': '\n    '.join('check(%du, %d, %d, %d, %d);' % (row['revision'], row['prepares_duck_attack'],
                                  row['recovers_to_duck'], row['stateful'], row['clears_attack']) for row in rows),
        }
        template = Path(__file__).with_name('ai_duck_actions_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_stance_reset_and_freeze_transitions(self):
        from test_early_jump_walkoff import braced_statement
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-posture-resets.json')
        rows = data['sources']
        self.assertEqual([row['revision'] for row in rows],
                         sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        game = (engine / 'openbor.c').read_text(encoding='latin-1')
        gravity = function(game, 'check_gravity')
        names = ('is_frozen', 'unfrozen', 'set_idle', 'common_pain', 'player_pain_check', 'tryjump',
                 'common_block', 'check_costmove')
        values = {
            'METHODS': '\n'.join(function(game, name) for name in names),
            'WALKOFF': braced_statement(gravity, 'if ( !cplat || (cplat && diff(get_platform_base(cplat)'),
            'JUMP_LANDING': re.search(r'(?ms)^        self->jumping = 0;.*?^        self->attacking = ATTACKING_INACTIVE;',
                                      function(game, 'common_jump'))[0],
            'CASES': '\n    '.join('check(%du, %d, %d, %d);' % (row['revision'], row['recovery'],
                                   row['ducking'], row['edge']) for row in rows),
        }
        template = Path(__file__).with_name('stance_reset_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {row["revision"]}\n' for row in rows))

    def test_6391_script_save_text(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-script-save-text.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text(encoding='latin-1')
        methods = '\n'.join(function(source, name) for name in ('vardump', 'saveScriptFile', 'loadScriptFile'))
        template = Path(__file__).with_name('script_save_text_contract.c.in').read_text()
        code = (template.replace('@METHODS@', methods)
                .replace('@SOURCE_TEXT@', json.dumps(data['input_string']))
                .replace('@EXPECTED@', json.dumps(data['file_text']))
                .replace('@PROFILES@', ', '.join(f'{revision}u' for revision in revisions)))
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_model_attack_selectors(self):
        from test_historical_common_think import native_output
        from test_historical_model_defaults import model_command_functions
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-6391-model-attack-choices.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text(encoding='latin-1')
        loader = function(source, 'load_cached_model')
        begin = loader.index('case CMD_MODEL_DEFENSE:')
        end = loader.index('case CMD_MODEL_HEIGHT:', loader.index('#undef tempoff', begin))
        lose_case = re.search(r'(?m)^                case CMD_MODEL_LOSE:\n(?:.*\n){3}', loader)[0]
        tables = []
        for row in rows:
            for name, slots in row['choices'].items():
                self.assertTrue(all(re.fullmatch(r'ATK_[A-Z0-9_]+|MAX_ATKS(?:\+1)?', slot) for slot in slots))
                mask = ' | '.join(f'(UINT64_C(1) << ({slot}))' for slot in slots) or '0'
                tables.append(f'{{{row["revision"]}u, {json.dumps(name)}, {mask}}}')
        values = {
            'COMMANDS': model_command_functions((engine / 'source/openborscript/commands.c').read_text(),
                                                (engine / 'source/utils.c').read_text()),
            'ATTACK_TYPE': model_attack_helpers(source) + function(source, 'translate_attack_type'),
            'DEFAULT_DEFENSE': re.search(r'(?ms)^const s_defense default_defense\s*=\s*\{[^}]+\};', source)[0],
            'MODEL_CHOICES': loader[begin:end],
            'LOSE_CASE': lose_case,
            'TESTS': ',\n'.join(tables),
            'PROFILES': '\n    '.join(
                f'check_profile({row["revision"]}u, '
                f'{json.dumps(row["lose_name"]) if row["lose_name"] else "NULL"});'
                for row in rows),
        }
        template = Path(__file__).with_name('model_attack_choices_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_original_input_replay_records(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / 'profile-6391-early-replay.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text(encoding='latin-1')
        header = (engine / 'openbor.h').read_text(encoding='latin-1')
        profiles = (engine / 'source/openborscript/profile_ids.h').read_text()
        script = (engine / 'openborscript.c').read_text(encoding='latin-1')
        records = [
            re.search(r'typedef struct\s+' + tag + r'\s*\{[^{}]*\}\s*' + name + r'\s*;', header)[0]
            for tag, name in (('InputKeys', 'RecKeys'), ('PlayRecStatus', 'a_playrecstatus'))
        ]
        records.append(re.search(r'typedef struct\s*\{[^{}]*\}\s*obor_early_replay_row\s*;', source)[0])
        layouts = {}
        checks = []
        for row in rows:
            layout = (row['record'], row['key_width'])
            number = layouts.setdefault(layout, len(layouts))
            checks.append(f'check_replay_{number}({row["revision"]}u);\n'
                          f'check_recording_paths({row["path_field_capacity"]}, {row["path_lookup_capacity"]});')
        values = {
            'RECORDS': '\n'.join(records),
            'ORIGINALS': '\n'.join(re.sub(r'\bRecKeys\b', f'original_rows_{number}', record)
                                   for (record, _), number in layouts.items()),
            'REPLAY_FUNCTIONS': '\n'.join(
                f'static void check_replay_{number}(unsigned revision)\n'
                f'{{\n    CHECK_REPLAY(original_rows_{number}, revision, {width});\n}}'
                for (_, width), number in layouts.items()),
            'METHODS': function(profiles, 'obor_profile_uses_5134_script_ids') + '\n'
                + '\n'.join(function(source, name) for name in (
                    'obor_read_replay', 'obor_write_early_replay_rows', 'obor_set_replay_paths',
                    'obor_open_replay_file', 'playRecordedInputs', 'stopRecordInputs',
                    'freeRecordedInputs')),
            'RECORD_INPUTS': function(script, 'openbor_recordinputs'),
            'TESTS': '\n'.join(checks),
            'VARIANT_FIELD': str(data['lns_path_control']['field_capacity']),
            'VARIANT_LOOKUP': str(data['lns_path_control']['lookup_capacity']),
        }
        template = Path(__file__).with_name('early_replay_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_6391_rush_hud_labels(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-6391-rush-labels-boundaries.json')
        rows = data['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text(encoding='latin-1')
        header = (engine / 'openbor.h').read_text(encoding='latin-1')
        loader = function(source, 'load_levelorder')
        start = loader.index('case CMD_LEVELORDER_RUSH:')
        stop = loader.index('case CMD_LEVELORDER_MAXWALLHEIGHT:', start)
        hud_start = source.index('if(rush[0] && player[i].ent->rush.count.current')
        hud_stop = source.index('if(player[i].ent->opponent', hud_start)
        values = {
            'NAME_LENGTH': re.search(r'^#define\s+MAX_NAME_LEN\s+\d+', header, re.M)[0],
            'RUSH_NAMES': re.search(r'^char\s+rush_names\[2\][^;]+;', source, re.M)[0],
            'PARSE_RUSH': loader[start:stop],
            'DRAW_RUSH': source[hud_start:hud_stop],
            'ROWS': ', '.join(f'{{{row["revision"]}u, {row["label_bytes"]}u}}' for row in rows),
        }
        template = Path(__file__).with_name('rush_labels_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        self.assertEqual(native_output(code, data, engine_source=engine),
                         ''.join(f'PASS {revision}\n' for revision in revisions))

    def test_classic_spawn_coordinate_storage_loading_and_player_positions(self):
        from historical_classic_spawn_storage import program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-spawn-storage.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=len(data['cases']), status='PASS')
                                 for row in data['sources']])

    def test_classic_spawn_callback_local_install_execution_and_cleanup(self):
        from historical_classic_spawn_selection import spawn_callback_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-spawn-selection.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(spawn_callback_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=32*len(data['spawn_positions']), status='PASS')
                                 for row in data['sources']])

    def test_classic_skipselect_background_music_and_credit_order(self):
        from historical_classic_spawn_selection import selection_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-spawn-selection.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(selection_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=len(data['selection_cases']), status='PASS')
                                 for row in data['sources']])

    def test_classic_property_diagnostic_whitespace_and_rejection_results(self):
        from historical_classic_diagnostics import diagnostics_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-diagnostics.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        self.assertTrue(all(len(row['cases']) == 9 for row in data['sources']))
        actual = [json.loads(line) for line in native_output(diagnostics_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=144, status='PASS')
                                 for row in data['sources']])

    def test_classic_duration_loading_getters_and_damage_effect_arithmetic(self):
        from historical_classic_time import time_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-classic-time.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(time_program(ROOT, data), data).splitlines()]
        seal_cases = 2*sum(-2147483648 <= int(value)*data['game_speed'] <= 2147483647 for value in data['script_values'])
        cases = (len(data['script_values'])*32 + len(data['raw_times'])*4 +
                 len(data['float_loads'])*6 + seal_cases + len(data['raw_times']) +
                 len(data['raw_times'])*len(data['clocks'])*9)
        self.assertEqual(actual, [dict(revision=row['revision'], cases=cases, status='PASS')
                                 for row in data['sources']])

    def test_classic_attack_staydown_native_pointer_and_integer_results(self):
        from historical_classic_entities import staydown_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-staydown.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(staydown_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=len(data['input_bits'])*8,
            status='PASS') for row in data['sources']])

    def test_classic_attack_dropv_axis_names_and_numeric_slots(self):
        from historical_classic_entities import dropv_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-dropv-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(dropv_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=68, status='PASS')
                                 for row in data['sources']])

    def test_classic_entity_namespaces_and_axis_warning_routes(self):
        from historical_classic_entities import namespace_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-entity-namespace-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(namespace_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'], cases=8*len(row['properties']) +
            len({'anim', 'y'}-set(row['properties'])) + 10 + 64*len(row['queries']), status='PASS')
            for row in data['sources']])

    def test_classic_drawmethod_property_ids_and_cached_updates(self):
        from historical_classic_scripts import drawmethod_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-drawmethod-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(drawmethod_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=8*len(row['properties'])+10, status='PASS') for row in data['sources']])

    def test_classic_player_properties_keep_source_ids_and_cached_arguments(self):
        from historical_classic_scripts import player_properties_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-player-property-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(player_properties_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=row['revision'],
            cases=16*len(row['properties'])+4+("newkeys" not in row['properties']), status='PASS')
            for row in data['sources']])

    def test_classic_weapon_loss_defaults_and_ordered_model_changes(self):
        from historical_classic_combat import weapon_loss_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-weapon-loss-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        for row in data['sources']:
            self.assertEqual(len(data['contracts'][row['contract']]), len(data['cases']))
        actual = [json.loads(line) for line in native_output(weapon_loss_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=len(data['cases']), status='PASS') for r in revisions])

    def test_classic_projectile_cost_modes_and_single_charge(self):
        from historical_classic_combat import projectile_cost_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-projectile-cost-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        for row in data['sources']:
            self.assertEqual(len(data['contracts'][row['contract']]), len(data['cases']))
        actual = [json.loads(line) for line in native_output(projectile_cost_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=len(data['cases']), repeats=2,
                                      status='PASS') for r in revisions])

    def test_classic_blocking_and_freeze_transition_contracts(self):
        from historical_classic_combat import program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-combat-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=48, status='PASS') for r in revisions])

    def test_classic_loading_mode_and_bar_height_contracts(self):
        from historical_classic_loading import policy_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-loading-policy-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(policy_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=11, status='PASS') for r in revisions])

    def test_classic_scroll_base_and_startup_palette_admission(self):
        from historical_classic_loading import program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-loading-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        actual = [json.loads(line) for line in native_output(program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, scroll_cases=len(data['scroll_cases']),
                                      formats=4, status='PASS') for r in revisions])

    def test_classic_backwalk_facing_and_animation_dispatch(self):
        from historical_classic_movement import backwalk_program
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-backwalk-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        for row in data['sources']:
            self.assertEqual(len(data['contracts'][row['contract']]), len(data['cases']))
        actual = [json.loads(line) for line in native_output(backwalk_program(ROOT, data), data).splitlines()]
        self.assertEqual(actual, [dict(revision=r, cases=len(data['cases']), status='PASS') for r in revisions])

    def test_classic_idle_and_walk_animation_selection(self):
        from historical_classic_movement import animation_selection_program

        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-animation-selection-contracts.json')
        rows = data['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(revisions), len(rows))
        self.assertTrue(set(data['boundary_controls']) <= revisions)
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        for profile in contract_profiles(data, profiles, source_range=tuple(data['range'])):
            if profile['engine'] == data['engine']:
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertIs(type(row['mode_selectors']), bool)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        native(animation_selection_program(ROOT, data))

    def test_classic_time_expansion_and_antigravity_property(self):
        from historical_classic_movement import program
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        data = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-classic-movement-contracts.json')
        revisions = [row['revision'] for row in data['sources']]
        self.assertEqual(len(revisions), len(set(revisions)))
        self.assertEqual(set(revisions), contract_revisions(data, data['expected_revisions']))
        registered = contract_profiles(data, json.loads((ROOT / 'src/pin.json').read_text())['profiles'],
            source_range=(min(data['expected_revisions']), max(data['expected_revisions'])))
        self.assertTrue({int(row.get('revision', row['build'])) for row in registered
                         if row['engine'] == data['engine']} <= set(revisions))
        with patch.dict(os.environ, sanitizer_environment()):
            native(program(ROOT, data), extra_flags=('-fno-sanitize-recover=all',))

    def test_global_line_readers_preserve_empty_and_unknown_commands(self):
        from global_line_contract import check_global_lines
        check_global_lines(ROOT, Path(__file__).parent /
                           'fixtures/profile-global-line-contracts.json')

    def test_release_assertions_cover_late_header_includes(self):
        from historical_assertions import render_late_assertions
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-assertion-contracts.json')
        port = ROOT / 'src/port/libretro'
        with patch.dict(os.environ, sanitizer_environment()):
            for enabled in (True, False):
                with self.subTest(assertions_enabled=enabled):
                    native(render_late_assertions(port, fixture, assertions_enabled=enabled),
                           include_dirs=(port,),
                           extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_every_engine_build_enables_controlled_assertions(self):
        for engine in json.loads((ROOT / 'src/pin.json').read_text())['engines']:
            with self.subTest(engine=engine['build']):
                text = (ROOT / 'src/engines' / engine['build'] / 'Makefile.libretro').read_text()
                self.assertIn('-DOBOR_CONTROLLED_ASSERTIONS=1', text)

    def test_assertion_diagnostics_and_safe_stop_match_source_profiles(self):
        from historical_assertions import render_assertions
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-assertion-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(fixture['safe_engine_termination'])
        self.assertTrue(contract_revisions(fixture, {3400, 3741, 3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] in ('3400', '3741', '3842'):
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['diagnostic_style'], 'logged_assert' if row['revision'] >= 3811 else 'c_assert')
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            for debug_assertions in (True, False):
                with self.subTest(debug_assertions=debug_assertions):
                    program = render_assertions(ROOT / 'src/engines/3842', ROOT / 'src/engines/3741',
                                                ROOT / 'src/port/libretro', fixture,
                                                assertions_enabled=debug_assertions)
                    native(program, extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_fade_pixels_and_frame_counts_match_source_profiles(self):
        from historical_fade import render_fade
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-fade-pixel-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            revision = row['revision']
            self.assertEqual(row['fade_kind'], 'legacy_mixed_gamma' if revision < 3774 else
                             'legacy_equal_gamma' if revision < 3775 else
                             'buffer_delta' if revision < 3777 else 'buffer_capped')
            self.assertEqual(row['capped_iterations'], revision >= 3777)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                if digest is not None:
                    self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_fade(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-Wno-unused-parameter', '-Wno-sign-compare',
                                '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_modelcopy_script_loading_and_callback_match_source_profiles(self):
        from historical_model_callbacks import render_modelcopy_callback
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-modelcopy-callback-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['modelcopy_available'], row['revision'] >= 3793)
            self.assertEqual(row['source_sha256']['callback'] is not None, row['modelcopy_available'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_modelcopy_callback(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-Wno-error=misleading-indentation',
                                '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_inline_model_and_level_scripts_match_source_boundaries(self):
        from historical_model_callbacks import render_inline_script_loading
        native(render_inline_script_loading(ROOT / 'src/engines/3842'))

    def test_callback_entry_storage_matches_each_source_profile(self):
        from historical_script_callbacks import render_callback_storage
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-callback-storage-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['creation_slot_original'], row['revision'] >= 3762)
            self.assertEqual(row['create_name'], None if row['revision'] < 3762 else
                             'init' if row['revision'] < 3767 else 'oncreate')
            self.assertEqual(row['destroy_name'], 'clear' if row['revision'] < 3767 else 'ondestroy')
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_callback_storage(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_video_parser_modes_and_spawn_coordinates_match_source_profiles(self):
        from historical_video_modes import render_video_spawn
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-video-spawn-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        self.assertTrue(fixture['standard_blocks_identical'])
        self.assertEqual(len(fixture['standard_modes']), 7)
        self.assertTrue(all(len(row) == 10 for row in fixture['standard_modes']))
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['direct_dimensions'], row['revision'] >= 3784)
            self.assertEqual(row['direct_offset'], row['revision'] >= 3785)
            self.assertEqual(row['spawn_z_clamp'], row['revision'] < 3800)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_video_spawn(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsigned-char', '-fsanitize=pointer-overflow',
                                '-fno-sanitize-recover=all'))

    def test_menu_key_names_and_unknown_commands_match_source_profiles(self):
        from historical_keyboard_names import render_keyboard_names
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-keyboard-names-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['escape_key_name'], row['revision'] >= 3777)
            self.assertEqual('SDID_ESC' in row['indices'], row['escape_key_name'])
            self.assertEqual(row['unknown_menu_command_warning'], row['revision'] < 3766)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_keyboard_names(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_selection_icon_zero_map_matches_each_source_profile(self):
        from historical_hud_icons import render_selection_icon
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-selection-icon-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['zero_map_uses_sprite_palette'], row['revision'] < 3673)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_selection_icon(ROOT / 'src/engines/3741', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_selection_names_and_final_player_countdown_match_source_profiles(self):
        from historical_selection_runtime import render_selection_runtime
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-selection-runtime-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['names_casefold_full'], row['revision'] >= 3831)
            self.assertEqual(row['join_gates_half_counter'], row['revision'] >= 3820)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_selection_runtime(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_native_player_menu_and_join_flow(self):
        from historical_selection_runtime import render_selection_flow
        from test_historical_common_think import native_output
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-selection-flow.json')
        rows = fixture['sources']
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(fixture, fixture['expected_revisions'])))
        self.assertTrue(set(fixture['boundary_controls']) <= set(revisions))
        engine = ROOT / 'src/engines' / fixture['engine']
        program = render_selection_flow((engine / 'openbor.c').read_text(),
                                        (engine / 'openbor.h').read_text(), revisions)
        output = iter(native_output(program, fixture).splitlines())
        for row in rows:
            self.assertEqual(int(next(output)), row['revision'])
            for name, expected in zip(fixture['scenarios'], fixture['contracts'][row['contract']], strict=True):
                self.assertEqual(json.loads(next(output)), expected, (row['revision'], name))
        self.assertIsNone(next(output, None))

    def test_saved_game_playable_reset_matches_source_profiles(self):
        from historical_model_selectors import render_playable_reset
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-playable-reset-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['saved_game_resets_playable'], row['revision'] < 3822)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_playable_reset(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_unsigned_score_and_ai_sentinels_match_source_profiles(self):
        from historical_unsigned_scalars import render_unsigned_scalars
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-unsigned-scalar-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['sentinel_equality'], row['revision'] >= 3791)
            self.assertTrue(row['unsigned_model_ai'])
            self.assertTrue(row['unsigned_spawn_score'])
            self.assertTrue(row['signed_spawn_multiple'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_unsigned_scalars(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-Wno-sign-compare', '-fsanitize=pointer-overflow',
                                '-fno-sanitize-recover=all'))

    def test_player_defaults_and_input_extent_match_source_profiles(self):
        from historical_player_extent import render_player_extent
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-player-extent-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['global_player_default'], row['revision'] >= 3667)
            self.assertEqual(row['refresh_all_ports'], row['revision'] >= 3668)
            self.assertTrue(row['movie_disabled'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_player_extent(ROOT / 'src/engines/3741', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_buffered_file_precedence_matches_each_source_profile(self):
        from historical_file_precedence import render_file_precedence
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-external-file-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['direct_loose_first'], row['revision'] >= 3777)
            self.assertTrue(row['uncached_loose_override'])
            self.assertTrue(row['cached_reads_archive_index'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_file_precedence(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_model_cache_selectors_match_each_source_profile(self):
        from historical_model_selectors import render_model_selectors
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-model-selector-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['name_lookup_selector'], row['revision'] >= 3822)
            self.assertTrue(row['getter_case1_falls_into_name'])
            self.assertTrue(row['setter_cases0to3_fall_into_selectable'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['function_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_selectors(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-Wno-implicit-fallthrough', '-fsanitize=pointer-overflow',
                                '-fno-sanitize-recover=all'))

    def test_animation_locals_and_table_capacity_match_source_profiles(self):
        from historical_animation_locals import render_animation_locals
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-animation-local-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertEqual(row['setter_requires_initialized_owner'], row['revision'] < 3814)
            self.assertEqual(row['setter_collects_at_capacity'], row['revision'] >= 3815)
            self.assertEqual(row['animation_saves_local_context'], row['revision'] >= 3813)
            self.assertEqual(row['animation_rebinds_current_model'], 3813 <= row['revision'] < 3884)
            self.assertEqual(row['nested_option_registered'], row['revision'] >= 3806)
            self.assertEqual(row['cmd_option_registered'], row['revision'] >= 3823)
            self.assertTrue(row['getter_requires_initialized_owner'])
            self.assertTrue(row['copy_initializes_destination'])
            self.assertTrue(row['copy_clear_preserves_locals_when_zero'])
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_animation_locals(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_model_constant_loading_phase_matches_each_source_profile(self):
        from historical_model_load_phase import render_model_load_phase
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-model-load-phase-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        header = (ROOT / 'src/engines/3842/openbor.h').read_text()
        constants = {name: int(value) for name, value in re.findall(
            r'^#define\s+(MAX_\w+)\s+(\d+)\b', header, re.M)}
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['facts'], fixture['fact_sets'])
            self.assertEqual(row['early_constants'], row['revision'] >= 3828)
            for name, value in fixture['fact_sets'][row['facts']]['defaults'].items():
                if name not in {'MAX_ATKS', 'STA_ATKS'}:
                    self.assertEqual(constants[name], value)
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_load_phase(ROOT / 'src/engines/3842', fixture),
                   extra_flags=('-Wno-sign-compare', '-fsanitize=pointer-overflow',
                                '-fno-sanitize-recover=all'))

    def test_gif_wire_and_persisted_record_layouts_match_source_profiles(self):
        from historical_gif_layout import render_gif_record_layout
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-gif-record-layout-contracts.json')
        revisions = {row['revision'] for row in fixture['sources']}
        self.assertEqual(len(revisions), len(fixture['sources']))
        self.assertTrue(contract_revisions(fixture, {3666, 3726, 3727, 3728, 3741}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == '3741' and revision <= 3728:
                self.assertIn(revision, revisions)
        for row in fixture['sources']:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertTrue(row['record_packing_is_unconditional'])
            self.assertEqual(row['wire_read_lengths'], [13, 9])
            self.assertEqual(row['record_constants'], {'MAX_PLAYERS': '4', 'MAX_NAME_LEN': '40'})
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        engine = ROOT / 'src/engines/3741'
        decoder = (engine / 'source/gamelib/anigif.c').read_text()
        self.assertRegex(decoder,
            r'readpackfile\(info->handle,\s*&info->gif_header,\s*sizeof_gifheaderstruct\)')
        self.assertRegex(decoder,
            r'readpackfile\(info->handle,\s*&iblock,\s*sizeof_iblock\)')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_gif_record_layout(engine, fixture),
                   (engine / 'source/gamelib',),
                   ('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_explicit_model_sync_follows_source_availability(self):
        from historical_animation_names import render_model_sync
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixtures = Path(__file__).parent / 'fixtures'
        animation = load_contract_fixture(fixtures / 'profile-animation-name-contracts.json')
        sync = load_contract_fixture(fixtures / 'profile-model-sync-contracts.json')
        revisions = {row['revision'] for row in sync['sources']}
        self.assertEqual(len(sync['sources']), len(revisions))
        self.assertTrue(contract_revisions(sync, {3761, 3769, 3773, *sync['boundary_controls']}) <= revisions)
        for profile in contract_profiles(sync, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        engine = ROOT / 'src/engines/3842'
        loader = function((engine / 'openbor.c').read_text(), 'load_cached_model')
        first = loader.rindex('\n\t\t\t\tdefault:')
        default = loader[first:loader.index('\n\t\t\t}', first)]
        for row in sync['sources']:
            self.assertEqual(row['registered_sync'], row['revision'] >= 3841)
            self.assertEqual(row['explicit_sync'], row['registered_sync'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertEqual(row['default_clause'], hashlib.sha256(default.encode()).hexdigest())
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_sync(engine, animation, sync),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_animation_names_and_defaults_match_each_source_profile(self):
        from historical_animation_names import render_animation_names
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-animation-name-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        engine = ROOT / 'src/engines/3842'
        source = (engine / 'openbor.c').read_text()
        header = (engine / 'openbor.h').read_text()
        constants = {key: int(value) for key, value in re.findall(
            r'^#define\s+(ANI_\w+)\s+(\d+)\b', header, re.M)}
        start = source.index('case CMD_MODEL_ANIM:')
        command = source[start:source.index('case CMD_MODEL_LOOP:', start)]
        prefix = command[:re.search(r'newanim->sync\s*=\s*-1;', command).end()]
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            self.assertEqual(constants, fixture['constant_sets'][row['constant_set']])
            self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(), row['prefix_sha256'])
            for name, digest in row['handler_sha256'].items():
                self.assertEqual(hashlib.sha256(function(source, name).encode()).hexdigest(), digest)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_animation_names(engine, fixture),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_steamer_type_sets_offscreen_distance_in_its_source_profiles(self):
        from test_historical_common_think import native_output
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        revisions = {int(row.get('revision', row['build'])) for row in profiles
                     if row['engine'] == '3842'} | {3893, 3894, 3895, 3896}
        engine = ROOT / 'src/engines/3842'
        handler = function((engine / 'openbor.c').read_text(), 'lcmHandleCommandType')
        rows = ','.join('{%d,%d}' % (rev, rev in {3894, 3896}) for rev in sorted(revisions))
        native_output(r'''
#include <stdlib.h>
#include <strings.h>
#include "openbor.h"
#undef assert
#include <assert.h>
#ifndef stricmp
#define stricmp strcasecmp
#endif
uint32_t obor_profile_build;
void shutdown(int status, char *message, ...){(void)status;(void)message;abort();}
@HANDLER@
int main(void)
{
    const struct { unsigned revision; int sets_distance; } rows[] = {@ROWS@};
    const int previous_distances[] = {0, 127};
    char type[] = "StEaMeR", filename[] = "model.test";
    ArgList args = {.count=2, .args={[1]=type}};
    for(unsigned i=0; i<sizeof(rows)/sizeof(*rows); ++i)
    {
        obor_profile_build = rows[i].revision;
        for(unsigned j=0; j<sizeof(previous_distances)/sizeof(*previous_distances); ++j)
        {
            s_model model = {.offscreenkill=previous_distances[j]};
            lcmHandleCommandType(&args, &model, filename);
            assert(model.type == TYPE_STEAMER);
            assert(model.offscreenkill == (rows[i].sets_distance ? 80 : previous_distances[j]));
        }
    }
    return 0;
}
'''.replace('@HANDLER@', handler).replace('@ROWS@', rows), {'engine': '3842'},
            extra_cflags=('-fgnu89-inline',))

    def test_hud_icon_palettes_follow_each_source_owner(self):
        from historical_hud_icons import render_hud_icons
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-hud-icon-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, *fixture['boundary_controls']}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['icon_usemap_selection'], row['revision'] >= 3776)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_hud_icons(ROOT / 'src/engines/3842', rows),
                   extra_flags=('-fsanitize=pointer-overflow', '-fno-sanitize-recover=all'))

    def test_camera_progress_limits_and_centering_match_each_source_profile(self):
        from historical_camera import render_camera
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-camera-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_camera(ROOT / 'src/engines/3842', rows))


    def test_early_camera_timing_progress_offsets_and_spawn_priority(self):
        from historical_camera import render_camera_step
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-camera-step.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_camera_step(engine, rows), extra_flags=(
                '-O1', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', *links))

    def test_early_animation_loop_widths_and_frames(self):
        from historical_animation_loop import render_animation_loop
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-animation-loop.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['mode_bits'], (8, 32))
            self.assertIn(row['frame_bits'], (16, 32))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_animation_loop(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_energy_availability_and_projectile_charge(self):
        from historical_energy_gate import render_energy_gate
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-energy-gate.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['flag_bits'], (8, 16))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_energy_gate(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_landing_entity_index_widths(self):
        from historical_land_entity import render_land_entity
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-land-entity.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['entity_bits'], (16, 32))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_land_entity(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_animation_range_widths_and_consumers(self):
        from historical_animation_range import render_animation_range
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-animation-range.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['range_bits'], (16, 32))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_animation_range(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_model_icon_domains_and_consumers(self):
        from historical_hud_icons import render_model_icon_domains
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-model-icons.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['icon_bits'], (16, 32))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_icon_domains(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_model_stealth_domains_and_target(self):
        from historical_model_stealth import render_model_stealth
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-model-stealth.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['stealth_bits'], (8, 16))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_stealth(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_layer_script_properties_match_source_storage_and_results(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-layer-properties.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openborscript.c').read_text()
        entries = [function(source, 'obor_layer_wavelength')]
        for layer in ('bg', 'fg'):
            for operation in ('get', 'change'):
                name = operation+layer+'layerproperty'
                mapper = function(source, 'mapstrings_'+name)
                tag = ('g' if operation=='get' else 'c')+layer+'lp'
                enum = re.findall(r'(?ms)^(?:typedef )?enum[^\n]*\n\{\s*_'+tag+
                                  r'_alpha,.*?^}[^;]*;', source)
                self.assertEqual(len(enum), 1)
                entries += [enum[0], mapper, function(source, 'openbor_'+name)]
        start = source.index('#define MAPSTRINGS(')
        macro = source[start:source.index('\n\n', start)]
        variant = (engine/'source/scriptlib/ScriptVariant.c').read_text()
        variants = '\n'.join(function(variant, name) for name in (
            'ScriptVariant_ChangeType', 'ScriptVariant_IntegerValue', 'ScriptVariant_DecimalValue'))
        search = function((engine/'source/utils.c').read_text(), 'searchList')
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int)
            self.assertIs(type(row['nested']), bool)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d);' % (row['revision'], row['nested']))
        program = (Path(__file__).parent/'fixtures/early_layer_properties.c').read_text()
        for key, value in dict(VARIANTS=variants, SEARCH=search, MACRO=macro,
                               ENTRIES='\n'.join(entries), CHECKS='\n'.join(checks)).items():
            program = program.replace('@'+key+'@', value)
        includes = [engine, ROOT/'src/port/libretro', ROOT/'src/glue', engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD='+fixture['engine'],
                 '-fsigned-char', '-ffunction-sections', '-fdata-sections',
                 '-Wno-unused-variable', '-Wno-unused-function', '-Wno-unused-parameter',
                 '-Wno-error=sign-compare', '-Wno-error=misleading-indentation',
                 '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1', '-no-pie', '-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()):
            native(program, includes, flags)

    def test_early_layer_loading_routes_and_repeat_origins(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-layer-loading.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openbor.c').read_text()
        functions = '\n'.join(function(source, name) for name in (
            'obor_layer_repeat', 'load_bglayer', 'load_fglayer'))
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int)
            for key in ('foreground_water_screen', 'reuse_background', 'repeat_origin', 'nested'):
                self.assertIs(type(row[key]), bool)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d,%d,%d);' % (row['revision'],
                row['foreground_water_screen'], row['reuse_background'], row['repeat_origin'], row['nested']))
        program = (Path(__file__).parent/'fixtures/early_layer_loading.c').read_text()
        program = program.replace('@FUNCTIONS@', functions).replace('@CHECKS@', '\n'.join(checks))
        includes = [engine, ROOT/'src/port/libretro', ROOT/'src/glue', engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD='+fixture['engine'],
                 '-fsigned-char', '-ffunction-sections', '-fdata-sections',
                 '-Wno-unused-variable', '-Wno-unused-function', '-Wno-unused-parameter',
                 '-Wno-error=sign-compare', '-Wno-error=misleading-indentation',
                 '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1', '-no-pie', '-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()):
            native(program, includes, flags)

    def test_early_layer_rendering_clocks_positions_methods_and_calls(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-layer-rendering.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openbor.c').read_text()
        plain = re.findall(r'(?ms)^const s_drawmethod plainmethod\s*=\s*\{.*?^};', source)
        self.assertEqual(len(plain), 1)
        functions = '\n'.join(function(source, name) for name in (
            'obor_layer_int', 'obor_layer_clock', 'applybglayers', 'applyfglayers'))
        originals = (Path(__file__).parent/'fixtures/early_layer_render_math.c').read_text()
        references = {tag: re.findall(r'(?m)^void (reference_'+tag+r'_[0-9]+)\(', originals)
                      for tag in ('bg','fg')}
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for key, tag in [('background_epoch','bg'),('foreground_epoch','fg')]:
                self.assertIs(type(row[key]), int)
                self.assertTrue(0 <= row[key] < len(references[tag]))
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d);' %
                          (row['revision'], row['background_epoch'], row['foreground_epoch']))
        fields = ('x','z','bgspeed','travelled','scroll_up','textbox','rocking','format','palette',
                  'style','source_type','method_enabled','clock','previous_clock','text_clock','xratio','zratio')
        self.assertTrue(1 <= len(fixture['inputs']) <= 256)
        inputs = []
        for row in fixture['inputs']:
            self.assertEqual(set(row), set(fields))
            self.assertTrue(all(type(v) in (int,float,bool) and -100 <= v <= 100 for v in row.values()))
            inputs.append('{'+','.join(repr(v)+'f' if type(v) is float else str(int(v))
                                      for v in [row[k] for k in fields])+'}')
        method_fields = ('fillcolor','flag','alpha','remap','flipx','flipy','transbg','fliprotate',
                         'rotate','scalex','scaley','shiftx','centerx','centery')
        program = (Path(__file__).parent/'fixtures/early_layer_rendering.c').read_text()
        values = dict(PLAIN=plain[0],FUNCTIONS=functions,ORIGINALS=originals,
                      REFERENCE_BG=','.join(references['bg']),REFERENCE_FG=','.join(references['fg']),
                      INPUTS=','.join(inputs),CHECKS='\n'.join(checks),
                      METHOD_CHECKS='\n'.join('assert(a->%s==b->%s);'%(f,f) for f in method_fields))
        for key,value in values.items(): program=program.replace('@'+key+'@',value)
        includes = [engine, ROOT/'src/port/libretro', ROOT/'src/glue', engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
                 '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
                 '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation','-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()):
            native(program, includes, flags)

    def test_early_script_packing_preserves_valid_value_results(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-script-pack.json')
        rows = fixture['sources']; revisions = {r['revision'] for r in rows}
        self.assertTrue(1 <= len(rows) <= 128); self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        source = (engine / 'source/scriptlib/ScriptVariant.c').read_text(); checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int); self.assertIs(type(row['original_packed']), bool)
            self.assertEqual(row['original_variant_size'], 12 if row['original_packed'] else 16)
            self.assertEqual(row['original_variant_alignment'], 4 if row['original_packed'] else 8)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values(): self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d);' % (row['revision'], row['original_packed']))
        names = ('ScriptVariant_DecimalValue', 'ScriptVariant_IntegerValue', 'ScriptVariant_IsTrue',
                 'ScriptVariant_Eq', 'ScriptVariant_Ne', 'ScriptVariant_Lt', 'ScriptVariant_Gt',
                 'ScriptVariant_Le', 'ScriptVariant_Ge')
        program = (Path(__file__).parent / 'fixtures/early_script_pack.c').read_text()
        declarations = '#include "openbor.h"\n#define EXPECTED_VARIANT_SIZE 16\n#define EXPECTED_VARIANT_ALIGNMENT 8\n'
        program = program.replace('@DECLARATIONS@', declarations)
        program = program.replace('@FUNCTIONS@', '\n'.join(function(source, n) for n in names))
        program = program.replace('@CHECKS@', '\n'.join(checks))
        includes = [engine, ROOT / 'src/port/libretro', ROOT / 'src/glue', engine / 'source',
                    *sorted(p for p in (engine / 'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=' + fixture['engine'], '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-function', '-Wno-unused-parameter',
                 '-Wno-unused-variable', '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-no-pie', '-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()): native(program, includes, flags)

    def test_early_header_transform_and_path_interfaces(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines/3400'))
        header = (engine / 'openbor.h').read_text()
        self.assertRegex(header, r'(?m)^#include\s+"transform.h"')
        self.assertRegex(header, r'(?m)^int checkpathblocked\(\);')
        program = r'''
#include "openbor.h"
typedef void (*transform_entry)(s_screen*,gfx_entry*,int,int,int,int,s_drawmethod*);
_Static_assert(_Generic(&checkpathblocked,int (*)():1,default:0),"path query interface");
_Static_assert(_Generic(&gfx_draw_rotate,transform_entry:1,default:0),"rotation interface");
_Static_assert(_Generic(&gfx_draw_scale,transform_entry:1,default:0),"scale interface");
_Static_assert(_Generic(&gfx_draw_water,transform_entry:1,default:0),"water interface");
_Static_assert(_Generic(&gfx_draw_plane,transform_entry:1,default:0),"plane interface");
int main(void){return 0;}
'''
        includes = [engine, ROOT / 'src/port/libretro', ROOT / 'src/glue', engine / 'source',
                    *sorted(p for p in (engine / 'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3400', '-fsigned-char',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-fno-sanitize-recover=all']
        if sys.platform != 'darwin': flags += ['-DLINUX=1', '-no-pie']
        with patch.dict(os.environ, sanitizer_environment()): native(program, includes, flags)

    def test_early_loaded_width_and_platform_shadow_boundaries(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-viewport-shadow.json')
        rows = fixture['sources']; revisions = {r['revision'] for r in rows}
        self.assertTrue(1 <= len(rows) <= 128); self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        source = (engine / 'openbor.c').read_text(); checks = []
        load = function(source, 'load_level'); display = function(source, 'display_ents')
        width = re.findall(r'if\(obor_profile_build >= 3437 && level->width < videomodes.hRes\)\s*'
                           r'level->width = videomodes.hRes;', load)
        shadow = re.findall(r'if\((!\(checkhole\(e->x \+ temp1, e->z \+ temp2\) && wall2<0 &&\s*'
                            r'\(obor_profile_build < 3408 \|\| !other\)\))\s*\)', display)
        self.assertEqual(len(width), 1); self.assertEqual(len(shadow), 1)
        for row in rows:
            self.assertIs(type(row['revision']), int)
            for field in ('minimum_viewport', 'platform_shadow'): self.assertIs(type(row[field]), bool)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values(): self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d,%d);' % (row['revision'], row['minimum_viewport'], row['platform_shadow']))
        program = (Path(__file__).parent / 'fixtures/early_viewport_shadow.c').read_text()
        program = program.replace('@WIDTH@', width[0]).replace('@SHADOW@', shadow[0]).replace('@CHECKS@', '\n'.join(checks))
        flags = ['-fsanitize=pointer-overflow', '-fno-sanitize-recover=all']
        if sys.platform != 'darwin': flags += ['-no-pie']
        with patch.dict(os.environ, sanitizer_environment()): native(program, extra_flags=flags)

    def test_early_movie_input_pause_and_main_menu_boundaries(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-movie-menu.json')
        rows = fixture['sources']; revisions = {r['revision'] for r in rows}
        self.assertTrue(1 <= len(rows) <= 128); self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        source = (engine / 'openbor.c').read_text(); checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int)
            for field in ('movie', 'menu_removed'): self.assertIs(type(row[field]), bool)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values(): self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d,%d);' % (row['revision'], row['movie'], row['menu_removed']))
        main = function(source, 'openborMain')
        selector = 'switch(obor_main_menu_action(selector))'
        self.assertEqual(main.count(selector), 1)
        brace = main.index('{', main.index(selector))
        body = function('void menu(void) ' + main[brace:], 'menu')
        action = selector + body[body.index('{'):]
        # Preserve the original wrap through the unlabelled last position.
        self.assertRegex(main, r'if\(selector\s*<\s*0\)\s*selector\s*=\s*5;')
        self.assertRegex(main, r'if\(selector\s*>\s*5\)\s*selector\s*=\s*0;')
        update = function(source, 'update'); start = update.index('if(ingame==1 &&')
        pause = update[start:update.index('{', start)]
        program = (Path(__file__).parent / 'fixtures/early_movie_menu.c').read_text()
        native_input = r'''
static s_level *level;
static int current_level;
unsigned obor_play_interval(unsigned rate, int level_index) {
    CHECK(level_index == -1);
    return timer_getinterval(rate);
}
''' + function(source, 'inputrefresh')
        program = program.replace('@INPUT@', native_input).replace('@PAUSE@', pause)
        program = program.replace('@HELPERS@', '\n'.join(function(source, name) for name in (
            'obor_main_menu_choices', 'obor_main_menu_action')))
        program = program.replace('@SWITCH@', action).replace('@CHECKS@', '\n'.join(checks))
        includes = [engine, ROOT / 'src/port/libretro', ROOT / 'src/glue', engine / 'source',
                    *sorted(p for p in (engine / 'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=' + fixture['engine'], '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-function', '-Wno-unused-parameter',
                 '-fsanitize=pointer-overflow', '-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-no-pie', '-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()): native(program, includes, flags)

    def test_early_screenshot_search_capacity_and_final_calls(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture=load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-shot-cap.json')
        rows=fixture['sources'];revisions={r['revision'] for r in rows}
        self.assertTrue(1 <= len(rows) <= 128);self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision=int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine=Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        source=(engine/'source/utils.c').read_text();checks=[]
        for r in rows:
            self.assertIs(type(r['revision']),int);self.assertIs(type(r['limit']),int)
            self.assertIn(r['limit'],(100,10000));self.assertRegex(r['commit'],r'^[0-9a-f]{40}$')
            self.assertRegex(r['source_sha256'],r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d);'%(r['revision'],r['limit']))
        collisions=fixture['collisions'];self.assertTrue(1 <= len(collisions) <= 16)
        self.assertTrue(all(type(v) is int and 0 <= v <= 10000 for v in collisions))
        program=(Path(__file__).parent/'fixtures/early_shot_cap.c').read_text()
        program=program.replace('@SCREENSHOT@',function(source,'screenshot')).replace('@CHECKS@','\n'.join(checks))
        program=program.replace('@COLLISIONS@',','.join(map(str,collisions)))
        includes=[engine,ROOT/'src/port/libretro',ROOT/'src/glue',engine/'source',
                  *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags=['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
               '-Wno-unused-function','-Wno-unused-parameter','-fsanitize=pointer-overflow',
               '-fno-sanitize-recover=all']
        if sys.platform!='darwin':flags+=['-DLINUX=1','-no-pie']
        with patch.dict(os.environ,sanitizer_environment()):native(program,includes,flags)

    def test_early_new_session_flag_and_level_entry_save_order(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture=load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-new-game.json')
        rows=fixture['sources'];revisions={r['revision'] for r in rows}
        self.assertTrue(1 <= len(rows) <= 128);self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision=int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine=Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        source=(engine/'openbor.c').read_text();checks=[]
        self.assertRegex(source,r'(?m)^int\s+new_game\s*=\s*0;')
        for r in rows:
            self.assertIs(type(r['revision']),int);self.assertIs(type(r['suppress_first_save']),bool)
            self.assertRegex(r['commit'],r'^[0-9a-f]{40}$')
            for digest in r['source_sha256'].values():self.assertRegex(digest,r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d);'%(r['revision'],r['suppress_first_save']))
        program=(Path(__file__).parent/'fixtures/early_new_game.c').read_text()
        program=program.replace('@FUNCTIONS@','\n'.join(function(source,n) for n in ('playlevel','playgame')))
        program=program.replace('@CHECKS@','\n'.join(checks))
        includes=[engine,ROOT/'src/port/libretro',ROOT/'src/glue',engine/'source',
                  *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags=['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
               '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
               '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
               '-Wno-error=misleading-indentation','-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        flags+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ,sanitizer_environment()):native(program,includes,flags)

    def test_early_model_obstacle_idle_rotation_and_forcemap_commands(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture=load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-model-remaining.json')
        rows=fixture['sources'];revisions={row['revision'] for row in rows}
        self.assertTrue(1 <= len(rows) <= 128);self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision=int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine=Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        source=(engine/'openbor.c').read_text();loader=function(source,'load_cached_model')
        cases={}
        for name in ('DRAWMETHOD','FORCEMAP'):
            marker='case CMD_MODEL_'+name+':'
            self.assertEqual(loader.count(marker),1)
            tail=loader.split(marker,1)[1];end=re.search(r'\n[ \t]*case CMD_MODEL_\w+:',tail)
            self.assertIsNotNone(end);cases[name]=marker+tail[:end.start()]
        checks=[]
        for row in rows:
            self.assertIs(type(row['revision']),int);self.assertRegex(row['commit'],r'^[0-9a-f]{40}$')
            self.assertIs(type(row['obstacle']),bool);self.assertIs(type(row['notargetidle']),bool)
            for name in ('rotate','fractional'):
                self.assertIs(type(row[name]),int);self.assertIn(row[name],(0,1))
            checks.append('check(%d,%d,%d,%d,%d);'%(row['revision'],row['obstacle'],row['notargetidle'],row['rotate'],row['fractional']))
        macros='\n'.join(re.search(r'(?m)^#define '+name+r'\([^\n]*',source)[0]
                         for name in ('GET_ARG','GET_ARGP','GET_INT_ARG','GET_FLOAT_ARG'))
        parsers='\n'.join(function(source,n) for n in ('isNumeric','getValidInt','getValidFloat','ParseArgs','findarg','obor_legacy_arg'))
        values=dict(MACROS=macros,PARSERS=parsers,HANDLERS='\n'.join(function(source,n) for n in
                    ('lcmHandleCommandType','lcmHandleCommandAimove')),
                    ORIGINALS=(Path(__file__).parent/'fixtures/early_model_remaining_math.c').read_text(),
                    DRAW_CASE=cases['DRAWMETHOD'],MAP_CASE=cases['FORCEMAP'],CHECKS='\n'.join(checks))
        program=(Path(__file__).parent/'fixtures/early_model_remaining.c').read_text()
        for key,value in values.items():program=program.replace('@'+key+'@',value)
        includes=[engine,ROOT/'src/port/libretro',ROOT/'src/glue',engine/'source',
                  *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags=['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
               '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
               '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
               '-Wno-error=misleading-indentation','-Wno-error=implicit-fallthrough',
               '-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        compiler=shlex.split(os.environ.get('HOST_CC','cc'))
        if 'clang' in subprocess.check_output(compiler+['--version'],text=True,timeout=10).lower():
            flags+=['-Wno-error=single-bit-bitfield-constant-conversion','-Wno-error=pragma-pack']
        flags+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ,sanitizer_environment()):native(program,includes,flags)

    def test_early_background_allocation_reset_and_owned_teardown(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-background-ownership.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertTrue(1 <= len(rows) <= 128)
        self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openbor.c').read_text()
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']),int)
            self.assertRegex(row['commit'],r'^[0-9a-f]{40}$')
            values = []
            for key in ('allocate','reset','release','texture'):
                self.assertIs(type(row[key]),bool)
                values.append(int(row[key]))
            for digest in row['source_sha256'].values():
                self.assertTrue(digest=='absent' or re.fullmatch(r'[0-9a-f]{64}',digest))
            checks.append('check(%d,%d,%d,%d,%d);'%tuple([row['revision'],*values]))
        # Bind the extracted helper to its real, singular load-level call site.
        loader = function(source,'load_level')
        self.assertEqual(loader.count('obor_prepare_background_buffer();'),1)
        program = (Path(__file__).parent/'fixtures/early_background_ownership.c').read_text()
        values = dict(FREE_SCREEN=function((engine/'source/gamelib/screen.c').read_text(),'freescreen'),
                      TEXTURE_FUNCTIONS='\n'.join(function(source,n) for n in ('unload_texture','load_texture')),
                      FUNCTIONS='\n'.join(function(source,n) for n in ('obor_prepare_background_buffer','unload_level')),
                      CHECKS='\n'.join(checks))
        for key,value in values.items():program=program.replace('@'+key+'@',value)
        includes = [engine,ROOT/'src/port/libretro',ROOT/'src/glue',engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
                 '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
                 '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation','-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ,sanitizer_environment()):
            native(program,includes,flags)

    def test_early_background_cache_clear_copy_and_texture_dispatch(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-background-cache.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertTrue(1 <= len(rows) <= 128)
        self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openbor.c').read_text()
        plain = re.findall(r'(?ms)^const s_drawmethod plainmethod\s*=\s*\{.*?^};',source)
        self.assertEqual(len(plain),1)
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']),int)
            self.assertIs(type(row['epoch']),int)
            self.assertTrue(0 <= row['epoch'] <= 5)
            self.assertRegex(row['commit'],r'^[0-9a-f]{40}$')
            self.assertRegex(row['source_sha256'],r'^[0-9a-f]{64}$')
            checks.append('check(%d,%d);'%(row['revision'],row['epoch']))
        fields = ('buffer','cached','paused','rocking','speed','texture','flat','nested','amplitude','count')
        self.assertTrue(1 <= len(fixture['inputs']) <= 128)
        inputs = []
        for row in fixture['inputs']:
            self.assertEqual(set(row),set(fields))
            self.assertTrue(all(type(v) is int and -2 <= v <= 3 for v in row.values()))
            inputs.append('{'+','.join(str(row[k]) for k in fields)+'}')
        program = (Path(__file__).parent/'fixtures/early_background_cache.c').read_text()
        for key,value in dict(PLAIN=plain[0],FUNCTION=function(source,'draw_scrolled_bg'),
                              CHECKS='\n'.join(checks),INPUTS=','.join(inputs)).items():
            program=program.replace('@'+key+'@',value)
        includes = [engine,ROOT/'src/port/libretro',ROOT/'src/glue',engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
                 '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
                 '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation','-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ,sanitizer_environment()):
            native(program,includes,flags)

    def test_early_layer_parsing_fields_loading_and_postload_defaults(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-layer-parsing.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT/'src/engines'/fixture['engine']))
        source = (engine/'openbor.c').read_text()
        parsed = function(source, 'load_level')
        cases = parsed[parsed.index('case CMD_LEVEL_BACKGROUND:'):parsed.index('case CMD_LEVEL_DIRECTION:')]
        plain = re.findall(r'(?ms)^const s_drawmethod plainmethod\s*=\s*\{.*?^};', source)
        self.assertEqual(len(plain), 1)
        helpers = '\n'.join(function(source, name) for name in (
            'isNumeric','getValidInt','getValidFloat','findarg','obor_legacy_arg',
            'obor_level_error','obor_layer_repeat','load_bglayer','load_fglayer',
            'obor_layer_blend','obor_finish_layers'))
        macros = '\n'.join(re.search(r'(?m)^#define '+name+r'\([^\n]*',source)[0]
                             for name in ('GET_ARG','GET_INT_ARG','GET_FLOAT_ARG'))
        start = source.index('#define OBOR_LEVEL_ERROR(')
        macros += '\n'+source[start:source.index('\n\n',start)]
        originals = (Path(__file__).parent/'fixtures/early_layer_parser_math.c').read_text()
        tags = ('background','bglayer','fglayer','water','post')
        references = {tag:re.findall(r'(?m)^static (?:int|void) (reference_'+tag+r'_[0-9]+)\(',originals)
                      for tag in tags}
        checks = []
        for row in rows:
            self.assertIs(type(row['revision']), int)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['load_level_sha256'], r'^[0-9a-f]{64}$')
            for tag in tags:
                self.assertIs(type(row[tag+'_epoch']),int)
                self.assertTrue(0 <= row[tag+'_epoch'] < len(references[tag]))
            checks.append('obor_profile_build=%d;check(%s);' %
                (row['revision'],','.join(str(row[tag+'_epoch']) for tag in tags)))
        inputs = []
        self.assertTrue(1 <= len(fixture['inputs']) <= 256)
        for row in fixture['inputs']:
            self.assertIn(row['command'], ('BACKGROUND','BGLAYER','FGLAYER','WATER'))
            self.assertTrue(2 <= len(row['args']) <= 18)
            self.assertTrue(all(isinstance(s,str) and len(s)<=64 and '\0' not in s for s in row['args']))
            inputs.append('{CMD_LEVEL_%s,%d,{%s}}' % (row['command'],len(row['args']),
                ','.join(json.dumps(word) for word in row['args'])))
        method_fields = ('fillcolor','flag','alpha','remap','flipx','flipy','transbg','fliprotate',
                         'rotate','scalex','scaley','shiftx','centerx','centery')
        layer_fields = ('handle','type','width','height','xratio','zratio','xoffset','zoffset',
                        'xspacing','zspacing','xrepeat','zrepeat','transparency','alpha',
                        'watermode','amplitude','wavelength','wavespeed','bgspeedratio','enabled')
        values = dict(PLAIN=plain[0],HELPERS=helpers,MACROS=macros,CASES=cases,ORIGINALS=originals,
                      INPUTS=','.join(inputs),CHECKS='\n'.join(checks),
                      METHOD_CHECKS='\n'.join('assert(a->%s==b->%s);'%(f,f) for f in method_fields),
                      LAYER_CHECKS='\n'.join('assert(a->%s==b->%s);'%(f,f) for f in layer_fields))
        values.update({tag.upper():','.join(references[tag]) for tag in tags})
        ownership = (Path(__file__).parent/'fixtures/early_screen_output.c').read_text()
        ownership = ownership.replace('@OWNED_FREE@',function((engine/'source/gamelib/screen.c').read_text(),'freescreen'))
        ownership = ownership.replace('@OWNED_LOAD@',function((engine/'source/gamelib/loadimg.c').read_text(),'loadscreen'))
        values['OWNERSHIP'] = ownership
        program = (Path(__file__).parent/'fixtures/early_layer_parsing.c').read_text()
        for key,value in values.items():program=program.replace('@'+key+'@',value)
        includes = [engine, ROOT/'src/port/libretro', ROOT/'src/glue', engine/'source',
                    *sorted(p for p in (engine/'source').iterdir() if p.is_dir())]
        flags = ['-std=gnu11','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD='+fixture['engine'],'-fsigned-char',
                 '-ffunction-sections','-fdata-sections','-Wno-unused-variable','-Wno-unused-function',
                 '-Wno-unused-parameter','-Wno-unused-but-set-variable','-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation','-fsanitize=pointer-overflow','-fno-sanitize-recover=all']
        flags += ['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-DLINUX=1','-no-pie','-Wl,--gc-sections']
        with patch.dict(os.environ, sanitizer_environment()):
            native(program, includes, flags)

    def test_early_water_row_and_palette_contracts(self):
        from historical_water_rows import render_water_rows
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-water-rows.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_water_rows(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O0', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-unused-but-set-variable', '-Wno-implicit-fallthrough',
                '-Wno-sign-compare', '-Wno-misleading-indentation',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_water_entry_remap_key_and_blend_order(self):
        from historical_water_entry import render_water_entry
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent/'fixtures/profile-early-water-entry.json')
        revisions = {r['revision'] for r in fixture['sources']}
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        includes = [engine,engine/'source',*sorted(p for p in (engine/'source').iterdir() if p.is_dir()),
                    ROOT/'src/port/libretro',ROOT/'src/glue']
        with patch.dict(os.environ,sanitizer_environment()):
            native(render_water_entry(engine,fixture),include_dirs=includes,extra_flags=(
                '-std=gnu99','-O0','-DUNIT_TEST=1','-DSAFEALLOC_H=1','-Dstricmp=strcasecmp',
                '-DLIBRETRO=1','-fcommon','-fsigned-char','-fno-sanitize-recover=all',
                '-fno-omit-frame-pointer','-Wno-unused-parameter','-Wno-unused-variable',
                '-Wno-unused-function','-Wno-unused-but-set-variable','-Wno-implicit-fallthrough',
                '-Wno-sign-compare','-Wno-misleading-indentation',
                *(() if sys.platform=='darwin' else ('-no-pie',))))

    def test_early_water_phase_period(self):
        from historical_water_phase import render_water_phase
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-water-phase.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_water_phase(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O0', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-unused-but-set-variable', '-Wno-implicit-fallthrough',
                '-Wno-sign-compare', '-Wno-misleading-indentation',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))


    def test_early_frame_and_draw_guards(self):
        from historical_frame_guards import render_frame_guards
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-frame-guards.json')
        revisions = {r['revision'] for r in fixture['sources']}
        self.assertEqual(len(revisions), len(fixture['sources']))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine, engine / 'source', *sorted(p for p in (engine / 'source').iterdir() if p.is_dir()),
                    ROOT / 'src/port/libretro', ROOT / 'src/glue']
        source = (engine / 'openbor.c').read_text()
        for name in ('getDrawMethod', 'update_frame'):
            body = function(source, name).rstrip('\n')
            self.assertEqual(source.count(body), 1)
            tail = source[source.index(body)+len(body):]
            self.assertRegex(tail, r'^\s*#pragma pop_macro\("assert"\)')
        program = render_frame_guards(engine, ROOT / 'src/port/libretro/libretroport.c', fixture)
        with patch.dict(os.environ, sanitizer_environment()):
            for enabled in (True, False):
                native(program, include_dirs=includes, extra_flags=(
                    '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-DLIBRETRO=1',
                    '-DOBOR_ENGINE_BUILD='+fixture['engine'], '-UNDEBUG' if enabled else '-DNDEBUG',
                    '-fcommon', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                    '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                    '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                    *(() if sys.platform == 'darwin' else ('-no-pie',)), '-lm'))

    def test_early_image_failure_routes(self):
        from historical_image_failures import render_image_failures
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-image-failures.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        for enabled in (True, False):
            with patch.dict(os.environ, sanitizer_environment()):
                native(render_image_failures(engine, ROOT / 'src/port/libretro/libretroport.c', fixture, assertions_enabled=enabled), include_dirs=includes, extra_flags=(
                    '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                    '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                    '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                    '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                    *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_loader_query_plumbing(self):
        from historical_loader_arguments import render_query_windows
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-parser-query.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_query_windows(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_playable_argument_limits(self):
        from historical_playable_models import render_playable_models
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-playable-arguments.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_playable_models(engine, ROOT / 'src/port/libretro/libretroport.c', fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_barstatus_argument_loading(self):
        from historical_loader_arguments import render_barstatus_arguments
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-barstatus-arguments.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_barstatus_arguments(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_level_failure_diagnostics(self):
        from historical_level_errors import render_level_errors
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-level-errors.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_level_errors(engine, ROOT / 'src/port/libretro/libretroport.c', fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_model_failure_diagnostics(self):
        from historical_model_errors import render_model_errors
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-model-errors.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_errors(engine, ROOT / 'src/port/libretro/libretroport.c', fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))



    def test_early_playable_model_validation(self):
        from historical_playable_models import render_playable_models
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-playable-models.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_playable_models(engine, ROOT / 'src/port/libretro/libretroport.c', fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))


    def test_early_menu_frame_and_locked_queue_routing(self):
        from historical_menu_queue import render_menu_queue
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-menu-queue.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_menu_queue(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fcommon', '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))

    def test_early_triangle_probe_requires_bounded_contexts(self):
        import copy
        from historical_early_triangle import render_early_triangle
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-triangle.json')
        for kind in ('duplicate', 'revision', 'capacity', 'angle'):
            invalid = copy.deepcopy(fixture)
            if kind == 'duplicate':
                invalid['sources'].append(copy.deepcopy(invalid['sources'][0]))
            elif kind == 'revision':
                invalid['sources'][0]['revision'] = True
            elif kind == 'capacity':
                invalid['vertex_capacity'] = 1000000
            else:
                invalid['geometry'][0]['rotate'] = 720
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                render_early_triangle(Path('unread-invalid-context'), invalid)

    def test_early_sprite_size_and_encoded_roundtrip(self):
        from test_sprite_encoding import encoding_program
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-triangle.json')
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        code = encoding_program((engine / 'source/gamelib/spritef.c').read_text())
        with patch.dict(os.environ, sanitizer_environment()):
            native(code, include_dirs=(engine / 'source/gamelib',), extra_flags=(
                '-fcommon', '-fno-sanitize-recover=all',
                *(() if sys.platform == 'darwin' else ('-no-pie',))))

    def test_early_triangle_routes_pixels_and_script_entries(self):
        from historical_early_triangle import render_early_triangle
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-triangle.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/scriptlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        units = tuple(str(engine / 'source/gamelib' / (name + '.c'))
                      for name in ('spritex8p16', 'spritex8p32'))
        if (engine / 'source/gamelib/transform.c').is_file():
            units += (str(engine / 'source/gamelib/transform.c'),)
        from native_c_fragments import split_macro_functions
        compile_fixture = load_contract_fixture(Path(__file__).parent/
            'fixtures/profile-early-inverse-transform.json')
        self.assertEqual(compile_fixture['engine'],fixture['engine'])
        colour = (engine/compile_fixture['colour_unit']).read_text()
        with tempfile.TemporaryDirectory(prefix='historical-native-copy-') as temporary:
            copies = []
            for label,code in split_macro_functions(colour,compile_fixture['macro_start'],
                    compile_fixture['macro_end'],compile_fixture['copy_functions']):
                source = Path(temporary)/(label+'.c');source.write_text(code);copies.append(str(source))
            with patch.dict(os.environ, sanitizer_environment()):
                native(render_early_triangle(engine, fixture), include_dirs=includes, extra_flags=(
                    '-std=gnu99', '-O0', '-fcommon', '-DLIBRETRO=1', '-DUNIT_TEST=1', '-Dstricmp=strcasecmp',
                    '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                    '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function', '-Wno-unused-but-set-variable',
                    '-Wno-sign-compare', '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                    *units, *copies, *links))

    def test_early_model_point_domains_and_arithmetic(self):
        from historical_model_points import render_model_points
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-model-points.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['point_bits'], (16, 32))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_model_points(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_counter_range_widths_and_damage(self):
        from historical_counter_range import render_counter_range
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-counter-range.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['flag_bits'], (8, 16))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_counter_range(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_quake_widths_defaults_counter_and_background(self):
        from historical_camera import render_camera_quake
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-camera-quake.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(row['frame_bits'], (8, 16))
            self.assertIn(row['repeat_bits'], (8, 16))
            self.assertEqual(row['count_bits'], row['repeat_bits'])
            self.assertEqual(row['amplitude_bits'], row['repeat_bits'])
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        includes = [engine / name for name in ('', 'source', 'source/gamelib', 'source/gfxlib',
                    'source/scriptlib', 'source/preprocessorlib', 'source/randlib', 'source/ramlib')]
        includes += [ROOT / 'src/port/libretro', ROOT / 'src/glue']
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_camera_quake(engine, fixture), include_dirs=includes, extra_flags=(
                '-std=gnu99', '-O1', '-DUNIT_TEST=1', '-DSAFEALLOC_H=1', '-Dstricmp=strcasecmp',
                '-fsigned-char', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-unused-function',
                '-Wno-sign-compare', '-Wno-misleading-indentation', *links))

    def test_early_entity_camera_origin_with_and_without_level(self):
        from historical_camera import render_camera_render_origin
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-early-camera-render-origin.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertEqual(row['offset_without_level'], row['revision'] < 3255)
            self.assertEqual(row['graphics_adjustment'], row['revision'] >= 3328)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        links = () if sys.platform == 'darwin' else ('-no-pie',)
        with patch.dict(os.environ, sanitizer_environment()):
            native(render_camera_render_origin(engine, rows), extra_flags=(
                '-O1', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', *links))

    def test_attack_drop_defaults_match_each_source_profile(self):
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-attack-drop-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        definitions = []
        constant_sets = []
        names = ['normal', 'blast', 'kill', 'check_lost', 'kill_all_enemies', 'time_over']
        pattern = (r'attack\.dropv\[0\]\s*=[^;]+;\s*'
                   r'attack\.dropv\[1\]\s*=[^;]+;\s*attack\.dropv\[2\]\s*=[^;]+;')
        for engine in ('3741', '3842'):
            source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text()
            header = (ROOT / 'src/engines' / engine / 'openbor.h').read_text()
            constant_sets.append('\n'.join(re.search(r'^#define\s+'+name+r'\b[^\n]*',
                header, re.M)[0] for name in ('ATK_NORMAL', 'ATK_BLAST', 'ATK_FREEZE',
                'ATK_STEAL', 'TYPE_ITEM', 'TYPE_ENEMY', 'GAME_SPEED')))
            model = function(source, 'load_cached_model')
            blocks = re.findall(pattern, model)
            self.assertEqual(len(blocks), 2)
            for name in names[2:]:
                found = re.findall(pattern, function(source, name))
                if engine == '3842' and name == 'check_lost':
                    # The later engine splits pit/lifespan callers. The
                    # earlier profiles enter the first branch for both.
                    self.assertEqual(len(found), 2)
                    self.assertEqual(found[0], found[1])
                    found = found[:1]
                self.assertEqual(len(found), 1)
                blocks += found
            for name, block in zip(names, blocks):
                definitions.append('static s_attack drop_'+engine+'_'+name+
                    '(void) {s_attack attack=emptyattack;'+block+'return attack;}')
            smartbomb = function(source, 'lcmHandleCommandSmartbomb')
            for helper in ('obor_profile_attack_short_value',):
                if helper+'(' in smartbomb:
                    renamed = helper+'_'+engine
                    definitions.append(function(header, helper).replace(helper+'(', renamed+'(', 1))
                    smartbomb = smartbomb.replace(helper+'(', renamed+'(')
            definitions.append(smartbomb.replace('lcmHandleCommandSmartbomb', 'smartbomb_'+engine, 1))
        self.assertEqual(constant_sets[0], constant_sets[1])
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        contexts = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            contexts.append('{%d,%d,smartbomb_%s,{%s}}' % (
                row['revision'], row['configured_drop'], row['engine'],
                ','.join('drop_'+row['engine']+'_'+name for name in names)))
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Attack defaults revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
@CONSTANTS@
typedef struct {float dropv[3];int attack_force,attack_type,attack_drop,blast,freeze,forcemap,steal,freezetime;} s_attack;
typedef struct {s_attack *smartbomb;int type,dofreeze;} s_model;
typedef struct {char *args[5];} ArgList;
#define GET_ARGP(i) (arglist->args[i])
static s_attack emptyattack;
static float default_model_dropv[3];
static void shutdown(int code,const char *fmt,const char *filename) {(void)code;(void)fmt;(void)filename;abort();}
@DEFINITIONS@
int main(void) {
 const struct {unsigned revision;int configured;void (*smartbomb)(ArgList*,s_model*,char*);s_attack (*drop[6])(void);} rows[]={@ROWS@};
 const float defaults[][3]={{3.0f,1.2f,0.0f},{9.0f,-2.0f,4.0f},{-1.0f,0.375f,-7.0f}};
 for(unsigned r=0;r<sizeof(rows)/sizeof(*rows);++r) {
  obor_profile_build=rows[r].revision;
  for(unsigned d=0;d<sizeof(defaults)/sizeof(*defaults);++d) {
   memcpy(default_model_dropv,defaults[d],sizeof(default_model_dropv));
   emptyattack=(s_attack){.dropv={11,12,13}};
   for(unsigned kind=0;kind<6;++kind) {
    ++test_case;s_attack attack=rows[r].drop[kind]();
    assert(attack.dropv[0]==(rows[r].configured?defaults[d][0]:3.0f));
    assert(attack.dropv[1]==(rows[r].configured?(kind==1?defaults[d][1]*2.083f:defaults[d][1]):(kind==1?2.5f:1.2f)));
    assert(attack.dropv[2]==(kind==1?0.0f:rows[r].configured?defaults[d][2]:0.0f));
   }
   const int types[]={ATK_NORMAL,ATK_BLAST,ATK_FREEZE,ATK_STEAL};
   for(int t=0;t<4;++t)for(int item=0;item<2;++item) {
    int type=types[t];
    ++test_case;char number[8];snprintf(number,sizeof(number),"%d",type);
    ArgList args={{"smartbomb","17",number,"2","4"}};
    s_model model={.type=item?TYPE_ITEM:TYPE_ENEMY};rows[r].smartbomb(&args,&model,"fixture");
    s_attack *attack=model.smartbomb;assert(attack);
    assert(attack->dropv[0]==(rows[r].configured?defaults[d][0]:3.0f));
    assert(attack->dropv[1]==(rows[r].configured?(type==ATK_BLAST?defaults[d][1]*2.083f:defaults[d][1]):(type==ATK_BLAST?2.5f:1.2f)));
    assert(attack->dropv[2]==13 && attack->attack_force==17 && attack->attack_type==type);
    assert(attack->blast==(type==ATK_BLAST) && attack->freeze==(type==ATK_FREEZE));
    assert(attack->steal==(type==ATK_STEAL) && attack->attack_drop==(type!=ATK_FREEZE));
    assert(model.dofreeze==(item?0:2) && attack->freezetime==(item?2:4)*GAME_SPEED);
    free(attack);
   }
  }
 }
 assert(test_case==sizeof(rows)/sizeof(*rows)*42);return 0;
}
'''.replace('@DEFINITIONS@', '\n'.join(definitions)).replace('@ROWS@', ','.join(contexts)).replace('@CONSTANTS@', constant_sets[0])
        with patch.dict(os.environ, sanitizer_environment()):
            native(program)

    def test_difficulty_menu_paging_matches_each_source_profile(self):
        from historical_difficulty_menu import render_difficulty_menu
        from native_sanitizers import sanitizer_environment
        from unittest.mock import patch
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-difficulty-menu-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
        engines = {e: ROOT / 'src/engines' / e for e in ('3741', '3842')}
        for engine in engines:
            with self.subTest(engine=engine), patch.dict(os.environ, sanitizer_environment()):
                native(render_difficulty_menu(engines,
                    [row for row in rows if row['engine'] == engine]))

    def test_level_table_and_stream_cleanup_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-level-table-cleanup.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        script = (root / 'openborscript.c').read_text()
        initializer = function(source, 'obor_level_fixed_tables_initialize') if 'obor_level_fixed_tables_initialize' in source else 'static int obor_level_fixed_tables_initialize(s_level *lv) {(void)lv;return 1;}'
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d);' % (
                row['revision'], row['legacy_fixed_tables'], row['clears_level_streams']))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Level cleanup: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
enum {R_LEVEL=1,R_TABLE,R_BLEND,R_TEXT,R_PIXELS,R_STREAM,R_SPAWN,R_CACHE,R_SCRIPT,R_NAME};
static struct {void *pointer;int role,live,cleared;} owned[1024];
static int owned_count,phase,in_destructor,clear_calls,clear_streams,fail_allocation=-1,init_calls;
static s_level *active_level;
static s_screen background_storage,*background=&background_storage;
static s_filestream stream_storage[50],*filestreams=stream_storage;
static int numfilestreams=50;
static int filled[50],factory_calls,factory_failure;
int pixelformat=PIXEL_8;
int obor_profile_blend_count(void) {return MAX_BLENDINGS;}
static void *take(size_t bytes,int role) {
 assert(bytes && bytes<=1024*1024 && owned_count<1024);
 void *p=calloc(1,bytes);assert(p);owned[owned_count].pointer=p;
 owned[owned_count].role=role;owned[owned_count].live=1;owned[owned_count].cleared=0;
 ++owned_count;return p;
}
static int live_role(int role) {
 int n=0;for(int i=0;i<owned_count;++i)n+=owned[i].live && owned[i].role==role;return n;
}
static void *initialize_calloc(size_t n,size_t bytes) {
 int call=init_calls++;if(call==fail_allocation)return NULL;
 assert(n && bytes && n<=1024*1024/bytes);return take(n*bytes,R_TABLE);
}
static void release(void *p) {
 if(!p)return;
 int index=-1;for(int i=0;i<owned_count;++i)if(owned[i].pointer==p && owned[i].live){index=i;break;}
 assert(index>=0);int role=owned[index].role;
 if(in_destructor) {
  int next=role==R_BLEND?0:role==R_PIXELS?1:role==R_TEXT?2:role==R_STREAM?3:
   role==R_SPAWN?5:role==R_SCRIPT || role==R_NAME || role==R_CACHE?6:role==R_TABLE?7:8;
  assert(next>=phase);phase=next;
  if(role==R_SPAWN){s_spawn_script_list_node *node=p;assert(!node->next && !node->spawn_script);}
  if(role==R_CACHE){s_spawn_script_cache_node *node=p;assert(!node->next && !node->filename && !node->cached_spawn_script);}
  if(role==R_SCRIPT)assert(owned[index].cleared);
 }
 owned[index].live=0;free(p);
}
void Script_Clear(Script *script,int localclear) {
 assert(in_destructor && localclear==2);
 if(clear_calls<5) {
  Script *slots[]={&active_level->update_script,&active_level->updated_script,&active_level->key_script,
   &active_level->level_script,&active_level->endlevel_script};
  assert(script==slots[clear_calls] && phase<=4);phase=4;
  assert(!live_role(R_BLEND) && !live_role(R_PIXELS) && !live_role(R_TEXT));
  for(int i=0;i<50;++i) {
   assert(filestreams[i].pos==i%5 && filestreams[i].size==(size_t)(17+i));
   assert(!!filestreams[i].buf==(filled[i] && !clear_streams));
   assert(filestreams[i].obor_capacity==(size_t)(filled[i] && !clear_streams?32:0));
  }
  if(obor_profile_build<3537)for(int i=0;i<50;++i){
   assert(!active_level->obor_legacy_filestreams[i].buf && !active_level->obor_legacy_filestreams[i].obor_capacity);
   assert(active_level->obor_legacy_filestreams[i].pos==i%5 && active_level->obor_legacy_filestreams[i].size==(size_t)(17+i));
  }
 } else {
  assert(phase<=6);phase=6;int found=0;
  for(int i=0;i<owned_count;++i)if(owned[i].pointer==script && owned[i].live && owned[i].role==R_SCRIPT) {
   assert(!owned[i].cleared);owned[i].cleared=1;++found;
  }
  assert(found==1);
 }
 ++clear_calls;
}
static unsigned char *table_factory(unsigned char *palette) {
 assert(palette);int call=factory_calls++;
 return call==factory_failure?NULL:take(16,R_BLEND);
}
static unsigned char *(*factories[OBOR_BLEND_STORAGE])(unsigned char*)={
 table_factory,table_factory,table_factory,table_factory,table_factory,table_factory,table_factory};
#define blending_table_functions factories
#define calloc initialize_calloc
#define free release
@TEXT_INITIALIZER@
@TABLE_INITIALIZER@
@CREATOR@
@STREAM_CLEAR@
@FREE_LEVEL@
static void begin(int stream_mode) {
 assert(!in_destructor);owned_count=phase=clear_calls=init_calls=0;fail_allocation=-1;
 memset(stream_storage,0,sizeof(stream_storage));memset(filled,0,sizeof(filled));
 for(int i=0;i<50;++i) {
  filestreams[i].pos=i%5;filestreams[i].size=17+i;
  filled[i]=stream_mode==2 || (stream_mode==1 && (i==0 || i==49));
  if(filled[i]){filestreams[i].buf=take(32,R_STREAM);strcpy(filestreams[i].buf,"stream");filestreams[i].obor_capacity=32;}
 }
 active_level=take(sizeof(*active_level),R_LEVEL);
 if(obor_profile_build<3537)for(int i=0;i<50;++i){
  s_filestream *slot=active_level->obor_legacy_filestreams+i;slot->pos=i%5;slot->size=17+i;
  if(filled[i]){slot->buf=take(32,R_STREAM);strcpy(slot->buf,"owned-level-stream");slot->obor_capacity=32;}
 }
}
static void finish(int expected_caches) {
 in_destructor=1;free_level(active_level);in_destructor=0;active_level=NULL;
 assert(clear_calls==5+expected_caches && !live_role(R_LEVEL) && !live_role(R_TABLE));
 assert(!live_role(R_BLEND) && !live_role(R_TEXT) && !live_role(R_PIXELS));
 assert(!live_role(R_SPAWN) && !live_role(R_CACHE) && !live_role(R_SCRIPT) && !live_role(R_NAME));
 for(int i=0;i<50;++i){release(filestreams[i].buf);filestreams[i].buf=NULL;}
 for(int i=0;i<owned_count;++i)assert(!owned[i].live);
}
static void check(int fixed,int stream_boundary) {
 clear_streams=stream_boundary;
 int palettes[]={0,1,39,40,47};
 for(int count=0;count<(fixed?4:5);++count)for(int streams=0;streams<3;++streams)
 for(int spawns=0;spawns<2;++spawns)for(int caches=0;caches<2;++caches) {
  ++test_case;begin(streams);s_level *lv=active_level;lv->numpalettes=palettes[count];
  int palette_slots=fixed?40:lv->numpalettes;
  if(palette_slots){lv->palettes=take(palette_slots*sizeof(*lv->palettes),R_TABLE);lv->blendings=take(palette_slots*sizeof(*lv->blendings),R_TABLE);}
  if(lv->numpalettes) {
   lv->blendings[0][0]=take(16,R_BLEND);
   if(lv->numpalettes>1)lv->blendings[lv->numpalettes-1][2]=take(16,R_BLEND);
  }
  if(fixed) {
   if(lv->numpalettes<40) {
    factory_calls=0;factory_failure=3;
    assert(!create_blending_tables(lv->palettes[lv->numpalettes],lv->blendings[lv->numpalettes],NULL));
    assert(factory_calls==4 && lv->blendings[lv->numpalettes][0] && lv->blendings[lv->numpalettes][2]);
   }
   lv->blendings[39][5]=take(16,R_BLEND);
  }
  lv->numlayers=4;lv->layers=take(4*sizeof(*lv->layers),R_TABLE);
  lv->layers[1].gfx.handle=take(16,R_PIXELS);lv->layers[2].gfx.handle=background;
  lv->numtextobjs=fixed?50:3;lv->textobjs=take(lv->numtextobjs*sizeof(*lv->textobjs),R_TABLE);
  lv->textobjs[0].text=take(16,R_TEXT);lv->textobjs[lv->numtextobjs-1].text=take(16,R_TEXT);
  lv->numspawns=spawns;int spawn_slots=fixed?600:spawns;
  if(spawn_slots)lv->spawnpoints=take(spawn_slots*sizeof(*lv->spawnpoints),R_TABLE);
  Script *cached=NULL;
  if(caches)for(int c=0;c<2;++c) {
   s_spawn_script_cache_node *node=take(sizeof(*node),R_CACHE);
   node->cached_spawn_script=take(sizeof(Script),R_SCRIPT);node->filename=take(16,R_NAME);
   strcpy(node->filename,"script");node->next=lv->spawn_script_cache_head;lv->spawn_script_cache_head=node;cached=node->cached_spawn_script;
  }
  if(spawns)for(int entry=0;entry<(fixed?2:1);++entry) {
   int index=entry?599:0;
   for(int c=0;c<2;++c) {
    s_spawn_script_list_node *node=take(sizeof(*node),R_SPAWN);node->spawn_script=cached;
    node->next=lv->spawnpoints[index].spawn_script_list_head;lv->spawnpoints[index].spawn_script_list_head=node;
   }
  }
  lv->layersref=take(sizeof(*lv->layersref),R_TABLE);
  lv->panels=take(sizeof(*lv->panels),R_TABLE);lv->frontpanels=take(sizeof(*lv->frontpanels),R_TABLE);
  lv->bglayers=take(sizeof(*lv->bglayers),R_TABLE);lv->fglayers=take(sizeof(*lv->fglayers),R_TABLE);
  lv->genericlayers=take(sizeof(*lv->genericlayers),R_TABLE);lv->waters=take(sizeof(*lv->waters),R_TABLE);
  lv->holes=take(sizeof(*lv->holes),R_TABLE);lv->walls=take(sizeof(*lv->walls),R_TABLE);
  finish(caches?2:0);
 }
 /* Allocation refusals exercise only the new constructor. Original fixed
    records had these slots inside their already allocated level object. */
 if(fixed)for(int failure=0;failure<4;++failure) {
  ++test_case;begin(1);fail_allocation=failure;
  assert(!(obor_textobjs_initialize(active_level) && obor_level_fixed_tables_initialize(active_level)));
  fail_allocation=-1;finish(0);
 }
 ++test_case;begin(1);
 assert(obor_textobjs_initialize(active_level) && obor_level_fixed_tables_initialize(active_level));
 assert(!!active_level->palettes==fixed && !!active_level->blendings==fixed && !!active_level->spawnpoints==fixed);
 assert(active_level->numtextobjs==(fixed?50:0) && !active_level->numpalettes && !active_level->numspawns);
 int calls=init_calls;assert(obor_level_fixed_tables_initialize(active_level) && calls==init_calls);finish(0);
}
int main(void) {@CHECKS@assert(test_case==@CASE_COUNT@);return 0;}
'''.replace('@TEXT_INITIALIZER@', function(source, 'obor_textobjs_initialize'))
           .replace('@TABLE_INITIALIZER@', initializer).replace('@CREATOR@', function(source, 'create_blending_tables'))
           .replace('@STREAM_CLEAR@', function(script, 'obor_filestream_level_clear') + '\n' +
                    (function(source, 'obor_filestream_release_level') if 'obor_filestream_release_level' in source else ''))
           .replace('@FREE_LEVEL@', function(source, 'free_level')).replace('@CHECKS@', '\n'.join(checks))
           .replace('@CASE_COUNT@', str(sum(53 if row['legacy_fixed_tables'] else 61 for row in rows))), includes, flags)

    def test_layer_reference_routing_and_absence_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-layer-reference-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        script = (root / 'openborscript.c').read_text()
        loader = function(source, 'load_level')
        start = loader.index('if(level->numlayers) {')
        brace = loader.index('{', start)
        wrapper = function('void selected(void) ' + loader[brace:], 'selected')
        binding = loader[start:brace] + wrapper[wrapper.index('{'):]
        helpers = '\n'.join(function(source, n) for n in ('obor_layer_encode', 'obor_layer_decode')) if 'obor_layer_encode' in source else ''
        enum = re.search(r'enum getlt_enum\s*\{[\s\S]*?\};', script)
        memory_error = re.search(r'static const char\* E_OUT_OF_MEMORY\s*=\s*"[^"\n]*";', source)
        self.assertIsNotNone(enum)
        self.assertIsNotNone(memory_error)
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for key in ('load_level_normalized_sha256', 'layer_lookup_normalized_sha256', 'layer_enum_normalized_sha256'):
                self.assertRegex(row[key], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d);' % (
                row['revision'], row['legacy_frontpanel_destination'], row['preserve_absent_layers']))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation', '-Wno-error=implicit-fallthrough']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Layer reference: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
static s_level storage,*level=&storage;
static s_screen background_storage={.width=64,.height=32},*background;
static int (*panels)[3],*order,panelcount=2,frontpanels_loaded,panel_width,panel_height;
static char *errormessage;
@MEMORY_ERROR@
static void load_layer_service(char *name,int index) {
 assert(!name && index>=0 && index<level->numlayers);
}
#define load_layer load_layer_service
@HELPERS@
@ENUM@
@GETLAYER@
static int bind_layers(void) {
 int i,j;s_layer *bgl;s_drawmethod *dm;
 if(0)goto lCleanup;
 @BINDING@
 return 1;
lCleanup:return 0;
}
static void reset(void) {
 free(level->layers);free(level->layersref);free(level->panels);
 free(level->frontpanels);free(level->bglayers);free(level->fglayers);
 free(level->genericlayers);free(level->waters);free(panels);free(order);
 memset(level,0,sizeof(*level));panels=NULL;order=NULL;errormessage=NULL;
 frontpanels_loaded=panel_width=panel_height=0;background=NULL;
}
static int append(bgloldtype kind) {
 int index=level->numlayers++;assert(index>=0 && index<64);
 s_layer *p=level->layers+index;p->oldtype=kind;p->enabled=1;
 p->width=64+index;p->height=32+index;return index;
}
static void oracle(int legacy_route,int preserve_absent) {
 int maps[_glt_the_end][100],counts[_glt_the_end]={0};
 for(int t=0;t<_glt_the_end;++t)for(int i=0;i<100;++i)maps[t][i]=-1;
 s_layer expected[128];memset(expected,0,sizeof(expected));int n=0;
 /* The authored input records already went through the native normalization
    pass. This independent model uses the original direct-pointer ordering. */
 for(int i=0;i<level->numlayers;++i)if(level->layers[i].oldtype==bgt_background) {
  expected[n]=level->layers[i];maps[_glt_background][0]=n++;
 }
 for(int i=0;i<level->numlayers;++i) {
  s_layer *p=&level->layers[i];if(p->oldtype==bgt_panel || p->oldtype==bgt_background)continue;
  expected[n]=*p;
  int type=-1;
  if(p->oldtype==bgt_bglayer)type=_glt_bglayer;
  if(p->oldtype==bgt_fglayer)type=_glt_fglayer;
  if(p->oldtype==bgt_generic)type=_glt_generic;
  if(p->oldtype==bgt_water)type=_glt_water;
  if(type>=0)maps[type][counts[type]++]=n;
  if(p->oldtype==bgt_frontpanel) {
   int index=counts[_glt_frontpanel]++;
   expected[n].xoffset=index*p->width;expected[n].xspacing=(frontpanels_loaded-1)*p->width;
   maps[legacy_route?_glt_bglayer:_glt_frontpanel][index]=n;
  }
  ++n;
 }
 counts[_glt_neon]=counts[_glt_panel]=counts[_glt_screen]=level->numpanels;
 for(int i=0;i<level->numpanels;++i)for(int j=0;j<3;++j)if(panels[order[i]][j]) {
  expected[n]=level->layers[panels[order[i]][j]];expected[n].xoffset=panel_width*i;
  maps[j==0?_glt_panel:j==1?_glt_neon:_glt_screen][i]=n++;
 }
 assert(n>0 && level->numlayersref==n && !memcmp(level->layersref,expected,n*sizeof(*expected)));
 assert(level->numbglayers==counts[_glt_bglayer] && level->numfglayers==counts[_glt_fglayer]);
 assert(level->numfrontpanels==counts[_glt_frontpanel] && level->numgenericlayers==counts[_glt_generic]);
 assert(level->numwaters==counts[_glt_water]);
 for(int type=0;type<_glt_the_end;++type) {
  int indices[]={-1,0,counts[type]-1,counts[type],counts[type]+1};
  for(unsigned k=0;k<sizeof(indices)/sizeof(*indices);++k) {
   int index=indices[k],valid=type==_glt_background || (index>=0 && index<counts[type]);
   int ref=valid?maps[type][type==_glt_background?0:index]:-1;
   if(valid && ref<0 && !preserve_absent)ref=0;
   s_layer *wanted=ref<0?NULL:level->layersref+ref,*actual=_getlayer(type,index);
   assert(actual==wanted);
   if(actual) {
    int old=actual->xoffset,mark=1000+type*13+index;actual->xoffset=mark;
    assert(level->layersref[ref].xoffset==mark);
    for(int other=0;other<_glt_the_end;++other) {
     s_layer *alias=_getlayer(other,0);if(alias==actual)assert(alias->xoffset==mark);
    }
    actual->xoffset=old;
   }
  }
 }
 assert(!_getlayer(_glt_the_end,0));
 if(legacy_route)for(int i=0;i<level->numfrontpanels;++i)assert(!level->frontpanels[i]);
}
static void check(int legacy_route,int preserve_absent) {
 static const bgloldtype routes[6][4]={
  {bgt_bglayer,bgt_frontpanel},{bgt_frontpanel,bgt_bglayer},
  {bgt_bglayer,bgt_bglayer,bgt_frontpanel},{bgt_frontpanel,bgt_frontpanel,bgt_bglayer},
  {bgt_bglayer,bgt_frontpanel,bgt_bglayer,bgt_frontpanel},
  {bgt_frontpanel,bgt_bglayer,bgt_bglayer,bgt_frontpanel}};
 static const int lengths[]={2,2,3,3,4,4};
 for(int has_bg=0;has_bg<2;++has_bg)for(int aux=0;aux<4;++aux)
 for(int route=0;route<6;++route)for(int arrangement=0;arrangement<4;++arrangement) {
  ++test_case;reset();level->layers=calloc(64,sizeof(*level->layers));assert(level->layers);
  if(has_bg){background=&background_storage;append(bgt_background);}
  else level->numlayers=1; /* Native panel parser reserves an empty first layer. */
  panels=calloc(2,sizeof(*panels));assert(panels);
  for(int i=0;i<2;++i) {
   panels[i][0]=append(bgt_panel);int mask=i?((aux&1)<<1)|((aux&2)>>1):aux;
   if(mask&1){panels[i][1]=append(bgt_panel);level->layers[panels[i][1]].neon=1;}
   if(mask&2)panels[i][2]=append(bgt_panel);
  }
  for(int i=0;i<lengths[route];++i){append(routes[route][i]);if(routes[route][i]==bgt_frontpanel)++frontpanels_loaded;}
  append(bgt_fglayer);append(bgt_generic);append(bgt_water);
  level->numpanels=arrangement?2:1;
  order=calloc(level->numpanels,sizeof(*order));level->panels=calloc(level->numpanels,sizeof(*level->panels));assert(order && level->panels);
  if(arrangement==2)order[1]=1;
  if(arrangement==3)order[0]=1;
  assert(bind_layers() && !errormessage);oracle(legacy_route,preserve_absent);
 }
 reset();
}
int main(void) {@CHECKS@assert(test_case==@CASE_COUNT@);return 0;}
'''.replace('@MEMORY_ERROR@', memory_error[0]).replace('@HELPERS@', helpers)
           .replace('@ENUM@', enum[0]).replace('@GETLAYER@', function(script, '_getlayer'))
           .replace('@BINDING@', binding).replace('@CHECKS@', '\n'.join(checks))
           .replace('@CASE_COUNT@', str(len(rows)*192)), includes, flags)

    def test_level_loading_caps_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-level-loading-caps.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        loader = function(source, 'load_level')
        selected = []
        for first, following in (
                ('BACKGROUND', 'WATER'), ('WATER', 'DIRECTION'),
                ('FRONTPANEL', 'STAGENUMBER'), ('ORDER', 'HOLE'),
                ('HOLE', 'WALL'), ('WALL', 'PALETTE'),
                ('PALETTE', 'UPDATESCRIPT'), ('AT', None)):
            start = loader.index('case CMD_LEVEL_' + first + ':')
            end = loader.index('case CMD_LEVEL_' + following + ':', start) if following else loader.index('default:', start)
            selected.append(loader[start:end])
        plain = re.search(r'const s_drawmethod plainmethod\s*=\s*\{[\s\S]*?\};', source)
        self.assertIsNotNone(plain)
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['load_level_normalized_sha256'], r'^[0-9a-f]{64}$')
            caps = row['declared_limit_constants']
            self.assertEqual(caps, dict(LAYERS=100, PANELS=100, HOLES=40, WALLS=40, PALETTES=40, SPAWNS=600))
            if row['legacy_fixed_caps']:
                self.assertEqual(len(row['guards']), 9)
                self.assertIn('LEVEL_MAX_PANELS', row['order_loop'])
            else:
                self.assertEqual(row['guards'], [])
                self.assertNotIn('LEVEL_MAX_PANELS', row['order_loop'])
            checks.append('obor_profile_build=%d;check(%s);' % (row['revision'], ','.join(
                [str(int(row['legacy_fixed_caps']))] + [str(caps[k]) for k in
                ('LAYERS', 'PANELS', 'HOLES', 'WALLS', 'PALETTES', 'SPAWNS')] + [str(int(row['independent_optional_panels']))])))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack', '-Wno-error=single-bit-bitfield-constant-conversion'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <limits.h>
#include "openbor.h"
#include "commands.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Level caps: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
static s_level storage,*level=&storage;
static int (*panels)[3],*order,panelcount,frontpanels_loaded;
static int PLAYER_MIN_Z=160,PLAYER_MAX_Z=232;
static s_spawn_entry next;
static char arguments[24][1024],bgPath[128],*errormessage;
static int allocations,layer_calls,layer_indices[8],image_calls,palette_calls,blend_calls;
static int holesprite=1,blendfx_is_set=1,blendfx[OBOR_BLEND_STORAGE];
int pixelformat=PIXEL_8;
int obor_profile_blend_count(void) {return MAX_BLENDINGS;}
@PLAIN@
static void *bounded_realloc(void *old,size_t size) {
 assert(size && size<=1024*1024);++allocations;
 void *out=realloc(old,size);assert(out);return out;
}
/* Retain the header's actual realloc-and-zero macro; bound its test service. */
#define realloc bounded_realloc
#undef GET_ARG
#undef GET_INT_ARG
#undef GET_FLOAT_ARG
#define GET_ARG(n) (arguments[(n)])
#define GET_INT_ARG(n) (atoi(GET_ARG(n)))
#define GET_FLOAT_ARG(n) (strtof(GET_ARG(n),NULL))
#ifndef MIN_INT
#define MIN_INT INT_MIN
#endif
#define NaN 0xAAAAAAAA
#define stricmp strcasecmp
static void layer_service(char *name,int index) {
 assert(*name && index==level->numlayers && layer_calls<8);
 layer_indices[layer_calls++]=index;
}
static int image_service(void) {++image_calls;return 17;}
static int palette_service(unsigned char *palette,char *name) {
 assert(*name && palette==level->palettes[level->numpalettes]);
 ++palette_calls;palette[0]=0x4a;return 1;
}
static int blending_service(unsigned char *palette,unsigned char **tables,int *usemap) {
 assert(palette[0]==0x4a && tables==level->blendings[level->numpalettes]);
 for(int i=0;i<OBOR_BLEND_COUNT;++i)assert(usemap[i]==0);
 ++blend_calls;return 1;
}
#define load_layer layer_service
#undef testpackfile
#define testpackfile(...) 1
#define loadsprite(...) image_service()
#define load_palette palette_service
#define create_blending_tables blending_service
static int command(levelCommands cmd) {
 int i=0,j=0,usemap[OBOR_BLEND_STORAGE]={0};char *value;
 s_layer *bgl;s_drawmethod *dm;
 switch(cmd) {@CASES@ default:assert(0);}
 return 1;
lCleanup:return 0;
}
static void reset(void) {
 free(level->layers);free(level->panels);free(level->holes);free(level->walls);
 free(level->palettes);free(level->blendings);free(level->spawnpoints);free(panels);free(order);
 memset(level,0,sizeof(*level));memset(&next,0,sizeof(next));
 panels=NULL;order=NULL;panelcount=frontpanels_loaded=0;
 memset(arguments,0,sizeof(arguments));*bgPath=0;errormessage=NULL;
 allocations=layer_calls=image_calls=palette_calls=blend_calls=0;holesprite=1;
}
static void order_step(int fixed,int limit,const char *text) {
 int initial=level->numpanels,expected=initial,accepted=0,bad=0;
 for(int k=0;text[k] && (!fixed || expected<limit);++k) {
  int c=(unsigned char)text[k];
  if(!((c>='A' && c<='Z')||(c>='a' && c<='z'))){bad=1;break;}
  ++expected;++accepted;
 }
 strcpy(arguments[1],text);allocations=0;errormessage=NULL;
 assert(command(CMD_LEVEL_ORDER)==!bad && level->numpanels==expected);
 assert(allocations==accepted*2);
 assert(!!errormessage==bad);
 if(bad)assert(!strcmp(errormessage,"Illegal character in panel order!"));
 for(int k=0;k<accepted;++k) {
  int c=(unsigned char)text[k];int index=c>='a'?c-'a':c-'A';
  assert(order[initial+k]==index);
  for(int j=0;j<3;++j)assert(!level->panels[initial+k][j]);
 }
}
static void check(int fixed,int layer_limit,int panel_limit,int hole_limit,int wall_limit,int palette_limit,int spawn_limit,int independent_panels) {
 const levelCommands layer_commands[]={CMD_LEVEL_BACKGROUND,CMD_LEVEL_BGLAYER,CMD_LEVEL_LAYER,
  CMD_LEVEL_FGLAYER,CMD_LEVEL_WATER,CMD_LEVEL_PANEL,CMD_LEVEL_FRONTPANEL};
 const int layer_counts[]={0,1,layer_limit-3,layer_limit-2,layer_limit-1,layer_limit,layer_limit+1};
 for(unsigned cmd_index=0;cmd_index<sizeof(layer_commands)/sizeof(*layer_commands);++cmd_index)
 for(unsigned v=0;v<sizeof(layer_counts)/sizeof(*layer_counts);++v)
 for(int aux=0;aux<(layer_commands[cmd_index]==CMD_LEVEL_PANEL?4:1);++aux) {
  ++test_case;reset();levelCommands cmd=layer_commands[cmd_index];
  int initial=layer_counts[v],is_panel=cmd==CMD_LEVEL_PANEL || cmd==CMD_LEVEL_FRONTPANEL;
  level->numlayers=initial;if(initial){level->layers=calloc(initial,sizeof(*level->layers));assert(level->layers);}
  strcpy(arguments[1],"image");
  if(is_panel){strcpy(arguments[2],aux&1?"neon":"none");strcpy(arguments[3],aux&2?"screen":"none");}
  int screen=(aux&2) && (independent_panels || (aux&1));
  int expected=initial,added=0,requested=1+!!(aux&1)+!!screen;
  int first=initial?initial:is_panel?1:0;
  if(is_panel && !initial)expected=1;
  while(added<requested && (!fixed || expected<layer_limit)){++expected;++added;}
  int allowed=added==requested;
  assert(command(cmd)==allowed && level->numlayers==expected);
  assert(!!errormessage==!allowed);
  if(!allowed)assert(!strcmp(errormessage,"Too many layers in level (check LEVEL_MAX_LAYERS)!"));
  assert(layer_calls==(cmd==CMD_LEVEL_BACKGROUND?0:added));
  for(int j=0;j<layer_calls;++j)assert(layer_indices[j]==first+j);
  if(!added)assert(!allocations);
  if(cmd==CMD_LEVEL_PANEL) {
   assert(panelcount==!!added);
   if(added) {
    assert(panels[0][0]==first);
    assert(panels[0][1]==((aux&1) && added>=2?first+1:0));
    assert(panels[0][2]==(screen && added==requested?first+requested-1:0));
   }
  }
  if(cmd==CMD_LEVEL_FRONTPANEL)assert(frontpanels_loaded==!!added);
 }
 const levelCommands other_commands[]={CMD_LEVEL_HOLE,CMD_LEVEL_WALL,CMD_LEVEL_PALETTE,CMD_LEVEL_AT};
 const int limits[]={hole_limit,wall_limit,palette_limit,spawn_limit};
 const char *messages[]={"Too many holes in level (check LEVEL_MAX_HOLES)!",
  "Too many walls in level (check LEVEL_MAX_WALLS)!","Too many palettes in level (check LEVEL_MAX_PALETTES)!",
  "too many spawn entries (see LEVEL_MAX_SPAWNS)"};
 for(int kind=0;kind<4;++kind)for(int position=0;position<4;++position)
 for(int sprite=0;sprite<(kind==0?2:1);++sprite) {
  ++test_case;reset();int count=position==0?0:limits[kind]+position-2;
  int allowed=!fixed || count<limits[kind];int *size=NULL;
  if(kind==0) {
   size=&level->numholes;level->holes=count?calloc(count,sizeof(*level->holes)):NULL;
   holesprite=sprite?-1:1;strcpy(arguments[1],"7");
  } else if(kind==1) {
   size=&level->numwalls;level->walls=count?calloc(count,sizeof(*level->walls)):NULL;
   for(int j=1;j<=8;++j)snprintf(arguments[j],sizeof(arguments[j]),"%d",j);
  } else if(kind==2) {
   size=&level->numpalettes;int slots=fixed?palette_limit:count;
   level->palettes=slots?calloc(slots,sizeof(*level->palettes)):NULL;
   level->blendings=slots?calloc(slots,sizeof(*level->blendings)):NULL;strcpy(arguments[1],"palette");
  } else {
   size=&level->numspawns;int slots=fixed?spawn_limit:count;
   level->spawnpoints=slots?calloc(slots,sizeof(*level->spawnpoints)):NULL;
   next.at=91;next.name=(char*)"entry";strcpy(arguments[1],"31");
  }
  *size=count;assert(command(other_commands[kind])==allowed && *size==count+allowed);
  assert(!!errormessage==!allowed);if(!allowed)assert(!strcmp(errormessage,messages[kind]));
  assert(allocations==(allowed?(fixed && kind>=2?0:kind==2?2:1):0));
  if(kind==0) {
   assert(image_calls==sprite && holesprite==(sprite?17:1));
   if(allowed){const float fields[]={7,240,12,1,200,287,45};assert(!memcmp(level->holes[count],fields,sizeof(fields)));}
  }
  if(kind==1 && allowed)for(int j=0;j<8;++j)assert(level->walls[count][j]==j+1);
  if(kind==2){assert(palette_calls==allowed && blend_calls==allowed);if(allowed)assert(level->palettes[count][0]==0x4a);}
  if(kind==3) {
   if(allowed){s_spawn_entry zero={0};assert(level->spawnpoints[count].at==31 && !strcmp(level->spawnpoints[count].name,"entry"));assert(!memcmp(&next,&zero,sizeof(next)));}
   else assert(next.at==31 && !strcmp(next.name,"entry"));
  }
 }
 const int initial_counts[]={0,panel_limit-1,panel_limit,panel_limit+1};
 for(unsigned c=0;c<sizeof(initial_counts)/sizeof(*initial_counts);++c)for(int pattern=0;pattern<7;++pattern) {
  ++test_case;reset();int initial=initial_counts[c];level->numpanels=initial;
  if(initial){order=calloc(initial,sizeof(*order));level->panels=calloc(initial,sizeof(*level->panels));assert(order && level->panels);}
  char text[1024]={0};
  if(pattern==1)strcpy(text,"aZ");
  if(pattern==2)strcpy(text,"*");
  if(pattern>=3) {
   int n=pattern==3?panel_limit+2:panel_limit-initial+(pattern-5);
   if(n<0)n=0;
   memset(text,'a',n);text[n]=pattern==3?0:'*';
  }
  order_step(fixed,panel_limit,text);
 }
 for(unsigned c=0;c<sizeof(initial_counts)/sizeof(*initial_counts);++c) {
  ++test_case;reset();int initial=initial_counts[c];level->numpanels=initial;
  if(initial){order=calloc(initial,sizeof(*order));level->panels=calloc(initial,sizeof(*level->panels));assert(order && level->panels);}
  order_step(fixed,panel_limit,"a");order_step(fixed,panel_limit,"bZ*");
 }
 reset();
}
int main(void) {@CHECKS@assert(test_case==@CASE_COUNT@);return 0;}
'''.replace('@PLAIN@', plain[0]).replace('@CASES@', '\n'.join(selected))
           .replace('@CHECKS@', '\n'.join(checks)).replace('@CASE_COUNT@', str(len(rows)*122)), includes, flags)

    def test_takedamage_pain_threshold_uses_each_profiles_factor_owner(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-pain-threshold-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        default = re.search(r'const\s+s_defense\s+default_defense\s*=\s*\{[^}]*\};', source)
        self.assertIsNotNone(default)
        helper = default[0] + '\n' + function(source, 'obor_combat_defense')
        if 'static u32 obor_profile_pain_deadline(' in source:
            helper += '\n' + function(source, 'obor_profile_pain_deadline')
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['common_takedamage_sha256'], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;pain_action_first=%d;check(%d);' % (
                row['revision'], row['pain_action_before_callback'], row['factor_target'] == 'model'))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Pain threshold: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
static int max_attack_types=24,grab_allowed=1,pain_calls,damage_calls,pain_action_first;
static void previous(void) {abort();}
static void pain_action(void) {abort();}
static void fall_action(void) {abort();}
static void grab_action(void) {abort();}
static void damage_service(entity *other,s_attack *attack) {
 assert(other && attack && self->health==100);++damage_calls;
}
static int pain_service(entity *e,int type,int reset) {
 assert(e==self && type==self->damagetype && reset==1 && self->takeaction==(pain_action_first?pain_action:previous));
 ++pain_calls;return 1;
}
#undef time
#define time 37u
#define common_pain pain_action
#define common_fall fall_action
#define common_grabattack grab_action
#define checkgrab(...) grab_allowed
#define checkdamagedrop(...) ((void)0)
#define dropweapon(...) ((void)0)
#define checkdamageeffects(...) ((void)0)
#define checkdamageflip(...) ((void)0)
#define checkmpadd(...) ((void)0)
#define checkhitscore(...) ((void)0)
#define checkdamage damage_service
#define checkdeath(...) ((void)0)
#define control_rumble(...) ((void)0)
#define player_die(...) abort()
#undef kill
#define kill(...) abort()
#define ent_unlink(...) ((void)0)
#define set_death(...) ((void)0)
#define toss(...) ((void)0)
#define set_fall(...) 1
#define set_pain pain_service
@HELPER@
@OPPONENT@
@METHOD@
static void check(int model_target) {
 s_defense model[25]={0},personal[24]={0};
 const float model_values[]={0,5,15,30,-2},personal_values[]={0,7,17};
 const int forces[]={-3,0,6,14,30},selectors[]={0,1,15,23};
 for(unsigned m=0;m<sizeof(model_values)/sizeof(*model_values);++m)
 for(unsigned p=0;p<sizeof(personal_values)/sizeof(*personal_values);++p)
 for(unsigned f=0;f<sizeof(forces)/sizeof(*forces);++f)
 for(unsigned t=0;t<sizeof(selectors)/sizeof(*selectors);++t)for(int gates=0;gates<8;++gates) {
  ++test_case;entity actor={0},attacker={0};self=&actor;s_attack attack={0};
  for(int i=0;i<25;++i)model[i].pain=model_values[m];
  for(int i=0;i<24;++i)personal[i].pain=personal_values[p];
  self->modeldata.defense=model;self->defense=personal;self->health=100;
  self->modeldata.type=TYPE_ENEMY;self->takeaction=previous;self->a=0;
  self->frozen=!!(gates&1);self->modeldata.nopain=!!(gates&2);attack.no_pain=!!(gates&4);
  attack.attack_force=forces[f];attack.attack_type=selectors[t];attacker.grabbing=self;
  pain_calls=damage_calls=0;
  float factor=model_target?model_values[m]:personal_values[p];
  int expected=!gates && !(factor && forces[f]<factor);
  assert(common_takedamage(&attacker,&attack)==1 && damage_calls==1 && pain_calls==expected);
  assert(self->damagetype==selectors[t] && self->opponent==&attacker && attacker.opponent==self);
  assert(self->takeaction==(expected?pain_action:previous) && self->health==100);
 }
 for(int early=0;early<3;++early) {
  ++test_case;entity actor={0},attacker={0};s_attack attack={0};self=&actor;
  self->dead=early==0;self->toexplode=early==1?2:0;grab_allowed=early!=2;
  pain_calls=damage_calls=0;
  assert(common_takedamage(&attacker,&attack)==0 && !pain_calls && !damage_calls);
 }
 grab_allowed=1;
}
int main(void) {@CHECKS@return 0;}
'''.replace('@HELPER@', helper).replace('@OPPONENT@', function(source, 'set_opponent'))
           .replace('@METHOD@', function(source, 'common_takedamage'))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def _block_pain_inputs(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-block-pain-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        root = ROOT / 'src/engines/3842'
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3842', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else ['-Wno-error=multistatement-macros']
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        return rows, (root / 'openbor.c').read_text(), includes, flags

    def test_block_hold_and_blockpain_match_each_source_profile(self):
        rows, source, includes, flags = self._block_pain_inputs()
        thinker = function(source, 'player_think')
        marker = thinker.index('// New block code for players')
        start = thinker.rfind('if(', 0, marker)
        brace = thinker.index('{', marker)
        wrapper = function('void selected(void) ' + thinker[brace:], 'selected')
        primary = thinker[start:brace] + wrapper[wrapper.index('{'):]
        # The old held-key path is immediately before running logic. Extract
        # its actual profile gate, not an independently rewritten algorithm.
        stop = thinker.index('//dang long run checking logic')
        match = list(re.finditer(r'if\(obor_profile_build < 3798\)\s*\{', thinker[:stop]))
        tail = ''
        if match:
            start = match[-1].start()
            brace = thinker.index('{', start)
            wrapper = function('void selected(void) ' + thinker[brace:], 'selected')
            tail = thinker[start:brace] + wrapper[wrapper.index('{'):]
        macro = source[source.index('#define painflags'):source.index('\nint set_blockpain', source.index('#define painflags'))]
        checks = []
        for row in rows:
            checks.append('obor_profile_build=%d;check(%s);' % (row['revision'], ','.join(
                str(int(row[k])) for k in ('legacy_block', 'ignore_pain', 'hold_pain_bit',
                'block_recovery', 'legacy_player_hold', 'blockpain_mode', 'max_atks'))))
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Block contract: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
static s_player player[MAX_PLAYERS];
static int max_attack_types,block_ids[64],*animblkpains=block_ids;
static int animations_seen,idles,unfreezes,seen_flags,seen_pain;
static int last_animation,last_reset;
static void previous(void) {abort();}
void common_pain(void) {abort();}
static int status(entity *e) {
 return e->idling | (e->falling<<1) | (e->projectile<<2) | (e->drop<<3) |
  (e->attacking<<4) | (e->getting<<5) | (e->charging<<6) | (e->jumping<<7) | (e->blocking<<8);
}
int set_idle(entity *e) {assert(e==self && !e->blocking && !e->takeaction);++idles;return 1;}
void ent_set_colourmap(entity *e,unsigned int map) {
 assert(e->frozen && map==(unsigned int)e->map);++unfreezes;seen_flags=status(e);seen_pain=e->inpain;
}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(validanim(e,animation));++animations_seen;last_animation=animation;last_reset=reset;
 seen_flags=status(e);seen_pain=e->inpain;
}
@PAINFLAGS@
@TYPE_MATCH@
@COMMON@
@BLOCKPAIN@
static int primary(s_player *pl,int notinair) {
 if(pl->playkeys & FLAG_SPECIAL) {@PRIMARY@}
 return 0;
endthinkcheck:return 1;
}
static int held(s_player *pl,int notinair) {
 if(0)goto endthinkcheck;
 @TAIL@
 return 0;
endthinkcheck:return 1;
}
static void init(entity *e,s_anim **animations) {
 memset(e,0,sizeof(*e));e->modeldata.animation=animations;e->modeldata.animation_capacity=512;
 e->takeaction=previous;e->xdir=3;e->zdir=-2;e->combostep[0]=9;
 e->idling=e->falling=e->projectile=e->drop=e->attacking=e->getting=e->charging=e->jumping=e->blocking=e->inpain=1;
 e->map=7;e->frozen=1;e->freezetime=90;
 animations_seen=idles=unfreezes=0;last_animation=last_reset=-1;seen_flags=seen_pain=-1;
}
static void check(int legacy,int ignore,int painbit,int recovery,int old_player,int bp_mode,int attack_count) {
 s_anim animation={0};animation.numframes=1;s_anim *animations[512]={0};
 entity actor,other;self=&actor;max_attack_types=attack_count;
 for(int i=0;i<64;++i)block_ids[i]=i?300+i:ANI_BLOCKPAIN;
 for(int hold=0;hold<4;++hold)for(int type=0;type<3;++type)for(int pain=0;pain<2;++pain)
 for(int animate=0;animate<2;++animate)for(int key=0;key<2;++key)for(int valid=0;valid<2;++valid) {
  ++test_case;init(self,animations);self->modeldata.holdblock=hold;
  self->modeldata.type=type==0?TYPE_ENEMY:type==1?TYPE_PLAYER:TYPE_PLAYER|TYPE_ENEMY;
  self->inpain=pain;self->animating=animate;
  animations[ANI_BLOCK]=valid?&animation:NULL;player[0].keys=key?FLAG_SPECIAL:0;
  self->takeaction=common_block;
  int player_type=type==1 || (type==2 && obor_profile_build>=3856);
  int hb=hold && player_type && (ignore || !pain || (painbit && (hold&2)));
  int rec=!legacy && recovery && pain && (hold&2) && !animate && valid;
  int finish=legacy?!animate:!rec && ((hb&&!key)||(!animate&&(!hb||!key)));
  common_block();assert(idles==finish && animations_seen==rec);
  assert(self->blocking==!finish && self->takeaction==(finish?NULL:common_block));
  assert(self->inpain==(rec?0:pain));
 }
 /* Defined handling of a player slot outside the table is separate from
    the original's valid-slot oracle. */
 init(self,animations);self->playerindex=MAX_PLAYERS;self->modeldata.type=TYPE_PLAYER;
 self->modeldata.holdblock=1;self->inpain=0;self->animating=1;common_block();
 assert(idles==!legacy);
 for(int hold=0;hold<4;++hold)for(int valid=0;valid<2;++valid)for(int ground=0;ground<2;++ground)
 for(int pressed=0;pressed<2;++pressed)for(int was_blocking=0;was_blocking<2;++was_blocking) {
  ++test_case;init(self,animations);self->modeldata.holdblock=hold;
  self->blocking=was_blocking;animations[ANI_BLOCK]=valid?&animation:NULL;
  player[0].playkeys=(pressed?FLAG_SPECIAL:0)|FLAG_ATTACK;
  int entered=pressed && valid && ground && (!old_player||!hold);
  assert(primary(&player[0],ground)==entered && animations_seen==entered);
  assert(player[0].playkeys==(unsigned int)((pressed&&!entered?FLAG_SPECIAL:0)|FLAG_ATTACK));
  assert(self->takeaction==(entered?common_block:previous));
  assert(self->xdir==(entered?0:3) && self->zdir==(entered?0:-2));
  assert(self->combostep[0]==(entered?0:9) && self->idling==!entered);
  assert(self->blocking==(entered?1:was_blocking));
  init(self,animations);self->modeldata.holdblock=hold;self->blocking=was_blocking;
  player[0].keys=(pressed?FLAG_SPECIAL:0)|FLAG_ATTACK;player[0].playkeys=FLAG_ATTACK;
  int active=old_player && valid && hold && pressed && ground;
  int changed=active && !was_blocking;
  assert(held(&player[0],ground)==active && animations_seen==changed);
  assert(self->blocking==(old_player?active:was_blocking));
  assert(self->takeaction==previous && self->idling==1 && self->combostep[0]==9);
  assert(self->xdir==(changed?0:3) && self->zdir==(changed?0:-2));
  assert(player[0].keys==(unsigned int)((pressed?FLAG_SPECIAL:0)|FLAG_ATTACK) && player[0].playkeys==FLAG_ATTACK);
 }
 int selectors[]={-1,0,1,attack_count-1,attack_count};
 for(int base=0;base<2;++base)for(int typed=0;typed<2;++typed)
 for(unsigned t=0;t<sizeof(selectors)/sizeof(*selectors);++t)
 for(int same=0;same<2;++same)for(int reset=0;reset<2;++reset)
 for(int initial=0;initial<2;++initial)for(int inp=0;inp<2;++inp) {
  ++test_case;memset(animations,0,sizeof(animations));init(&actor,animations);init(&other,animations);
  if(!initial) {
   actor.idling=actor.falling=actor.projectile=actor.drop=actor.attacking=actor.getting=actor.charging=actor.jumping=actor.blocking=0;
   other.idling=other.falling=other.projectile=other.drop=other.attacking=other.getting=other.charging=other.jumping=other.blocking=0;
  }
  actor.inpain=other.inpain=inp;
  self=same?&actor:&other;entity *target=&actor;int selector=selectors[t];
  animations[ANI_BLOCKPAIN]=base?&animation:NULL;
  for(int i=1;i<attack_count;++i)animations[block_ids[i]]=typed?&animation:NULL;
  int chosen=selector<0 || selector>=attack_count || !validanim(target,block_ids[selector])?0:selector;
  int fallback=bp_mode==0 && !base;
  int played=!fallback && !!validanim(target,block_ids[chosen]);
  assert(set_blockpain(target,selector,reset)==(fallback||played));
  assert(animations_seen==played && unfreezes==(played && bp_mode==1));
  assert(target->takeaction==(fallback || (played&&bp_mode==1)?common_pain:played?common_block:previous));
  int original_flags=initial?511:0;
  int target_flags=!played || fallback?original_flags:bp_mode==0?(original_flags&~1)|16:bp_mode==1?0:same?(original_flags&~1)|256:original_flags;
  int expected_pain=played && bp_mode>=1?1:inp;
  assert(status(target)==target_flags && target->inpain==expected_pain);
  if(played)assert(last_animation==block_ids[chosen] && last_reset==reset && seen_flags==target_flags && seen_pain==expected_pain);
  assert(target->frozen==!(played && bp_mode==1));
  if(!same)assert(status(self)==(played&&bp_mode==2?(original_flags&~1)|256:original_flags));
  self=&actor;
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@PAINFLAGS@', macro).replace('@COMMON@', function(source, 'common_block'))
           .replace('@TYPE_MATCH@', function(source, 'obor_entity_type_matches'))
           .replace('@BLOCKPAIN@', function(source, 'set_blockpain')).replace('@PRIMARY@', primary)
           .replace('@TAIL@', tail).replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_pain_guard_and_callback_order_match_each_source_profile(self):
        rows, source, includes, flags = self._block_pain_inputs()
        macro = source[source.index('#define painflags'):source.index('\nint set_blockpain', source.index('#define painflags'))]
        checks = ['obor_profile_build=%d;check(%d,%d);' % (
            row['revision'], row['early_guard_reset'], row['max_atks']) for row in rows]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
uint32_t obor_profile_build;
static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Pain order: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
static int max_attack_types,pain_ids[64],*animpains=pain_ids;
static int animations_seen,scripts,unfreezes,seen_guard,seen_max,seen_flags;
static int seen_pain,last_animation,last_reset,mutation,unfreeze_pain;
static int script_guard,script_pain;
static int status(entity *e) {
 return e->idling | (e->falling<<1) | (e->projectile<<2) | (e->drop<<3) |
  (e->attacking<<4) | (e->getting<<5) | (e->charging<<6) | (e->jumping<<7) | (e->blocking<<8);
}
void ent_set_colourmap(entity *e,unsigned int map) {
 assert(e->frozen && map==(unsigned int)e->map && status(e)==0);
 ++unfreezes;unfreeze_pain=e->inpain;
}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(validanim(e,animation) && !e->xdir && !e->zdir && !e->tossv);
 ++animations_seen;last_animation=animation;last_reset=reset;
 seen_guard=e->modeldata.guardpoints.current;seen_max=e->modeldata.guardpoints.maximum;
 seen_flags=status(e);seen_pain=e->inpain;
 if(mutation==1)e->modeldata.guardpoints.current=0;
 if(mutation==2)e->modeldata.guardpoints.current=7;
 if(mutation==3)e->modeldata.guardpoints.maximum=37;
}
void execute_onpain_script(entity *e,int type,int reset) {
 (void)type;assert(reset==last_reset && !e->frozen && !e->freezetime && status(e)==0);
 ++scripts;script_guard=e->modeldata.guardpoints.current;script_pain=e->inpain;
}
@PAINFLAGS@
@METHOD@
static void check(int early,int attack_count) {
 s_anim animation={0};animation.numframes=1;s_anim *animations[512]={0};
 max_attack_types=attack_count;for(int i=0;i<64;++i)pain_ids[i]=250+i;
 int selectors[]={-1,0,1,attack_count-1,attack_count};
 for(int broken=0;broken<3;++broken)for(unsigned t=0;t<sizeof(selectors)/sizeof(*selectors);++t)
 for(int mask=0;mask<8;++mask)for(mutation=0;mutation<4;++mutation)
 for(int frozen=0;frozen<2;++frozen)for(int reset=0;reset<2;++reset) {
  ++test_case;entity actor={0};int selector=selectors[t];
  actor.modeldata.animation=animations;actor.modeldata.animation_capacity=512;
  actor.modeldata.guardpoints.maximum=broken==2?0:20;
  actor.modeldata.guardpoints.current=broken==0?0:5;
  actor.xdir=3;actor.zdir=-2;actor.tossv=7;actor.map=9;actor.frozen=frozen;actor.freezetime=90;
  actor.idling=actor.falling=actor.projectile=actor.drop=actor.attacking=actor.getting=actor.charging=actor.jumping=actor.blocking=1;
  actor.inpain=0;
  memset(animations,0,sizeof(animations));
  int pain=broken==0?ANI_GUARDBREAK:selector==-1 || selector>=attack_count?ANI_GRABBED:pain_ids[selector];
  animations[pain]=mask&1?&animation:NULL;
  animations[pain_ids[0]]=mask&2?&animation:NULL;
  animations[ANI_IDLE]=mask&4?&animation:NULL;
  int chosen=validanim(&actor,pain)?pain:validanim(&actor,pain_ids[0])?pain_ids[0]:validanim(&actor,ANI_IDLE)?ANI_IDLE:-1;
  int played=chosen>=0,initial=broken==0?0:5;
  int expected_guard=early && broken==0?20:initial;
  animations_seen=scripts=unfreezes=0;seen_guard=seen_flags=seen_pain=last_animation=last_reset=-1;
  unfreeze_pain=script_guard=script_pain=-1;
  assert(set_pain(&actor,selector,reset)==played);
  assert(animations_seen==played && scripts==played && unfreezes==(played && frozen));
  assert(!actor.xdir && !actor.zdir && !actor.tossv);
  int expected_max=broken==2?0:20;
  if(played) {
   assert(last_animation==chosen && last_reset==reset && seen_guard==expected_guard && seen_max==expected_max);
   assert(seen_flags==511 && seen_pain==0);
   if(mutation==1)expected_guard=0;
   if(mutation==2)expected_guard=7;
   if(mutation==3)expected_max=37;
   if(!early && expected_max>0 && expected_guard<=0)expected_guard=expected_max;
   assert(status(&actor)==0 && actor.inpain==(pain!=ANI_GRABBED));
   assert(script_guard==expected_guard && script_pain==actor.inpain);
   if(frozen)assert(unfreeze_pain==(early?1:pain!=ANI_GRABBED));
   assert(!actor.frozen && !actor.freezetime);
  } else {
   assert(status(&actor)==511 && actor.inpain==0 && actor.frozen==frozen);
   assert(actor.freezetime==90);
  }
  assert(actor.modeldata.guardpoints.current==expected_guard && actor.modeldata.guardpoints.maximum==expected_max);
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@PAINFLAGS@', macro).replace('@METHOD@', function(source, 'set_pain'))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_idle_callback_and_projectile_damage_factor_boundaries(self):
        rows, source, includes, flags = self._block_pain_inputs()
        checks = '\n'.join('obor_profile_build = %du; check(%d, %d);' % (
            row['revision'], row['idle_callback_first'], row['projectiles_skip_factors']) for row in rows)
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "openbor.h"

uint32_t obor_profile_build;
entity *self;
static int max_attack_types = 1;
static int idle_calls, idle_flags, reported_force;

#undef assert
#define assert(condition) do { if (!(condition)) { \
    fprintf(stderr, "Idle and damage contract: revision=%u line=%d\n", obor_profile_build, __LINE__); \
    abort(); \
} } while (0)

HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}

static int flags_of(const entity *ent)
{
    return ent->idling | ent->attacking << 1 | ent->inpain << 2 |
        ent->jumping << 3 | ent->blocking << 4;
}

static void common_idle_anim(entity *ent)
{
    ++idle_calls;
    idle_flags = flags_of(ent);
    ent->inpain = 1;
}

void execute_takedamage_script(entity *ent, entity *other, int force,
        int drop, int type, int noblock, int guard, int juggle, int pause)
{
    assert(ent == self && other && !drop && !type && !noblock && !guard && !juggle && !pause);
    reported_force = force;
}

void execute_ondeath_script(entity *ent, entity *other, int force,
        int drop, int type, int noblock, int guard, int juggle, int pause)
{
    abort();
}

@IDLE@
@DAMAGE@

static void check(int idle_first, int legacy_factors)
{
    entity actor = {0};
    actor.attacking = actor.inpain = actor.jumping = actor.blocking = 1;
    idle_calls = 0;
    assert(set_idle(&actor) == 1 && idle_calls == 1);
    assert(idle_flags == (idle_first ? 30 : 1));
    assert(flags_of(&actor) == (idle_first ? 1 : 5));

    entity attacker = {0};
    s_defense defense[] = {{.factor = 0.5f}};
    float offense[] = {1.5f};
    s_attack attack = {.attack_force = 20, .attack_type = 0};
    self = &actor;
    actor.modeldata.health = 100;
    actor.defense = defense;
    actor.offense_factors = attacker.offense_factors = offense;
    for (int landing = 0; landing <= 1; ++landing)
    for (int same = 0; same <= 1; ++same)
    for (int projectile = 0; projectile <= 1; ++projectile)
    {
        entity *other = same ? &actor : &attacker;
        other->projectile = projectile;
        actor.damage_on_landing = landing;
        actor.health = 100;
        reported_force = -1;
        checkdamage(other, &attack);
        int force = legacy_factors && (projectile || (same && landing)) ? 20 : 15;
        assert(actor.health == 100 - force && reported_force == force);
    }
}

int main(void)
{
    @CHECKS@
    return 0;
}
'''.replace('@IDLE@', function(source, 'set_idle')).replace('@DAMAGE@', function(source, 'checkdamage'))
           .replace('@CHECKS@', checks), includes, flags)

    def test_historical_filter_requests_preserve_unfiltered_pixels(self):
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        contexts = {}
        for profile in pin['profiles']:
            contexts.setdefault(profile['engine'], []).append(
                int(profile.get('revision', profile['build'])))
        if 'OBOR_HISTORICAL_ENGINE' in os.environ:
            contexts = {ENGINE.name: contexts.get(ENGINE.name, [])}
        # Pending private profiles extend the explicit engine context. Default
        # CI still covers every registered engine and logical profile.
        extra = json.loads(os.environ.get('OBOR_TEST_PROFILE_BUILDS', '[]'))
        self.assertIsInstance(extra, list)
        self.assertLessEqual(len(extra), 512)
        self.assertTrue(all(type(p) is int and 0 < p <= 0xffffffff for p in extra))
        if extra:
            profiles = contexts.setdefault(ENGINE.name, [])
            profiles += sorted(set(extra) - set(profiles))
        self.assertTrue(contexts)
        for engine, profiles in contexts.items():
            root = ENGINE if engine == ENGINE.name else ROOT / 'src/engines' / engine
            with self.subTest(engine=engine, profiles=len(profiles)):
                self.assertTrue(profiles)
                self._check_filter_context(root, profiles)

    def _check_filter_context(self, engine, profiles):
        video = (ROOT / 'src/port/libretro/video.c').read_text()
        declarations = re.search(
            r'^static s_videomodes mode;[\s\S]*?(?=\n#ifdef OBOR_HAS_YUV)', video, re.M)
        self.assertIsNotNone(declarations)
        methods = '\n'.join(function(video, name) for name in (
            'ensure_fb', 'vga_setpalette', 'video_set_mode', 'video_restore_mode',
            'convert_screen', 'video_copy_screen'))
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "types.h"
DECLARATIONS
static int yuv_mode;
static const unsigned expected[4]={0xff0000,0x00ff00,0x0000ff,0xffffff};
static unsigned submitted,yielded;
uint32_t obor_profile_build;
static void obor_port_submit_frame(const unsigned *pixels,int w,int h,int pitch) {
    assert(obor_profile_build && w==2 && h==2 && pitch==2);
    assert(!memcmp(pixels,expected,sizeof(expected)));
    ++submitted;
}
static void obor_yield_frame(void) { ++yielded; }
METHODS
int main(void) {
    static const uint32_t profiles[]={PROFILES};
    unsigned char palette[768]={0};
    palette[3]=255;palette[7]=255;palette[11]=255;
    palette[12]=palette[13]=palette[14]=255;
    vga_setpalette(palette);
    s_screen *screen=calloc(1,sizeof(*screen)+16);
    assert(screen);
    screen->width=2;screen->height=2;
    const unsigned pixels32[4]={0x0000ff,0x00ff00,0xff0000,0xffffff};
    const unsigned short pixels16[4]={0x001f,0x07e0,0xf800,0xffff};
    const unsigned char pixels8[4]={1,2,3,4};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        obor_profile_build=profiles[p];
        for(int filter=-128;filter<=127;++filter) {
            for(int display=0;display<3;++display) {
                s_videomodes requested={0};
                requested.hRes=2;requested.vRes=2;
                requested.filter=(__typeof__(requested.filter))filter;
                requested.mode=(__typeof__(requested.mode))display;
                assert(video_set_mode(requested)==1);
                assert(video_restore_mode()==1);
                assert(!yuv_mode && mode.filter==requested.filter);
                for(int format=0;format<4;++format) {
                    screen->palette=0;
                    if(format==0) {
                        screen->pixelformat=PIXEL_32;
                        memcpy(screen->data,pixels32,sizeof(pixels32));
                    } else if(format==1) {
                        screen->pixelformat=PIXEL_16;
                        memcpy(screen->data,pixels16,sizeof(pixels16));
                    } else {
                        screen->pixelformat=PIXEL_8;
                        memcpy(screen->data,pixels8,sizeof(pixels8));
                        if(format==2)screen->palette=palette;
                    }
                    unsigned old_submitted=submitted,old_yielded=yielded;
                    assert(video_copy_screen(screen)==1);
                    assert(state_source==screen);
                    assert(submitted==old_submitted+1 && yielded==old_yielded+1);
                }
            }
        }
    }
    free(screen);free(fb);
    return 0;
}
'''.replace('DECLARATIONS', declarations[0]).replace('METHODS', methods).replace(
            'PROFILES', ','.join(map(str, profiles))),
            include_dirs=(engine / 'source/gamelib',), extra_flags=('-fsigned-char',))



    def test_projected_shadow_queue_palette_matches_each_source_profile(self):
        fixture=load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-shadow-palette-contracts.json')
        rows=fixture['sources'];revisions={row['revision'] for row in rows}
        self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls'])<=revisions)
        for row in rows:
            self.assertRegex(row['commit'],r'^[0-9a-f]{40}$')
            self.assertIs(type(row['uses_entity_palette']),bool)
            for digest in row['source_sha256'].values():self.assertRegex(digest,r'^[0-9a-f]{64}$')
        for engine in sorted({row['engine'] for row in rows}):
            with self.subTest(engine=engine):
                root=ROOT/'src/engines'/engine
                source=(root/'openbor.c').read_text();types=(root/'source/gamelib/types.h').read_text()
                records=[]
                for name in ('water_transform','s_drawmethod'):
                    match=re.search(r'\}\s*'+re.escape(name)+r'\b[^;]*;',types)
                    self.assertIsNotNone(match,name)
                    start=types.rfind('typedef struct',0,match.start());records.append(types[start:match.end()])
                body=function(source,'display_ents');start=body.index('shadowmethod = plainmethod;')
                first=body.index('spriteq_add_sprite(',start);second=body.index('spriteq_add_sprite(',first+1)
                stop=body.index('}',body.index(';',second))+1;block=body[start:stop]
                profiles=','.join('{%d,%d}'%(row['revision'],row['uses_entity_palette'])
                                  for row in rows if row['engine']==engine)
                native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
@TYPES@
static uint32_t obor_profile_build;static unsigned test_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Shadow palette revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
static s_drawmethod plainmethod;
static int shadowcolor,shadowalpha,light[2],alty;
static struct {int x,y,z,frame,sort;s_drawmethod method;} queue[2];
static int submitted;
static unsigned char base_palette[256],entity_palette[256];
static void spriteq_add_sprite(int x,int y,int z,int frame,s_drawmethod *method,int sort) {
 assert(submitted<2);queue[submitted].x=x;queue[submitted].y=y;queue[submitted].z=z;
 queue[submitted].frame=frame;queue[submitted].sort=sort;queue[submitted].method=*method;++submitted;
}
static void project(s_drawmethod *drawmethod,int use_mirror) {
 int qx=31,qy=41,z=5,f=7,sy=-41,sz=9;s_drawmethod shadowmethod;
 @BLOCK@
}
static void check(int takes_entity,int base_map,int actor_map,int colour,int alpha,
                  int vertical_light,int scale,int flips,int rotation,int mirror,int altitude) {
 memset(&plainmethod,0,sizeof(plainmethod));plainmethod.table=base_map?base_palette:NULL;
 /* All-bits-set is true for both signed one-bit and full-width flags. */
 plainmethod.centerx=17;plainmethod.centery=13;plainmethod.flag=-1;
 s_drawmethod actor;memset(&actor,0,sizeof(actor));actor.table=actor_map?entity_palette:NULL;
 actor.scalex=384;actor.scaley=scale;actor.flipx=!!(flips&1);actor.flipy=!!(flips&2);
 actor.rotate=rotation;actor.shiftx=11;actor.centerx=99;
 shadowcolor=colour;shadowalpha=alpha;light[0]=73;light[1]=vertical_light;alty=altitude;
 submitted=0;project(&actor,mirror);assert(submitted==1+mirror);
 unsigned char *palette=takes_entity?actor.table:plainmethod.table;
 int expected_scale=vertical_light*scale/256;
 int expected_center=plainmethod.centery+altitude,expected_flip=!!actor.flipy;
 if(expected_flip)expected_center=-expected_center;
 if(expected_scale<0){expected_scale=-expected_scale;expected_flip=!expected_flip;}
 for(int i=0;i<submitted;++i){
  s_drawmethod *method=&queue[i].method;
  assert(queue[i].x==31 && queue[i].y==(i?-41:41) && queue[i].z==(i?9:5));
  assert(queue[i].frame==7 && queue[i].sort==0 && method->table==palette);
  if(palette)assert(method->table[7]==(palette==base_palette?41:91));
  assert(method->fillcolor==(unsigned)(colour>0?colour:0) && method->alpha==alpha);
  assert(method->scalex==actor.scalex && method->scaley==expected_scale);
  assert(!!method->flipx==!!actor.flipx && !!method->flipy==(i?!expected_flip:expected_flip));
  assert(method->centery==(i?-expected_center:expected_center) && method->centerx==17);
  assert(method->rotate==rotation && method->shiftx==84 && !!method->flag);
 }
}
int main(void) {
 const struct {unsigned revision;int takes_entity;} profiles[]={@PROFILES@};
 const int colours[]={-9,0,19},alphas[]={1,6},lights[]={-256,128,256},scales[]={128,256},rotations[]={-135,0,135};
 base_palette[7]=41;entity_palette[7]=91;
 for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p){
  obor_profile_build=profiles[p].revision;test_case=0;
  for(int base=0;base<2;++base)for(int actor=0;actor<2;++actor)
  for(int colour=0;colour<3;++colour)for(int alpha=0;alpha<2;++alpha)
  for(int light=0;light<3;++light)for(int scale=0;scale<2;++scale)
  for(int flips=0;flips<4;++flips)for(int rotate=0;rotate<3;++rotate)
  for(int mirror=0;mirror<2;++mirror)for(int altitude=0;altitude<2;++altitude){
   ++test_case;check(profiles[p].takes_entity,base,actor,colours[colour],alphas[alpha],
                    lights[light],scales[scale],flips,rotations[rotate],mirror,altitude?7:0);
  }
 }
 return 0;
}
'''.replace('@TYPES@','\n'.join(records)).replace('@BLOCK@',block).replace('@PROFILES@',profiles),
                       extra_flags=['-DLIBRETRO=1'])

    def test_model_clip_frame_and_submission_coordinate_boundary(self):
        source = (ENGINE / 'openbor.c').read_text()
        types = (ENGINE / 'source/gamelib/types.h').read_text()
        records = []
        for name in ('water_transform', 's_drawmethod'):
            match = re.search(r'\}\s*' + re.escape(name) + r'\b[^;]*;', types)
            self.assertIsNotNone(match, name)
            start = types.rfind('typedef struct', 0, match.start())
            records.append(types[start:match.end()])
        helpers = '\n'.join(function(source, name) for name in (
            'obor_model_clip_coordinate', 'obor_model_clip_frame', 'obor_model_clip_screen'))
        start = source.index('if(drawmethod.flag)')
        stop = source.index('else dm.flag = 0;', start) + len('else dm.flag = 0;')
        frame_code = source[start:stop]
        display = function(source, 'display_ents')
        start = display.index('obor_model_clip_screen(drawmethod,')
        stop = display.index('spriteq_add_sprite(', start)
        submission = display[start:display.index(';', stop)+1]
        self.assertEqual(source.count('obor_model_clip_frame(&dm, offset);'), 1)
        self.assertEqual(source.count('obor_model_clip_screen(drawmethod,'), 1)
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
TYPES
static uint32_t obor_profile_build;
HELPERS
static int submitted_x,submitted_y,submissions;
static s_drawmethod submitted_method;
static void spriteq_add_sprite(int x,int y,int z,int f,s_drawmethod *method,int sortid) {
    assert(z==13 && f==17 && sortid==19);
    submitted_x=x;submitted_y=y;submitted_method=*method;++submissions;
}
static s_drawmethod frame(s_drawmethod drawmethod,int x,int y) {
    int offset[2]={x,y};s_drawmethod dm={0};
    FRAME
    return dm;
}
typedef struct { float x,z,a; } entity;
static void submit(s_drawmethod *drawmethod,entity *e,float scrx,float scry) {
    int z=13,f=17,sortid=19;
    SUBMISSION
}
int main(void) {
    const int clips[2][2]={{75,-20},{-20,40}};
    const int offsets[2][2]={{11,-7},{-3,4}};
    const int frame_expected[2][2]={{64,-13},{-17,36}};
    const int screen_expected[2][2]={{79,10},{-24,35}};
    entity positions[2]={{18.75f,30.5f,2.25f},{-2.75f,-1.25f,3.0f}};
    const float cameras[2][2]={{3.5f,4.75f},{5.0f,-2.5f}};
    const int projected[2][2]={{15,23},{-7,-1}};
    const int widths[3]={0,23,-5};
    /* Every requested logical build and every existing pre-3842 profile is
       exercised; this does not register profiles or admit pre-3746 clip syntax. */
    for(uint32_t profile=3666;profile<=3842;++profile) {
        obor_profile_build=profile;
        for(int test=0;test<2;++test) for(unsigned w=0;w<3;++w) {
            s_drawmethod input={0};input.flag=1;input.alpha=3;input.rotate=45;
            input.clipx=clips[test][0];input.clipy=clips[test][1];
            input.clipw=widths[w];input.cliph=31;
            s_drawmethod method=frame(input,offsets[test][0],offsets[test][1]);
            const int *expected=(profile>=3842 && input.clipw)?frame_expected[test]:clips[test];
            assert(method.clipx==expected[0] && method.clipy==expected[1]);
            submissions=0;submit(&method,&positions[test],cameras[test][0],cameras[test][1]);
            expected=(profile>=3842 && input.clipw)?screen_expected[test]:clips[test];
            assert(submissions==1 && submitted_x==projected[test][0] && submitted_y==projected[test][1]);
            assert(submitted_method.clipx==expected[0] && submitted_method.clipy==expected[1]);
            assert(submitted_method.flag==1 && submitted_method.alpha==3 && submitted_method.rotate==45);
            assert(submitted_method.clipw==input.clipw && submitted_method.cliph==31);
        }
        s_drawmethod disabled={0};disabled.clipw=23;
        assert(frame(disabled,11,-7).flag==0);
    }
}
'''.replace('TYPES', '\n'.join(records)).replace('HELPERS', helpers)
   .replace('FRAME', frame_code).replace('SUBMISSION', submission), extra_flags=('-DLIBRETRO',))

    def test_model_clip_integer_extremes_remain_bounded(self):
        source = (ENGINE / 'openbor.c').read_text()
        helpers = '\n'.join(function(source, name) for name in (
            'obor_model_clip_coordinate', 'obor_model_clip_frame', 'obor_model_clip_screen'))
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
typedef struct { int clipx,clipy,clipw; } s_drawmethod;
static uint32_t obor_profile_build;
HELPERS
int main(void) {
    assert(obor_model_clip_coordinate(INT_MIN,1,1)==INT_MIN);
    assert(obor_model_clip_coordinate(INT_MAX,1,0)==INT_MAX);
    assert(obor_model_clip_coordinate(0,INT_MIN,1)==INT_MAX);
    assert(obor_model_clip_coordinate(0,INT_MIN,0)==INT_MIN);
    assert(obor_model_clip_coordinate(0,INT_MAX,1)==-INT_MAX);
    for(uint32_t profile=3666;profile<=3842;++profile) {
        obor_profile_build=profile;
        s_drawmethod method={INT_MAX,INT_MIN,23};int offset[2]={-1,1};
        obor_model_clip_frame(&method,offset);
        obor_model_clip_screen(&method,1,-1);
        assert(method.clipx==INT_MAX && method.clipy==INT_MIN && method.clipw==23);
    }
}
'''.replace('HELPERS', helpers))

    def test_upstream_sdk_deprecations_remain_visible_warnings(self):
        native('int legacy(void) __attribute__((deprecated("SDK API")));\n'
               'int legacy(void) { return 0; }\n'
               'int main(void) { return legacy(); }\n')

    def test_unrelated_probe_warnings_remain_errors(self):
        with self.assertRaises(subprocess.CalledProcessError):
            native('int main(void) { int unused; return 0; }\n')

    def test_unary_numeric_and_unsupported_value_boundary(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-unary-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, 3827, 3828}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            self.assertEqual(row['clear_non_numeric'], row['revision'] < 3828)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        source = (ENGINE / 'source/scriptlib/ScriptVariant.c').read_text()
        methods = '\n'.join(function(source, name) for name in ('ScriptVariant_Pos', 'ScriptVariant_Neg'))
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef int32_t LONG;
enum { VT_EMPTY,VT_INTEGER,VT_DECIMAL,VT_STR,VT_PTR };
typedef struct { union { LONG lVal; double dblVal; void *ptrVal; }; int vt; } ScriptVariant;
static uint32_t obor_profile_build;
static int cleared;
static void ScriptVariant_Clear(ScriptVariant *v) { ++cleared;memset(v,0,sizeof(*v)); }
METHODS
int main(void) {
    const unsigned profiles[]={PROFILES};
    for(unsigned i=0;i<sizeof(profiles)/sizeof(*profiles);++i) {
        unsigned profile=profiles[i];
        obor_profile_build=profile;
        for(int kind=0;kind<5;++kind) {
            ScriptVariant v={.lVal=7,.vt=kind},before=v;cleared=0;
            if(kind==VT_DECIMAL)v.dblVal=before.dblVal=1.25;
            ScriptVariant_Pos(&v);
            if(profile<3828 && kind!=VT_INTEGER && kind!=VT_DECIMAL)
                assert(v.vt==VT_EMPTY && cleared==1);
            else assert(!memcmp(&v,&before,sizeof(v)) && cleared==0);
            v=before;cleared=0;ScriptVariant_Neg(&v);
            if(kind==VT_INTEGER)assert(v.vt==VT_INTEGER && v.lVal==-7 && cleared==0);
            else if(kind==VT_DECIMAL)assert(v.vt==VT_DECIMAL && v.dblVal==-1.25 && cleared==0);
            else if(profile<3828)assert(v.vt==VT_EMPTY && cleared==1);
            else assert(!memcmp(&v,&before,sizeof(v)) && cleared==0);
        }
        if(profile<3828) {
            ScriptVariant v={.lVal=INT32_MIN,.vt=VT_INTEGER};
            ScriptVariant_Neg(&v);assert(v.lVal==INT32_MIN && v.vt==VT_INTEGER);
            v=(ScriptVariant){.dblVal=0.1,.vt=VT_DECIMAL};
            ScriptVariant_Neg(&v);assert(v.dblVal==-0.1 && v.vt==VT_DECIMAL);
        }
    }
}
'''.replace('METHODS', methods).replace('PROFILES', ','.join(str(row['revision']) for row in rows)))

    def test_model_switch_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-model-switch-contracts.json')
        rows = fixture['sources']
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(fixture['boundary_controls']) <= {r['revision'] for r in rows})
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(s['engine'] == profile['engine'] and s['first'] <= revision <= s['last']
                   for s in fixture['coverage']):
                self.assertIn(revision, {r['revision'] for r in rows})
        for engine in sorted({r['engine'] for r in rows}):
            with self.subTest(engine=engine):
                source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text()
                names = ('ent_set_model', 'set_model_ex')
                if engine == '3842':
                    names = ('obor_entity_type_matches', *names)
                functions = '\n'.join(function(source, name) for name in names)
                counters = '' if engine != '3741' else '\n'.join(function(source, n) for n in (
                    'obor_scene_counters_active', 'obor_scene_counter_adjust'))
                checks = []
                for row in rows:
                    if row['engine'] == engine:
                        self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                        self.assertEqual(row['wrapper_uses_sync_api'], row['sync_api'])
                        checks.append('obor_profile_build=%d;check(%d,%d,%d,%d,%d,%d,%d);' % (
                            row['revision'], row['sync_api'], row['sync_requires_animation'],
                            row['sync_updates_frame'], row['sync_schedules_delay'],
                            row['modelcopy_callback'], row['platform_counter'],row['clear_before_copy']))
                program = r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TYPE_PLAYER 1
#define TYPE_ENEMY 2
#define ANI_IDLE 0
#define ANI_SPAWN 1
#define ANI_RESPAWN 2
#define ANI_SELECT 3
#define MODEL_NO_COPY 1
#define MODEL_NO_SCRIPT_COPY 2
#define MODEL_NO_WEAPON_COPY 4
typedef struct {int numframes,id;} s_anim;
typedef struct {int initialized;} Script;
typedef struct {Script *onmodelcopy_script;} Scripts;
typedef struct {int marker;float factor;} s_defense;
typedef struct Model {
 char *name;int type,model_flag,hasPlatforms,animation_capacity;
 float speed,runspeed,runjumpheight,runjumpdist,runupdown,runhold;
 struct {int def,pain,get,die;} icon;
 int shadow,knife,pshotno,bomb,star,flash,bflash,dust[2],diesound;
 int weapnum,*weapon,numweapons;
 s_anim **animation;Scripts *scripts;s_defense *defense;float *offense_factors;
} s_model;
typedef struct Entity {
 s_model *model,modeldata;s_anim *animation;
 int animnum,animpos,attacking,nextanim,map,exists;
 Scripts *scripts;s_defense *defense;float *offense_factors;char name[32];
} entity;
static unsigned obor_profile_build,cases;
static int time,selectScreen,numPlatforms,max_attack_types=3;
static s_model old_model,new_model;
static entity live;
static s_anim old_animations[8],new_animations[8],*old_slots[8],*new_slots[8];
static Script old_callback,new_callback,live_callback;
static Scripts old_scripts,new_scripts,live_scripts;
static s_defense old_defense[5],new_defense[5],live_defense[5];
static float old_offense[5],new_offense[5],live_offense[5];
static int old_weapons[3],new_weapons[2];
static struct {s_model *model;} model_cache[1];
static int lookups,uninit_calls,colours,sets,frames,delays,clears,copies,callback_checks,callbacks;
@COUNTERS@
static void shutdown(int code,const char *message,...) {(void)code;(void)message;abort();}
static s_model *findmodel(const char *name) {
 ++lookups;assert(!strcmp(name,"old") || !strcmp(name,"new"));return !strcmp(name,"old")?&old_model:&new_model;
}
static int obor_model_copy(s_model *out,const s_model *in) {*out=*in;return 1;}
static void ent_copy_uninit(entity *ent,s_model *old) {assert(ent==&live && old->name==old_model.name);++uninit_calls;}
static void ent_set_colourmap(entity *ent,int map) {assert(ent==&live && map==2);++colours;}
static int validanim(entity *ent,int index) {
 return index>=0 && index<ent->modeldata.animation_capacity && ent->modeldata.animation[index] && ent->modeldata.animation[index]->numframes>0;
}
static void update_frame(entity *ent,int frame) {
 ++frames;assert(ent->animation);
 if(frame>=ent->animation->numframes)return;
 assert(frame>=0);ent->animpos=frame;ent->nextanim=900+frame;
}
static void ent_set_anim(entity *ent,int index,int reset) {
 assert(reset==0 && validanim(ent,index));++sets;ent->animnum=index;ent->animation=ent->modeldata.animation[index];
 ent->animpos=0;update_frame(ent,0);
}
static int calculate_edelay(entity *ent,int frame) {
 assert(ent->animation && frame>=0 && frame<ent->animation->numframes);++delays;return 20+frame;
}
static void clear_all_scripts(Scripts *scripts,int mode) {assert(scripts==&live_scripts && !mode);++clears;scripts->onmodelcopy_script->initialized=0;}
static void copy_all_scripts(Scripts *source,Scripts *dest,int mode) {
 assert(source==&new_scripts && dest==&live_scripts && !mode);++copies;
 if(source->onmodelcopy_script->initialized)dest->onmodelcopy_script->initialized=1;
}
static int Script_IsInitialized(Script *script) {++callback_checks;return script->initialized;}
static void execute_onmodelcopy_script(entity *ent,entity *before) {
 ++callbacks;assert(ent==&live && before->exists==1 && before->model==&old_model);
 assert(before->animation==&old_animations[4] && before->attacking==1);
 assert(before->defense!=ent->defense && before->offense_factors!=ent->offense_factors);
 for(int i=0;i<3;++i){assert(before->defense[i].marker==70+i && before->defense[i].factor==71+i);assert(before->offense_factors[i]==81+i);}
}
static int model_animation_reserve(s_model *model,int last) {assert(model==&new_model && last==7 && model->animation_capacity==8);return 1;}
@FUNCTIONS@
static void reset(int mask,int has_current,int fallback,int kind,int elapsed,int screen,int enemy,int position,int callback) {
 memset(&old_model,0,sizeof(old_model));memset(&new_model,0,sizeof(new_model));memset(&live,0,sizeof(live));
 for(int i=0;i<8;++i){old_animations[i]=(s_anim){3,100+i};new_animations[i]=(s_anim){2,200+i};old_slots[i]=&old_animations[i];new_slots[i]=NULL;}
 new_slots[0]=&new_animations[0];for(int i=1;i<4;++i)if(fallback&(1<<(i-1)))new_slots[i]=&new_animations[i];
 if(has_current)new_slots[4]=&new_animations[4];
 old_callback.initialized=live_callback.initialized=0;new_callback.initialized=callback;
 old_scripts.onmodelcopy_script=&old_callback;new_scripts.onmodelcopy_script=&new_callback;live_scripts.onmodelcopy_script=&live_callback;
 old_model.name="old";new_model.name="new";old_model.type=TYPE_PLAYER;new_model.type=enemy?TYPE_ENEMY:TYPE_PLAYER;
 old_model.animation=old_slots;new_model.animation=new_slots;old_model.animation_capacity=new_model.animation_capacity=8;
 old_model.scripts=&old_scripts;new_model.scripts=&new_scripts;new_model.model_flag=mask;
 old_model.speed=1.5f;old_model.runspeed=2.5f;old_model.runjumpheight=3;old_model.runjumpdist=4;old_model.runupdown=5;old_model.runhold=6;
 new_model.speed=kind?8:0;new_model.runspeed=kind?9:0;
 new_model.runjumpheight=new_model.runjumpdist=new_model.runupdown=new_model.runhold=11;
 old_model.icon.def=3;old_model.icon.pain=4;old_model.icon.get=5;old_model.icon.die=6;
 new_model.icon.def=new_model.icon.pain=new_model.icon.get=new_model.icon.die=kind?9:-1;
 old_model.shadow=old_model.knife=old_model.pshotno=old_model.bomb=old_model.star=old_model.flash=old_model.bflash=old_model.dust[0]=old_model.dust[1]=old_model.diesound=3;
 new_model.shadow=new_model.knife=new_model.pshotno=new_model.bomb=new_model.star=new_model.flash=new_model.bflash=new_model.dust[0]=new_model.dust[1]=new_model.diesound=kind?9:-1;
 old_model.weapon=old_weapons;old_model.numweapons=3;old_model.weapnum=7;
 new_model.weapon=kind?new_weapons:NULL;new_model.numweapons=2;new_model.weapnum=5;new_model.hasPlatforms=!kind;
 for(int i=0;i<5;++i){old_defense[i]=(s_defense){10+i,11+i};new_defense[i]=(s_defense){30+i,31+i};live_defense[i]=(s_defense){70+i,71+i};old_offense[i]=21+i;new_offense[i]=41+i;live_offense[i]=81+i;}
 old_model.defense=old_defense;new_model.defense=new_defense;old_model.offense_factors=old_offense;new_model.offense_factors=new_offense;
 live.model=&old_model;live.modeldata=old_model;live.animation=&old_animations[4];live.animnum=4;live.animpos=position;
 live.attacking=1;live.nextanim=777;live.map=2;live.exists=1;strcpy(live.name,"entity");live.scripts=&live_scripts;
 live.defense=live_defense;live.offense_factors=live_offense;model_cache[0].model=&new_model;
 time=elapsed?100:0;selectScreen=screen;numPlatforms=100;
 lookups=uninit_calls=colours=sets=frames=delays=clears=copies=callback_checks=callbacks=0;
}
#undef assert
#define assert(c) do{if(!(c)){fprintf(stderr,"Model switch revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
static void check(int sync_api,int require_animation,int refresh,int schedule,int callback_api,int count_platforms,int clear_before_copy) {
 for(int wrapper=0;wrapper<2;++wrapper)for(int flag=0;flag<2;++flag)
 for(int mask=0;mask<8;++mask)for(int has_current=0;has_current<2;++has_current)
 for(int fallback=0;fallback<8;++fallback)for(int kind=0;kind<2;++kind)
 for(int elapsed=0;elapsed<2;++elapsed)for(int screen=0;screen<2;++screen)
 for(int enemy=0;enemy<2;++enemy)for(int position=0;position<=2;position+=2) {
  ++cases;reset(mask,has_current,fallback,kind,elapsed,screen,enemy,position,1);
  int inherit=wrapper && !(mask&MODEL_NO_COPY),legacy_bypass=wrapper && !sync_api && !flag;
  s_anim *expected_current=has_current?&new_animations[4]:inherit?&old_animations[4]:NULL;
  int synced=sync_api && flag && (!require_animation || expected_current!=NULL);
  int chosen=4;
  if(!legacy_bypass && !synced) {
   int spawn=inherit || (fallback&1),respawn=inherit || (fallback&2),select=inherit || (fallback&4);
   if((!screen && !elapsed) || enemy)chosen=spawn?ANI_SPAWN:ANI_IDLE;
   else if(!screen && elapsed)chosen=respawn?ANI_RESPAWN:spawn?ANI_SPAWN:ANI_IDLE;
   else chosen=select?ANI_SELECT:ANI_IDLE;
   expected_current=(inherit && chosen>0 && !(fallback&(1<<(chosen-1))))?&old_animations[chosen]:&new_animations[chosen];
  }
  if(wrapper)set_model_ex(&live,"new",-1,&new_model,flag);
  else ent_set_model(&live,"new",flag);
  assert(live.model==&new_model && live.modeldata.name==new_model.name);
  assert(live.modeldata.type==(wrapper?TYPE_PLAYER:(enemy?TYPE_ENEMY:TYPE_PLAYER)));
  assert(live.animation==expected_current && live.animnum==chosen);
  int expected_pos=legacy_bypass || synced?position:0;
  if(synced && schedule && expected_pos>=expected_current->numframes)expected_pos=expected_current->numframes-1;
  assert(live.animpos==expected_pos);
  assert(live.attacking==((!synced && sync_api) || (wrapper && !sync_api && flag)?0:1));
  assert(uninit_calls==1 && colours==(wrapper?legacy_bypass?1:2:1));
  assert(sets==(!legacy_bypass && !synced));
  int expected_frames=legacy_bypass?0:synced?refresh:1;
  assert(frames==expected_frames && delays==(synced && schedule));
  int next=777;
  if(expected_frames && expected_current && expected_pos<expected_current->numframes)next=900+expected_pos;
  if(synced && schedule)next=time+20+expected_pos;
  assert(live.nextanim==next && numPlatforms==100+(count_platforms && new_model.hasPlatforms));
  assert(copies==wrapper && clears==(wrapper && clear_before_copy && (mask&MODEL_NO_SCRIPT_COPY)!=0));
  assert(callback_checks==(wrapper && callback_api?2:0) && callbacks==(wrapper && callback_api));
  for(int i=0;i<5;++i){int copied=wrapper && sync_api && i<3;assert(live_defense[i].marker==(copied?30:70)+i);assert(live_defense[i].factor==(copied?31:71)+i);assert(live_offense[i]==(copied?41:81)+i);}
  assert(new_model.speed==(inherit && !kind?1.5f:kind?8:0));
  assert(new_model.runspeed==(inherit && !kind?2.5f:kind?9:0));
  assert(new_model.runjumpheight==(inherit && !kind?3:11));
  assert(new_model.icon.def==(inherit && !kind?3:kind?9:-1));
  assert(new_model.icon.pain==(inherit && !kind?4:kind?9:-1));
  int weapon_copy=inherit && !(mask&MODEL_NO_WEAPON_COPY);
  assert(new_model.weapnum==(weapon_copy?7:5));
  assert(new_model.weapon==(kind?new_weapons:weapon_copy?old_weapons:NULL));
  assert(new_model.numweapons==(weapon_copy && !kind?3:2));
 }
 /* A wrapper targeting its current model returns before copying or callbacks. */
 ++cases;reset(0,1,7,1,1,0,0,2,1);set_model_ex(&live,"old",-1,&old_model,1);
 assert(live.model==&old_model && live.animation==&old_animations[4] && live.attacking==1 && live.animpos==2);
 assert(!uninit_calls && !colours && !copies && !callbacks && numPlatforms==100);
}
int main(void) {@CHECKS@assert(cases==@TOTAL@);return 0;}
'''
                for key, value in {'COUNTERS': counters, 'FUNCTIONS': functions,
                    'CHECKS': '\n'.join(checks), 'TOTAL': str(16385 * len(checks))}.items():
                    program = program.replace('@' + key + '@', value)
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4), program, flags=re.MULTILINE)
                native(program, extra_flags=('-Wno-unused-function', '-Wno-unused-variable',
                    '-Wno-error=misleading-indentation'))

    def test_classic_weapon_model_and_player_record_order(self):
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-model-switch-contracts.json')
        rows = [row for row in fixture['sources'] if row['engine'] == '3842']
        code = (ROOT / 'src/engines/3842/openbor.c').read_text()
        methods = '\n'.join(function(code, name) for name in (
            'obor_entity_type_matches', 'obor_apply_weapon_model', 'set_weapon'))
        checks = '\n'.join('obor_profile_build = %du; check(%d, %d);' % (
            row['revision'], row['weapon_model_first'], row['weapon_player_type_is_mask']) for row in rows)
        native(r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>

enum { TYPE_PLAYER = 1, TYPE_ENEMY = 2 };
typedef struct { int type, numweapons, *weapon, weaploss[1]; } s_model;
typedef struct { s_model modeldata, *defaultmodel; int playerindex; } entity;
static struct { int weapnum; } player[1];
static struct { int setweap; } stage = {9}, *level = &stage;
static uint32_t obor_profile_build;
static int changed_loss, saved_at_change, model_index, model_sync, model_calls;
static s_model *selected_model;

static void set_model_ex(entity *ent, char *name, int index, s_model *model, int sync)
{
    assert(name == NULL);
    ++model_calls;
    saved_at_change = player[0].weapnum;
    model_index = index;
    selected_model = model;
    model_sync = sync;
    ent->modeldata.weaploss[0] = changed_loss;
}

@METHODS@

static void check(int first, int player_mask)
{
    s_model default_model = {0};
    int models[] = {17, 0};
    const int types[] = {TYPE_PLAYER, TYPE_ENEMY, TYPE_PLAYER | TYPE_ENEMY};
    for (int wp = 0; wp <= 3; ++wp)
    for (int anim = 0; anim <= 1; ++anim)
    for (int kind = 0; kind < 3; ++kind)
    for (int old_loss = 2; old_loss <= 3; ++old_loss)
    for (changed_loss = 2; changed_loss <= 3; ++changed_loss)
    {
        entity actor = {{types[kind], 2, models, {old_loss}}, &default_model, 0};
        int is_player = kind == 0 || (kind == 2 && player_mask);
        int equipped = (first ? changed_loss : old_loss) >= 3 ? wp : level->setweap;
        player[0].weapnum = -1;
        model_calls = 0;
        set_weapon(&actor, wp, anim);
        assert(model_calls == 1);
        assert(saved_at_change == (!first && is_player ? equipped : -1));
        assert(player[0].weapnum == (is_player ? equipped : -1));
        assert(model_index == (wp == 1 ? 17 : -1));
        assert(selected_model == (wp == 1 ? NULL : &default_model));
        assert(model_sync == (wp == 1 ? !anim : 1));
    }
}

int main(void)
{
    @CHECKS@
    return 0;
}
'''.replace('@METHODS@', methods).replace('@CHECKS@', checks))

    def test_campaign_and_selection_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-campaign-contracts.json')
        rows = fixture['sources']
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(fixture['boundary_controls']) <= {r['revision'] for r in rows})
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(s['engine'] == profile['engine'] and s['first'] <= revision <= s['last']
                   for s in fixture['coverage']):
                self.assertIn(revision, {r['revision'] for r in rows})

        def expression(body, marker):
            start = body.index('(', body.index(marker))
            depth = 0
            for i in range(start, len(body)):
                depth += (body[i] == '(') - (body[i] == ')')
                if not depth:
                    return body[start + 1:i]
            raise AssertionError('Unclosed native condition: ' + marker)

        for engine in sorted({r['engine'] for r in rows}):
            with self.subTest(engine=engine):
                source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text()
                game, level, select, status, update, order, main, scroll = (
                    function(source, n) for n in ('playgame', 'playlevel', 'selectplayer',
                        'updatestatus', 'update', 'load_levelorder', 'openborMain', 'update_scroller'))
                begin = game[game.index('memset(player,'):game.index('if((useSavedGame')]
                phase = level[level.index('kill_all();'):level.index('time = 0;')]
                finish = game[game.index('bonus += save->times_completed++;'):]
                finish = finish[:finish.index('\n\t\t}')]
                level_fade = next(line for line in level.splitlines() if 'fade_out(0, 0);' in line)
                skip_case = order.split('case CMD_LEVELORDER_SKIPSELECT:', 1)[1].split('break;', 1)[0]
                noselect = expression(select, 'if(obor_profile_build < 3698 ?' if 'if(obor_profile_build < 3698 ?' in select
                    else 'if(skipselect[0][0] || set->noselect)')
                if 'if(obor_profile_build < 3698)' in select:
                    start = select.index('if(obor_profile_build < 3698)')
                    name_copy = select[start:select.index('//else continue;', start)]
                else:
                    name_copy = 'strncpy(player[i].name, skipselect[i], MAX_NAME_LEN);'
                join = expression(status, 'if((player[i].playkeys')
                start = status.index('model = obor_profile_build < 3698 ?' if 'model = obor_profile_build < 3698 ?' in status
                    else 'model = skipselect[i][0]?')
                lookup = status[start:status.index(';', start) + 1]
                timer = expression(update, 'if(level->settime > 0')
                # This fixture covers the later campaign path. Earlier profiles
                # have their own combined HUD and frame-order contract.
                status_region = update[update.index('/************ gfx queueing'):]
                status_calls = '\n'.join(next(line for line in status_region.splitlines() if re.search(r'\b' + name + r'\(\);', line))
                    for name in ('updatestatus', 'predrawstatus', 'drawstatus'))
                scroller = expression(scroll, 'if(!findent(TYPE_ENDLEVEL)')
                quick = expression(game, 'if(obor_profile_build >= 3700 && useSave)' if 'if(obor_profile_build >= 3700 && useSave)' in game
                    else 'if(useSave)')
                start = main.index('if(obor_profile_build >= 3700) loadGameFile();') if 'if(obor_profile_build >= 3700) loadGameFile();' in main else main.index('loadGameFile();\n\t\t\tplaygame(')
                stop = main.index(';', main.index('playgame(', start)) + 1
                skip_start = main[start:stop]
                success = re.search(r'return [^;]+;\s*//4player', level)
                self.assertIsNotNone(success)
                success = success[0].split(';', 1)[0] + ';'
                checks = []
                for row in rows:
                    if row['engine'] != engine:
                        continue
                    self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                    phase_id = {'new_game': 0, 'nosave': 1, 'post_load': 2}[row['save_phase']]
                    flag_id = {'new_game': 0, 'nosave_else': 1, 'nosave_always': 2}[row['game_initial_flag']]
                    checks.append('obor_profile_build=%d;check(%d,%d,%d,%d,%d,%d,%d,%d);' % (
                        row['revision'], row['runtime_skipselect'], row['restore_flag_required'],
                        phase_id, flag_id, row['type2_status_gate'], row['fade_gate'],
                        row['completion_hof_gate'], row['quick_exit']))
                program = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define MAX_PLAYERS 4
#define MAX_NAME_LEN 31
#define FLAG_ANYBUTTON 4
#define TYPE_ITEM 1
#define TYPE_OBSTACLE 2
#define TYPE_ENDLEVEL 4
static unsigned obor_profile_build,cases;
static int obor_profile_new_game,nosave,nofadeout,useSave,skiptoset;
typedef struct {int lives,score,colourmap,weapnum,spawnhealth,spawnmp,playkeys;void *ent;char name[32];} s_player;
static s_player player[4];static char skipselect[4][32];
static struct {char *skipselect[4];int maxplayers,noselect,noshowhof;} set_record,*set=&set_record;
static struct {int flag,level,stage,pLives[4],pScores[4],pColourmap[4],pWeapnum[4],pSpawnhealth[4],pSpawnmp[4],credits,times_completed;char pName[4][32];} save_record,*save=&save_record;
static struct {int type,settime;} level_record,*level=&level_record;
static int current_level,current_stage,credits,bonus,level_override,freezeall,nojoin,presence,status_count;
static int endgame;
static char trace[64],lookup_name[32];
static void event(char ch) {size_t n=strlen(trace);assert(n+1<sizeof(trace));trace[n]=ch;trace[n+1]=0;}
static int loadScriptFile(void) {event('R');return 1;}
static void reset_playable_list(int mode) {assert(mode==1);event('P');}
static void kill_all(void) {event('K');}
static void savelevelinfo(void) {event('I');}
static void saveGameFile(void) {event('G');}
static void saveHighScoreFile(void) {event('H');}
static void saveScriptFile(void) {event('S');}
static void load_level(char *filename) {assert(!strcmp(filename,"level"));event('L');nosave=level_override;}
static void fade_out(int a,int b) {assert(!a && !b);event('F');}
static void hallfame(int mode) {assert(mode==1);event('T');}
static void updatestatus(void) {++status_count;}
static void predrawstatus(void) {++status_count;}
static void drawstatus(void) {++status_count;}
static int findent(int mask) {return (presence&mask)!=0;}
typedef struct {int dummy;} Model;
static Model storage,*model;
static Model *findmodel(const char *name) {snprintf(lookup_name,sizeof(lookup_name),"%s",name);return &storage;}
static Model *nextplayermodel(void *unused) {assert(!unused);strcpy(lookup_name,"<next>");return &storage;}
@NEXT_MODEL_SLOT@
static void begin_game(int useSavedGame) {int i;@BEGIN@}
static void phase(void) {char *filename="level";@PHASE@}
static void finish(void) {@FINISH@}
static void level_fade(void) {@FADE@}
static int select_without_file(void) {return (@NOSELECT@);}
static void copy_name(int i) {@COPY@}
static int join(int i) {return (@JOIN@);}
static void choose(int i) {@LOOKUP@(void)model;}
static int timer(void) {return (@TIMER@);}
static void statuses(void) {@STATUSES@}
static int scroller(void) {return (@SCROLLER@);}
static int campaign_exit_requested(void) {return (@QUICK@);}
static int level_success(int type) {@SUCCESS@}
static struct {int count;} arglist;
static char *arguments[5];
#define GET_ARG(i) arguments[i]
#define NAME(s) (s)
#define CHKDEF assert(set)
static void shutdown(int reason,const char *message) {(void)reason;(void)message;abort();}
static void parse_skip(void) {(void)shutdown;int i;char *arg;switch(0){case 0:@SKIP_CASE@break;}}
static int restore_argument,start_loads;
static int loadGameFile(void) {++start_loads;return 1;}
static void playgame(int *players,int target,int restore) {(void)players;assert(target==skiptoset);restore_argument=restore;}
static void skip_start(void) {int players[4]={0};@SKIP_START@}
#undef assert
#define assert(c) do{if(!(c)){fprintf(stderr,"Campaign revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
static void check(int runtime,int saved_flag,int save_phase,int initial_flag,int type2,int faded,int hof,int quick) {
 endgame=0;
 for(int restored=0;restored<2;++restored)for(int flag=0;flag<3;++flag)
 for(int new_before=0;new_before<2;++new_before)for(int nosave_before=0;nosave_before<2;++nosave_before)
 for(int kind=0;kind<3;++kind) {
  ++cases;memset(set,0,sizeof(*set));memset(save,0,sizeof(*save));set->maxplayers=4;
  for(int i=0;i<4;++i){set->skipselect[i]=kind==0?NULL:kind==1?"":"owner";strcpy(skipselect[i],"stale");save->pLives[i]=3+i;save->pScores[i]=101+i;save->pColourmap[i]=2+i;save->pWeapnum[i]=4+i;save->pSpawnhealth[i]=61+i;save->pSpawnmp[i]=21+i;snprintf(save->pName[i],32,"saved%d",i);}
  save->flag=flag;save->level=8;save->stage=9;save->credits=14;
  current_level=0;current_stage=1;credits=17;obor_profile_new_game=new_before;nosave=nosave_before;*trace=0;
  begin_game(restored);int loaded=restored && (!saved_flag || flag);
  assert(!strcmp(trace,loaded?(flag==2?"RP":"R"):""));
  assert(current_level==(loaded?8:0) && current_stage==(loaded?9:1) && credits==(loaded && flag==2?14:17));
  assert(obor_profile_new_game==(initial_flag==0 && !loaded?1:new_before));
  assert(nosave==(initial_flag==2 || (initial_flag==1 && !loaded)?1:nosave_before));
  for(int i=0;i<4;++i) {
   assert(!strcmp(skipselect[i],runtime?(kind==2?"owner":""):"stale"));
   assert(player[i].lives==(loaded && flag==2?3+i:0) && player[i].score==(loaded && flag==2?101+i:0));
   assert(player[i].colourmap==(loaded && flag==2?2+i:0) && player[i].weapnum==(loaded && flag==2?4+i:0));
   assert(player[i].spawnhealth==(loaded && flag==2?61+i:0) && player[i].spawnmp==(loaded && flag==2?21+i:0));
   assert(!strcmp(player[i].name,loaded && flag==2?save->pName[i]:""));
  }
 }
 for(int initial_new=0;initial_new<2;++initial_new)for(int initial_nosave=0;initial_nosave<2;++initial_nosave)
 for(level_override=0;level_override<2;++level_override) {
  obor_profile_new_game=initial_new;nosave=initial_nosave;
  for(int repeat=0;repeat<2;++repeat) {
   ++cases;int before=save_phase==0?obor_profile_new_game:nosave;*trace=0;phase();
   assert(!strcmp(trace,save_phase==2?(level_override?"KIL":"KILGHS"):(before?"KL":"KIGHSL")));
   assert(obor_profile_new_game==(save_phase==0?0:initial_new));
   assert(nosave==(save_phase==2?0:level_override));
  }
 }
 for(nofadeout=0;nofadeout<2;++nofadeout)for(set->noshowhof=0;set->noshowhof<2;++set->noshowhof) {
  ++cases;save->times_completed=3;bonus=7;*trace=0;finish();
  char wanted[16]="G";if(!faded || !nofadeout)strcat(wanted,"F");if(!hof || !set->noshowhof)strcat(wanted,"T");
  assert(!strcmp(trace,wanted) && bonus==10 && save->times_completed==4);
  *trace=0;level_fade();assert(!strcmp(trace,!faded || !nofadeout?"F":""));
 }
 const char *owners[]={NULL,"","owner"};
 for(int owner=0;owner<3;++owner)for(int cached=0;cached<2;++cached)
 for(int key=0;key<2;++key)for(freezeall=0;freezeall<2;++freezeall)for(nojoin=0;nojoin<2;++nojoin) {
  ++cases;for(int i=0;i<4;++i){set->skipselect[i]=(char*)owners[owner];strcpy(skipselect[i],cached?"cache":"");player[i].playkeys=key?FLAG_ANYBUTTON:0;strcpy(player[i].name,"prior");}
  int selected=runtime?cached:owner!=0;
  assert(join(0)==((key || selected) && !freezeall && !nojoin));
  *lookup_name=0;choose(0);assert(!strcmp(lookup_name,selected?(runtime?"cache":owners[owner]):"<next>"));
  for(set->noselect=0;set->noselect<2;++set->noselect)assert(select_without_file()==(runtime?(cached || set->noselect):owner!=0));
  for(int i=0;i<4;++i){copy_name(i);assert(!strcmp(player[i].name,runtime?(cached?"cache":""):owner?owners[owner]:"prior"));}
 }
 for(int count=1;count<4;++count)for(int before=0;before<2;++before) {
  ++cases;arglist.count=count;set->noselect=before;
  for(int i=0;i<5;++i)arguments[i]="";
  if(count>1)arguments[1]="alpha";
  if(count>2)arguments[2]="beta";
  for(int i=0;i<4;++i){set->skipselect[i]=malloc(6);assert(set->skipselect[i]);memcpy(set->skipselect[i],"prior",6);}
  parse_skip();assert(set->noselect==(runtime && count==1?1:before));
  for(int i=0;i<4;++i){assert(!strcmp(set->skipselect[i],i+1<count?arguments[i+1]:"prior"));free(set->skipselect[i]);set->skipselect[i]=NULL;}
 }
 for(level->type=-1;level->type<4;++level->type)for(level->settime=0;level->settime<2;++level->settime)
 for(int active=0;active<2;++active) {
  ++cases;for(int i=0;i<4;++i){player[i].ent=active?&storage:NULL;player[i].lives=active;}
  assert(timer()==(level->settime>0 || ((!type2 || level->type!=2) && !active)));
  status_count=0;statuses();assert(status_count==(!type2 || level->type!=2?3:0));
  assert(level_success(level->type)==((type2 && level->type==2) || active));
  for(presence=0;presence<8;++presence) {
   int expected=!(presence&TYPE_ENDLEVEL) && (type2?(!(presence&(TYPE_ITEM|TYPE_OBSTACLE)) && level->type==1) || level->type==0:
     (!(presence&(TYPE_ITEM|TYPE_OBSTACLE)) && level->type) || level->type!=1);
   assert(scroller()==expected);
  }
 }
 for(useSave=0;useSave<2;++useSave) {
  ++cases;assert(campaign_exit_requested()==(quick && useSave));skiptoset=7;start_loads=0;restore_argument=-1;skip_start();
  assert(start_loads==quick && restore_argument==(quick?useSave:0));
 }
}
int main(void) {@CHECKS@assert(cases==@TOTAL@);return 0;}
'''
                # Only later source lookups call the slot-aware provider. Do
                # not emit an unused static helper for earlier engines.
                slot_provider = ('static Model *nextplayermodeln(void *unused,int slot) '
                    '{assert(slot>=0 && slot<4);return nextplayermodel(unused);}'
                    if re.search(r'\bnextplayermodeln\s*\(', lookup) else '')
                replacements = {'NEXT_MODEL_SLOT': slot_provider,
                    'BEGIN': begin, 'PHASE': phase, 'FINISH': finish,
                    'FADE': level_fade, 'NOSELECT': noselect, 'COPY': name_copy, 'JOIN': join,
                    'LOOKUP': lookup, 'TIMER': timer, 'STATUSES': status_calls, 'SCROLLER': scroller,
                    'QUICK': quick, 'SUCCESS': success, 'SKIP_CASE': skip_case,
                    'SKIP_START': skip_start, 'CHECKS': '\n'.join(checks), 'TOTAL': str(168 * len(checks))}
                for key, value in replacements.items():
                    program = program.replace('@' + key + '@', value)
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4), program, flags=re.MULTILINE)
                native(program)

    def test_animation_script_append_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-animation-script-append.json')
        rows = fixture['sources']
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(fixture['boundary_controls']) <= {r['revision'] for r in rows})
        for engine in sorted({r['engine'] for r in rows}):
            with self.subTest(engine=engine):
                source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text()
                model = function(source, 'load_cached_model')
                case = model.split('case CMD_MODEL_AT_SCRIPT:', 1)[1].split('case CMD_MODEL_AT_CMD:', 1)[0]
                start = re.search(r'static const char(?:\*\s*|\s+)pre_text', model).start()
                constants = model[start:model.index('modelCommands cmd;', start)]
                init_start = model.index('sbsize = size+1;')
                init_end = model.index('scriptbuf = (char*)malloc(sbsize);', init_start) + len('scriptbuf = (char*)malloc(sbsize);')
                identity = (function(source, 'obor_profile_animation_identity')
                            if 'static LONG obor_profile_animation_identity(' in source else '')
                checks = []
                for row in rows:
                    if row['engine'] == engine:
                        self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                        self.assertRegex(row['script_case_sha256'], r'^[0-9a-f]{64}$')
                        checks.append('obor_profile_build=%d;check(%d);' % (row['revision'], row['character_copy']))
                program = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include "anybor_abi.h"
static unsigned obor_profile_build,cases;
static int diagnostics;
int record_diagnostic(const char *format,...) {(void)format;++diagnostics;return 0;}
#define printf record_diagnostic
static void shutdown(int code,const char *format,...) {(void)code;(void)format;abort();}
#define starts_with(a,b) (!strncmp((a),(b),strlen(b)))
#define strclen(s) strlen(s)
@APPEND@
static char *scriptbuf,filename[]="model",namebuf[256],buf[128];
static const char *shutdownmessage;
static size_t sbsize,scriptlen,len;
static ptrdiff_t pos;
static int script_id,ani_id;
typedef int32_t LONG;
typedef struct {int index;} s_anim;
static s_anim animation={7},*newanim=&animation;
@IDENTITY@
@CONSTANTS@
static void initialize(size_t size) {@INITIALIZER@assert(scriptbuf);*scriptbuf=0;scriptlen=0;}
static void generate(void) {
 shutdownmessage=NULL;
 switch(0){case 0:@CASE@}
 @CLEANUP@
}
#undef assert
#define assert(c) do{if(!(c)){fprintf(stderr,"Script append revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
static void check(int character_copy) {
 const char payloads[][8]={{'\n','A','\n'},{'\n','A',0,'B','\n'},{0}};
 const size_t lengths[]={3,5,0};
 const char *prefix="void main()\n{\n    int frame = getlocalvar(\"frame\");\n    int animhandle = getlocalvar(\"animhandle\");\n";
 const char *animation_prefix="    if(animhandle==7)\n    {\n";
 const char *animation_suffix="        return;\n    }\n";
 for(int animated=0;animated<2;++animated)for(int payload=0;payload<3;++payload) {
  ++cases;initialize(4096);assert(sbsize==(character_copy?8193:4097));
  diagnostics=0;script_id=-1;ani_id=animated?0:-1;
  const char *body=payload==0?"\nA\n":payload==1?(character_copy?"\nAB\n":"\nA"):"";
  for(int repeat=1;repeat<=2;++repeat) {
   ++cases;memset(buf,0,sizeof(buf));memcpy(buf,"prefix @script",14);
   memcpy(buf+14,payloads[payload],lengths[payload]);
   memcpy(buf+14+lengths[payload],"@end_script",12);pos=0;
   generate();assert(!shutdownmessage);char expected[1024];strcpy(expected,prefix);
   if(animated)strcat(expected,animation_prefix);
   for(int j=0;j<repeat;++j)strcat(expected,body);
   if(animated)strcat(expected,animation_suffix);
   strcat(expected,"\n}\n");
   assert(!strcmp(scriptbuf,expected) && scriptlen==strlen(expected));
   assert(pos==(ptrdiff_t)(14+lengths[payload]+11) && !diagnostics);
   assert(script_id==(animated?ani_id:-1));
  }
  free(scriptbuf);scriptbuf=NULL;
 }
}
int main(void) {@CHECKS@return 0;}
'''
                for key, value in {'APPEND': function(source, 'buffer_append'), 'CONSTANTS': constants, 'IDENTITY': identity,
                    'INITIALIZER': model[init_start:init_end], 'CASE': case,
                    'CLEANUP': 'lCleanup: return;' if 'goto lCleanup' in case else '',
                    'CHECKS': '\n'.join(checks)}.items():
                    program = program.replace('@' + key + '@', value)
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4), program, flags=re.MULTILINE)
                native(program, include_dirs=(ROOT / 'src/port/libretro',),
                       extra_flags=('-Wno-unused-const-variable', '-Wno-unused-variable'))

    def test_text_inclusion_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-text-inclusion-contracts.json')
        rows = fixture['sources']
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(fixture['boundary_controls']) <= {r['revision'] for r in rows})
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(s['engine'] == profile['engine'] and s['first'] <= revision <= s['last']
                   for s in fixture['coverage']):
                self.assertIn(revision, {r['revision'] for r in rows})
        for engine in sorted({r['engine'] for r in rows}):
            with self.subTest(engine=engine):
                source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text()
                dispatch = []
                for name in ('load_cached_model', 'load_level'):
                    body = function(source, name)
                    use = body.index('handle_txt_include(command')
                    start = body.rfind('if(command && command[0])', 0, use)
                    self.assertGreaterEqual(start, 0)
                    brace = body.index('{', start)
                    wrapper = function('void selected(void) ' + body[brace:], 'selected')
                    dispatch.append(body[start:brace] + wrapper[wrapper.index('{'):])
                checks = []
                for row in rows:
                    if row['engine'] != engine:
                        continue
                    self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                    checks.append('obor_profile_build=%d;check(%d,%d,%d);' % (
                        row['revision'], row['model_include'], row['level_include'], row['missing_file_fatal']))
                program = r'''
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
#include <setjmp.h>
#define stricmp strcasecmp
typedef struct {char *args[2];} ArgList;
#define GET_ARGP(N) (arglist->args[N])
#define GET_INT_ARGP(N) atoi(GET_ARGP(N))
static unsigned obor_profile_build,cases;
static char diagnostic[512];static jmp_buf stop;
static int loads,fatal;
static int record_diagnostic(const char *format,...) {
 va_list ap;va_start(ap,format);size_t n=strlen(diagnostic);
 int result=vsnprintf(diagnostic+n,sizeof(diagnostic)-n,format,ap);va_end(ap);
 assert(result>=0 && (size_t)result<sizeof(diagnostic)-n);return result;
}
#define printf record_diagnostic
static void shutdown(int code,const char *format,...) {
 assert(code==1);va_list ap;va_start(ap,format);
 vsnprintf(diagnostic,sizeof(diagnostic),format,ap);va_end(ap);fatal=1;longjmp(stop,1);
}
static int buffer_pakfile(char *name,char **out,size_t *size) {
 ++loads;*out=NULL;*size=0;
 if(!strcmp(name,"missing"))return 0;
 assert(!strcmp(name,"child"));*size=strlen("inside\n");*out=malloc(*size+1);assert(*out);
 memcpy(*out,"inside\n",*size+1);return 1;
}
@HELPER@
static char *command,*filename,fnbuf[128],*buf;
static ArgList arglist;static ptrdiff_t pos;static size_t size;
static void model_dispatch(void) {@MODEL@}
static void level_dispatch(void) {@LEVEL@}
#undef assert
#define assert(c) do{if(!(c)){fprintf(stderr,"Text inclusion revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
static void check(int model_support,int level_support,int missing_fatal) {
 const char *commands[]={"@include","@include","@jump","@end","@filename","unknown",""};
 const char *values[]={"child","missing","7","","other","",""};
 const char *initial="head\n@include child\n";
 for(int level=0;level<2;++level)for(int q=0;q<7;++q) {
  ++cases;size=strlen(initial);buf=malloc(size+1);assert(buf);memcpy(buf,initial,size+1);
  size_t initial_size=size;pos=5;filename="main";*fnbuf=0;*diagnostic=0;loads=fatal=0;
  command=(char*)commands[q];arglist.args[0]=command;arglist.args[1]=(char*)values[q];
  int support=level?level_support:model_support;
  if(!setjmp(stop)){if(level)level_dispatch();else model_dispatch();}
  assert(fatal==(support && q==1 && missing_fatal));
  assert(loads==(support && q<2));
  if(fatal)assert(!strcmp(diagnostic,"Can't find file 'missing' to include.\n"));
  else if(*command && (!support || q==1 || q==5)) {
   char wanted[256];
   if(support)snprintf(wanted,sizeof(wanted),"Command '%s' not understood in file 'main'!\n",command);
   else if(level)snprintf(wanted,sizeof(wanted),"Command '%s' not understood!",command);
   else snprintf(wanted,sizeof(wanted),"Command '%s' not understood in file 'main'!",command);
   assert(!strcmp(wanted,diagnostic));
  } else assert(!*diagnostic);
  if(support && q==0) {
   const char *expected="head\n#include child\r\n@end\r\n@filename child\r\ninside\n\r\n@filename main\r\n@jump 5\r\n";
   assert(!strcmp(buf,expected) && size==strlen(expected) && pos==(ptrdiff_t)(initial_size+6));
  } else {
   assert(!strcmp(buf,initial) && size==initial_size);
   assert(pos==(support && q==2?7:support && q==3?(ptrdiff_t)size:5));
  }
  assert(!strcmp(filename,support && q==4?"other":"main"));
  free(buf);buf=NULL;
 }
}
int main(void) {@CHECKS@return 0;}
'''
                for key, value in {'HELPER': function(source, 'handle_txt_include'),
                    'MODEL': dispatch[0], 'LEVEL': dispatch[1], 'CHECKS': '\n'.join(checks)}.items():
                    program = program.replace('@' + key + '@', value)
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4), program, flags=re.MULTILINE)
                native(program, extra_flags=('-Wno-unused-variable', '-Wno-unused-parameter'))

    def test_own_system_property_domains_and_native_effects(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-system-property-contracts.json')
        label_fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-pak-label-contracts.json')
        label_rows = label_fixture['sources']
        self.assertEqual(len(label_rows), len({r['revision'] for r in label_rows}))
        for profile in contract_profiles(label_fixture,
                json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == '3741' and 3500 <= revision <= 3665:
                self.assertIn(revision, {r['revision'] for r in label_rows})
        rows = fixture['sources']
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(s['engine'] == profile['engine'] and s['first'] <= revision <= s['last']
                   for s in fixture['coverage']):
                self.assertIn(revision, {r['revision'] for r in rows})
        introductions = fixture.get('query_introductions', [])
        self.assertEqual(len(introductions), len({(r['engine'], r['revision']) for r in introductions}))
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(s['engine'] == profile['engine'] and s['first'] <= revision <= s['last']
                   for s in fixture.get('query_coverage', [])):
                self.assertIn((profile['engine'], revision),
                              {(r['engine'], r['revision']) for r in introductions})
        fields = ('current_stage', 'current_set', 'current_level', 'nofadeout',
                  'nopause', 'nosave', 'noscreenshot', 'skiptoset', 'useSave',
                  'blockade', 'shadowalpha', 'shadowcolor', 'scrollminz',
                  'scrollmaxz', 'scrollminx', 'scrollmaxx', 'slowmotion[0]', 'slowmotion[1]')
        query_fields = {'usesave': 'useSave', 'slowmotion': 'slowmotion[0]',
                        'slowmotion_duration': 'slowmotion[1]'}
        for engine in sorted({r['engine'] for r in rows}):
            with self.subTest(engine=engine):
                root = ROOT / 'src/engines' / engine
                script = (root / 'openborscript.c').read_text()
                main = (root / 'openbor.c').read_text()
                header = (root / 'openborscript.h').read_text()
                variants = (root / 'source/scriptlib/ScriptVariant.c').read_text()
                variant_header = (root / 'source/scriptlib/ScriptVariant.h').read_text()
                records = []
                for tag, alias in (('enum VariantType', 'VARTYPE'), ('struct ScriptVariant', 'ScriptVariant')):
                    start = variant_header.index('typedef ' + tag)
                    end = re.search(r'\}\s*' + alias + r'\s*;', variant_header[start:])
                    self.assertIsNotNone(end)
                    records.append(variant_header[start:start + end.end()])
                start = header.index('enum systemvariant_enum')
                enum = header[start:header.index('};', start) + 2]
                start = script.index('static const char* svlist[]')
                names = script[start:script.index('};', start) + 2]
                start = script.index('#define MAPSTRINGS(')
                macro = script[start:script.index('\n\n', start)]
                methods = system_variant_methods(script)
                converters = '\n'.join(function(variants, n) for n in (
                    'ScriptVariant_ChangeType', 'ScriptVariant_Clear',
                    'ScriptVariant_IntegerValue', 'ScriptVariant_DecimalValue'))
                callbacks = '\n'.join(function(main, n) for n in (
                    'getsyspropertybyindex', 'changesyspropertybyindex'))
                dispatcher = function(script, 'Script_GetStringMapFunction')
                refs = set(re.findall(r'\(void\*\)\s*(\w+)', dispatcher))
                implemented = {'openbor_systemvariant', 'openbor_changesystemvariant',
                               'mapstrings_systemvariant', 'mapstrings_changesystemvariant'}
                dispatcher = '\n'.join('static void %s(void) {}' % n
                    for n in sorted(refs - implemented)) + '\n' + dispatcher
                legacy = ''
                if any(r['engine'] == engine and 'write_names' in r for r in rows):
                    bank = fixture['legacy_write_fields']
                    legacy = Path(__file__).with_name('system_legacy_contract.c.in').read_text()
                    legacy = legacy.replace('@LEGACY_BANK@', '\n'.join(
                        'case %d:return %s;' % (i, name) for i, name in enumerate(bank)))
                    legacy = legacy.replace('@LEGACY_COUNT@', str(len(bank)))
                    legacy = legacy.replace('@LEGACY_NARROW@', ' || '.join(
                        'k==%d' % i for i, name in enumerate(bank) if name.startswith('slowmotion[')))

                contexts, definitions = [], []
                for row in rows:
                    if row['engine'] != engine:
                        continue
                    self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                    tag = 'profile_' + str(row['revision'])
                    definitions.append('static const char *%s[]={%s};' % (
                        tag, ','.join(json.dumps(n) for n in row['names'])))
                    if 'write_names' in row:
                        definitions.append('static const char *%s_writes[]={%s};' % (
                            tag, ','.join(json.dumps(n) for n in row['write_names'])))
                        for suffix, values in [('read_lookup', row['read_lookup']),
                                               ('write_lookup', row['write_lookup']),
                                               ('targets', row['write_targets'])]:
                            definitions.append('static const int %s_%s[]={%s};' % (
                                tag, suffix, ','.join(str(v) for v in values)))
                        kinds = {'integer': 'VT_INTEGER', 'decimal': 'VT_DECIMAL',
                                 'pointer': 'VT_PTR', 'string': 'VT_STR'}
                        definitions.append('static const legacy_expected %s_values[]={%s};' % (
                            tag, ','.join('{%s,%s,%d,%s}' % (kinds[v['kind']],
                                json.dumps(v.get('number', 0)), v.get('pointer', 0),
                                json.dumps(v.get('text', ''))) for v in row['read_values'])))
                        contexts.append('obor_profile_build=%d;legacy_domains(%s,%s_read_lookup,%s_values,%d,%s_writes,%s_write_lookup,%s_targets,%d);' % (
                            row['revision'], tag, tag, tag, len(row['names']), tag,
                            tag, tag, len(row['write_names'])))
                        continue
                    contexts.append('obor_profile_build=%d;domains(%s,%d);' % (
                        row['revision'], tag, len(row['names'])))
                    for name in sorted(set(row['getters']) | set(row['setters'])):
                        if name not in row['names']:
                            continue
                        get = row['getters'].get(name)
                        put = row['setters'].get(name)
                        key = query_fields.get(name, name)
                        index = fields.index(key) if key in fields else -1
                        target = fields.index(put['target']) if put else -1
                        narrow = put is not None and put['cast'] == 'unsigned char'
                        contexts.append('effect(%s,%d,%d,%d,%d,%d);' % (
                            json.dumps(name), bool(get), index, get is not None and get['kind'] == 'decimal',
                            target, narrow))
                    if 'system_limits' in row:
                        limits = row['system_limits']
                        self.assertEqual(set(limits), {'self', 'maxima', 'waiting_returns'})
                        contexts.append('system_limits(%d,%d,%d);' % (
                            limits['self'], limits['maxima'], limits['waiting_returns']))
                for row in fixture.get('query_introductions', []):
                    if row['engine'] == engine:
                        self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                        self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
                        contexts.append('obor_profile_build=%d;system_limits(%d,%d,-1);' % (
                            row['revision'], row['self'], row['maxima']))
                string_limits = re.findall(r'(?m)^#define[ \t]+MAX_STR_VAR_LEN[ \t]+([0-9]+)\b',
                    (root / 'source/scriptlib/depends.h').read_text())
                self.assertEqual(len(string_limits), 1)
                string_limit = int(string_limits[0])
                self.assertTrue(32 <= string_limit <= 4095)
                label_checks = ''
                pak_provider = ('static void getPakName(char *out,int size,int index) '
                    '{(void)index;snprintf(out,size,"test");}')
                if engine == '3741':
                    pak_provider = ('static void writeToLogFile(const char *format,...) '
                        '{(void)format;abort();}\nstatic void borExit(int code) '
                        '{(void)code;abort();}\n' +
                        function((root / 'source/utils.c').read_text(), 'getPakName'))
                    label_checks = r'''
static void pak_labels(int available) {
 assert(obor_systemvariant_available(_sv_pakname)==available);
 static const struct {const char *path,*label;} paths[]={@LABEL_PATHS@};
 for(unsigned i=0;i<sizeof(paths)/sizeof(*paths);++i)for(int form=0;form<3;++form) {
  ++cases;reset();strcpy(packfile,paths[i].path);memset(cache[0],'Z',sizeof(cache[0]));
  ScriptVariant name=text("pakname"),result=integer(911),*out=&result,*args[]={&name};
  if(form==1)mapstrings_systemvariant(args,1);
  if(form==2) {
   int logical=-1;
   for(int k=0;k<_sv_the_end;++k)if(obor_systemvariant_native(k)==_sv_pakname){logical=k;break;}
   assert((logical>=0)==available);name=integer(logical);
  }
  assert(openbor_systemvariant(args,&out,1)==(available?S_OK:E_FAIL));
  assert(out==(available?&result:NULL));
  if(available) {
   assert(result.vt==VT_STR && !strcmp(StrCache_Get(result.strVal),paths[i].label));
   assert(StrCache_Get(result.strVal)[strlen(paths[i].label)]==0);
   assert(!*diagnostic && cache[0][MAX_STR_VAR_LEN]=='Z');
  } else if(form==2)assert(result.vt==VT_EMPTY);
  else assert(result.vt==VT_INTEGER && result.lVal==911);
 }
 if(available)for(int edge=0;edge<3;++edge) {
  ++cases;reset();
  if(edge==0)strcpy(packfile,"abc");
  else {memset(packfile,'a',MAX_STR_VAR_LEN-1+edge);strcpy(packfile+MAX_STR_VAR_LEN-1+edge,".pak");}
  ScriptVariant name=text("pakname"),result=integer(911),*out=&result,*args[]={&name};
  assert(openbor_systemvariant(args,&out,1)==(edge==1?S_OK:E_FAIL));
  assert(out==(edge==1?&result:NULL));
  if(edge==1)assert(result.vt==VT_STR && strlen(StrCache_Get(result.strVal))==MAX_STR_VAR_LEN);
  else assert(result.vt==VT_EMPTY);
 }
}
'''.replace('@LABEL_PATHS@', ','.join('{%s,%s}' %
                        (json.dumps(row['path']), json.dumps(row['label']))
                        for row in label_fixture['cases']))
                    for row in label_rows:
                        self.assertEqual(row['engine'], engine)
                        self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                        self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
                        contexts.append('obor_profile_build=%d;pak_labels(%d);' %
                            (row['revision'], row['available']))
                read_fields = '\n'.join('case %d:return %s;' % (i, name) for i, name in enumerate(fields))
                initializers = '\n'.join('%s=%d;' % (name, 201 + i) for i, name in enumerate(fields))
                program = r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
typedef int32_t LONG;typedef double DOUBLE;typedef void VOID;typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define stricmp strcasecmp
@RECORDS@
static unsigned obor_profile_build,cases;
#define MAX_STR_VAR_LEN @STRING_LIMIT@
static char cache[4][MAX_STR_VAR_LEN+1],diagnostic[512];static int collects;
static char *StrCache_Get(int index) {assert(index>=0 && index<4);return cache[index];}
static int StrCache_Pop(void) {return 0;}
static void StrCache_Collect(int index) {assert(index>=0 && index<4);++collects;}
@CONVERTERS@
static int record_diagnostic(const char *format,...) {
 va_list ap;va_start(ap,format);size_t n=strlen(diagnostic);
 int result=vsnprintf(diagnostic+n,sizeof(diagnostic)-n,format,ap);va_end(ap);
 assert(result>=0 && (size_t)result<sizeof(diagnostic)-n);return result;
}
#define printf record_diagnostic
@ENUM@
@NAMES@
@SEARCH@
@MACRO@
typedef struct {int unused;} entity;
typedef struct {int unused;} s_screen;
static s_screen *canvas;
static entity player[4],*self,*smartbomber,*textbox;
static struct {int width,numpalettes,pos,waiting;} level_record,*level=&level_record;
static struct {int effectvol,musicvol,soundvol;} savedata;
static struct {int hRes,vRes;} videomodes;
static struct {int maxplayers;struct {char *branchname;} levelorder[1];} levelsets[1];
/* Level-set storage is a separate native contract;observe the supplied record. */
static int obor_level_set_player_count(int index) {assert(index==0);return levelsets[0].maxplayers;}
static int ent_count,ent_max,gameOver,selectScreen,titleScreen,hallOfFame,showComplete,menuScreen;
static int optionsMenu,systemoptionsMenu,cheatoptionsMenu,controloptionsMenu,soundoptionsMenu;
static int videooptionsMenu,startgameMenu,newgameMenu,loadgameMenu;
static int time,pause,gfx_x_offset,gfx_y_offset,gfx_y_offset_adj,lasthitc,lasthitt;
static int current_set,current_level,current_palette,current_stage,panel_height;
static int max_entity_vars,max_global_vars,max_indexed_vars,max_script_vars,models_cached,models_loaded;
static int nofadeout,nojoin,nopause,nosave,noscreenshot,pixelformat,shadowalpha,shadowcolor,skiptoset,useSave;
static int viewportx,viewporty,viewportw,viewporth,max_attack_types,max_animations,sample_play_id;
static float lasthita,lasthitx,lasthitz,advancex,advancey,blockade,scrollminz,scrollmaxz,scrollminx,scrollmaxx;
static int light[2];static char *currentScene,*branch_name;static void *background,*vscreen;
static @SLOWTYPE@ slowmotion[2];
#define TYPE_ENEMY 1
#define TYPE_PLAYER 2
#define TYPE_NPC 3
#define GAME_SPEED 200
#define PLAYER_MAX_Z 240
#define PLAYER_MIN_Z 160
#define KBYTES 1
static int count_ents(int kind) {return kind+10;}
static int getSystemRam(int unit) {return unit+20;}
static int getFreeRam(int unit) {return unit+30;}
static int getUsedRam(int unit) {return unit+40;}
static int timer_gettick(void) {return 991;}
static char packfile[512]="test.pak";
@PAK_HEADER@
@PAK_PROVIDER@
@CALLBACKS@
@METHODS@
@DISPATCHER@
static double field(int index) {switch(index){@READ_FIELDS@default:abort();}}
static ScriptVariant integer(int number) {ScriptVariant v={0};v.vt=VT_INTEGER;v.lVal=number;return v;}
static ScriptVariant text(const char *name) {ScriptVariant v={0};v.vt=VT_STR;v.strVal=1;snprintf(cache[1],sizeof(cache[1]),"%s",name);return v;}
static void reset(void) {
 @INITIALIZERS@
 strcpy(packfile,"test.pak");
 current_set=current_level=0;levelsets[0].levelorder[0].branchname="branch";
 *diagnostic=0;collects=0;
}
static int physical(const char *name) {
 for(int i=0;i<_sv_the_end;++i)if(!strcmp(svlist[i],name))return i;
 return _sv_the_end;
}
#undef assert
#define assert(c) do{if(!(c)){fprintf(stderr,"System property revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
static void domains(const char **names,int count) {
 assert(Script_GetStringMapFunction((void*)openbor_systemvariant)==(void*)mapstrings_systemvariant);
 assert(Script_GetStringMapFunction((void*)openbor_changesystemvariant)==(void*)mapstrings_systemvariant);
 assert(sizeof(svlist)/sizeof(*svlist)==_sv_the_end);
 for(int i=0;i<_sv_the_end;++i) {
  ++cases;reset();int logical=-1;
  for(int j=0;j<count;++j)if(!strcmp(names[j],svlist[i]))logical=j;
  assert(obor_systemvariant_available(i)==(logical>=0));
  ScriptVariant a=text(svlist[i]),*v[]={&a};mapstrings_systemvariant(v,1);
  assert(a.vt==(logical<0?VT_STR:VT_INTEGER));
  assert(collects==(logical>=0));
  if(logical>=0){assert(a.lVal==logical && obor_systemvariant_native(logical)==i && !*diagnostic);}
  else {char wanted[256];snprintf(wanted,sizeof(wanted),"openborvariant: System variable name not found: '%s'\n",svlist[i]);assert(!strcmp(wanted,diagnostic));}
 }
 assert(obor_systemvariant_native(-1)==_sv_the_end && obor_systemvariant_native(count)==_sv_the_end);
 assert(obor_systemvariant_native(INT_MAX)==_sv_the_end);
}
static void effect(const char *name,int readable,int field_id,int decimal,int target,int narrow) {
 for(int numeric=0;numeric<2;++numeric) {
  ++cases;reset();double before[18];for(int i=0;i<18;++i)before[i]=field(i);
  ScriptVariant a=text(name),result=integer(911),*out=&result,*args[]={&a};
  if(numeric)mapstrings_systemvariant(args,1);
  assert(a.vt==VT_STR || obor_systemvariant_native(a.lVal)==physical(name));
  assert(openbor_systemvariant(args,&out,1)==(readable?S_OK:E_FAIL));
  assert(out==(readable?&result:NULL));
  assert(a.vt==VT_INTEGER && collects==1);
  if(readable) {
   if(!strcmp(name,"current_branch")){assert(result.vt==VT_STR && !strcmp(StrCache_Get(result.strVal),"branch"));}
   else {double expected=field_id>=0?before[field_id]:991;assert(result.vt==(decimal?VT_DECIMAL:VT_INTEGER));assert((decimal?result.dblVal:result.lVal)==expected);}
   assert(!*diagnostic);
  } else assert(result.vt==VT_EMPTY && !strcmp(diagnostic,"Unknown system property name.\n"));
  for(int i=0;i<18;++i)assert(field(i)==before[i]);
  for(int value_type=0;value_type<3;++value_type) {
   ++cases;reset();for(int i=0;i<18;++i)before[i]=field(i);
   a=text(name);ScriptVariant value=integer(300);result=integer(911);out=&result;
   if(value_type==1){value.vt=VT_DECIMAL;value.dblVal=300.75;}
   if(value_type==2){value.vt=VT_STR;value.strVal=2;strcpy(cache[2],"unconverted");}
   ScriptVariant *put[]={&a,&value};if(numeric)mapstrings_systemvariant(put,2);
   assert(openbor_changesystemvariant(put,&out,2)==(target>=0?S_OK:E_FAIL));
   assert(out==(target>=0?&result:NULL) && result.vt==VT_INTEGER && result.lVal==911);
   assert(a.vt==VT_INTEGER && collects==1 && !*diagnostic);
   for(int i=0;i<18;++i)assert(field(i)==(i==target && value_type<2?(narrow?44:300):before[i]));
  }
 }
}
static void system_limits(int has_self,int has_maxima,int waiting_returns) {
 for(int present=0;present<2;++present) {
  level=present?&level_record:NULL;level_record.waiting=419;max_attack_types=513;max_animations=773;
  self=present?player+2:NULL;
  const char *queries[]={"self","maxanimations","maxattacktypes","waiting"};
  for(int q=0;q<(waiting_returns<0?3:4);++q)for(int numeric=0;numeric<2;++numeric) {
   ++cases;reset();int available=q==0?has_self:q<3?has_maxima:1;
   int success=available && (q!=3 || waiting_returns);
   ScriptVariant name=text(queries[q]),result=integer(911),*out=&result,*args[]={&name};
   if(numeric)mapstrings_systemvariant(args,1);
   assert(openbor_systemvariant(args,&out,1)==(success?S_OK:E_FAIL));
   assert(out==(success?&result:NULL));
   if(success) {
    assert(!*diagnostic);
    if(q==0)assert(result.vt==VT_PTR && result.ptrVal==self);
    else assert(result.vt==VT_INTEGER && result.lVal==(q==1?773:513));
   } else {
    assert(result.vt==VT_INTEGER && result.lVal==(available?(present?419:0):911));
    if(available)assert(!strcmp(diagnostic,"Unknown system property name.\n"));
    else {
     char wanted[256],both[512];snprintf(wanted,sizeof(wanted),"openborvariant: System variable name not found: '%s'\n",queries[q]);
     snprintf(both,sizeof(both),"%s%s",wanted,numeric?wanted:"");assert(!strcmp(both,diagnostic));
    }
   }
   if(waiting_returns<0)continue; /* Earlier sources have separate numeric domains. */
   *diagnostic=0;result=integer(911);
   assert(getsyspropertybyindex(&result,physical(queries[q]))==success);
   if(q==3 && !success)assert(result.vt==VT_INTEGER && result.lVal==(present?419:0));
   if(!success)assert(!strcmp(diagnostic,"Unknown system property name.\n"));
  }
  if(waiting_returns<0)continue;
  for(int numeric=0;numeric<2;++numeric)for(int kind=0;kind<3;++kind) {
   ++cases;reset();level_record.waiting=419;
   ScriptVariant name=text("waiting"),value=integer(300),result=integer(911),*out=&result,*args[]={&name,&value};
   if(kind==1){value.vt=VT_DECIMAL;value.dblVal=300.75;}
   if(kind==2){value.vt=VT_STR;value.strVal=2;strcpy(cache[2],"unconverted");}
   if(numeric)mapstrings_systemvariant(args,2);
   assert(openbor_changesystemvariant(args,&out,2)==S_OK && out==&result);
   assert(result.vt==VT_INTEGER && result.lVal==911 && !*diagnostic);
   assert(level_record.waiting==(present && kind<2?300:419));
  }
 }
 level=&level_record;
}
@LEGACY@
@LABEL_CHECKS@
@DEFINITIONS@
int main(void) {@CONTEXTS@return 0;}
'''
                replacements = {'RECORDS': '\n'.join(records), 'CONVERTERS': converters,
                    'ENUM': enum, 'NAMES': names, 'MACRO': macro,
                    'SEARCH': function((root / 'source/utils.c').read_text(), 'searchList'),
                    'CALLBACKS': callbacks, 'METHODS': methods, 'DISPATCHER': dispatcher,
                    'LEGACY': legacy, 'READ_FIELDS': read_fields,
                    'INITIALIZERS': initializers, 'DEFINITIONS': '\n'.join(definitions),
                    'CONTEXTS': '\n'.join(contexts), 'SLOWTYPE': 'unsigned char' if engine == '3741' else 'unsigned'}
                replacements.update(PAK_HEADER=(ROOT / 'src/port/libretro/anybor_pak_name.h').read_text(),
                    PAK_PROVIDER=pak_provider, LABEL_CHECKS=label_checks, STRING_LIMIT=str(string_limit))
                for key, value in replacements.items():
                    program = program.replace('@' + key + '@', value)
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4), program, flags=re.MULTILINE)
                native(program, extra_flags=('-Wno-unused-variable', '-Wno-unused-function',
                    '-Wno-unused-parameter', '-Wno-implicit-fallthrough'))

    def test_system_property_numeric_and_text_domains(self):
        source = (ENGINE / 'openborscript.c').read_text()
        header = (ENGINE / 'openborscript.h').read_text()
        start = header.index('enum systemvariant_enum')
        enum = header[start:header.index('};', start)+2]
        start = source.index('static const char* svlist[]')
        names = source[start:source.index('};', start)+2]
        methods = system_variant_methods(source)
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
#include <string.h>
typedef long LONG;
typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
enum { VT_EMPTY,VT_INTEGER,VT_STR };
typedef struct { int vt; LONG lVal; const char *strVal; } ScriptVariant;
static uint32_t obor_profile_build;
static int read_index,write_index;
static void ScriptVariant_ChangeType(ScriptVariant *v,int type) { memset(v,0,sizeof(*v));v->vt=type; }
static void ScriptVariant_Clear(ScriptVariant *v) { memset(v,0,sizeof(*v)); }
#define MAPSTRINGS(VAR,LIST,COUNT,MESSAGE) do { \
 if((VAR)->vt==VT_STR) {for(prop=0;prop<(COUNT);prop++) \
 if(!strcmp((VAR)->strVal,(LIST)[prop])) break; \
 if(prop<(COUNT)) {ScriptVariant_ChangeType(VAR,VT_INTEGER);(VAR)->lVal=prop;} } \
 (void)propname; } while(0)
ENUM
NAMES
static int getsyspropertybyindex(ScriptVariant *v,int index) { read_index=index;v->vt=VT_INTEGER;v->lVal=index;return index>=0 && index<_sv_the_end; }
static int changesyspropertybyindex(int index,ScriptVariant *v) { assert(v->lVal==123);write_index=index;return index>=0 && index<_sv_the_end; }
METHODS
int main(void) {
    assert(sizeof(svlist)/sizeof(*svlist)==_sv_the_end);
    for(unsigned profile=3780;profile<=3842;++profile) {
        obor_profile_build=profile;int logical=0;
        for(int physical=0;physical<_sv_the_end;++physical) {
            int absent=(profile<3783 && (!strcmp(svlist[physical],"scrollmaxx") || !strcmp(svlist[physical],"scrollminx"))) ||
                       (profile<3838 && !strcmp(svlist[physical],"sample_play_id"));
            ScriptVariant arg={VT_STR,0,svlist[physical]},value={VT_INTEGER,123,0},result={0},*out=&result,*args[]={&arg,&value};
            assert(openbor_systemvariant(args,&out,1)==(absent?E_FAIL:S_OK));
            if(absent) { assert(!out);continue; }
            assert(arg.vt==VT_INTEGER && arg.lVal==logical && out==&result && read_index==physical);
            arg=(ScriptVariant){VT_INTEGER,logical,0};out=&result;
            assert(openbor_systemvariant(args,&out,1)==S_OK && read_index==physical);
            arg=(ScriptVariant){VT_STR,0,svlist[physical]};out=&result;
            assert(openbor_changesystemvariant(args,&out,2)==S_OK && write_index==physical && arg.lVal==logical);
            arg=(ScriptVariant){VT_INTEGER,logical,0};out=&result;
            assert(openbor_changesystemvariant(args,&out,2)==S_OK && write_index==physical);
            ++logical;
        }
        for(int index=logical;index<=_sv_the_end;++index) {
            ScriptVariant arg={VT_INTEGER,index,0},result={0},*out=&result,*args[]={&arg};
            assert(openbor_systemvariant(args,&out,1)==E_FAIL && !out);
        }
        assert(obor_systemvariant_native(-1)==_sv_the_end && obor_systemvariant_native(INT_MAX)==_sv_the_end);
    }
}
'''.replace('ENUM', enum).replace('NAMES', names).replace('METHODS', methods))

    def test_entity_weapon_block_orbit_and_sleep_boundaries(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-entity-state-boundaries.json')
        extra = []
        for row in fixture['sources']:
            self.assertEqual(row['engine'], '3842')
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertEqual(set(row['source_sha256']), {'ent_default_init', 'ent_set_anim',
                'update_animation', 'set_idle', 'set_weapon', 'common_idle_anim', 'common_try_wander'})
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            extra.append(row['revision'])
        boundary = fixture.get('_contract_boundaries')
        required = ({revision for engine, revision in boundary['profiles'] if engine == '3842'}
                    if boundary is not None else {3761, 3769, 3773, *fixture['boundary_controls']})
        self.assertEqual(set(extra), required)
        profiles = sorted(set(extra) | set(range(3780, 3843)))
        source = (ENGINE / 'openbor.c').read_text()
        methods = '\n'.join(function(source, name) for name in (
            'obor_entity_type_matches', 'obor_apply_weapon_model', 'set_weapon', 'set_idle', 'common_block'))
        idle = function(source, 'common_idle_anim')
        start = idle.index('if(obor_profile_build >= 3819 && self->idling)')
        idle_bit = idle[start:idle.index(';', start)+1]
        start = idle.index('else if(validanim(ent,ANI_SLEEP)')
        sleep_check = idle[start:idle.index('{', start)].replace('else if', 'if', 1)
        animate = function(source, 'ent_set_anim')
        start = animate.index('if(obor_profile_build < 3819 && aninum != ANI_SLEEP)')
        animation_time = animate[start:animate.index(';', start)+1]
        update = function(source, 'update_animation')
        start = update.index('if((obor_profile_build >= 3819')
        frame_time = update[start:update.index(';', start)+1]
        wander = function(source, 'common_try_wander')
        start = wander.index('mod = ')
        orbit = wander[start:wander.index('if(dox)', start)]
        initialize = function(source, 'ent_default_init')
        start = initialize.index('if( validanim(e,ANI_SPAWN))')
        spawn_animation = initialize[start:initialize.index('//else set_idle(e);', start)]
        start = initialize.index('if(validanim(e,ANI_SPAWN)', initialize.index('SUBTYPE_NOTGRAB'))
        spawn_action = initialize[start:initialize.index('else', start)]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
static uint32_t obor_profile_build;
enum { TYPE_PLAYER=1,ANI_SLEEP=2,ANI_BLOCK=3,FLAG_SPECIAL=4,ANI_SPAWN=4,ANI_RESPAWN=5,MAX_PLAYERS=1 };
typedef struct entity { struct { int type,weaploss[2],numweapons,*weapon,sleepwait,aggression,holdblock; float speed; } modeldata;
    struct entity *defaultmodel; int playerindex,idling,attacking,inpain,jumping,blocking,animating,
    sleeptime,animnum,sortid,health,pathblocked; void (*takeaction)(void);
} entity;
static entity object,*self=&object;
static struct { int weapnum,keys; } player[1];
static struct { int setweap; } room={2},*level=&room;
static struct { int hRes; } videomodes={320};
static int time=100,model_calls,idle_calls,animation_calls,seen_idle,last_animation,has_spawn,has_respawn;
static int validanim(entity *e,int anim) { assert(e==self);return anim==ANI_SPAWN?has_spawn:(anim==ANI_RESPAWN?has_respawn:1); }
static int common_idle_anim(entity *ent) { assert(ent==self);seen_idle=ent->idling;++idle_calls; IDLE_BIT return 1; }
static void ent_set_anim(entity *ent,int anim,int reset) { assert(ent==self && reset==0);last_animation=anim;++animation_calls; }
static void set_model_ex(entity *ent,char *name,int index,entity *model,int flag) {
    (void)name;(void)index;(void)model;(void)flag;assert(ent==self);++model_calls;ent->modeldata.weaploss[0]=0;
}
METHODS
static void animation_time(entity *ent,int aninum) { ANIMATION_TIME }
static void frame_time(void) { FRAME_TIME }
static int can_sleep(entity *ent) { SLEEP_CHECK { return 1; } return 0; }
static int orbit(void) { int mod; ORBIT return mod; }
static void common_spawn(void) { }
static void initial_spawn(entity *e) { SPAWN_ANIMATION }
static void initial_spawn_action(entity *e) { SPAWN_ACTION }
int main(void) {
    const unsigned profiles[]={PROFILES};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        unsigned profile=profiles[p];
        obor_profile_build=profile;memset(&object,0,sizeof(object));
        object.modeldata.type=TYPE_PLAYER;object.modeldata.weaploss[0]=3;
        player[0].weapnum=99;model_calls=0;
        set_weapon(&object,7,0);assert(model_calls==1 && player[0].weapnum==(profile<3793?2:7));
        object.idling=0;idle_calls=0;set_idle(&object);
        assert(idle_calls==1 && seen_idle==(profile<3819?0:1));
        assert(object.idling==(profile<3819?1:3));
        object.modeldata.sleepwait=5;object.sleeptime=7;animation_time(&object,ANI_BLOCK);
        assert(object.sleeptime==(profile<3819?105:7));
        object.sleeptime=7;animation_time(&object,ANI_SLEEP);assert(object.sleeptime==7);
        for(int idling=0;idling<=3;++idling)for(int sleep=0;sleep<=1;++sleep)
        for(int animating=0;animating<=1;++animating) {
            object.idling=idling;object.animnum=sleep?ANI_SLEEP:ANI_BLOCK;
            object.animating=animating;object.sleeptime=7;
            frame_time();
            int changed=profile<3819?0:(profile<3824?(!sleep&&(idling&2)):(!(idling&2)||(sleep&&!animating)));
            assert(object.sleeptime==(changed?105:7));
        }
        object.sleeptime=time;object.animating=0;
        assert(can_sleep(&object)==(profile==3824));
        object.animating=1;assert(can_sleep(&object)==(profile<3825));
        object.sleeptime=time-1;object.animating=0;assert(can_sleep(&object)==(profile>=3824));
        object.modeldata.speed=2;
        for(int id=-200;id<=200;id+=100)for(int health=-9;health<=9;++health) {
            object.sortid=id;object.health=health;
            int expected=((int)(time/(320/2.0f))+id/100+health/3)%4;
            if(profile>=3801) { if(expected<0)expected=-expected;if((id/100)%2)expected=3-expected; }
            assert(orbit()==expected);
        }
        object.inpain=1;object.animating=0;object.blocking=1;object.modeldata.type=TYPE_PLAYER;
        object.modeldata.holdblock=2;
        player[0].keys=FLAG_SPECIAL;idle_calls=animation_calls=0;common_block();
        if(profile>=3834)assert(animation_calls==1 && object.inpain==0);
        else if(profile==3798 || profile>=3801)assert(animation_calls==0 && idle_calls==0 && object.inpain==1);
        else assert(animation_calls==0 && idle_calls==1);
        for(has_spawn=0;has_spawn<=1;++has_spawn)for(has_respawn=0;has_respawn<=1;++has_respawn) {
            animation_calls=0;initial_spawn(&object);
            int available=has_spawn || (profile>=3787 && has_respawn);
            assert(animation_calls==available);
            if(available)assert(last_animation==(has_spawn?ANI_SPAWN:ANI_RESPAWN));
            object.takeaction=NULL;initial_spawn_action(&object);
            assert(object.takeaction==(available?common_spawn:NULL));
        }
    }
}
'''.replace('METHODS', methods).replace('IDLE_BIT', idle_bit)
           .replace('ANIMATION_TIME', animation_time).replace('FRAME_TIME', frame_time)
           .replace('SLEEP_CHECK', sleep_check).replace('ORBIT', orbit)
           .replace('SPAWN_ANIMATION', spawn_animation).replace('SPAWN_ACTION', spawn_action)
           .replace('PROFILES', ','.join(map(str, profiles))))

    def test_level_shadow_color_and_saved_model_loading_boundaries(self):
        from test_historical_save_bonus import saved_bonus_model_rows
        profiles = [row['revision'] for row in saved_bonus_model_rows()]
        source = (ENGINE / 'openbor.c').read_text()
        start = source.index('case CMD_LEVEL_SHADOWCOLOR:')
        color = source[start:source.index('case CMD_LEVEL_SHADOWALPHA:', start)]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint32_t obor_profile_build;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"saved model profile=%u line=%d\n",obor_profile_build,__LINE__);abort();}}while(0)
enum { VT_EMPTY,VT_PTR };
typedef struct { int vt; } ScriptVariant;
static struct { void *owner; const char *key; ScriptVariant value; } *global_var_list[1];
static ScriptVariant indexed_var_list[1];
static int max_global_var_index=-1,max_indexed_vars,current_set,models_cached=3;
typedef struct { int unload; } model;
static struct { const char *name; int selectable; model *model; } model_cache[3];
static char probe_prefix[256],probe_file[256]="state.s00";
static void getBasePath(char *out,const char *kind,int n) { assert(!strcmp(kind,"Saves") && n==0);strcpy(out,probe_prefix); }
static void getPakName(char *out,size_t capacity,int n) { assert(n==2 && capacity>10);strcpy(out,"state.s00"); }
static int obor_pak_path_append(char *out,size_t capacity,const char *name) { assert(strlen(out)+strlen(name)<capacity);strcat(out,name);return 1; }
static void borExit(int code) { (void)code;assert(0); }
static void vardump(ScriptVariant *v,char *out) { (void)v;(void)out;assert(0); }
METHOD
static int parsed;
static const char *argument;
static int parsecolor(const char *text) { ++parsed;return strchr(text,'_')?0x123456:atoi(text)+1000; }
#define GET_ARG(n) (argument)
#define GET_INT_ARG(n) (atoi(argument))
enum { CMD_LEVEL_SHADOWCOLOR };
static int color(void) {
    struct { int shadowcolor; } next;
    switch(CMD_LEVEL_SHADOWCOLOR) { COLOR_BODY }
    return next.shadowcolor;
}
int main(void) {
    if(getenv("ANYBOR_NATIVE_ARTIFACTS")) {
        const char *scratch=getenv("TMPDIR");assert(scratch);
        int n=snprintf(probe_prefix,sizeof(probe_prefix),"%s/",scratch);
        assert(n>0 && (size_t)n<sizeof(probe_prefix));
        n=snprintf(probe_file,sizeof(probe_file),"%sstate.s00",probe_prefix);
        assert(n>0 && (size_t)n<sizeof(probe_file));
    }
    unsigned cases=0;
    model loaded={3};
    model_cache[0].name="first";model_cache[0].selectable=1;model_cache[0].model=&loaded;
    model_cache[1].name="cached";model_cache[1].model=NULL;
    model_cache[2].name="third";model_cache[2].model=&loaded;
    const unsigned profiles[]={@PROFILES@};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        unsigned profile=profiles[p];
        obor_profile_build=profile;
        parsed=0;argument="17";assert(color()==(profile<3819?17:1017));
        argument="12_34_56";assert(color()==(profile<3819?12:0x123456));
        assert(parsed==(profile<3819?0:2));
        assert(saveScriptFile()==1);
        FILE *file=fopen(probe_file,"rb");assert(file);char text[1024]={0};
        assert(fread(text,1,sizeof(text)-1,file)>0);fclose(file);
        assert((strstr(text,"changemodelproperty(\"first\",4,1);")!=NULL)==(profile>=3822));
        assert((strstr(text,"loadmodel(\"first\",3,1);")!=NULL)==(profile>=3822 && profile<3835));
        assert((strstr(text,"loadmodel(\"third\",3,0);")!=NULL)==(profile>=3822 && profile<3835));
        assert(strstr(text,"loadmodel(\"cached\"")==NULL);
        ++cases;
    }
    assert(remove(probe_file)==0);
    printf("{\"status\":\"PASS\",\"cases\":%u}\n",cases);
}
'''.replace('METHOD', function(source, 'saveScriptFile')).replace('COLOR_BODY', color)
           .replace('@PROFILES@', ','.join(map(str, profiles))))

    def test_dynamic_animation_ids_and_initial_attack_slots(self):
        source = (ENGINE / 'openbor.c').read_text()
        header = (ENGINE / 'openbor.h').read_text()
        constants = header[header.index('#define\t\tATK_NORMAL\t'):header.index('#define     MAX_DOTS')]
        helpers = '\n'.join(function(source, n) for n in ('obor_attack_base', 'obor_attack_special'))
        build = function(source, 'obor_build_model_constants')
        start = build.index('memcpy(animpains,')
        initialization = build[start:build.rindex('}')]
        script = (ENGINE / 'openborscript.c').read_text()
        start = script.index('static int obor_numbered_constant_has_prefix(')
        macro = script[start:script.index('mapstrings_transconst(', start)].rsplit('\n', 1)[0]
        pain = re.search(r'(?m)^#define\s+ANI_PAIN\s+[^\r\n]+', header)[0]
        mapper = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-constant-mapper-contracts.json')
        controls = {row['revision'] for row in mapper['sources'] if row['revision'] in (3826, 3827)}
        self.assertEqual(controls, {3826, 3827})
        revisions = sorted(set(attack_domain_revisions()) | controls)
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
static uint32_t obor_profile_build;
CONSTANTS
HELPERS
#define strnicmp strncasecmp
typedef long LONG;
ANI_PAIN_DEFINE
enum { FALSE=0 };
MACRO
static int pains[20],falls[20],rises[20],riseattacks[20],blkpains[20],deaths[20];
static int *animpains,*animfalls,*animrises,*animriseattacks,*animblkpains,*animdies;
static int max_attack_types,maxanim;
static void initialize(void) { int i; INITIALIZATION }
static int lookup(const char *constname) {
    struct { LONG lVal; } v={0};
    int found=1;
    if(0) { }
    ICMPSCONSTB(ANI_PAIN,animpains)
    return found ? (int)v.lVal : 0;
}
int main(void) {
    for(int i=0;i<20;++i) pains[i]=falls[i]=rises[i]=riseattacks[i]=blkpains[i]=deaths[i]=100+i;
    const unsigned profiles[]={PROFILES};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        unsigned profile=profiles[p];
        obor_profile_build=profile;max_attack_types=OBOR_ATTACK_BASE+2;maxanim=500;
        int **tables[]={&animpains,&animfalls,&animrises,&animriseattacks,&animblkpains,&animdies};
        for(unsigned i=0;i<6;++i) { *tables[i]=calloc(max_attack_types+1,sizeof(int));assert(*tables[i]);(*tables[i])[max_attack_types]=12345; }
        initialize();assert(maxanim==512);
        for(unsigned i=0;i<6;++i) {
            assert((*tables[i])[14]==114);
            for(int slot=15;slot<OBOR_ATTACK_BASE;++slot)
                assert((*tables[i])[slot]==(profile<3831?0:100+slot));
            assert((*tables[i])[OBOR_ATTACK_BASE]==500+(int)i*2);
            assert((*tables[i])[max_attack_types]==12345);
        }
        assert(lookup("ANI_PAIN11")==((profile<3827 || profile==3830)?0:500));
        assert(lookup("ANI_PAIN12")==((profile<3827 || profile==3830)?0:501));
        for(unsigned i=0;i<6;++i)free(*tables[i]);
    }
}
'''.replace('CONSTANTS', constants).replace('HELPERS', helpers)
           .replace('ANI_PAIN_DEFINE', pain).replace('MACRO', macro).replace('INITIALIZATION', initialization)
           .replace('PROFILES', ','.join(map(str, revisions))))

    def test_environment_damage_keeps_the_selected_type_and_health_contract(self):
        source = (ENGINE / 'openbor.c').read_text()
        start = source.index('if(self->damage_on_landing > 0 && !self->dead)')
        landing = source[start:source.index('// in case landing, set hithead', start)]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
enum { ATK_LAND=16,ATK_PIT,ATK_LIFESPAN,ATK_TIMEOVER, TYPE_PLAYER=1,
    TYPE_OBSTACLE=8,
    SCROLL_UP=2,SCROLL_DOWN=4,DEFAULT_OFFSCREEN_KILL=1000,COUNTER_SPEED=400,GAME_SPEED=200 };
#define PIT_DEPTH (-10)
typedef struct { int attack_type,attack_force; float dropv[3]; } s_attack;
typedef struct entity { float x,z,a,lifespancountdown; int health,damage_on_landing,damagetype,dead;
    struct { int offscreenkill,type; } modeldata;
    struct { float factor; } defense[20];
    void (*takedamage)(struct entity *,s_attack *);
} entity;
static uint32_t obor_profile_build;
static entity object,*self=&object;
static struct { int scrolldir,type,settime; } storage,*level=&storage;
static struct { int hRes,vRes; } videomodes={320,240};
static struct { entity *ent; } player[4];
static struct { int effectvol; } savedata;
static int max_attack_types,level_completed,endgame,SAMPLE_TIMEOVER=-1,timeleft,showtimeover;
static int damage_calls,kind,force,previous_health,killed,player_deaths;
static float advancex,advancey,default_model_dropv[3];
static s_attack emptyattack;
static int is_frozen(entity *e) { assert(e==self);return 0; }
static void kill(entity *e) { assert(e==self);++killed; }
static void player_die(void) { ++killed;++player_deaths; }
static void damage(entity *e,s_attack *a) { assert(e==self);++damage_calls;kind=a->attack_type;force=a->attack_force;previous_health=e->health; }
static void sound_play_sample(int id,int priority,int left,int right,int speed) { (void)id;(void)priority;(void)left;(void)right;(void)speed;assert(0); }
TYPE_MATCH
LOST
TIMEOVER
static void land(void) { s_attack attack; LANDING }
static void reset(void) {
    memset(&object,0,sizeof(object));object.health=40;object.takedamage=damage;
    object.damagetype=3;object.lifespancountdown=100;
    object.defense[ATK_LAND].factor=0.25f;damage_calls=killed=0;
}
int main(void) {
    const unsigned profiles[]={PROFILES};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        unsigned profile=profiles[p];
        obor_profile_build=profile;max_attack_types=profile<3830?16:20;
        reset();object.damage_on_landing=8;land();
        assert(damage_calls==1 && kind==(profile<3830?3:ATK_LAND) && force==8);
        reset();object.takedamage=0;object.damage_on_landing=8;land();
        assert(object.health==(profile<3830?32:38) && object.damage_on_landing==0);
        for(int expired=0;expired<2;++expired) {
            reset();if(expired)object.lifespancountdown=-1;else object.a=-11;
            check_lost();assert(damage_calls==1 && force==40);
            assert(kind==(profile<3830?max_attack_types:(expired?ATK_LIFESPAN:ATK_PIT)));
            assert(previous_health==(profile<3830?0:40));
            reset();object.takedamage=0;if(expired)object.lifespancountdown=-1;else object.a=-11;
            check_lost();assert(killed==1 && damage_calls==0);
        }
        reset();player_deaths=0;object.a=2*PIT_DEPTH-1;object.modeldata.type=TYPE_PLAYER|TYPE_OBSTACLE;
        check_lost();assert(killed==1 && damage_calls==0 && player_deaths==(profile>=3856));
        reset();player[0].ent=&object;level_completed=0;level->type=0;
        time_over();assert(damage_calls==1 && kind==(profile<3830?max_attack_types:ATK_TIMEOVER));
    }
}
'''.replace('TYPE_MATCH', function(source, 'obor_entity_type_matches'))
           .replace('LOST', function(source, 'check_lost'))
           .replace('TIMEOVER\n', function(source, 'time_over') + '\n')
           .replace('LANDING', landing).replace('PROFILES', ','.join(map(str, attack_domain_revisions()))))

    def test_camera_mean_extremes_span_and_integer_truncation(self):
        source = (ENGINE / 'openbor.c').read_text()
        start = source.index('case CMD_LEVEL_SCROLLZ:')
        scroll_parser = source[start:source.index('case CMD_LEVEL_BLOCKADE:', start)]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
enum { TYPE_ENEMY=1,TYPE_ENDLEVEL=2,TYPE_ITEM=4,TYPE_OBSTACLE=8,
       SCROLL_RIGHT=2,SCROLL_DOWN=4,SCROLL_LEFT=8,SCROLL_UP=16,
       SCROLL_OUTWARD=32,SCROLL_INWARD=64,SCROLL_BACK=128,
       COUNTER_SPEED=400,GAME_SPEED=200 };
typedef struct { float x,z,a; int dead; } entity;
static uint32_t obor_profile_build;
static struct { entity *ent; } player[4];
typedef struct { int at,musicfade,musicoffset,wait,groupmin,groupmax,nojoin,scrollminz,scrollmaxz,
    scrollminx,scrollmaxx,blockade,palette,light[2],shadowcolor,shadowalpha; char music[128]; } spawn;
static struct { int advancetime,numspawns,type,pos,waiting,noreset,settime,scrolldir,width,
    cameraxoffset,camerazoffset,rocking; float scrollspeed; spawn *spawnpoints; } room,*level=&room;
static struct { int maxplayers; } levelsets[1];
static struct { int hRes,vRes; } videomodes={320,240};
static struct { int musicvol; } savedata;
static int current_set,current_spawn,groupmin,groupmax,level_completed,freezeall,time,
    timeleft,go_time,musicoffset,musicloop,nojoin,light[2],shadowcolor,shadowalpha,panel_height=5000,cameratype;
static char musicname[128];
static float advancex,advancey,scrolldx,scrolldy,scrollminx,scrollmaxx,scrollminz,scrollmaxz,blockade,musicfade[2];
static int entity_count=9999;
static int findent(int type) { (void)type;return 1; }
static int count_ents(int type) { (void)type;return entity_count; }
static void change_system_palette(int n) { (void)n;assert(0); }
static void smartspawn(spawn *s) { (void)s;assert(0); }
METHOD
enum { CMD_LEVEL_SCROLLZ,CMD_LEVEL_SCROLLX };
static spawn next;
#define GET_INT_ARG(n) ((n)==1?low:high)
static void parse_scroll(int code,int low,int high) { switch(code) { SCROLL_PARSER } }
static int close_enough(float a,float b) { return a-b<0.001f && b-a<0.001f; }
int main(void) {
    entity ent[3]={{1000.5f,600.5f,10,0},{1001.5f,601.5f,20,0},{1200.5f,720.5f,40,0}};
    for(int i=0;i<3;++i)player[i].ent=ent+i;
    levelsets[0].maxplayers=3;room.width=5000;room.scrollspeed=10000;
    room.cameraxoffset=7;room.camerazoffset=13;scrollmaxx=scrollmaxz=5000;
    const int directions[]={SCROLL_RIGHT,SCROLL_LEFT,SCROLL_OUTWARD,SCROLL_INWARD};
    for(unsigned profile=3780;profile<=3842;++profile) {
        obor_profile_build=profile;
        for(unsigned d=0;d<4;++d)for(cameratype=0;cameratype<=1;++cameratype) {
            room.scrolldir=directions[d]|SCROLL_BACK;room.advancetime=0;room.waiting=0;time=1;
            advancex=advancey=500;level_completed=0;update_scroller();
            const float x=profile<3837?(1000+1001+1200)/3.0f-160+7:1100.5f-160+7;
            float z;
            if(profile<3837) {
                if(d<2)z=cameratype?(590+581+680)/3.0f-120+13:(600+601+720)/3.0f-120+13;
                else z=(600+601+720)/3.0f-120+(d==2?7:13);
            } else z=cameratype&&d<2?(581.5f+720.5f)/2-120+13:660.5f-120+13;
            assert(close_enough(advancex,x) && close_enough(advancey,z));
            assert(close_enough(scrolldx,x-500) && close_enough(scrolldy,z-500));
        }
        /* The later contract holds the camera when players exceed the viewport. */
        ent[2].x=2000.5f;room.scrolldir=SCROLL_RIGHT;advancex=500;advancey=500;
        update_scroller();assert(close_enough(advancex,profile<3837?(1000+1001+2000)/3.0f-160+7:500));
        ent[2].x=1200.5f;
        parse_scroll(CMD_LEVEL_SCROLLX,1000,1300);
        assert(profile<3783 ? next.scrollminz==1000 && next.scrollminx==0 :
               (next.scrollminx&0x7fffffff)==1000 && next.scrollminz==0);
        room.spawnpoints=&next;room.numspawns=1;current_spawn=0;groupmin=groupmax=1;entity_count=0;
        room.scrolldir=SCROLL_RIGHT;advancex=advancey=500;scrollminx=scrollminz=0;scrollmaxx=scrollmaxz=5000;cameratype=0;
        update_scroller();assert(current_spawn==1);
        assert(profile<3783 ? scrollminz==1000 && scrollminx==0 && advancey==1000 :
               scrollminx==1000 && scrollminz==0 && advancex==1000);
        room.numspawns=0;entity_count=9999;groupmin=0;scrollminx=scrollminz=0;scrollmaxx=scrollmaxz=5000;
        parse_scroll(CMD_LEVEL_SCROLLZ,-3,0);
        assert(profile<3783 ? next.scrollminz==0 && next.scrollmaxz==0 : (next.scrollminz&0x80000000)!=0);
        for(int i=0;i<3;++i)player[i].ent=NULL;
        advancex=500;advancey=500;update_scroller();
        assert(advancex==500 && advancey==500);
        for(int i=0;i<3;++i)player[i].ent=ent+i;
    }
}
'''.replace('METHOD', function(source, 'update_scroller')).replace('SCROLL_PARSER', scroll_parser))

    def test_attack_tables_suffixes_and_defense_all_boundaries(self):
        source = (ENGINE / 'openbor.c').read_text()
        header = (ENGINE / 'openbor.h').read_text()
        constants = header[header.index('#define\t\tATK_NORMAL\t'):header.index('#define     MAX_DOTS')]
        helpers = '\n'.join(function(source, name) for name in (
            'obor_attack_base', 'obor_attack_special', 'obor_attack_name_available'))
        start = source.index('case CMD_MODEL_DEFENSE:')
        cases = source[start:source.index('case CMD_MODEL_HEIGHT:', start)]
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
static uint32_t obor_profile_build;
CONSTANTS
HELPERS
#define stricmp strcasecmp
#define starts_with(a,b) (!strncasecmp(a,b,sizeof(b)-1))
#define get_tail_number(n,a,b) n=atoi((a)+sizeof(b)-1); if(n<1)n=1
#define GET_ARG(n) (args[n])
#define GET_FLOAT_ARG(n) ((float)atof(args[n]))
enum { CMD_MODEL_DEFENSE, CMD_MODEL_OFFENSE, SUBTYPE_BIKER };
typedef struct { float factor,pain,knockdown,blockpower,blockthreshold,blockratio,blocktype; } s_defense;
static const s_defense default_defense={1,0,0,0,0,0,0};
typedef struct { int subtype; s_defense *defense; float *offense_factors; } model;
static model data,*newchar=&data;
static int max_attack_types, warnings;
static void writeToLogFile(const char *format,...) { (void)format; ++warnings; }
static void parse(int code,const char *name) {
    const char *args[]={"command",name,"0.25","0","0","0","0","0","0"};
    struct { int count; } arglist={9};
    const char *value,*filename="synthetic",*command="command";
    s_defense defense; int i,tempInt; float tempFloat;
    switch(code) { CASES default: assert(0); }
}
int main(void) {
    const unsigned profiles[]={PROFILES};
    const char *names[]={"normal","normal1","normal2","normal10","normal11",
        "normal12","normal2147483647","item","land","pit","lifespan","timeover","ALL"};
    const int named_types[]={ATK_ITEM,ATK_LAND,ATK_PIT,ATK_LIFESPAN,ATK_TIMEOVER};
    for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
        obor_profile_build=profiles[p];
        assert(OBOR_ATTACK_BASE==(profiles[p]<3830?16:20));
        assert(OBOR_ATTACK_SPECIAL==(profiles[p]<3831?6:10));
        for(int extension=0;extension<2;++extension) {
            max_attack_types=OBOR_ATTACK_BASE+(extension?2:0);
            data.defense=calloc(max_attack_types+1,sizeof(*data.defense));
            data.offense_factors=calloc(max_attack_types+1,sizeof(*data.offense_factors));
            assert(data.defense && data.offense_factors);
            for(unsigned n=0;n<sizeof(names)/sizeof(*names);++n) {
                memset(data.defense,0,(max_attack_types+1)*sizeof(*data.defense));
                memset(data.offense_factors,0,(max_attack_types+1)*sizeof(*data.offense_factors));
                data.defense[max_attack_types].factor=123;
                data.offense_factors[max_attack_types]=123;
                warnings=0; parse(CMD_MODEL_DEFENSE,names[n]); parse(CMD_MODEL_OFFENSE,names[n]);
                int suffix=n==1 && profiles[p]<3831 ? 11 : n==4 ? 11 : n==5 ? 12 : 0;
                int suffix_index=suffix+(profiles[p]<3831?6:10)-1;
                float spare=suffix && suffix_index==max_attack_types ? 0.25f : 123;
                assert(data.defense[max_attack_types].factor==spare && data.offense_factors[max_attack_types]==spare);
                if(n==0) {
                    assert(data.defense[ATK_NORMAL].factor==0.25f);
                    assert(data.offense_factors[ATK_NORMAL]==0.25f);
                }
                if(n==1) {
                    const float normal=profiles[p]>=3831?0.25f:0;
                    assert(data.defense[ATK_NORMAL].factor==normal);
                    assert(data.offense_factors[ATK_NORMAL]==normal);
                    if(profiles[p]<3831) {
                        assert(data.defense[16].factor==0.25f);
                        assert(data.offense_factors[16]==0.25f);
                    }
                }
                if(n==2 || n==3) {
                    const int type=n==2?ATK_NORMAL2:ATK_NORMAL10;
                    assert(data.defense[type].factor==0.25f);
                    assert(data.offense_factors[type]==0.25f);
                }
                if(n==4 || n==5) {
                    int index=(n==4?11:12)+(profiles[p]<3831?6:10)-1;
                    assert(warnings==(index>max_attack_types?2:0));
                    if(index<=max_attack_types) assert(data.defense[index].factor==0.25f && data.offense_factors[index]==0.25f);
                }
                if(n==6) assert(warnings==2);
                if(n>=7 && n<=11) {
                    const int type=named_types[n-7];
                    if(profiles[p]>=3831) {
                        assert(data.defense[type].factor==0.25f);
                        assert(data.offense_factors[type]==0.25f);
                    } else {
                        for(int i=0;i<max_attack_types;++i) {
                            assert(data.defense[i].factor==0);
                            assert(data.offense_factors[i]==0);
                        }
                    }
                }
                if(n==12) {
                    for(int i=0;i<max_attack_types;++i) {
                        int environmental=i==ATK_PIT || i==ATK_LIFESPAN || i==ATK_TIMEOVER;
                        assert(data.defense[i].factor==((profiles[p]>=3830 && environmental)?0:0.25f));
                        assert(data.offense_factors[i]==((profiles[p]>=3831 && environmental)?0:0.25f));
                    }
                }
            }
            free(data.defense);free(data.offense_factors);
        }
    }
}
'''.replace('CONSTANTS', constants).replace('HELPERS', helpers).replace('CASES', cases).replace('PROFILES', ','.join(map(str, attack_domain_revisions()))))

    def test_model_frame_argument_readers_keep_native_types_and_source_values(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-model-frame-argument-contracts.json')
        rows, commands = fixture['sources'], fixture['commands']
        by_revision = {row['revision']: row for row in rows}
        self.assertEqual(len(rows), len(by_revision))
        self.assertIn(3680, by_revision)
        self.assertIn(3681, by_revision)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), by_revision)
        root = ROOT / 'src/engines/3741'
        text = (root / 'openbor.c').read_text()
        loader = function(text, 'load_cached_model')
        actual, fields = [], []
        for index, command in enumerate(commands):
            label = 'case ' + command['command'] + ':'
            self.assertEqual(loader.count(label), 1)
            tail = loader.split(label, 1)[1]
            end = re.search(r'\n[ \t]*(?:case CMD_MODEL_\w+:|default:)', tail)
            self.assertIsNotNone(end)
            body = tail[:end.start()]
            statements = []
            for field in command['fields']:
                matches = re.findall(r'newanim->' + re.escape(field) + r'\s*=\s*[^;]+;', body)
                self.assertEqual(len(matches), 1, (command['command'], field))
                statements.append(matches[0])
                if field not in fields:
                    fields.append(field)
            actual.append('case %d: %s break;' % (index, '\n'.join(statements)))
        expected = []
        for key, readers in fixture['contracts'].items():
            cases = []
            for index, command in enumerate(commands):
                statements = []
                for item in readers[command['command']]:
                    if item['kind'] == 'copy':
                        value = 'want.' + item['from']
                    else:
                        arg = item['argument'] - 1
                        value = 'input->%s[%d]' % (
                            'floating' if item['kind'] == 'float' else 'integer', arg)
                        if item['kind'] == 'frame':
                            value = '(input->this_token[%d]?frame:%s)' % (arg, value)
                        skip = 'input->this_token[%d]' % arg if item['kind'] == 'frame' else '0'
                        statements.append('expected_warnings += *input->arguments[%d] && '
                            '!input->numeric[%d] && !(%s);' % (arg, arg, skip))
                    statements.append('want.' + item['field'] + '=' + value + ';')
                cases.append('case %d: %s break;' % (index, '\n'.join(statements)))
            expected.append('case %d:switch(command_index){%s}break;' %
                (list(fixture['contracts']).index(key), '\n'.join(cases)))
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row.get('loader_sha256', row.get('source_file_sha256')), r'^[0-9a-f]{64}$')
            for digest in row['parser_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d);' % (
                row['revision'], list(fixture['contracts']).index(row['contract'])))
        inputs = []
        for item in fixture['inputs']:
            inputs.append('{{%s},{%s},{%s},{%s},{%s}}' % (
                ','.join(json.dumps(s) for s in item['arguments']),
                ','.join(map(str, item['integer'])),
                ','.join(str(float(v))+'f' for v in item['floating']),
                ','.join(str(int(v)) for v in item['numeric']),
                ','.join(str(int(s.lower() == 'this')) for s in item['arguments'])))
        macros = '\n'.join(re.search(r'(?m)^#define '+name+r'\(z\)[^\r\n]*', text)[0]
            for name in ('GET_ARG', 'GET_INT_ARG', 'GET_FLOAT_ARG', 'GET_FRAME_ARG'))
        parsers = '\n'.join(function(text, name) for name in ('isNumeric', 'getValidInt', 'getValidFloat'))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        compiler = shlex.split(os.environ.get('HOST_CC', 'cc'))
        version = subprocess.check_output(compiler + ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "openbor.h"
#undef printf
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Frame argument mismatch: revision=%u line=%d\n",obor_profile_build,__LINE__);abort();}}while(0)
uint32_t obor_profile_build;
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
static int warnings;
static int warning(const char *format,...) {(void)format;++warnings;return 0;}
#define printf warning
@PARSERS@
#undef printf
static struct {int count;char *args[3];} arglist;
static char *filename="fixture",*command="frame";
static s_anim *newanim;
@MACROS@
static void apply(int command_index) {switch(command_index){@ACTUAL@}}
struct input {const char *arguments[2];int integer[2];float floating[2];int numeric[2],this_token[2];};
static const struct input inputs[]={@INPUTS@};
static const int frames[]={@FRAMES@};
static void check(int contract) {
 for(unsigned t=0;t<sizeof(inputs)/sizeof(*inputs);++t)
 for(unsigned f=0;f<sizeof(frames)/sizeof(*frames);++f)
 for(int command_index=0;command_index<@COMMANDS@;++command_index) {
  const struct input *input=inputs+t;
  int frame=frames[f],expected_warnings=0;
  s_anim actual={0},want={0};
  __typeof__(*actual.weaponframe) actual_weapon[2]={0},want_weapon[2]={0};
  __typeof__(*actual.spawnframe) actual_spawn[5]={0},want_spawn[5]={0};
  __typeof__(*actual.summonframe) actual_summon[5]={0},want_summon[5]={0};
  actual.weaponframe=actual_weapon;want.weaponframe=want_weapon;
  actual.spawnframe=actual_spawn;want.spawnframe=want_spawn;
  actual.summonframe=actual_summon;want.summonframe=want_summon;
  actual.numframes=want.numframes=frame;
  arglist.count=3;arglist.args[1]=(char*)input->arguments[0];arglist.args[2]=(char*)input->arguments[1];
  newanim=&actual;warnings=0;apply(command_index);
  switch(contract){@EXPECTED@}
  assert(warnings==expected_warnings);
  @COMPARE@
 }
}
int main(void) {@CHECKS@ return 0;}
'''.replace('@PARSERS@', parsers).replace('@MACROS@', macros)
           .replace('@ACTUAL@', '\n'.join(actual)).replace('@EXPECTED@', '\n'.join(expected))
           .replace('@INPUTS@', ','.join(inputs)).replace('@FRAMES@', ','.join(map(str, fixture['frame_positions'])))
           .replace('@COMMANDS@', str(len(commands)))
           .replace('@COMPARE@', '\n'.join('assert(actual.%s==want.%s);' % (s, s) for s in fields))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_projectile_terminal_health_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-projectile-health-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['star_move_sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(row['sites'], 2)
            checks.append('obor_profile_build=%d;check(%d);' % (
                row['revision'], int(row['subtract_terminal_health'])))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static unsigned test_case;
#define assert(c) do {if(!(c)){fprintf(stderr,"Projectile health mismatch: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
static s_level level_storage,*level=&level_storage;
static s_videomodes videomodes={.hRes=320};
static float advancex;
static int PLAYER_MAX_Z=232,wall_index,kills,falls,seen_health,mutate;
#undef time
#define time projectile_clock
static int projectile_clock=37;
void common_fall(void) {abort();}
void common_lie(void) {abort();}
static void flying(void) {abort();}
void kill(entity *e) {assert(e==self && ++kills==1);}
int checkwall(float x,float z) {assert(x==self->x && z==self->z);return wall_index;}
float randf(float max) {assert(max==1);return 0.25f;}
int set_fall(entity *e,int type,int reset,entity *other,int force,int drop,int noblock,int guardcost,int jugglecost,int pauseadd) {
 assert(e==self && other==self && type==ATK_NORMAL && !reset && force==100000 && !drop && !noblock && !guardcost && !jugglecost && !pauseadd && ++falls==1);
 seen_health=self->health;if(mutate)self->health=250000;return 1;
}
@TOSS@
@STAR_MOVE@
static int terminal_health(int value,int legacy) {
 if(!legacy)return 0;
 int64_t result=(int64_t)value-100000;return result<INT_MIN?INT_MIN:(int)result;
}
static void check(int legacy) {
 const int healths[]={1,99999,100000,100001,200000,INT_MAX,INT_MIN+100000,INT_MIN+99999,INT_MIN};
 s_anim fall={0};fall.numframes=1;
 s_anim *animations[MAX_ANIS]={0};
 float walls[1][8];memset(walls,0,sizeof(walls));walls[0][7]=20;
 for(int route=0;route<10;++route)for(unsigned h=0;h<sizeof(healths)/sizeof(*healths);++h)
 for(mutate=0;mutate<2;++mutate)for(int direction=0;direction<2;++direction)for(int blink=0;blink<2;++blink) {
  ++test_case;entity actor={0},platform={0};self=&actor;memset(level,0,sizeof(*level));
  self->health=healths[h];self->modeldata.animation=animations;self->modeldata.animation_capacity=MAX_ANIS;
  animations[ANI_FALL]=route==6?NULL:&fall;
  self->x=route==1 || route==6?300:route==7?-100:route==9?500:100;self->z=220;
  self->base=route==3?1:route==8?0:10;self->a=self->base;
  self->landed_on_platform=route==4 || route==5?&platform:NULL;
  self->modeldata.falldie=route==8?0:1;self->modeldata.nodieblink=blink?2:0;
  self->direction=direction;self->animating=1;self->attacking=1;self->projectile=1;
  self->xdir=2;self->takeaction=flying;self->damage_on_landing=9;
  level->width=320;level->walls=walls;level->exit_blocked=route==1 || route==6;
  wall_index=route==2 || route==5?0:-1;level->numwalls=wall_index>=0?1:0;
  kills=falls=0;seen_health=INT_MAX;
  int expired=route==7 || route==8 || route==9;
  int bounce=route==1 || route==2 || route==5;
  int landed=route==3 || route==4 || route==5;
  int expected=healths[h],first=expected;
  if(bounce){first=expected=terminal_health(expected,legacy);if(mutate)expected=250000;}
  if(landed)expected=terminal_health(expected,legacy);
  assert(star_move()==!expired && kills==expired && falls==bounce);
  assert(self->health==expected);
  if(bounce)assert(seen_health==first && self->tossv==2.75f && self->toss_time==(u32)(time+1));
  assert(self->nextthink==(u32)(expired?0:time+THINK_SPEED/2));
  assert(self->takeaction==(expired?flying:landed?common_lie:bounce?common_fall:flying));
  assert(!!self->animating==!(landed && blink));
  assert(!!self->attacking==!bounce && !!self->projectile==!bounce);
  assert(self->damage_on_landing==(bounce?0:9));
  assert(self->xdir==(bounce?(direction?-1.2f:1.2f):2));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@TOSS@', function(source, 'toss')).replace('@STAR_MOVE@', function(source, 'star_move'))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_pickup_script_order_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-pickup-order-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        thinker = function(source, 'player_think')
        match = re.search(r'(?m)^[ \t]*if\([^{};]*find_ent_here[^{};]*player_test_pickable[^{};]*\)\s*\{', thinker)
        self.assertIsNotNone(match)
        brace = thinker.index('{', match.start())
        wrapper = function('void selected(void) ' + thinker[brace:], 'selected')
        block = thinker[match.start():brace] + wrapper[wrapper.index('{'):]
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for key in ('common_sha256', 'player_pickup_block_sha256', 'didfind_sha256'):
                self.assertRegex(row[key], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d,%d);' % (
                row['revision'], int(row['common_hide_before_script']),
                int(row['player_effect_before_animation_and_script']),int(row['common_ride_before_animation'])))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static unsigned test_case;
#define assert(c) do {if(!(c)){fprintf(stderr,"Pickup order mismatch: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
s_player player[4];
s_savedata savedata;
static s_level level_storage,*level=&level_storage;
#undef time
#define time pickup_clock
static int pickup_clock=11;
int timeleft,noshare,credits;
int SAMPLE_GET=10,SAMPLE_GET2=11,SAMPLE_1UP=12;
static entity *item;
static int mutate,available,anim_calls,script_calls,drops,weapons,score_total;
static int trace_count;
static char trace[4];
static struct {float item_z,x,z;int health,item_health;} animation_seen,script_seen;
static void event(char e) {assert(trace_count<3);trace[trace_count++]=e;trace[trace_count]=0;}
void common_get(void) {abort();}
void suicide(void) {abort();}
void dropweapon(int flag) {assert(!flag);++drops;}
void set_weapon(entity *e,int number,int flag) {assert(e==self && e->weapent==item && number==7 && !flag);++weapons;}
void addscore(int index,int amount) {assert(index==0 && amount==25);score_total+=amount;}
void smart_bomb(entity *e,s_attack *a) {(void)e;(void)a;abort();}
int sound_play_sample(int sample,unsigned priority,int left,int right,unsigned speed) {
 assert(sample>=10 && sample<=12 && !priority && left==savedata.effectvol && right==savedata.effectvol && speed==100);return 0;
}
int test_item(entity *e,entity *other) {assert(e==self && other==item);return 1;}
@HELPERS@
void set_opponent(entity *e,entity *other) {event('D');native_set_opponent(e,other);}
entity *find_ent_here(entity *exclude,float x,float z,int types,int (*test)(entity*,entity*)) {
 assert(exclude==self && x==self->x && z==self->z && types==TYPE_ITEM && test==(obor_profile_build<3646?NULL:player_test_pickable));
 return available && (!test || test(self,item))?item:NULL;
}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(e==self && animation==ANI_GET && !reset && ++anim_calls==1);event('A');
 animation_seen.item_z=item->z;animation_seen.health=e->health;animation_seen.item_health=item->health;
 animation_seen.x=e->x;animation_seen.z=e->z;e->animnum=animation;
}
void execute_didhit_script(entity *e,entity *other,int force,int drop,int type,int noblock,int guardcost,int jugglecost,int pauseadd,int blocked) {
 assert(e==item && other==self && !force && !drop && type==item->modeldata.subtype && !noblock && !guardcost && !jugglecost && !pauseadd && !blocked && ++script_calls==1);
 event('H');script_seen.item_z=item->z;script_seen.health=self->health;script_seen.item_health=item->health;
 script_seen.x=self->x;script_seen.z=self->z;
 if(mutate){item->z=77;item->health=30;}
}
@DIDFIND@
@COMMON@
static int player_pickup(void) {entity *other=NULL;float seta=-1;@PLAYER_BLOCK@return 0;endthinkcheck:return 1;}
static void check(int common_before,int player_before,int common_ride_before) {
 int allowed_weapons[7]={0};
 s_anim anim={0};anim.numframes=1;
 s_anim *animations[MAX_ANIS]={0};
 savedata.effectvol=50;
 for(int path=0;path<2;++path)for(int kind=0;kind<5;++kind)for(int valid=0;valid<2;++valid)
 for(mutate=0;mutate<2;++mutate)for(int holding=0;holding<2;++holding)for(int animal=0;animal<3;++animal)
 for(available=0;available<2;++available) {
  if((!path && !available) || (path && holding))continue;
  ++test_case;entity actor={0},object={0},held={0};self=&actor;item=&object;
  memset(player,0,sizeof(player));memset(&animation_seen,0,sizeof(animation_seen));memset(&script_seen,0,sizeof(script_seen));
  anim_calls=script_calls=drops=weapons=score_total=trace_count=0;trace[0]=0;
  self->health=50;self->modeldata.health=100;self->x=10;self->z=20;
  self->xdir=2;self->zdir=3;self->idling=1;self->modeldata.animal=animal;
  self->modeldata.weapon=allowed_weapons;self->modeldata.numweapons=7;
  self->modeldata.animation=animations;self->modeldata.animation_capacity=MAX_ANIS;animations[ANI_GET]=valid?&anim:NULL;
  self->weapent=holding?&held:NULL;
  item->x=30;item->z=40;item->modeldata.name="fixture";item->modeldata.weapnum=7;
  item->modeldata.subtype=kind==1?SUBTYPE_WEAPON:kind==2?SUBTYPE_PROJECTILE:kind==3?SUBTYPE_TOUCH:SUBTYPE_NONE;
  item->health=(kind==0 || kind==3)?20:0;item->modeldata.score=kind==4?25:0;
  int accepted=path?(valid && available && kind!=3 && !(kind==1 && animal==2)):
                      ((kind!=1 && kind!=2) || (!holding && valid));
  int animated=accepted && (path || (valid && kind!=3));
  if(path)assert(player_pickup()==accepted);else common_pickupitem(item);
  assert(anim_calls==animated && script_calls==accepted);
  const char *expected_trace=!accepted?"":path?(player_before?"DAH":"AHD"):animated?"AH":"H";
  assert(!strcmp(trace,expected_trace));
  int equipped=accepted && (kind==1 || kind==2) && (!path || player_before || !mutate);
  assert(self->weapent==(equipped?item:holding?&held:NULL));
  assert(drops==equipped && weapons==(equipped && kind==1));
  assert(score_total==(path && accepted && kind==4?25:0));
  int expected_health=50;
  if(accepted && (kind==0 || (!path && kind==3)))expected_health=70;
  if(path && accepted && !player_before && mutate && kind!=4)expected_health=80;
  assert(self->health==expected_health);
  int remaining=(kind==0 || kind==3)?20:0;
  if(accepted)remaining=mutate && (!path || player_before || kind==4)?30:0;
  assert(item->health==remaining);
  float final_z=!accepted?40:mutate && (path?player_before:common_before)?77:100000;
  assert(item->z==final_z);
  int copied=equipped && kind==1 && animal;
  assert(self->x==(copied?30:10) && self->z==(copied?40:20));
  assert(self->xdir==(animated?0:2) && self->zdir==(animated?0:3));
  if(animated) {
   assert(animation_seen.item_z==(path && player_before?100000:40));
   assert(animation_seen.health==(path && player_before && kind==0?70:50));
   int seen_copy=copied && (path?player_before:common_ride_before);
   assert(animation_seen.x==(seen_copy?30:10) && animation_seen.z==(seen_copy?40:20));
  }
  if(accepted) {
   assert(script_seen.item_z==((path?player_before:common_before)?100000:40));
   assert(script_seen.health==((!path && (kind==0 || kind==3)) || (path && player_before && kind==0)?70:50));
   assert(script_seen.item_health==(path && !player_before && kind==0?20:0));
  }
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@HELPERS@', '\n'.join(function(source, name) for name in (
                'diff','isSubtypeWeapon','isSubtypeProjectile','isSubtypeTouch','player_test_pickable')) + '\n' +
                (function(source, 'obor_legacy_player_weapon_allowed') + '\n' if
                 'static int obor_legacy_player_weapon_allowed(' in source else '') +
                function(source, 'set_opponent').replace('set_opponent(', 'native_set_opponent(', 1))
           .replace('@DIDFIND@', function(source, 'didfind_item'))
           .replace('@COMMON@', function(source, 'common_pickupitem'))
           .replace('@PLAYER_BLOCK@', block).replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_jump_combo_action_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-jump-combo-action-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['costmove_sha256'], r'^[0-9a-f]{64}$')
            self.assertRegex(row['combo_sha256'], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d,%d,%d);' % (row['revision'], int(row['jump_keeps_action']), row['action_before_animation'], row['clears_movement_step'], row['longest_combo_caller']))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static unsigned test_case;
#define assert(c) do {if(!(c)){fprintf(stderr,"Jump combo action mismatch: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
s_player player[4];
static s_level level_storage,*level=&level_storage;
static int nocost,healthcheat,energy_mode,matched,anim_calls,unlink_calls;
static void (*seen_action)(void);
static void airborne_action(void) {abort();}
void common_attack_proc(void) {abort();}
int check_energy(int which,int animation) {
 assert(animation==ANI_ATTACK1 || animation==ANI_ATTACK2);
 return !!(energy_mode&(which?2:1));
}
static int match_combo(int *input,s_player *p,int steps) {
 assert(p==player && (steps==1 || steps==2) && input[0]==steps);return matched;
}
void ent_unlink(entity *e) {assert(e==self && ++unlink_calls==1);}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(e==self && animation==ANI_ATTACK2 && !reset && unlink_calls==1 && ++anim_calls==1);
 seen_action=e->takeaction;
}
@FUNCTIONS@
static void check(int keeps_action,int before_animation,int clears_step,int combo_caller) {
 s_anim anim={0},pose={0};anim.numframes=1;anim.energycost.cost=7;
 s_anim *animations[MAX_ANIS]={0};animations[ANI_ATTACK1]=animations[ANI_ATTACK2]=&anim;
 s_com commands[2];memset(commands,0,sizeof(commands));
 commands[0].steps=1;commands[0].input[0]=1;commands[0].anim=ANI_ATTACK1;
 commands[1].steps=2;commands[1].input[0]=2;commands[1].anim=ANI_ATTACK2;
 for(int caller=0;caller<2;++caller)for(int jump=0;jump<2;++jump)
 for(int setting=0;setting<4;++setting)for(energy_mode=0;energy_mode<4;++energy_mode)
 for(nocost=0;nocost<2;++nocost)for(healthcheat=0;healthcheat<2;++healthcheat)
 for(int route=0;route<2;++route) {
  if(caller && !combo_caller)continue;
  ++test_case;entity actor={0};self=&actor;memset(player,0,sizeof(player));
  self->modeldata.animation=animations;self->modeldata.animation_capacity=MAX_ANIS;
  self->modeldata.special=commands;self->modeldata.specials_loaded=2;
  self->animation=&pose;self->animnum=ANI_IDLE;self->idling=1;
  self->jumping=jump;self->takeaction=airborne_action;self->movestep=7;
  self->mp=self->health=100;self->xdir=2;self->zdir=3;self->inpain=1;
  memset(self->combostep,0x5a,sizeof(self->combostep));
  level->nospecial=setting;anim_calls=unlink_calls=0;seen_action=NULL;
  matched=route;int fs=caller?1:route;
  int allowed=energy_mode && ((fs && setting<2) || (!fs && (setting==0 || setting==3)));
  if(caller && !matched)allowed=0;
  int result=caller?check_combo():check_costmove(ANI_ATTACK2,fs,jump);
  assert(result==!!allowed && anim_calls==!!allowed && unlink_calls==!!allowed);
  void (*expected_action)(void)=allowed && (!keeps_action || !jump)?common_attack_proc:airborne_action;
  assert(self->takeaction==expected_action);
  if(allowed)assert(seen_action==(before_animation?expected_action:airborne_action));
  assert(self->movestep==(allowed && clears_step?0:7));
  int spent=allowed && !nocost && !healthcheat;
  assert(self->mp==100-(spent && (energy_mode&2)?7:0));
  assert(self->health==100-(spent && !(energy_mode&2)?7:0));
  assert(self->xdir==(allowed?0:2) && self->zdir==(allowed?0:3));
  assert(!!self->attacking==!!allowed && !!self->idling==!allowed && !!self->inpain==!allowed);
  for(unsigned i=0;i<sizeof(self->combostep);++i)
   assert(self->combostep[i]==(allowed && i<sizeof(int)*5?0:0x5a));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@FUNCTIONS@', '\n'.join(function(source, name) for name in ('diff', 'check_costmove', 'check_combo')))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_player_running_policy_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-player-running-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        thinker = function(source, 'player_think')
        tail = thinker.split('//dang long run checking logic', 1)[1].lstrip()
        brace = tail.index('{')
        wrapper = function('void selected(void) ' + tail[brace:], 'selected')
        policy = tail[:brace] + wrapper[wrapper.index('{'):]
        entries = re.findall(r'if\([^\n]*runupdown&2[^\n]*validanim\(self,ANI_RUN\)\)\s*\{[^{}]*\}', thinker)
        self.assertEqual(len(entries), 2)
        stops = re.findall(r'(?m)^[ \t]*[^\n]*self->running = 0;[^\n]*// '
                           r'(?:Quits running if player (?:presses (?:up|down)|changes direction)|'
                           r'Player let go)[^\n]*', thinker)
        self.assertEqual(len(stops), 5)
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertEqual(row['special_input_steps'], 27)
            checks.append('obor_profile_build=%d;check(%d);' % (row['revision'], int(row['modern_run_policy'])))
        methods = '\n'.join('static void tap_%d(void){%s else ++fallbacks;}' % (i, body)
            for i, body in enumerate(entries))
        methods += '\n' + '\n'.join('static void stop_%d(void){\n%s\n}' % (i, statement)
            for i, statement in enumerate(stops))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static unsigned test_case;
#define assert(c) do {if(!(c)){fprintf(stderr,"Running policy mismatch: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
static s_player input,*pl=&input;
static int oldrunning,t,fallbacks;
@DIFF@
static void update_running(void) {int runx,runz,movex,movez;@POLICY@}
@METHODS@
static const int decision_cases[][7]={@CASES@};
static void check(int modern) {
 entity actor={0};self=&actor;
 for(test_case=0;test_case<sizeof(decision_cases)/sizeof(*decision_cases);++test_case) {
  const int *c=decision_cases[test_case];
  self->modeldata.runupdown=c[0];oldrunning=c[4];self->running=c[5];self->xdir=c[2];self->zdir=c[3];
  pl->keys=(c[1]&1?FLAG_MOVEUP:0)|(c[1]&2?FLAG_MOVEDOWN:0)|
           (c[1]&4?FLAG_MOVELEFT:0)|(c[1]&8?FLAG_MOVERIGHT:0);
  u32 keys=pl->keys;update_running();
  assert(!!self->running==(modern?c[6]:c[5]));
  assert(self->xdir==c[2] && self->zdir==c[3] && pl->keys==keys);
 }
 s_anim anim={0};anim.numframes=1;
 s_anim *animations[MAX_ANIS]={0};self->modeldata.animation=animations;
 self->modeldata.animation_capacity=MAX_ANIS;
 void (*tap[])(void)={tap_0,tap_1};
 const int combo[]={0,1,MAX_SPECIAL_INPUTS-1};
 for(int direction=0;direction<2;++direction)for(int policy=0;policy<8;++policy)
 for(t=0;t<2;++t)for(int valid=0;valid<2;++valid)for(int active=0;active<2;++active)
 for(int c=0;c<3;++c) {
  ++test_case;self->modeldata.runupdown=policy;self->running=active;
  animations[ANI_RUN]=valid?&anim:NULL;
  pl->playkeys=FLAG_MOVEUP|FLAG_MOVEDOWN|FLAG_ATTACK;pl->combostep=combo[c];fallbacks=0;
  u32 initial=pl->playkeys,flag=direction?FLAG_MOVEDOWN:FLAG_MOVEUP;
  int enter=modern && t && (policy&2) && valid;tap[direction]();
  assert(fallbacks==!enter && !!self->running==(enter?1:active));
  assert(pl->playkeys==(enter?initial&~flag:initial));
  assert(pl->combostep==(enter?(combo[c]+MAX_SPECIAL_INPUTS-1)%MAX_SPECIAL_INPUTS:combo[c]));
 }
 void (*stops[])(void)={stop_0,stop_1,stop_2,stop_3,stop_4};
 for(int site=0;site<5;++site)for(int policy=0;policy<8;++policy)for(int active=0;active<2;++active) {
  ++test_case;self->modeldata.runupdown=policy;self->running=active;stops[site]();
  int stopped=!modern && (site>=2 || !policy);
  assert(!!self->running==(stopped?0:active));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@DIFF@', function(source, 'diff')).replace('@POLICY@', policy)
           .replace('@METHODS@', methods)
           .replace('@CASES@', ','.join('{'+','.join(map(str, row))+'}' for row in fixture['decision_cases']))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_turn_animation_velocity_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-turn-velocity-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        thinker = function(source, 'player_think')
        blocks = re.findall(r'(?:if\(obor_profile_build\s*>=\s*3584\)\s*)?self->takeaction\s*=\s*common_turn;[\s\S]*?goto endthinkcheck;', thinker)
        self.assertEqual(len(blocks), 4)
        wrappers = '\n'.join('static void turn_%d(void){%s\nassert(0);\nendthinkcheck:++completed;}' % (i, block)
            for i, block in enumerate(blocks))
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertEqual(len(row['branch_sha256']), 4)
            for digest in row['branch_sha256']:
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;action_first=%d;check(%d);' % (row['revision'], int(row['action_before_animation']), int(row['clear_velocity'])))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static int branch,mutate,calls,completed,action_first;
#define assert(c) do {if(!(c)){fprintf(stderr,"Turn velocity mismatch: revision=%u branch=%d line=%d\n",obor_profile_build,branch,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
static float seen_x,seen_z;
void common_turn(void) {abort();}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(e==self && animation==ANI_TURN && !reset && ++calls==1);
 assert(e->takeaction==(action_first?common_turn:NULL) && e->turning && !e->idling);
 seen_x=e->xdir;seen_z=e->zdir;
 if(mutate){e->xdir=-7;e->zdir=11;}
}
@BRANCHES@
static void check(int clear_velocity) {
 static const float velocities[]={-2,0,3};
 void (*turns[])(void)={turn_0,turn_1,turn_2,turn_3};
 for(branch=0;branch<4;++branch)for(unsigned x=0;x<3;++x)for(unsigned z=0;z<3;++z)
 for(mutate=0;mutate<2;++mutate) {
  entity actor={0};self=&actor;
  self->idling=1;self->xdir=velocities[x];self->zdir=velocities[z];
  calls=completed=0;turns[branch]();
  assert(calls==1 && completed==1 && self->takeaction==common_turn);
  assert(seen_x==(clear_velocity?0:velocities[x]));
  assert(seen_z==(clear_velocity?0:velocities[z]));
  assert(self->xdir==(mutate?-7:seen_x) && self->zdir==(mutate?11:seen_z));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@BRANCHES@', wrappers).replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_jump_special_callback_order_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-jump-special-order-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['jump_check_sha256'], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d,%d,%d,%d,%d);' % (
                row['revision'], int(row['callback_after_motion_reset']), row['consumes_special'], row['consumes_attack'], row['consumes_failed_special'], row['legacy_preinput']))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static int scenario,healthcheat,noaircancel,mutate,calls,called_animation,preinputs;
#define assert(c) do {if(!(c)){fprintf(stderr,"Jump special order mismatch: revision=%u case=%d line=%d\n",obor_profile_build,scenario,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
entity *self;
s_player player[4];
static s_level current_level,*level=&current_level;
static struct {float x,z,toss;int attacking,special,health,mp;} seen;
int check_energy(int which,int animation) {
 assert(animation==ANI_JUMPSPECIAL);
 return scenario!=2 && (which?scenario!=1:1);
}
void ent_set_anim(entity *e,int animation,int reset) {
 assert(e==self && reset==0 && ++calls==1);called_animation=animation;
 seen.x=e->xdir;seen.z=e->zdir;seen.toss=e->tossv;seen.attacking=!!e->attacking;
 seen.special=!!(player[e->playerindex].playkeys&FLAG_SPECIAL);seen.health=e->health;seen.mp=e->mp;
 e->animnum=animation;
 if(mutate && animation==ANI_JUMPSPECIAL){e->xdir=11;e->zdir=12;e->tossv=13;e->attacking=0;}
}
/* The isolated special path has no cancel combo; input refresh is observed separately. */
static int obor_check_combo_key(int key) {(void)key;abort();}
int player_preinput(void) {++preinputs;return 0;}
void common_jump(void) {abort();}
@JUMP_CHECK@
static void check(int after_reset,int consume_special,int consume_attack,int consume_failed,int legacy) {
 for(scenario=0;scenario<9;++scenario)for(healthcheat=0;healthcheat<2;++healthcheat)
 for(mutate=0;mutate<2;++mutate) {
  entity actor={0};self=&actor;
  memset(player,0,sizeof(player));memset(level,0,sizeof(*level));memset(&seen,0,sizeof(seen));
  calls=preinputs=0;called_animation=-1;noaircancel=0;
  s_anim anim={0},pose={0};self->animation=&pose;anim.numframes=1;anim.energycost.cost=7;
  s_anim *animations[MAX_ANIS]={0};
  animations[ANI_JUMPSPECIAL]=animations[ANI_JUMPCANT]=animations[ANI_JUMPATTACK]=&anim;
  self->modeldata.animation=animations;self->modeldata.animation_capacity=MAX_ANIS;
  self->xdir=2;self->zdir=3;self->tossv=4;self->mp=self->health=100;
  self->jumpid=ANI_JUMP;self->animnum=ANI_IDLE;
  player[0].playkeys=FLAG_SPECIAL;
  if(scenario==3)animations[ANI_JUMPSPECIAL]=NULL;
  if(scenario==4)player[0].playkeys=FLAG_ATTACK;
  if(scenario==5 || scenario==8){noaircancel=1;self->animating=1;}
  if(scenario==6)level->nospecial=1;
  if(scenario==7)level->nospecial=3;
  if(scenario==8)self->animnum=self->jumpid;
  player_jump_check();assert(preinputs==legacy);
  int special=scenario==0 || scenario==1 || scenario==7 || scenario==8;
  int expected_animation=special?ANI_JUMPSPECIAL:scenario==2?ANI_JUMPCANT:scenario==4?ANI_JUMPATTACK:-1;
  assert(calls==(expected_animation>=0) && called_animation==expected_animation);
  assert(self->health==(special && scenario==1 && !healthcheat?93:100));
  assert(self->mp==(special && scenario!=1 && !healthcheat?93:100));
  if(special) {
   assert(seen.special==!consume_special && seen.health==self->health && seen.mp==self->mp);
   assert(seen.x==(after_reset?0:2) && seen.z==(after_reset?0:3) && seen.toss==(after_reset?0:4));
   assert(seen.attacking==after_reset);
   assert(self->xdir==(after_reset && mutate?11:0));
   assert(self->zdir==(after_reset && mutate?12:0));
   assert(self->tossv==(after_reset && mutate?13:0));
   assert(!!self->attacking==!(after_reset && mutate));
   assert(player[0].playkeys==(consume_special?0:FLAG_SPECIAL));
  } else {
   assert(self->xdir==2 && self->zdir==3 && self->tossv==(scenario==2?0:4));
   assert(!!self->attacking==(scenario==4));
   assert(player[0].playkeys==(scenario==4?(consume_attack?0:FLAG_ATTACK):scenario==2 && consume_failed?0:FLAG_SPECIAL));
  }
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@JUMP_CHECK@', function(source, 'player_jump_check'))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_gif_footer_palette_and_errors_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-gif-palette-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        source = (root / 'openbor.c').read_text()
        header = (root / 'openbor.h').read_text()
        flags = '\n'.join(line for line in header.splitlines()
            if re.match(r'#define\s+(?:GAME_SPEED|FLAG_\w+)\s', line))
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['playgif_sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(row['restore_after_playback'], row['restore_after_error'])
            checks.append('obor_profile_build=%d;check(%d,%s);' % (
                row['revision'], int(row['restore_after_playback']), json.dumps(row['error_format'])))
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "types.h"
#include "anigif.h"
@FLAGS@
#define stricmp strcasecmp
uint32_t obor_profile_build;
static int scenario,rgb_case;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"GIF footer mismatch: revision=%u mode=%d rgb=%d line=%d\n",obor_profile_build,scenario,rgb_case,__LINE__);abort();}}while(0)
int pixelformat,screenformat;
static s_videomodes videomodes={.hRes=2,.vRes=2};
static s_screen old_background,*background;
static char *packfile="fixture.pak";
static struct {int gamma,brightness;} savedata;
static u32 time,newtime,bothnewkeys;
static int allocations,releases,opens,updates,palette_calls,palette_value,decodes[3];
static int palette_restored_background[2];
static char logtext[256];
static int gif_log(const char *format,...) {
 va_list args;va_start(args,format);int result=vsnprintf(logtext,sizeof(logtext),format,args);va_end(args);return result;
}
static s_screen *allocscreen(int width,int height,int format) {
 (void)format;assert(width==2 && height==2);++allocations;
 s_screen *screen=calloc(1,sizeof(*screen));assert(screen);screen->width=width;screen->height=height;return screen;
}
static void clearscreen(s_screen *s) {assert(s && s->width==2);}
static void freescreen(s_screen **s) {assert(s && *s);++releases;free(*s);*s=NULL;}
static void standard_palette(int correction) {
 assert(correction==1 && palette_calls<2);palette_restored_background[palette_calls++]=(background==&old_background);palette_value=1;
}
static int testpackfile(char *name,char *pak) {(void)name;assert(pak==packfile);return scenario==4?-1:0;}
int anigif_open(char *name,char *pak,unsigned char *pal,anigif_info *info) {
 assert(name && pak==packfile && pal && opens<3);int index=opens++;decodes[index]=0;
 if(scenario==1 || (scenario==3 && index==1)){info->handle=-1;return 0;}
 info->handle=index+100;return 1;
}
int anigif_decode(s_screen *screen,int *delay,int x,int y,unsigned char *pal,anigif_info *info) {
 assert(screen && delay && x==3 && y==5 && pal && info->handle>=100 && info->handle<103);
 int stage=decodes[info->handle-100]++;assert(stage<3);
 *delay=1;pal[0]=77;
 return stage==0?ANIGIF_DECODE_RETRY:stage==1?ANIGIF_DECODE_FRAME:ANIGIF_DECODE_END;
}
void anigif_close(anigif_info *info) {info->handle=-1;}
static u32 sound_getinterval(void) {return UINT32_MAX;}
static void update_backbuffer(s_screen *b,s_screen **frames) {assert(b && frames[0] && frames[1] && frames[2]);}
static void spriteq_add_screen(int x,int y,int z,s_screen *s,s_drawmethod *method,int sort) {
 assert(!x && !y && !z && s && !method && !sort);
}
static void vga_vwait(void) {}
static void palette_set_corrected(unsigned char *pal,int r,int g,int b,int br,int bg,int bb) {
 assert(pal[0]==77 && !r && !g && !b && !br && !bg && !bb);palette_value=2;
}
static void update(int ingame,int wait) {assert(!ingame && (wait==0 || wait==1));assert(++updates<4);time+=10;newtime+=20;}
#define printf gif_log
@PLAYGIF@
#undef printf
static void check(int restore,const char *error_format) {
 /* Start with the RGB success path so all three static decoder contexts have
    a completed open/close before exercising later open refusals. */
 for(rgb_case=1;rgb_case>=0;--rgb_case)for(scenario=0;scenario<5;++scenario) {
  if(!rgb_case && (scenario==3 || scenario==4))continue;
  for(int noskip=0;noskip<2;++noskip) {
   allocations=releases=opens=updates=palette_calls=palette_value=0;logtext[0]=0;
   pixelformat=screenformat=rgb_case?PIXEL_x8:PIXEL_8;
   background=&old_background;time=123;newtime=456;
   bothnewkeys=scenario==2?FLAG_ESC:0;
   int failed=scenario==1 || scenario==3;
   int result=playgif("fixture.gif",3,5,noskip);
   assert(result==(failed?0:scenario==2?-1:1));
   assert(time==123 && newtime==456 && background==&old_background);
   assert(allocations==releases && allocations==(rgb_case && scenario!=4?4:1));
   assert(palette_calls==1+restore && !palette_restored_background[0]);
   if(restore)assert(palette_restored_background[1]);
   assert(palette_value==(!failed && (!rgb_case || scenario==4) && !restore?2:1));
   char expected[256]={0};if(failed && *error_format)snprintf(expected,sizeof(expected),error_format,"fixture.gif");
   assert(!strcmp(logtext,expected));
   assert(failed?updates==0:updates==1);
  }
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@FLAGS@', flags).replace('@PLAYGIF@', function(source, 'playgif'))
           .replace('@CHECKS@', '\n'.join(checks)), [root / 'source/gamelib'],
           ['-DLIBRETRO=1'])

    def test_biker_defense_extent_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-biker-defense-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        text = (root / 'openbor.c').read_text()
        macro = re.search(r'(?m)^#define GET_ARGP\(z\)[^\r\n]*', text)[0]
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['subtype_sha256'], r'^[0-9a-f]{64}$')
            checks.append('obor_profile_build=%d;check(%d);' % (
                row['revision'], row['fixed_slots'] or 0))
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
#define assert(c) do {if(!(c)){fprintf(stderr,"Subtype defense mismatch: revision=%u line=%d\n",obor_profile_build,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
void shutdown(int status,char *format,...) {(void)status;(void)format;abort();}
int max_attack_types;
@MACRO@
@HANDLER@
static void check(int fixed_slots) {
 static char *names[]={"biker","BIKER","arrow"};
 static const int counts[]={MAX_ATKS,MAX_ATKS+1,MAX_ATKS+7};
 for(unsigned n=0;n<3;++n)for(unsigned c=0;c<3;++c)for(int custom=0;custom<2;++custom) {
  max_attack_types=counts[c];
  s_model model={0};
  s_defense actual[MAX_ATKS+9],expected[MAX_ATKS+9];
  memset(actual,0,sizeof(actual));
  for(unsigned i=0;i<sizeof(actual)/sizeof(*actual);++i)actual[i].factor=0.25f+(float)i;
  memcpy(expected,actual,sizeof(actual));
  if(n<2)for(int i=0;i<(fixed_slots?fixed_slots:max_attack_types);++i)expected[i].factor=2;
  model.defense=actual;model.offscreenkill=custom?37:0;
  ArgList args={0};args.count=2;args.args[0]="subtype";args.args[1]=names[n];
  lcmHandleCommandSubtype(&args,&model,"fixture");
  assert(!memcmp(actual,expected,sizeof(actual)));
  assert(model.subtype==(n<2?SUBTYPE_BIKER:SUBTYPE_ARROW));
  assert(model.offscreenkill==(custom?37:n<2?300:200));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@MACRO@', macro)
           .replace('@HANDLER@', function(text, 'lcmHandleCommandSubtype'))
           .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_global_command_availability_and_values_follow_own_source(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-global-command-contracts.json')
        rows, commands = fixture['sources'], fixture['commands']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        text = (root / 'openbor.c').read_text()
        domain_info = {'models': ('load_models', 'getModelstxtCommand', 'createModelstxtCommandList'),
                       'order': ('load_levelorder', 'getLevelOrderCommand', 'createLevelOrderCommandList'),
                       'model': ('load_cached_model', 'getModelCommand', 'createModelCommandList'),
                       'level': ('load_level', 'getLevelCommand', 'createLevelCommandList')}
        fields = [target for command in commands for target in command['targets']]
        integer_fields = {'skiptoset'} | {target for command in commands if command.get('integer')
                                        for target in command['targets']}
        self.assertEqual(len(fields), len(set(fields)))
        dispatch, lookup = [], []
        for domain_index, (domain, (loader_name, getter, create)) in enumerate(domain_info.items()):
            loader = function(text, loader_name)
            cases = []
            for command in commands:
                if command['domain'] != domain:
                    continue
                label = 'case '+command['enum']+':'
                self.assertEqual(loader.count(label), 1)
                tail = loader.split(label, 1)[1]
                end = re.search(r'\n[ \t]*(?:case CMD_|default:)', tail)
                self.assertIsNotNone(end)
                cases.append(label + tail[:end.start()])
            defaults = list(re.finditer(r'(?m)^(\t+)default:\n', loader))
            self.assertTrue(defaults)
            command_defaults = []
            for candidate in defaults:
                end = loader.index('\n'+candidate[1][:-1]+'}', candidate.end())
                block = loader[candidate.start():end]
                if 'not understood' in block:
                    command_defaults.append(block)
            self.assertEqual(len(command_defaults), 1, loader_name)
            cases.append(command_defaults[0])
            dispatch.append('case %d:switch(code){%s}break;' % (domain_index, '\n'.join(cases)))
            lookup.append('case %d:code=%s(lists[%d],command);break;' % (domain_index, getter, domain_index))
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            checks.append('obor_profile_build=%d;check((const int[]){%s},%d);' % (
                row['revision'], ','.join(str(int(row['available'][c['name']])) for c in commands),
                int(row['constructor_uses_global_defaults'])))
        cases = []
        for command in commands:
            expected = []
            for index, target in enumerate(command['targets']):
                arg = index if len(command['targets']) > 1 else 0
                value = 'values[argument_case][%d]' % arg
                if command.get('integer'):
                    value = '(argument_case==0?0:argument_case==1?7:-3)'
                if target == 'skiptoset':
                    value = '0'  # All fixed examples have integer conversion zero.
                if target == 'newchar->attackthrottletime':
                    value += '*GAME_SPEED'
                    expected.append('if(argument_case>0) want[%d]=%s;' % (fields.index(target), value))
                else:
                    expected.append('want[%d]=%s;' % (fields.index(target), value))
            cases.append('{%d,%s,%s},' % (list(domain_info).index(command['domain']),
                json.dumps(command['name']), command['enum']))
            command['expectation'] = '\n'.join(expected)
        expect = '\n'.join('case %d:%s break;' % (i, c['expectation']) for i, c in enumerate(commands))
        init = function(text, 'init_model')
        constructor = []
        for name in fixture['constructor_fields']:
            statements = re.findall(r'newchar->'+name+r'\s*=\s*[^;]+;', init)
            self.assertEqual(len(statements), 1)
            constructor.append(statements[0])
        includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                    *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
        version = subprocess.check_output(shlex.split(os.environ.get('HOST_CC', 'cc')) +
            ['--version'], text=True, timeout=10)
        flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD=3741', '-fsigned-char',
                 '-ffunction-sections', '-fdata-sections', '-Wno-unused-variable',
                 '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-unused-label', '-Wno-error=sign-compare',
                 '-Wno-error=misleading-indentation', '-Wno-error=int-to-pointer-cast']
        flags += ['-Wno-error=pragma-pack'] if 'clang' in version.lower() else []
        flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
static int command_index,argument_case;
#define assert(c) do {if(!(c)){fprintf(stderr,"Configuration mismatch: revision=%u command=%d arguments=%d line=%d\n",obor_profile_build,command_index,argument_case,__LINE__);abort();}}while(0)
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
@LOWERCASE@
#include @LIST_C@
#include @COMMANDS_C@
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Configuration mismatch: revision=%u command=%d arguments=%d line=%d\n",obor_profile_build,command_index,argument_case,__LINE__);abort();}}while(0)
static int warnings;
static int warning(const char *format,...) {(void)format;++warnings;return 0;}
#define printf warning
@PARSERS@
@DECLARATIONS@
static s_model model,*newchar=&model;
static struct {int count;char *args[4];} arglist;
static char *filename="fixture",*command,*buf,fnbuf[128];
static ptrdiff_t pos;
static size_t size;
static int handle_txt_include(char *c,void *a,char **f,char *n,char **b,ptrdiff_t *p,size_t *s) {
 (void)c;(void)a;(void)f;(void)n;(void)b;(void)p;(void)s;return 0;
}
@MACROS@
static void apply(int domain,int code) {int line=1;switch(domain){@DISPATCH@}}
static const struct {int domain;const char *name;int code;} commands[]={@COMMANDS@};
static void check(const int *available,int globals) {
 List *lists[]={@CREATE_LISTS@};
 static const float values[3][3]={{0,0,0},{0.5f,0,0},{0.5f,-0.25f,1.5f}};
 for(command_index=0;command_index<@COMMAND_COUNT@;++command_index)
 for(argument_case=0;argument_case<3;++argument_case)
 for(int upper=0;upper<2;++upper) {
  memset(&model,0,sizeof(model));
  @SEED@
  float want[@FIELD_COUNT@];for(int i=0;i<@FIELD_COUNT@;++i)want[i]=17.5f;
  skiptoset=17;want[@SKIP_INDEX@]=17;
  @INT_SEED@
  if(available[command_index])switch(command_index){@EXPECT@}
  char name[64];strcpy(name,commands[command_index].name);
  if(upper)for(char *p=name;*p;++p)*p=(char)toupper((unsigned char)*p);
  command=name;arglist.count=argument_case==0?1:argument_case==1?2:4;
  arglist.args[0]=command;arglist.args[1]="0.5";arglist.args[2]="-0.25";arglist.args[3]="1.5";
  if(commands[command_index].domain==3)arglist.args[1]=argument_case==1?"7":"-3";
  int code=0;switch(commands[command_index].domain){@LOOKUP@}
  assert(code==(available[command_index]?commands[command_index].code:0));
  warnings=0;apply(commands[command_index].domain,code);
  assert(warnings==!available[command_index]);
  @COMPARE@
  @CONSTRUCTOR@
  assert(newchar->jumpspeed==(globals?default_model_jumpspeed:-1));
  assert(newchar->jumpheight==(globals?default_model_jumpheight:4));
  assert(newchar->runjumpheight==(globals?default_model_jumpheight:4));
  assert(newchar->grabdistance==(globals?default_model_grabdistance:36));
  assert(newchar->throwdist==(globals?default_model_jumpheight*0.625f:2.5f));
 }
 for(int i=0;i<@DOMAIN_COUNT@;++i)freeCommandList(lists[i]);
}
int main(void) {@CHECKS@return 0;}
'''.replace('@LOWERCASE@', function((root / 'source/utils.c').read_text(), 'lc'))
           .replace('@LIST_C@', json.dumps(str(root / 'source/scriptlib/List.c')))
           .replace('@COMMANDS_C@', json.dumps(str(root / 'source/gamelib/commands.c')))
           .replace('@PARSERS@', '\n'.join(function(text, name) for name in ('isNumeric','getValidInt','getValidFloat')))
           .replace('@DECLARATIONS@', '\n'.join(('int ' if name in integer_fields else 'float ')+name+';' for name in fields if '[' not in name and '->' not in name and name != 'skiptoset') +
                '\nfloat default_model_dropv[3];int skiptoset;')
           .replace('@MACROS@', '\n'.join(re.search(r'(?m)^#define '+name+r'\(z\)[^\r\n]*', text)[0]
                for name in ('GET_ARG','GET_INT_ARG','GET_FLOAT_ARG')))
           .replace('@DISPATCH@', '\n'.join(dispatch)).replace('@LOOKUP@', '\n'.join(lookup))
           .replace('@COMMANDS@', '\n'.join(cases)).replace('@COMMAND_COUNT@', str(len(commands)))
           .replace('@FIELD_COUNT@', str(len(fields))).replace('@SKIP_INDEX@', str(fields.index('skiptoset')))
           .replace('@SEED@', '\n'.join(field+('=17;' if field in integer_fields else '=17.5f;') for field in fields if field != 'skiptoset'))
           .replace('@INT_SEED@', '\n'.join('want[%d]=17;' % fields.index(field) for field in integer_fields))
           .replace('@CREATE_LISTS@', ','.join(item[2]+'()' for item in domain_info.values()))
           .replace('@DOMAIN_COUNT@', str(len(domain_info)))
           .replace('@EXPECT@', expect)
           .replace('@COMPARE@', '\n'.join('assert(%s==want[%d]);' % (field, i) for i, field in enumerate(fields)))
           .replace('@CONSTRUCTOR@', '\n'.join(constructor)).replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_model_drawmethod_arguments_match_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-model-drawmethod-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3729, 3730, 3731, 3770, 3771}) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] in ('3741', '3842') and 3666 <= revision <= 3773:
                self.assertIn(revision, revisions)
        for engine in ('3741', '3842'):
            root = ROOT / 'src/engines' / engine
            text = (root / 'openbor.c').read_text()
            loader = function(text, 'load_cached_model')
            label = 'case CMD_MODEL_DRAWMETHOD:'
            self.assertEqual(loader.count(label), 1)
            tail = loader.split(label, 1)[1]
            end = re.search(r'\n[ \t]*case CMD_MODEL_\w+:', tail)
            self.assertIsNotNone(end)
            command_body = tail[:end.start()]
            fields = fixture['fields'] + fixture['extra_fields'].get(engine, [])
            initial = []
            for seed in fixture['seeds']:
                initial.append('{' + ','.join(str(seed[name]) for name in fields) + '}')
            inputs = []
            for args in fixture['inputs']:
                inputs.append('{%d,{%s}}' % (len(args) + 1,
                    ','.join(json.dumps(s) for s in ['drawmethod', *args])))
            expectations = []
            contract_ids = {}
            for key, cases in fixture['contracts'].items():
                if not any(row['engine'] == engine and row['contract'] == key for row in rows):
                    continue
                contract_ids[key] = len(contract_ids)
                entries = []
                for case in cases:
                    color = case['color_inputs']
                    self.assertIn(len(color), (0, 3))
                    entries.append('{%d,%d,{%s},%d,%d,{%s},%d}' % (
                        case['seed'], case['input'],
                        ','.join(str(case['fields'][name]) for name in fields),
                        case['warnings'], int(bool(color)),
                        ','.join(map(str, color or [0, 0, 0])),
                        -1 if case['blend_mark'] is None else case['blend_mark']))
                expectations.append('{' + ','.join(entries) + '}')
            checks = []
            for row in rows:
                if row['engine'] != engine:
                    continue
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                self.assertRegex(row['command_sha256'], r'^[0-9a-f]{64}$')
                checks.append('obor_profile_build=%d;check(%d);' % (
                    row['revision'], contract_ids[row['contract']]))
            macro_source = text + '\n' + (root / 'openbor.h').read_text()
            macros = '\n'.join(re.search(r'(?m)^#define '+name+r'\(z\)[^\r\n]*', macro_source)[0]
                for name in ('GET_ARG', 'GET_INT_ARG', 'GET_FLOAT_ARG'))
            parsers = '\n'.join(function(text, name) for name in (
                'isNumeric', 'getValidInt', 'getValidFloat', 'parsecolor'))
            includes = [root, ROOT / 'src/port/libretro', ROOT / 'src/glue', root / 'source',
                        *sorted(p for p in (root / 'source').iterdir() if p.is_dir())]
            compiler = shlex.split(os.environ.get('HOST_CC', 'cc'))
            version = subprocess.check_output(compiler + ['--version'], text=True, timeout=10)
            flags = ['-std=gnu11', '-DLIBRETRO=1', '-DOBOR_ENGINE_BUILD='+engine,
                     '-fsigned-char', '-ffunction-sections', '-fdata-sections',
                     '-Wno-unused-variable', '-Wno-unused-function', '-Wno-unused-parameter',
                     '-Wno-error=sign-compare', '-Wno-error=misleading-indentation']
            # The original signed one-bit flag stores 1 as -1. Keep that
            # value and check it; Clang diagnoses the native assignment.
            flags += ['-Wno-error=pragma-pack',
                      '-Wno-error=single-bit-bitfield-constant-conversion'] if 'clang' in version.lower() else []
            flags += ['-Wl,-dead_strip'] if sys.platform == 'darwin' else ['-DLINUX=1', '-Wl,--gc-sections']
            with self.subTest(engine=engine):
                native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "openbor.h"
#undef printf
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Drawmethod mismatch: revision=%u case=%u line=%d\n",obor_profile_build,test_case,__LINE__);abort();}}while(0)
uint32_t obor_profile_build;
static unsigned test_case;
HRESULT Interpreter_Call(Interpreter *p) {(void)p;abort();}
HRESULT Interpreter_EvalInstruction(Interpreter *p) {(void)p;abort();}
static int warnings,color_calls,color_inputs[3];
static int warning(const char *format,...) {(void)format;++warnings;return 0;}
int _makecolour(int r,int g,int b) {
 ++color_calls;color_inputs[0]=r;color_inputs[1]=g;color_inputs[2]=b;return 37;
}
#define printf warning
@PARSERS@
#undef printf
static struct {int count;char *args[11];} arglist;
static char *filename="fixture",*command="drawmethod";
static char *value;
static s_drawmethod drawmethod;
static int blendfx[8],blendfx_is_set;
int obor_profile_blend_count(void) {return obor_profile_build==3730?7:6;}
@MACROS@
static void apply(void) {switch(0){case 0:@COMMAND_BODY@}}
static const long long seeds[][ @FIELD_COUNT@ ]={@INITIAL@};
static const struct {int count;char *args[11];} inputs[]={@INPUTS@};
struct expected {int seed,input;long long fields[@FIELD_COUNT@];int warnings,color_calls,color[3],blend_mark;};
static const struct expected expected[][ @CASES@ ]={@EXPECTED@};
static void check(int contract) {
 for(test_case=0;test_case<@CASES@;++test_case)
 for(blendfx_is_set=0;blendfx_is_set<=1;++blendfx_is_set) {
  const struct expected *want=&expected[contract][test_case];
  memset(&drawmethod,0,sizeof(drawmethod));
  @SEED_FIELDS@
  arglist.count=inputs[want->input].count;
  for(int i=0;i<arglist.count;++i)arglist.args[i]=inputs[want->input].args[i];
  memset(blendfx,0,sizeof(blendfx));
  warnings=color_calls=0;memset(color_inputs,0,sizeof(color_inputs));apply();
  @COMPARE@
  assert(warnings==want->warnings && color_calls==want->color_calls);
  assert(!memcmp(color_inputs,want->color,sizeof(color_inputs)));
  for(int i=0;i<8;++i)assert(blendfx[i]==(!blendfx_is_set && i==want->blend_mark));
 }
}
int main(void) {@CHECKS@return 0;}
'''.replace('@PARSERS@', parsers).replace('@MACROS@', macros)
               .replace('@COMMAND_BODY@', command_body)
               .replace('@FIELD_COUNT@', str(len(fields)))
               .replace('@INITIAL@', ','.join(initial)).replace('@INPUTS@', ','.join(inputs))
               .replace('@CASES@', str(len(fixture['inputs']) * len(fixture['seeds'])))
               .replace('@EXPECTED@', ','.join(expectations))
               .replace('@SEED_FIELDS@', '\n'.join('drawmethod.%s=seeds[want->seed][%d];' % (name, i)
                    for i, name in enumerate(fields)))
               .replace('@COMPARE@', '\n'.join('assert((long long)drawmethod.%s==want->fields[%d]);' % (name, i)
                    for i, name in enumerate(fields)))
               .replace('@CHECKS@', '\n'.join(checks)), includes, flags)

    def test_aiattack_constants_follow_each_source_namespace_and_value(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-aiattack-constant-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision']: row for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertIsNone(revisions[3675]['constants']['AIATTACK1_ALWAYS'])
        self.assertEqual(revisions[3676]['constants']['AIATTACK1_ALWAYS'], 8)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3741':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        root = ROOT / 'src/engines/3741'
        text = (root / 'openborscript.c').read_text()
        mapper = function(text, 'mapstrings_transconst')
        entry = function(text, 'openbor_transconst')
        start = text.index('#define ICMPCONST(')
        macro = text[start:text.index('void mapstrings_transconst(', start)]
        constants = set(re.findall(r'ICMPCONST\((\w+)\)', mapper))
        assessed = tuple(rows[0]['constants'])
        definitions = []
        header = (root / 'openbor.h').read_text()
        for name in assessed:
            match = re.search(r'(?m)^#define\s+' + name + r'\s+(0x[0-9A-Fa-f]+|[0-9]+)', header)
            self.assertIsNotNone(match)
            definitions.append('#define %s %s' % (name, match[1]))
        # Only the declared AI namespace is assessed; unrelated constant
        # values supply neutral definitions for the complete mapper body.
        definitions += ['#define '+name+' 0' for name in sorted(constants -
            set(assessed) - {'VT_EMPTY', 'VT_INTEGER', 'VT_STR'})]
        definitions += ['#define MAX_ATKS 16'] if 'MAX_ATKS' not in constants else []
        definitions += ['#define STA_ATKS 6'] if 'STA_ATKS' not in constants else []
        if 'obor_entity_type_reserved(' in mapper:
            definitions = [line for line in definitions if not line.startswith('#define TYPE_RESERVED ')]
            definitions += [re.search(r'(?m)^#define\s+TYPE_RESERVED\s+[^\r\n]+', header)[0],
                            function(text, 'obor_entity_type_reserved')]
        arrays = sorted(set(re.findall(r'\b(anim\w+)\[', entry)))
        definitions += ['static int '+name+'[1];' for name in arrays]
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for key in ('mapper_sha256', 'entry_sha256'):
                self.assertRegex(row[key], r'^[0-9a-f]{64}$')
            values = [row['constants'][name] for name in assessed]
            values += [row['constants']['AIATTACK1_ALWAYS'], None]
            checks.append('obor_profile_build=%d;check((const int[]){%s});' %
                (row['revision'], ','.join(str(value if value is not None else -1) for value in values)))
        names = list(assessed) + ['aiattack1_always', 'SYNTHETIC_UNKNOWN_AI']
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
typedef long LONG;
typedef int HRESULT;
enum {VT_EMPTY,VT_INTEGER,VT_STR};
typedef struct {int vt;LONG lVal;int strVal;} ScriptVariant;
#define S_OK 0
#define E_FAIL (-1)
#define stricmp strcasecmp
#define strnicmp strncasecmp
static uint32_t obor_profile_build;
static const char *names[]={NAMES};
static char *StrCache_Get(int index) {
 assert(index>=0 && (unsigned)index<sizeof(names)/sizeof(*names));return (char*)names[index];
}
static void ScriptVariant_ChangeType(ScriptVariant *v,int type) {v->vt=type;v->lVal=0;}
static void ScriptVariant_Clear(ScriptVariant *v) {memset(v,0,sizeof(*v));}
DEFINITIONS
MACRO
MAPPER
ENTRY
static void check(const int *values) {
 for(unsigned i=0;i<sizeof(names)/sizeof(*names);++i) {
  ScriptVariant arg={VT_STR,0,(int)i},result={VT_EMPTY,77,0},*out=&result,*args[]={&arg};
  assert(openbor_transconst(args,&out,1)==S_OK && out==&result);
  if(values[i]>=0)assert(arg.vt==VT_INTEGER && result.vt==VT_INTEGER && result.lVal==values[i]);
  else assert(arg.vt==VT_STR && arg.strVal==(int)i && result.vt==VT_EMPTY);
 }
 ScriptVariant arg={VT_INTEGER,99,0},result={0},*out=&result,*args[]={&arg};
 assert(openbor_transconst(args,&out,1)==S_OK && out==&result && result.vt==VT_INTEGER && result.lVal==99);
}
int main(void) {CHECKS return 0;}
'''.replace('NAMES', ','.join(json.dumps(name) for name in names))
           .replace('DEFINITIONS', '\n'.join(definitions)).replace('MACRO', macro)
           .replace('MAPPER', mapper).replace('ENTRY', entry).replace('CHECKS', '\n'.join(checks)),
           extra_flags=('-Wno-unused-variable',))

    def test_sample_arguments_defaults_payload_and_result_per_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-sample-call-contracts.json')
        rows = fixture['sources']
        by_revision = {row['revision']: row for row in rows}
        self.assertEqual(len(rows), len(by_revision))
        self.assertTrue(by_revision[3705]['exact_six_arguments'])
        self.assertFalse(by_revision[3706]['exact_six_arguments'])
        self.assertFalse(by_revision[3837]['returns_channel'])
        self.assertTrue(by_revision[3838]['returns_channel'])
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] in ('3741', '3842'):
                revision = int(profile.get('revision', profile['build']))
                self.assertEqual(by_revision[revision]['engine'], profile['engine'])
        for engine in ('3741', '3842'):
            root = ENGINE if engine == ENGINE.name else ROOT / 'src/engines' / engine
            method = function((root / 'openborscript.c').read_text(), 'openbor_playsample')
            checks = []
            for row in rows:
                if row['engine'] != engine:
                    continue
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
                checks.append('obor_profile_build=%d;check(%d,%d);' % (
                    row['revision'], row['exact_six_arguments'], row['returns_channel']))
            native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef long LONG;
typedef int HRESULT;
enum {VT_EMPTY,VT_INTEGER,VT_STR};
typedef struct {int vt;LONG lVal;} ScriptVariant;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x)<0)
static uint32_t obor_profile_build;
static struct {int effectvol;} savedata={41};
static int calls,looped,conversions;
static LONG observed[5];
static HRESULT ScriptVariant_IntegerValue(ScriptVariant *v,LONG *out) {
 ++conversions;if(v->vt!=VT_INTEGER)return E_FAIL;*out=v->lVal;return S_OK;
}
void ScriptVariant_ChangeType(ScriptVariant *v,int type) {
 memset(v,0,sizeof(*v));v->vt=type;
}
static int sound_play_sample(int id,unsigned priority,int left,int right,unsigned speed) {
 ++calls;observed[0]=id;observed[1]=priority;observed[2]=left;observed[3]=right;observed[4]=speed;
 return id<0?-1:7;
}
static int sound_loop_sample(int id,unsigned priority,int left,int right,unsigned speed) {
 ++looped;return sound_play_sample(id,priority,left,right,speed);
}
METHOD
static void check(int strict,int returns_channel) {
 for(int count=0;count<=8;++count)for(int id=-1;id<=1;++id)for(int loop=0;loop<=1;++loop) {
  ScriptVariant values[8]={{VT_INTEGER,id},{VT_INTEGER,13},{VT_INTEGER,23},{VT_INTEGER,29},
      {VT_INTEGER,125},{VT_INTEGER,loop},{VT_STR,77},{VT_STR,88}};
  ScriptVariant result={VT_EMPTY,1234},*out=&result,*args[8];
  for(int i=0;i<8;++i)args[i]=values+i;
  calls=looped=conversions=0;memset(observed,0,sizeof(observed));
  int status=openbor_playsample(args,&out,count);
  if(strict && count!=6) {
   assert(status==E_FAIL && out==&result && result.vt==VT_EMPTY && result.lVal==1234);
   assert(!calls && !conversions);continue;
  }
  assert(conversions==(count<6?count:6));
  int effective_id=count?id:-1;
  if(!returns_channel && effective_id<0) {
   assert(status==E_FAIL && !out && !calls);continue;
  }
  assert(status==S_OK && calls==1);
  assert(looped==(count>=6?loop:0));
  assert(observed[0]==effective_id && observed[1]==(count>=2?13:0));
  assert(observed[2]==(count>=3?23:41) && observed[3]==(count>=4?29:41));
  assert(observed[4]==(count>=5?125:100));
  if(returns_channel)
   assert(out==&result && result.vt==VT_INTEGER && result.lVal==(effective_id<0?-1:7));
  else assert(!out && result.vt==VT_EMPTY && result.lVal==1234);
 }
 for(int bad=0;bad<6;++bad) {
  ScriptVariant values[6],result={VT_EMPTY,1234},*out=&result,*args[6];
  for(int i=0;i<6;++i) {values[i]=(ScriptVariant){i==bad?VT_STR:VT_INTEGER,1};args[i]=values+i;}
  calls=looped=conversions=0;
  assert(openbor_playsample(args,&out,6)==E_FAIL && !out && !calls && conversions==bad+1);
 }
}
int main(void) {CHECKS return 0;}
'''.replace('METHOD', method).replace('CHECKS', '\n'.join(checks)))

    def test_playsample_void_integer_results_invalid_ids_and_conversion(self):
        source = (ENGINE / 'openborscript.c').read_text()
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef long LONG;
typedef int HRESULT;
enum { VT_EMPTY, VT_INTEGER, VT_STR };
typedef struct { int vt; LONG lVal; } ScriptVariant;
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x)<0)
static uint32_t obor_profile_build;
static struct { int effectvol; } savedata={64};
static int calls,looped;
static HRESULT ScriptVariant_IntegerValue(ScriptVariant *v,LONG *out) { if(v->vt!=VT_INTEGER)return E_FAIL;*out=v->lVal;return S_OK; }
static void ScriptVariant_ChangeType(ScriptVariant *v,int type) { memset(v,0,sizeof(*v));v->vt=type; }
static int sound_play_sample(int id,unsigned priority,int l,int r,unsigned speed) { (void)priority;(void)l;(void)r;(void)speed;++calls;return id<0?-1:7; }
static int sound_loop_sample(int id,unsigned priority,int l,int r,unsigned speed) { ++looped;return sound_play_sample(id,priority,l,r,speed); }
METHOD
int main(void) {
    for(unsigned profile=3780;profile<=3842;++profile) {
        obor_profile_build=profile;
        for(int id=-1;id<=1;++id) for(int loop=0;loop<=1;++loop) {
            ScriptVariant values[6]={{VT_INTEGER,id},{VT_INTEGER,0},{VT_INTEGER,64},
                {VT_INTEGER,64},{VT_INTEGER,100},{VT_INTEGER,loop}};
            ScriptVariant result={0},*out=&result,*args[6];
            for(int i=0;i<6;++i)args[i]=values+i;
            calls=looped=0;int status=openbor_playsample(args,&out,6);
            if(profile<3838) {
                assert(!out);
                assert(status==(id<0?E_FAIL:S_OK));
                assert(calls==(id<0?0:1));
            } else {
                assert(status==S_OK && out==&result && result.vt==VT_INTEGER);
                assert(result.lVal==(id<0?-1:7) && calls==1);
            }
            assert(looped==(calls&&loop?1:0));
            out=&result;values[2].vt=VT_STR;calls=0;
            assert(openbor_playsample(args,&out,6)==E_FAIL && !out && !calls);
        }
    }
}
'''.replace('METHOD', function(source, 'openbor_playsample')))

    def test_native_script_function_namespace_and_valid_results(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-script-function-contracts.json')
        rows = [dict(row, **fixture['contracts'][row['contract']])
                for row in fixture['sources']]
        by_revision = {row['revision']: row for row in rows}
        self.assertEqual(len(rows), len(by_revision))
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] in ('3741', '3842'):
                revision = int(profile.get('revision', profile['build']))
                self.assertEqual(by_revision[revision]['engine'], profile['engine'])
        for before, after, name in ((3677, 3678, 'strwidth'),
                (3699, 3700, 'shutdown'), (3703, 3704, 'options'),
                (3833, 3834, 'exit'), (3837, 3838, 'querychannel'),
                (3837, 3838, 'stopchannel')):
            self.assertNotIn(name, by_revision[before]['registered'])
            self.assertIn(name, by_revision[after]['registered'])
        for engine in ('3741', '3842'):
            root = ENGINE if engine == ENGINE.name else ROOT / 'src/engines' / engine
            text = (root / 'openborscript.c').read_text()
            parts = {name: function(text, name) for name in (
                'obor_script_function_available', 'Script_GetFunctionName',
                'Script_LoadSystemFunctions')}
            callbacks = {}
            for name in ('strwidth', 'shutdown', 'options', 'querychannel', 'stopchannel'):
                if re.search(r'(?m)^HRESULT openbor_' + name + r'\(', text):
                    callbacks['openbor_' + name] = function(text, 'openbor_' + name)
            declarations = '\n'.join('static void %s(void) { }' % name
                for name in fixture['names'] if name not in callbacks)
            checks = []
            for row in rows:
                if row['engine'] != engine:
                    continue
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                for key in ('registry_sha256', 'lookup_sha256'):
                    self.assertRegex(row[key], r'^[0-9a-f]{64}$')
                for digest in row['callback_sha256'].values():
                    self.assertRegex(digest, r'^[0-9a-f]{64}$')
                entries = ','.join('{%s,(void*)%s}' % (json.dumps(name), symbol)
                    for name, symbol in row['registered'].items())
                queries = ','.join('{%s,(void*)%s}' % (
                    json.dumps(row['lookup'].get(symbol, '<unknown function>')), symbol)
                    for symbol in fixture['names'])
                present = ','.join(str(int(name in row['registered'])) for name in
                    ('strwidth', 'shutdown', 'options', 'querychannel', 'stopchannel'))
                checks.append('''{
 obor_profile_build=%d;Script_LoadSystemFunctions();
 const struct entry expected[]={%s},queries[]={%s};
 assert(used==sizeof(expected)/sizeof(*expected));
 for(unsigned i=0;i<used;++i)
  assert(!strcmp(observed[i].name,expected[i].name) && observed[i].function==expected[i].function);
 for(unsigned i=0;i<sizeof(queries)/sizeof(*queries);++i)
  assert(!strcmp(Script_GetFunctionName(queries[i].function),queries[i].name));
 valid_calls(%s);
}''' % (row['revision'], entries, queries, present))
            native(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int HRESULT;
typedef long LONG;
typedef struct {int vt;union {LONG lVal;int strVal;};} ScriptVariant;
enum {VT_EMPTY,VT_INTEGER,VT_STR};
#define S_OK 0
#define E_FAIL (-1)
#define FAILED(x) ((x)<0)
#define DEFAULT_SHUTDOWN_MESSAGE "default"
#define HAS_CHANNELS CHANNEL_FLAG
static uint32_t obor_profile_build;
static const char *strings[]={"zero","sample","status"};
static int options_calls,shutdown_status,query_value,stopped,last_cache;
static const char *shutdown_text;
static int ScriptVariant_IntegerValue(ScriptVariant *v,LONG *out) {
 if(v->vt!=VT_INTEGER)return E_FAIL;*out=v->lVal;return S_OK;
}
static void ScriptVariant_ChangeType(ScriptVariant *v,int type) {v->vt=type;}
static char *StrCache_Get(int index) {
 assert(index>=0 && index<3);last_cache=index;return (char*)strings[index];
}
static int font_string_width(int font,char *text) {
 assert(font>=0 && font<2);return font*100+(int)strlen(text);
}
static void options(void) {++options_calls;}
static void shutdown(int status,const char *text) {shutdown_status=status;shutdown_text=text;}
static int sound_query_channel(int channel) {query_value=channel;return channel+17;}
static void sound_stop_sample(int channel) {stopped=channel;}
struct entry {const char *name;void *function;};
static struct entry observed[512];
static unsigned used;
static int theFunctionList;
static void List_Reset(int *list) {assert(list==&theFunctionList);used=0;}
static void List_InsertAfter(int *list,void *function,const char *name) {
 assert(list==&theFunctionList && used<512);
 observed[used++]=(struct entry){name,function};
}
DECLARATIONS
CALLBACKS
METHODS
static void valid_calls(int width,int shutdown_available,int menu,int query,int stop) {
 ScriptVariant first={VT_STR,{.strVal=1}},second={VT_INTEGER,{.lVal=0}};
 ScriptVariant result={0},*out=&result,*arguments[]={&first,&second};
 if(width)for(int font=0;font<2;++font) {
  second.lVal=font;out=&result;last_cache=-1;
  assert(openbor_strwidth(arguments,&out,2)==S_OK && out==&result);
  assert(result.vt==VT_INTEGER && result.lVal==font*100+6 && last_cache==1);
 }
 if(menu) {
  options_calls=0;out=&result;
  assert(openbor_options(arguments,&out,0)==S_OK && !out && options_calls==1);
 }
 if(shutdown_available)for(int count=0;count<=2;++count) {
  first=(ScriptVariant){VT_INTEGER,{.lVal=2}};
  second=(ScriptVariant){VT_STR,{.strVal=1}};
  out=&result;shutdown_status=-1;shutdown_text=NULL;
  assert(openbor_shutdown(arguments,&out,count)==S_OK && !out);
  assert(shutdown_status==(count?2:0));
  /* Compare the source-defined cache selection, separately from core exit. */
  assert(!strcmp(shutdown_text,count>1?strings[2]:DEFAULT_SHUTDOWN_MESSAGE));
 }
#if HAS_CHANNELS
 first=(ScriptVariant){VT_INTEGER,{.lVal=2}};
 if(query) {
  out=&result;result=(ScriptVariant){0};query_value=-1;
  assert(openbor_querychannel(arguments,&out,1)==E_FAIL && !out);
  assert(query_value==2 && result.vt==VT_INTEGER && result.lVal==19);
 }
 if(stop) {
  out=&result;stopped=-1;
  assert(openbor_stopchannel(arguments,&out,1)==E_FAIL && !out && stopped==2);
 }
#else
 (void)query;(void)stop;
#endif
}
int main(void) { CHECKS return 0; }
'''.replace('CHANNEL_FLAG', str(int('openbor_querychannel' in callbacks)))
               .replace('DECLARATIONS', declarations)
               .replace('CALLBACKS', '\n'.join(callbacks.values()))
               .replace('METHODS', '\n'.join(parts.values()))
               .replace('CHECKS', '\n'.join(checks)),
               extra_flags=('-Wno-unused-function', '-Wno-unused-parameter',
                            '-Wno-misleading-indentation'))

    def test_animation_cmd_text_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-animation-cmd-contracts.json')
        rows = fixture['sources']
        self.assertEqual(len(rows), len({(r['revision'], r['flag']) for r in rows}))
        covered = {r['revision'] for r in rows}
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, 3812, 3813, 3820, 3821, 3822, 3823}) <= covered)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), covered)
        source = (ENGINE / 'openbor.c').read_text()
        method = function(source, 'load_cached_model')
        self.assertEqual(method.count('case CMD_MODEL_AT_CMD:'), 1)
        case = method.split('case CMD_MODEL_AT_CMD:', 1)[1].split('default:', 1)[0]
        first = re.search(r'static const char(?:\*\s*|\s+)pre_text', method)
        self.assertIsNotNone(first)
        constants = method[first.start():method.index('modelCommands cmd;', first.start())]
        helpers = '\n'.join(function(source, name) for name in (
            'obor_animation_cmd_grouped', 'obor_animation_cmd_returns'))
        checks = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['cmd_body_sha256'], r'^[0-9a-f]{64}$')
            calls = ''.join('curframe=%d;arguments[1]=%s;generate();\n' %
                (cmd['frame'], json.dumps(cmd['name'])) for cmd in fixture['commands'])
            checks.append('reset(%d,%d);%scheck(%s);' % (
                row['revision'], row['flag'], calls, json.dumps(row['expected'])))
        native(r'''
#include <assert.h>
#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint32_t obor_profile_build;
static int no_cmd_compatible,ani_id,script_id,frm_id,curframe,j;
static char storage[8192],*scriptbuf=storage,*value,*shutdownmessage;
static size_t scriptlen,sbsize;
static char namebuf[256],*arguments[]={"@cmd","alpha",""};
static struct {int index;} animation={7},*newanim=&animation;
#define GET_ARG(i) arguments[(i)]
#define strclen(s) strlen(s)
CONSTANTS
HELPERS
static void buffer_append(char **out,const char *text,int limit,size_t *capacity,size_t *length) {
    size_t n=strlen(text);assert(limit>0 && *out==storage && *length+n<*capacity);
    memcpy(*out+*length,text,n+1);*length+=n;
}
static void generate(void) {
    switch(0) {case 0: CASE}
lCleanup:
    assert(!shutdownmessage);
}
static void reset(uint32_t revision,int flag) {
    obor_profile_build=revision;no_cmd_compatible=flag;
    script_id=frm_id=-1;ani_id=0;scriptlen=0;sbsize=sizeof(storage);
    *storage=0;shutdownmessage=NULL;
}
static void check(const char *expected) {
    size_t j=0;
    for(size_t i=0;storage[i];++i)
        if(!isspace((unsigned char)storage[i])) {
            assert(expected[j] && storage[i]==expected[j]);++j;
        }
    assert(!expected[j]);
}
int main(void) { CHECKS return 0; }
'''.replace('CONSTANTS', constants).replace('HELPERS', helpers)
           .replace('CASE', case).replace('CHECKS', '\n'.join(checks)),
           extra_flags=('-Wno-unused-const-variable',))

    def test_nested_interpreter_and_exit_registration_boundaries(self):
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-nested-execution-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(contract_revisions(fixture, {3761, 3769, 3773, 3805, 3806, 3812, 3813,
                         3833, 3834, 3835, 3836}) <= revisions)
        for profile in contract_profiles(Path(__file__).parent / 'fixtures/profile-nested-execution-contracts.json', json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            if profile['engine'] == '3842':
                self.assertIn(int(profile.get('revision', profile['build'])), revisions)
        for row in rows:
            for key, boundary in (('nested_suppression', 3806), ('nested_snapshot', 3813),
                                  ('snapshot_option', 3836), ('exit_registered', 3834)):
                self.assertEqual(row[key], row['revision'] >= boundary)
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        source = (ENGINE / 'openborscript.c').read_text()
        model_source = (ENGINE / 'openbor.c').read_text()
        cmd_helpers = '\n'.join(function(model_source, name) for name in (
            'obor_animation_cmd_grouped', 'obor_animation_cmd_returns'))
        registration = function(source, 'Script_LoadSystemFunctions')
        match = re.search(r'if\(obor_profile_build >= 3834\)\s*List_InsertAfter\([^;]*system_exit[^;]*;', registration)
        self.assertIsNotNone(match)
        native(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <stdarg.h>
#define FALSE 0
#define SUCCEEDED(x) ((x)>=0)
static uint32_t obor_profile_build;
typedef struct { int bReset,cursor; struct { const char *name; } theSymbolTable; } Interpreter;
typedef struct { Interpreter *pinterpreter; const char *comment; } Script;
static Script *pcurrentscript;
static int no_cmd_compatible,no_nested_script,executions;
CMD_HELPERS
static void Interpreter_Reset(Interpreter *v) { v->cursor=0;v->bReset=1; }
static int Interpreter_EvaluateImmediate(Interpreter *v) { assert(v->cursor==0);v->cursor=9;v->bReset=1;++executions;return 0; }
static void shutdown(int code,const char *format,...) { (void)code;(void)format;assert(0); }
static void system_exit(void) { }
static int theFunctionList,registrations;
static void List_InsertAfter(int *list,void *func,const char *name) { assert(list==&theFunctionList && func==(void*)system_exit && !strcmp(name,"exit"));++registrations; }
METHOD
static void register_exit(void) { REGISTRATION }
int main(void) {
    Script outer={0},script={0}; Interpreter interpreter;
    script.pinterpreter=&interpreter;
    const unsigned profiles[]={PROFILES};
    for(unsigned i=0;i<sizeof(profiles)/sizeof(*profiles);++i) {
        unsigned profile=profiles[i];
        obor_profile_build=profile;registrations=0;register_exit();
        assert(registrations==(profile>=3834));
        for(int nested=0;nested<=1;++nested) for(int compatible=0;compatible<=1;++compatible)
        for(int blocked=0;blocked<=1;++blocked) {
            interpreter=(Interpreter){nested,41,{"synthetic"}};
            no_cmd_compatible=compatible;no_nested_script=blocked;executions=0;
            pcurrentscript=&outer;
            assert(Script_Execute(&script)==1 && pcurrentscript==&outer);
            if(profile>=3806 && nested && blocked) assert(executions==0 && interpreter.cursor==41);
            else if(nested && ((profile>=3813 && profile<3836) || (profile>=3836 && compatible)))
                assert(executions==1 && interpreter.cursor==41 && interpreter.bReset==1);
            else assert(executions==1 && interpreter.cursor==9 && interpreter.bReset==!(profile>=3836 && nested));
            assert(obor_animation_cmd_grouped()==(profile>=3813 && (profile<3823 || compatible)));
            assert(obor_animation_cmd_returns()==(profile>=3821 && (profile<3823 || compatible)));
        }
    }
}
'''.replace('METHOD', function(source, 'Script_Execute')).replace('REGISTRATION', match.group())
           .replace('CMD_HELPERS', cmd_helpers)
           .replace('PROFILES', ','.join(str(row['revision']) for row in rows)))


if __name__ == '__main__':
    unittest.main()
