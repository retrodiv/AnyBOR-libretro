"""Check source-defined configuration records on native and Windows layouts.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import hashlib
import json
import os
from pathlib import Path
from platform import machine
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from contract_fixtures import contract_profiles, load_contract_fixture
from native_sanitizers import sanitizer_environment
from test_historical_common_think import native_output
from test_historical_player import function, rename_identifiers

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
FIXTURE = Path(__file__).parent / 'fixtures/profile-early-settings-records.json'


class EarlySettingsRecordTests(unittest.TestCase):
    def test_selected_pack_and_default_configuration_files(self):
        fixture = load_contract_fixture(FIXTURE.with_name('profile-early-settings-files.json'))
        rows = fixture['sources']
        engines = set(fixture['records'])
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        expected = {(row['engine'], int(row.get('revision', row['build'])))
                    for row in contract_profiles(fixture, profiles) if row['engine'] in engines}
        expected.update((row['engine'], row['revision']) for row in fixture['source_controls'])
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({(row['engine'], row['revision']) for row in rows}, expected)
        template = (FIXTURE.parent / 'early-settings-file-contract.c.in').read_text()
        names = ('clearsettings', 'savesettings', 'saveasdefault', 'loadsettings', 'loadfromdefault')

        for engine in sorted(engines):
            with self.subTest(engine=engine), tempfile.TemporaryDirectory(prefix='anybor-cfg-files-') as directory:
                source = (ROOT / 'src/engines' / engine / 'openbor.c').read_text(
                    encoding='utf-8', errors='surrogateescape')
                selected = [row for row in rows if row['engine'] == engine]
                candidate_names = {name: 'candidate_' + name for name in names}
                methods = ['static ' + rename_identifiers(function(source, name), candidate_names) for name in names]
                declarations = ['static void ' + name + '(void);' for name in candidate_names.values()]
                original_groups = {}
                for index, key in enumerate(sorted({row['contract'] for row in selected})):
                    targets = {name: f'original_{index}_{name}' for name in names}
                    replacements = targets | {'savedata': 'original_config', 'getPakName': 'original_pack_name'}
                    declarations.extend('static void ' + name + '(void);' for name in targets.values())
                    methods.extend('static ' + rename_identifiers(fixture['contracts'][key][name], replacements)
                                   for name in names)
                    original_groups[key] = ', '.join(targets.values()) + ', set_original, &original_config'
                cases = ['{%du, {%s}}' % (row['revision'], original_groups[row['contract']]) for row in selected]
                record = rename_identifiers(fixture['records'][engine], {'s_savedata': 'original_savedata'})
                record = '#pragma pack(push, 4)\n' + record + '\n#pragma pack(pop)'
                code = (template.replace('@ORIGINAL_RECORD@', record)
                        .replace('@DIRECTORY@', json.dumps(Path(directory).as_posix() + '/'))
                        .replace('@METHODS@', '\n'.join(declarations + methods))
                        .replace('@CANDIDATE_CALLS@', ', '.join(candidate_names.values()))
                        .replace('@ORIGINAL_PROFILES@', ',\n'.join(cases)))
                flags = ('-fgnu89-inline', '-Wno-unused-but-set-variable', '-Wno-unused-result')
                results = native_output(code, {'engine': engine}, extra_cflags=flags).splitlines()
                self.assertEqual(results, [f"PASS {row['revision']}" for row in selected])

    def test_profile_file_bytes_and_partial_reads(self):
        fixture = load_contract_fixture(FIXTURE)
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertEqual((min(revisions), max(revisions)), tuple(fixture['range']))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and fixture['range'][0] <= revision <= fixture['range'][1]:
                self.assertIn(revision, revisions)
        engine = Path(os.environ.get('OBOR_SETTINGS_RECORD_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        source = (engine / 'openbor.c').read_text()
        header = (engine / 'openbor.h').read_text()
        current = re.search(r'typedef struct\s*\{[^{}]*\}\s*s_savedata;', header)
        self.assertIsNotNone(current)
        helper = re.search(r'/\* Preserve the source-defined settings record[^\n]*\*/[\s\S]*?(?=void savesettings\()', source)
        self.assertIsNotNone(helper)
        for name, call in [('savesettings', 'obor_profile_write_settings'),
                           ('saveasdefault', 'obor_profile_write_settings'),
                           ('loadsettings', 'obor_profile_read_settings'),
                           ('loadfromdefault', 'obor_profile_read_settings')]:
            self.assertIn(call + '(handle)', function(source, name))
        checks = []
        for row in rows:
            self.assertEqual(row['engine'], fixture['engine'])
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['record_sha256'], r'^[0-9a-f]{64}$')
            self.assertIn(row['record'], fixture['records'])
            checks.append('check(%d,%d);' % (row['revision'], row['record'] == 'early'))
        oracles = []
        for name in ['early', 'later']:
            text = fixture['records'][name]
            self.assertRegex(text, r'\bs_savedata\s*;\s*$')
            text = text.replace('typedef struct', 'typedef struct ORACLE_LAYOUT', 1)
            oracles.append(re.sub(r'\bs_savedata\b', 'oracle_' + name, text))
        port = (ROOT / 'src/port/libretro/anybor_cfg.h').read_text()
        scalars = re.search(r'#define ANYBOR_CFG_EARLY_SCALARS\(X\)(?:[^\n]*\\\n)*[^\n]*', port)[0]
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define MAX_PLAYERS 4
#define SDL 0
#define PSP 0
#ifndef ORACLE_LAYOUT
#define ORACLE_LAYOUT
#endif
#pragma pack(push,4)
@CURRENT@
@ORACLES@
#pragma pack(pop)
uint32_t obor_profile_build;
static s_savedata savedata;
/* The record before the SDL video block, written and read as it is: the
 * translation of its key words is not part of this layout contract. */
#define ANYBOR_CFG_EARLY_END 237
@SCALARS@
#define anybor_cfg_write(stream,record,size,build,flags) ((void)fwrite((record),1,(size),(stream)))
static int read_record(void *record,size_t size,FILE *stream) {
 size_t received=fread(record,1,size,stream);(void)received;return 1;
}
#define anybor_cfg_read(stream,record,size,build,flags) read_record((record),(size),(stream))
@HELPER@
#define INITIALIZE(record,fullscreen_value) do { \
 memset(&(record),0,sizeof(record)); \
 (record).compatibleversion=0x11223344;(record).gamma=-3;(record).brightness=257; \
 (record).usesound=1;(record).soundrate=44100;(record).soundvol=100; \
 (record).usemusic=1;(record).musicvol=99;(record).effectvol=123; \
 (record).soundbits=16;(record).usejoy=1;(record).mode=1;(record).windowpos=2; \
 (record).showtitles=1;(record).videoNTSC=0;(record).logo=1;(record).uselog=1; \
 (record).debuginfo=1;(record).fullscreen=(fullscreen_value);(record).stretch=1; \
 for(int i=0;i<MAX_PLAYERS;i++) for(int j=0;j<12;j++) (record).keys[i][j]=100*i+j; \
 for(int i=0;i<7;i++) for(int j=0;j<2;j++) (record).screen[i][j]=(char)(i+j); \
} while(0)
static void compare_bytes(const void *expected,size_t length) {
 unsigned char actual[1024];assert(length<=sizeof(actual));
 FILE *stream=tmpfile();assert(stream);
 assert(obor_profile_write_settings(stream)==length && (size_t)ftell(stream)==length);
 rewind(stream);assert(fread(actual,1,sizeof(actual),stream)==length);
 assert(!memcmp(actual,expected,length));assert(fclose(stream)==0);
}
static void check(unsigned revision,int early) {
 obor_profile_build=revision;
 for(int mode=0;mode<2;mode++) {
  oracle_early old;oracle_later newer;
  INITIALIZE(old,mode);INITIALIZE(newer,mode);INITIALIZE(savedata,mode);
  const void *expected=early?(const void *)&old:(const void *)&newer;
  size_t length=ANYBOR_CFG_EARLY_END;
  compare_bytes(expected,length);
  // Full input, ignored trailing bytes and every prefix preserve original fread semantics.
  for(size_t prefix=0;prefix<=length;prefix++) {
   oracle_early old_result;oracle_later new_result;
   INITIALIZE(old_result,1-mode);INITIALIZE(new_result,1-mode);
   void *output=early?(void *)&old_result:(void *)&new_result;
   memcpy(output,expected,prefix);
   FILE *stream=tmpfile();assert(stream);
   assert(fwrite(expected,1,prefix,stream)==prefix);rewind(stream);
   INITIALIZE(savedata,1-mode);
   assert(obor_profile_read_settings(stream)==prefix && (size_t)ftell(stream)==prefix);
   assert(fclose(stream)==0);compare_bytes(output,length);
  }
  FILE *stream=tmpfile();assert(stream);
  assert(fwrite(expected,1,length,stream)==length && fputc(17,stream)!=EOF);rewind(stream);
  INITIALIZE(savedata,1-mode);assert(obor_profile_read_settings(stream)==length);
  assert(fgetc(stream)==17 && fclose(stream)==0);compare_bytes(expected,length);
 }
}
int main(void) {@CHECKS@ puts("early_settings_records=1");return 0;}
'''.replace('@CURRENT@', current[0]).replace('@ORACLES@', '\n'.join(oracles)).replace(
            '@HELPER@', helper[0]).replace('@CHECKS@', '\n'.join(checks)).replace('@SCALARS@', scalars)
        observations = []
        with tempfile.TemporaryDirectory(prefix='early-settings-records-') as name:
            work = Path(name)
            unit = work / 'probe.c'
            unit.write_text(program)
            layouts = [('native', [])]
            # The emulated Windows layout keeps the oracle records in GCC layout,
            # which clang (the macOS compiler) cannot request per structure.
            if sys.platform != 'darwin' and machine().lower() in ('x86_64', 'amd64', 'i386', 'i686'):
                layouts.append(('windows', ['-mms-bitfields',
                                            '-DORACLE_LAYOUT=__attribute__((gcc_struct))']))
            for label, layout_flags in layouts:
                binary = work / label
                command = shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                    '-std=gnu99', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-fno-omit-frame-pointer', *layout_flags, str(unit),
                    *([] if sys.platform == 'darwin' else ['-no-pie']), '-o', str(binary)]
                build = subprocess.run(command, capture_output=True, text=True, timeout=45)
                self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
                run = subprocess.run([str(binary)], capture_output=True, text=True,
                                     timeout=20, env=sanitizer_environment())
                observations.append({'layout': label, 'command': command,
                                     'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
                                     'returncode': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr})
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn('early_settings_records=1', run.stdout)
        if os.environ.get('OBOR_SETTINGS_OBSERVATIONS'):
            Path(os.environ['OBOR_SETTINGS_OBSERVATIONS']).write_text(json.dumps({
                'contexts': len(rows), 'observations': observations,
                'probe_sha256': hashlib.sha256(program.encode()).hexdigest(),
                'retirement': 'TemporaryDirectory removes source and both binaries',
            }, indent=2) + '\n')


if __name__ == '__main__':
    unittest.main()
