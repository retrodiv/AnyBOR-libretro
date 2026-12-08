"""Check native early blend tables, color results and table ownership.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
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

from contract_fixtures import contract_profiles, load_contract_fixture
from native_sanitizers import sanitizer_environment
from test_historical_behavior import native
from test_historical_player import function, rename_identifiers

ROOT=Path(os.environ.get('OBOR_TEST_SOURCE',Path(__file__).resolve().parents[1]))
FIXTURES=Path(__file__).parent/'fixtures'


class EarlyPixelBlendTests(unittest.TestCase):
    def test_optional_blend_factories_handle_allocation_refusal(self):
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        engines = sorted({row['engine'] for row in pin['profiles']})
        modes = ('multiply', 'screen', 'overlay', 'hardlight', 'dodge', 'half')
        dependencies = tuple('_' + mode + suffix for suffix in ('', '16') for mode in modes[:-1])
        code = []
        cases = []
        for engine in engines:
            path = ROOT / 'src/engines' / engine / 'source/gamelib/pixelformat.c'
            source = path.read_text(encoding='utf-8', errors='surrogateescape')
            code.extend('#undef ' + name for name in dependencies)
            code.extend(re.search(r'^#define\s+' + name + r'\([^\r\n]*', source, re.M)[0]
                        for name in dependencies)
            providers = {f'blend_{mode}': f'candidate_{engine}_blend_{mode}' for mode in modes}
            code.extend(rename_identifiers(function(source, name), providers) for name in providers)
            for mode in modes:
                for bits, size in ((16, 5120), (32, 65536)):
                    name = f'create_{mode}{bits}_tbl'
                    definition = function(source, name)
                    self.assertRegex(definition, r'if\s*\(\s*!tbl\s*\)\s*return\s+NULL\s*;')
                    label = f'candidate_{engine}_{name}'
                    code.append(rename_identifiers(definition, {name: label, 'malloc': 'table_allocate', **providers}))
                    revisions = (int(engine),)
                    if (engine, name) == ('3400', 'create_dodge16_tbl'):
                        self.assertIn('obor_profile_build < 3467', definition)
                        revisions = (3465, 3467)
                    for revision in revisions:
                        cases.append('{%s,%du,%du,%s}' % (json.dumps(f'{revision} {name}'), revision, size, label))
        template = (FIXTURES / 'optional-blend-allocation-contract.c.in').read_text()
        native(template.replace('@FUNCTIONS@', '\n'.join(code)).replace('@CASES@', ',\n'.join(cases)))

    def test_independent_rgb_channels_match_own_source(self):
        fixture = load_contract_fixture(FIXTURES / 'profile-rgb-channel-blend32.json')
        pin = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        excluded = {*fixture['unavailable_profiles'], *fixture['unbound_profiles']}
        expected = {row['build']: (row['engine'], int(row.get('revision', row['build'])))
                    for row in contract_profiles(fixture, pin) if row['build'] not in excluded}
        rows = fixture['sources']
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({row['profile']: (row['engine'], row['revision']) for row in rows}, expected)
        name = 'blend_rgbchannel32'
        dependencies = ('_color', '_channel')
        code = []

        def append_body(body, macros, label):
            code.extend('#undef ' + key for key in dependencies)
            code.extend(macros[key] for key in dependencies)
            code.append(rename_identifiers(body, {name: label}))

        for engine in sorted({row['engine'] for row in rows}):
            source = (ROOT / 'src/engines' / engine / 'source/gamelib/pixelformat.c').read_text(
                encoding='utf-8', errors='surrogateescape')
            macros = {key: re.search(r'^#define\s+' + key + r'\([^\r\n]*', source, re.M)[0]
                      for key in dependencies}
            append_body(function(source, name), macros, 'candidate_' + engine)
        originals = {}
        for index, key in enumerate(sorted({row['contract'] for row in rows})):
            contract = fixture['contracts'][key]
            label = 'original_%d' % index
            append_body(contract['function'], contract['macros'], label)
            originals[key] = label
        entries = ['{%s,%du,%s,candidate_%s}' % (json.dumps(row['profile']), row['revision'],
                                                originals[row['contract']], row['engine']) for row in rows]
        template = (FIXTURES / 'rgb-channel-blend32-contract.c.in').read_text()
        native(template.replace('@FUNCTIONS@', '\n'.join(code)).replace('@PROFILES@', ',\n'.join(entries))
               .replace('@COUNT@', str(len(entries) * 256 * 8)))

    def test_3741_packed_blend_order_matches_own_source(self):
        fixture = load_contract_fixture(FIXTURES / 'profile-3741-packed-blend.json')
        pin = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        expected = {int(row.get('revision', row['build'])) for row in contract_profiles(fixture, pin)
                    if row['engine'] == '3741'}
        rows = fixture['sources']
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({row['revision'] for row in rows}, expected)
        self.assertTrue(set(fixture['boundary_controls']) <= expected)
        engine = ROOT / 'src/engines/3741/source/gamelib'
        source = (engine / 'pixelformat.c').read_text(encoding='utf-8', errors='surrogateescape')
        types = (engine / 'types.h').read_text(encoding='utf-8', errors='surrogateescape')
        slot = int(re.search(r'^#define\s+BLEND_HALF\s+(\d+)', types, re.M)[1])
        self.assertEqual(fixture['slot'], slot)
        dependencies = ('_color', '_channel', 'rs', 'gs', 'bs', 'rd', 'gd', 'bd', 'ri', 'gi', 'bi')
        macros = {key: re.search(r'^#define\s+' + re.escape(key) + r'(?:\(|\s+)[^\r\n]*', source, re.M)[0]
                  for key in dependencies}
        undefinitions = '\n'.join('#undef ' + key for key in dependencies)
        methods = ('blend_channel32', 'blend_half32')
        factories = ('blend_half', 'create_half32_tbl')
        code = [function(source, 'obor_pack_base32'), '\n'.join(macros[key] for key in dependencies)]
        code.extend(rename_identifiers(function(source, name), dict(zip(methods, ('candidate_channel', 'candidate_half'))))
                    for name in methods)
        for prefix, functions in (('candidate', {name: function(source, name) for name in factories}),
                                  ('original', fixture['table_functions'])):
            names = dict(zip(factories, (prefix + '_average', prefix + '_table')))
            code.extend(rename_identifiers(functions[name], names) for name in factories)
        originals = {}
        for index, key in enumerate(sorted({row['contract'] for row in rows})):
            original = fixture['contracts'][key]
            names = ('original_channel_%d' % index, 'original_half_%d' % index)
            originals[key] = names
            code.extend((undefinitions, '\n'.join(original['macros'][key] for key in dependencies)))
            code.extend(rename_identifiers(original['functions'][method], dict(zip(methods, names)))
                        for method in methods)
        entries = ['{%du,%s,%s}' % (row['revision'], *originals[row['contract']]) for row in rows]
        template = (FIXTURES / 'packed-blend-contract.c.in').read_text()
        native(template.replace('@SLOT@', str(slot)).replace('@FUNCTIONS@', '\n'.join(code))
               .replace('@PROFILES@', ',\n'.join(entries))
               .replace('@COUNT@', str(len(entries) * 256 * 8)))

    def test_corrected_palette_matches_each_own_source(self):
        fixture = load_contract_fixture(FIXTURES / 'profile-palette-correction.json')
        pin = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        expected = {row['build']: row['engine'] for row in contract_profiles(fixture, pin)
                    if row['build'] not in fixture['unresolved_profiles']}
        rows = fixture['sources']
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({row['profile']: row['engine'] for row in rows}, expected)
        self.assertTrue(set(fixture['boundary_controls']) <= {row['revision'] for row in rows})
        dependencies = ('gammacorrect', 'brightnesscorrect', 'gbcorrect')
        undefinitions = '\n'.join('#undef ' + name for name in dependencies)

        def correction_code(body, macros, name):
            return '\n'.join((undefinitions, *(macros[key] for key in dependencies),
                              rename_identifiers(body, {'palette_set_corrected': name})))

        code = []
        for engine in sorted(set(expected.values())):
            path = ROOT / 'src/engines' / engine / 'source/gamelib'
            source = (path / 'palette.c').read_text(encoding='utf-8', errors='surrogateescape')
            header = (path / 'palette.h').read_text(encoding='utf-8', errors='surrogateescape')
            macros = {}
            for name in dependencies:
                declarations = re.findall(r'^#define\s+' + name + r'\([^\r\n]*', header + '\n' + source, re.M)
                self.assertEqual(len({re.sub(r'\s+', '', item) for item in declarations}), 1, (engine, name))
                macros[name] = declarations[0]
            code.append(correction_code(function(source, 'palette_set_corrected'), macros,
                                        'candidate_' + engine))
        originals = {}
        for index, key in enumerate(sorted({row['contract'] for row in rows})):
            contract = fixture['contracts'][key]
            name = 'original_%d' % index
            originals[key] = name
            code.append(correction_code(contract['function'], contract['macros'], name))
        entries = ['{%s,candidate_%s}' % (originals[row['contract']], row['engine']) for row in rows]
        template = (FIXTURES / 'palette-correction-contract.c.in').read_text()
        native(template.replace('@FUNCTIONS@', '\n'.join(code))
               .replace('@PROFILES@', ',\n'.join(entries))
               .replace('@COUNT@', str(len(entries) * 242)))

    def test_tables_pixels_and_lifecycle_per_profile(self):
        fixture=load_contract_fixture(FIXTURES/'profile-early-pixel-blends.json')
        rows=fixture['sources']; revisions={r['revision'] for r in rows}
        self.assertEqual(len(rows),len(revisions))
        self.assertTrue(set(fixture['boundary_controls'])<=revisions)
        for profile in contract_profiles(fixture,json.loads((ROOT/'src/pin.json').read_text())['profiles']):
            revision=int(profile.get('revision',profile['build']))
            if profile['engine']==fixture['engine'] and fixture['range'][0]<=revision<=fixture['range'][1]:
                self.assertIn(revision,revisions)
        reference=FIXTURES/'blend-luts.bin'; raw=reference.read_bytes()
        self.assertEqual(len(raw),fixture['reference_bytes'])
        self.assertEqual(hashlib.sha256(raw).hexdigest(),fixture['reference_sha256'])
        engine=Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE',ROOT/'src/engines'/fixture['engine']))
        core=(engine/'openbor.c').read_text()
        pixels=(engine/'source/gamelib/pixelformat.c').read_text()
        # Keep the exact color/table portion together. The unrelated unrolled
        # copy switches are checked in the complete unit's syntax pass below;
        # instrumenting them can exhaust a small compiler guard on Clang.
        self.assertEqual(pixels.count('#define _revcpy '),1)
        colors=pixels[:pixels.index('#define _revcpy ')]
        registry=re.search(r'(?s)blend_table_function blending_table_functions16.*?blending_table_functions32.*?};',core)
        self.assertIsNotNone(registry)
        start=re.search(r'if\(obor_profile_build >= 3454 && pixelformat == PIXEL_x8\)\s*create_blend_tables_x8\(blendtables\);',function(core,'startup'))
        stop=re.search(r'if\(startup_done\) obor_free_blend_tables_x8\(\);',function(core,'shutdown'))
        self.assertIsNotNone(start); self.assertIsNotNone(stop)
        cases=[]
        for case in fixture['cases']:
            expected='{'+','.join('{'+','.join(str(v)+'u' for v in era)+'}' for era in case['expected'])+'}'
            cases.append('{%d,%d,%du,%du,%s}'%(case['bits'],case['mode'],case['source'],case['destination'],expected))
        program=(FIXTURES/'early_pixel_blends.c').read_text()
        values=dict(REGISTRIES=registry[0],HELPERS='\n'.join(function(core,n) for n in
            ['create_blend_tables_x8','obor_free_blend_tables_x8']),START_TABLES=start[0],STOP_TABLES=stop[0],
            CASES=',\n'.join(cases),OLD_DODGE=','.join(map(str,bytes.fromhex(fixture['legacy_dodge16']))),
            REFERENCE=json.dumps(str(reference)),CHECKS='\n'.join('check(%d,%d);'%(r['revision'],r['era'])for r in rows))
        for key,value in values.items(): program=program.replace('@'+key+'@',value)
        compiler=shlex.split(os.environ.get('HOST_CC','cc'))
        version=subprocess.check_output(compiler+['--version'],text=True,timeout=10)
        syntax_warnings=['-Wno-error=unused-command-line-argument'] if 'clang' in version.lower() else []
        includes=[engine/'source/gamelib',engine/'source',engine,ROOT/'src/glue',ROOT/'src/port/libretro']
        # Optimization is unnecessary for these bounded arithmetic controls.
        flags=['-std=gnu11','-O0','-g','-UNDEBUG','-DLIBRETRO=1','-DOBOR_ENGINE_BUILD=3400',
            '-fsigned-char','-fcommon','-ffunction-sections','-fdata-sections',
            '-fsanitize=address,undefined,pointer-overflow','-fno-sanitize-recover=all',
            '-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
            '-Wno-error=deprecated-declarations','-Wno-unused-variable','-Wno-implicit-fallthrough']
        flags+=['-I'+str(p)for p in includes]
        links=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-no-pie','-Wl,--gc-sections']
        with tempfile.TemporaryDirectory(prefix='early-pixel-blends-')as temporary:
            directory=Path(temporary); unit=directory/'pixel.o'; source=directory/'probe.c'; binary=directory/'probe'
            source.write_text(program)
            color_source=directory/'colors.c'; color_source.write_text(colors)
            for command in [compiler+flags+syntax_warnings+['-fsyntax-only',str(engine/'source/gamelib/pixelformat.c')],
                            compiler+flags+['-Dmalloc=obor_malloc','-c',str(color_source),'-o',str(unit)],
                            compiler+flags+[str(source),str(unit),*links,'-o',str(binary)]]:
                built=subprocess.run(command,capture_output=True,text=True,timeout=90)
                self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=30,env=sanitizer_environment())
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn('early_pixel_blends=1',run.stdout)
            if os.environ.get('OBOR_PIXEL_BLEND_OBSERVATIONS'):
                Path(os.environ['OBOR_PIXEL_BLEND_OBSERVATIONS']).write_text(json.dumps(dict(
                    compiler=compiler,contexts=len(rows),cases=len(cases),stdout=run.stdout,
                    source_sha256=hashlib.sha256(program.encode()).hexdigest(),
                    color_source_sha256=hashlib.sha256(colors.encode()).hexdigest(),
                    compilation_scope='Full-unit syntax plus exact native color/table prefix under sanitizers; unrelated copy routines are not executed.',
                    scope=fixture['scope']),indent=2)+'\n')


if __name__=='__main__':unittest.main()
