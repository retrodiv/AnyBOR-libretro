"""External engine choices and bounded .anybor routing, using synthetic media.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import os
import io
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zipfile

from content_key import selector
from content_selection_probe import compile_probe
from native_sanitizers import sanitizer_environment
from test_zip_content import build_probe, GLUE, THIRD
from make_fixture import write_pak, files as fixture_files

PROGRAM = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdarg>
#include <strings.h>
#include <filesystem>
#define RETRO_LOG_ERROR 1
#define RETRO_LOG_WARN 2
#define RETRO_LOG_INFO 0
static void log_cb(int,const char *format,...) {
 va_list args;va_start(args,format);vfprintf(stderr,format,args);va_end(args);
}
static void mkdir_p(const char *path) { std::filesystem::create_directories(path); }
@TABLE@
#include "anybor_transform_vm.h"
static unsigned transform_calls;
#define obor_content_transform_execute_reader(...) (++transform_calls, obor_content_transform_execute_reader(__VA_ARGS__))
#define obor_content_transform_execute_view(...) (++transform_calls, obor_content_transform_execute_view(__VA_ARGS__))
#include "anybor_zip.h"
#undef obor_content_transform_execute_reader
#undef obor_content_transform_execute_view
#include "anybor_content_override.h"
int main(int argc,char **argv) {
 if(argc==3&&!strcmp(argv[1],"--hash")) {
  obor_pak_stream *f=obor_pak_stream_open(argv[2]);if(!f)return 2;
  obor_pak_stream_seek(f,0,SEEK_END);int64_t size=obor_pak_stream_tell(f);unsigned char digest[16];
  bool ok=size>=0&&obor_imohash_read(obor_content_hash_read,f,(uint64_t)size,digest);
  obor_pak_stream_close(f);if(!ok)return 3;
  printf("imohash:pak:");for(unsigned i=0;i<16;++i)printf("%02x",digest[i]);puts("");return 0;
 }
 if(argc!=5)return 2;
 g_content_override_directives=!getenv("OBOR_PROBE_OVERRIDES_OFF");
 char out[4096]={0},engine[48]={0},evidence[4608]={0};
 obor_content_choice choice;
 obor_engine_identity identity={};
 bool ok=obor_storage_begin(argv[3],false,false);
 if(ok)ok=obor_content_loose(argv[2],out,sizeof(out),choice);
 bool from_zip=ok&&obor_content_suffix(out,".zip");
 if(from_zip) {
  char archive[4096];snprintf(archive,sizeof(archive),"%s",out);
  ok=obor_zip_prepare(archive,argv[3],out,sizeof(out),argv[4],&identity,&choice,true);
 }
 if(ok&&!from_zip) {
  char prepared[4096];ok=obor_packed_prepare(out,argv[3],argv[4],prepared,sizeof(prepared),choice.transform,&choice.function);
  if(ok)snprintf(out,sizeof(out),"%s",prepared);
 }
 if(ok)ok=obor_content_override(argv[4],choice,engine,evidence,sizeof(evidence));
 printf("ok=%d\npath=%s\nsource=%s\nengine=%s\nevidence=%s\n",ok,out,choice.source,engine,evidence);
 printf("transform_calls=%u\n",transform_calls);
 printf("transform=%s\nmask=%u\nlabel=%s\n",choice.transform,obor_content_buttons(choice.controls,(1u<<OBOR_BTN_ATTACK)|(1u<<OBOR_BTN_ATTACK3)),choice.controls.labels[OBOR_BTN_SPECIAL]);
 return 0;
}
'''


class ContentOverrideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-content-overrides-')
        cls.directory = Path(cls.work.name)
        cls.route = build_probe(cls.directory, program=PROGRAM)
        cls.selection = cls.directory / 'selection'
        compile_probe(GLUE / 'libretro.cpp', GLUE / 'anybor_engines.h', GLUE,
                      THIRD, cls.selection, sanitizers=True)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.directory)
        self.folder = Path(self.case.name)
        self.system = self.folder / 'system'
        self.system.mkdir()
        self.pak = self.folder / 'authored [Build 8023].pak'
        write_pak(self.pak, {'data/models.txt': b'load Block data/chars/block.txt\n',
                            'data/chars/block.txt': b'name Block\ntype player\n'})
        self.key = self.process([self.route, '--hash', self.pak]).stdout.strip()

    def tearDown(self):
        self.case.cleanup()

    @staticmethod
    def process(command, **extra):
        return subprocess.run(list(map(str, command)), capture_output=True, text=True,
                              timeout=45, env={**sanitizer_environment(), **extra})

    def ini(self, engine='6330', key=None):
        text = f'[{key or self.key}.overrides]\nengine = {engine}\n'
        (self.system / 'AnyBOR.ini').write_text(text)
        return text

    def route_content(self, path=None, *, zip=False, off=False):
        run = self.process([self.route, 'zip' if zip else 'loose', path or self.pak,
                        self.folder / 'save', self.system],
                        **({'OBOR_PROBE_OVERRIDES_OFF': '1'} if off else {}))
        self.assertEqual(run.returncode, 0, run.stderr)
        return dict(line.split('=', 1) for line in run.stdout.splitlines()), run.stderr

    def select(self, engine='', manual='Auto', path=None, off=False):
        return self.process([self.selection, '--external', path or self.pak,
                         self.system, manual, engine],
                         **({'OBOR_PROBE_OVERRIDES_OFF': '1'} if off else {}))

    def descriptor(self, path=None, engine='6330', payload=None):
        path = path or self.folder / 'Alias.anybor'
        text = f'[anybor]\npayload = {payload or self.pak.name}\n'
        if engine is not None:
            text += f'\n[overrides]\nengine = {engine}\n'
        path.write_text(text)
        return path

    def archive(self, members):
        path = self.folder / 'authored.zip'
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as stream:
            for name, value in members.items():
                stream.writestr(name, value)
        return path

    def test_selector_tool_matches_core_at_sampling_boundaries(self):
        for size in (1, 3, 127, 128, 16384, 131071, 131072, 131073, 262144):
            raw = bytes((i * 37 + 11) % 256 for i in range(size))
            path = self.folder / 'sample.pak'
            path.write_bytes(raw)
            expected = self.process([self.route, '--hash', path]).stdout.strip()
            self.assertEqual(selector(io.BytesIO(raw), size), expected)
        with self.assertRaises(ValueError):
            selector(io.BytesIO(b''), 0)
        with self.assertRaises(ValueError):
            selector(io.BytesIO(b'x'), 2)
        class Bounded(io.BytesIO):
            def read(self, length):
                self.total = getattr(self, 'total', 0) + length
                return super().read(length)
        stream = Bounded(bytes(262144))
        selector(stream, 262144)
        self.assertEqual(stream.total, 3 * 16384)

    def test_ini_matches_original_payload_and_all_engine_notations(self):
        for value, profile in [('6330', '6330'), ('v3.0 6330', '6330'),
                               ('6391-mod', '6391-mod'), ('v3.0 6391-mod', '6391-mod'),
                               ('v4.0 7142-alpha', '7142'), ('3742-dev', '3742')]:
            with self.subTest(value=value):
                self.ini(value)
                result, _ = self.route_content()
                self.assertEqual(result['engine'], value)
                run = self.select()
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn('selection_profile=' + profile + ' ', run.stdout)
                self.assertIn('AnyBOR.ini ' + self.key, run.stdout)

    def test_precedence_manual_then_ini_then_descriptor_then_detection(self):
        self.ini('6330')
        self.assertIn('selection_profile=3400 ', self.select('6391', manual='3400').stdout)
        self.assertIn('selection_profile=6330 ', self.select('6391').stdout)
        (self.system / 'AnyBOR.ini').unlink()
        self.assertIn('selection_profile=6391 ', self.select('6391').stdout)
        run = self.select()
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn('selection_profile=8023 ', run.stdout)

    def test_directives_off_fall_through_to_detection_and_manual_still_wins(self):
        self.ini('6330')
        self.assertIn('selection_profile=3400 ', self.select('6391', manual='3400', off=True).stdout)
        self.assertIn('selection_profile=6330 ', self.select('6391', off=False).stdout)
        off = self.select('6391', off=True)
        self.assertEqual(off.returncode, 0, off.stdout)
        self.assertIn('selection_profile=8023 ', off.stdout)
        self.assertNotIn('AnyBOR.ini ' + self.key, off.stdout)
        self.ini('9999')
        self.assertEqual(self.select(off=True).returncode, 0)
        (self.system / 'AnyBOR.ini').write_text('[' + self.key + '.overrides]\nengine = 6330\nengine = 3400\n')
        self.assertEqual(self.select(off=True).returncode, 3)

    def test_exact_override_missing_or_wrong_version_is_rejected(self):
        for value in ('9999', 'v4.0 6330', '6391-dev'):
            with self.subTest(value=value):
                self.ini(value)
                run = self.select()
                self.assertEqual(run.returncode, 3, run.stdout)
                self.assertIn('unavailable', run.stdout)
                self.assertIn('selection_profile= selection_engine=', run.stdout)

    def test_unmatched_size_or_digest_preserves_detection(self):
        raw = self.pak.read_bytes()+b'x'
        changed_size = selector(io.BytesIO(raw), len(raw))
        changed_digest = self.key[:-1]+('0' if self.key[-1]!='0' else '1')
        for key in (changed_size, changed_digest):
            self.ini(key=key)
            self.assertIn('selection_profile=8023 ', self.select().stdout)

    def test_digest_is_case_insensitive_and_configuration_is_reread(self):
        self.ini('6330', self.key[:-32] + self.key[-32:].upper())
        self.assertEqual(self.route_content()[0]['engine'], '6330')
        self.ini('6391')
        self.assertEqual(self.route_content()[0]['engine'], '6391')
        (self.system / 'AnyBOR.ini').unlink()
        self.assertEqual(self.route_content()[0]['engine'], '')

    def test_malformed_duplicate_and_unsupported_selectors_are_rejected(self):
        good = self.ini()
        for text in (good+good, good+'engine=6391\n', good.replace('engine', 'unknown'),
                     good.replace('imohash:pak:', 'sha256:'), good.replace('.overrides]', ']'),
                     good.replace('engine = 6330', 'engine = Auto'),
                     f'[{self.key}.overrides]\n', good.replace('imohash:pak:', 'imohash:pak:0'),
                     '[imohash:pak:18446744073709551616:'+'a'*32+'.overrides]\nengine=6330\n',
                     good.replace('imohash:pak:', 'imohash:'),
                     good.replace('imohash:pak:', 'imohash:rar:'),
                     good.replace('imohash:pak:', 'pak-imohash:'),
                     good.replace('imohash:pak:', 'zip-imohash:'),
                     good.replace('imohash:pak:', 'imohash:zip:')*2,
                     good+'\0', 'x'*(524288+1)):
            with self.subTest(text=text[:100]):
                (self.system / 'AnyBOR.ini').write_text(text)
                self.assertEqual(self.route_content()[0]['ok'], '0')

    def test_embedded_size_rejects_zero_noncanonical_and_overflow_encodings(self):
        invalid = ('00'+'11'*15, '8100'+'11'*14,
                   '80'*9+'02'+'11'*6, '80'*10+'11'*6)
        for kind in ('pak', 'zip'):
            for digest in invalid:
                self.ini(key=f'imohash:{kind}:{digest}')
                self.assertEqual(self.route_content()[0]['ok'], '0', digest)
            # UINT64_MAX is canonical, but no sample read is needed for this PAK.
            digest = 'ff'*9+'01'+'00'*6
            self.ini(key=f'imohash:{kind}:{digest}')
            result, log = self.route_content()
            self.assertEqual(result['ok'], '1', log)
            self.assertEqual(result['engine'], '')

    def test_transform_strings_cannot_introduce_an_override(self):
        text = '[transforms]\ninput = buffer unchanged() {\nparameters("['+self.key+'.overrides]");\nreturn slice(0,input_size);\n}\n'
        (self.system / 'AnyBOR.ini').write_text(text)
        result, log = self.route_content()
        self.assertEqual(result['ok'], '1', log)
        self.assertEqual(result['engine'], '')
        self.ini()
        with (self.system / 'AnyBOR.ini').open('a') as stream:
            stream.write(text)
        self.assertEqual(self.route_content()[0]['engine'], '6330')

    def test_direct_and_unique_sibling_descriptor_select_same_pak(self):
        descriptor = self.descriptor()
        for target in (descriptor, self.pak):
            result, log = self.route_content(target)
            self.assertEqual(result['ok'], '1', log)
            self.assertEqual(Path(result['path']), self.pak)
            self.assertEqual(Path(result['source']), self.pak)
            self.assertEqual(result['engine'], '6330')
        self.ini('6391')
        self.assertEqual(self.route_content(descriptor)[0]['engine'], '6391')
        self.descriptor(engine=None)
        (self.system / 'AnyBOR.ini').unlink()
        self.assertEqual(self.route_content()[0]['engine'], '')

    def test_unrelated_sibling_is_ignored_but_matching_siblings_are_ambiguous(self):
        self.descriptor(payload='missing.pak')
        self.assertEqual(self.route_content()[0]['engine'], '')
        self.descriptor()
        self.descriptor(self.folder / 'Second.anybor')
        self.assertEqual(self.route_content()[0]['ok'], '0')

    def test_descriptor_paths_formats_sizes_and_links_are_bounded(self):
        path = self.folder / 'Alias.anybor'
        for payload in ('../escape.pak', '/abs.pak', 'C:\\game.pak', './game.pak',
                        'nested/../game.pak', 'Alias.anybor', 'content.zip', 'data/models.txt', 'absent.pak'):
            self.descriptor(path, payload=payload)
            self.assertEqual(self.route_content(path)[0]['ok'], '0', payload)
        for text in ('[anybor]\n', '[anybor]\npayload=x.pak\nunknown=yes\n',
                     '[unknown]\npayload=x.pak\n', 'x'*65537, '[anybor]\n\0'):
            path.write_text(text)
            self.assertEqual(self.route_content(path)[0]['ok'], '0')
        link = self.folder / 'link.pak'
        link.symlink_to(self.pak)
        self.descriptor(path, payload=link.name)
        self.assertEqual(self.route_content(path)[0]['ok'], '0')
        nested = self.folder / 'nested'
        nested.symlink_to(self.folder, target_is_directory=True)
        self.descriptor(path, payload='nested/' + self.pak.name)
        self.assertEqual(self.route_content(path)[0]['ok'], '0')

    def test_descriptor_presentation_grammar_and_crt_last_wins(self):
        path = self.folder / 'Display.anybor'
        header = f'[anybor]\npayload={self.pak.name}\n[overrides]\n'
        for fields in ('15|192|60', '641|192|60', '256|481|60', '256|192|1',
                       '256|192|301', 'window_h|192|60', '256|window_fps|60',
                       '256|192|window_w', '256|192|window_fpsx', '256||60',
                       '256|192|60|', '256|192|999999999999'):
            with self.subTest(fields=fields):
                path.write_text(header + '?crt crtmode|' + fields + '\n')
                self.assertEqual(self.route_content(path)[0]['ok'], '0')
        path.write_text(header + '?crt crtmode|window_w|window_h|window_fps\n')
        self.assertEqual(self.route_content(path)[0]['ok'], '1')
        path.write_text(header + '?crt crtmode|256|192|60\n'
                                '?crt crtmode|window_w|window_h|window_fps\n'
                                '?crt=vertical windowraster|240|320\n'
                                '?crt roomspeed|2,4-7|72\n'
                                '?gameres ?global.hud drawhold|overlay|($global.size + 2) / 2\n'
                                '?gameres @window_w=320; ?gameres @present_shift_y=-7\n')
        self.assertEqual(self.route_content(path)[0]['ok'], '1')
        for directive in ('?crt=diagonal windowraster|240|320', '?crt=horizontal crtmode|240|320|60',
                          '?crt=vertical roomspeed|1-3|50', '?crt roomspeed|4-2|50',
                          '?crt roomspeed|1024|50', '?crt roomspeed|3|301',
                          '?crt windowraster|3841|2160', '?gameres drawhold|x|inf',
                          '?gameres ?global. drawhold|x|1', '?crt @present_shift_x=(2+3',
                          '?crt @present_shift_x=$global.x/',
                          '?crt @window_w=' + '(' * 17 + '320' + ')' * 17):
            with self.subTest(directive=directive):
                path.write_text(header + directive + '\n')
                self.assertEqual(self.route_content(path)[0]['ok'], '0')

    def test_zip_descriptor_selects_payload_among_multiple_games(self):
        path = self.archive({'bundle/Name.anybor': b'[anybor]\npayload=Paks/game.pak\n[overrides]\nengine=6330\n',
                             'bundle/Paks/game.pak': self.pak.read_bytes(),
                             'other.pak': self.pak.read_bytes(), 'helper.pak': b'unknown auxiliary'})
        result, log = self.route_content(path, zip=True)
        self.assertEqual(result['ok'], '1', log)
        self.assertTrue(result['path'].endswith('/bundle/Paks/game.pak'))
        self.assertEqual(result['engine'], '6330')
        self.ini('6391')
        self.assertEqual(self.route_content(path, zip=True)[0]['engine'], '6391')

    def test_stored_pak_keeps_descriptor_and_payload_overrides(self):
        path = self.folder / 'stored.zip'
        with zipfile.ZipFile(path, 'w') as stream:
            stream.writestr('folder/game.pak', self.pak.read_bytes(), zipfile.ZIP_STORED)
            stream.writestr('folder/game.anybor',
                            b'[anybor]\npayload=game.pak\n[overrides]\nengine=6330\n',
                            zipfile.ZIP_DEFLATED)
        result, log = self.route_content(path, zip=True)
        self.assertIn('reading stored PAK in place', log)
        self.assertEqual(result['ok'], '1', log)
        self.assertEqual(result['engine'], '6330')
        self.ini('6391')
        result, log = self.route_content(path, zip=True)
        self.assertIn('reading stored PAK in place', log)
        self.assertEqual(result['ok'], '1', log)
        self.assertEqual(result['engine'], '6391')

    def test_zip_rule_survives_repacking_and_reads_original_before_repair(self):
        self.ini()
        for name in ('first.pak', 'nested/renamed.pak'):
            path = self.archive({name: self.pak.read_bytes(), 'notes.txt': b'auxiliary'})
            result, log = self.route_content(path, zip=True)
            self.assertEqual(result['ok'], '1', log)
            self.assertEqual(result['engine'], '6330')
        write_pak(self.pak, fixture_files())
        raw = b'BROK' + self.pak.read_bytes()[4:]
        self.pak.write_bytes(raw)
        self.key = self.process([self.route, '--hash', self.pak]).stdout.strip()
        self.ini()
        path = self.archive({'game.pak': raw})
        result, log = self.route_content(path, zip=True)
        self.assertEqual(result['ok'], '1', log)
        self.assertEqual(result['engine'], '6330')
        self.assertNotEqual(result['path'], result['source'])

    def test_zip_invalid_missing_ambiguous_descriptors_and_invalid_pak_reject(self):
        cases = [
            {'x.anybor': b'[anybor]\npayload=missing.pak\n'},
            {'x.anybor': b'[anybor]\npayload=../game.pak\n'},
            {'x.anybor': b'[anybor]\npayload=broken.pak\n', 'broken.pak': b'junk'},
            {'x.anybor': b'x'*65537},
            {'x.anybor': b'[anybor]\npayload=game.pak\n',
             'y.anybor': b'[anybor]\npayload=game.pak\n'},
        ]
        for members in cases:
            path = self.archive(dict({'game.pak': self.pak.read_bytes()}, **members))
            self.assertEqual(self.route_content(path, zip=True)[0]['ok'], '0')

    @staticmethod
    def file_key(path, kind):
        with path.open('rb') as stream:
            return selector(stream, path.stat().st_size, kind)

    def test_cli_selectors_distinguish_pak_spk_and_zip(self):
        from content_key import __file__ as script
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        spk = self.folder / 'game.SPK'
        spk.write_bytes(self.pak.read_bytes())
        for path, kind in ((self.pak, 'pak'), (spk, 'pak'), (archive, 'zip')):
            run = self.process(['python3', script, path])
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.strip(), self.file_key(path, kind))
            self.assertRegex(run.stdout.strip(), rf'^imohash:{kind}:[0-9a-f]{{32}}$')
        unknown = self.folder / 'game.txt'
        unknown.write_bytes(b'x')
        self.assertNotEqual(self.process(['python3', script, unknown]).returncode, 0)

    def test_zip_ini_wins_over_pak_and_both_descriptor_profiles(self):
        archive = self.archive({'game.pak': self.pak.read_bytes(),
                                'inside.anybor': b'[anybor]\npayload=game.pak\n[overrides]\nengine=6391\n'})
        outer = self.descriptor(engine='3400', payload=archive.name)
        zip_rule = f'[{self.file_key(archive, "zip")}.overrides]\nengine=3740\n'
        pak_rule = self.ini('6330')
        for text in (pak_rule+zip_rule, zip_rule+pak_rule):
            (self.system / 'AnyBOR.ini').write_text(text)
            for target in (archive, outer):
                result, log = self.route_content(target)
                self.assertEqual(result['ok'], '1', log)
                self.assertEqual(result['engine'], '3740')
                self.assertIn('AnyBOR.ini imohash:zip:', result['evidence'])
        self.ini('6330')
        self.assertEqual(self.route_content(outer)[0]['engine'], '6330')
        (self.system / 'AnyBOR.ini').unlink()
        self.assertEqual(self.route_content(outer)[0]['engine'], '3400')
        self.descriptor(engine=None, payload=archive.name)
        self.assertEqual(self.route_content(outer)[0]['engine'], '6391')

    def test_full_decision_precedence_and_unavailable_winning_zip_profile(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        zip_rule = f'[{self.file_key(archive, "zip")}.overrides]\nengine=3740\n'
        pak_rule = self.ini('6330')
        def decide(manual='Auto', outer='3400', inner='6391'):
            return self.process([self.selection, '--external', self.pak,
                                 self.system, manual, outer, archive, inner])
        (self.system / 'AnyBOR.ini').write_text(pak_rule+zip_rule)
        self.assertIn('selection_profile=4432 ', decide(manual='4432').stdout)
        self.assertIn('selection_profile=3740 ', decide().stdout)
        self.ini('6330')
        self.assertIn('selection_profile=6330 ', decide().stdout)
        (self.system / 'AnyBOR.ini').unlink()
        self.assertIn('selection_profile=3400 ', decide().stdout)
        self.assertIn('selection_profile=6391 ', decide(outer='').stdout)
        self.assertIn('selection_profile=8023 ', decide(outer='', inner='').stdout)
        self.ini('9999', key=self.file_key(archive, 'zip'))
        invalid = decide()
        self.assertEqual(invalid.returncode, 3, invalid.stdout)
        self.assertIn("profile '9999' is unavailable", invalid.stdout)
        self.assertIn('selection_profile=4432 ', decide(manual='4432').stdout)

    def test_zip_rule_matches_only_archive_and_pak_rule_only_payload(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        for key in (self.file_key(archive, 'pak'), self.file_key(self.pak, 'zip')):
            self.ini(key=key)
            result, log = self.route_content(archive)
            self.assertEqual(result['ok'], '1', log)
            self.assertEqual(result['engine'], '')
        # Identical size/digest in different namespaces is valid, not a duplicate.
        text = self.ini(key=self.file_key(archive, 'pak'))
        text += self.ini('6391', key=self.file_key(archive, 'zip'))
        (self.system / 'AnyBOR.ini').write_text(text)
        self.assertEqual(self.route_content(archive)[0]['engine'], '6391')
        self.assertEqual(self.route_content()[0]['engine'], '')

    def test_zip_identity_changes_on_repack_but_pak_identity_survives(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        zip_key = self.file_key(archive, 'zip')
        self.ini(key=zip_key)
        self.assertEqual(self.route_content(archive)[0]['engine'], '6330')
        renamed = archive.with_name('renamed.ZIP')
        archive.rename(renamed)
        self.assertEqual(self.route_content(renamed)[0]['engine'], '6330')
        archive = self.archive({'game.pak': self.pak.read_bytes(), 'notes.txt': b'new'})
        self.assertNotEqual(zip_key, self.file_key(archive, 'zip'))
        self.assertEqual(self.route_content(archive)[0]['engine'], '')
        self.ini()
        self.assertEqual(self.route_content(archive)[0]['engine'], '6330')

    def test_unmatched_zip_size_or_digest_falls_back_to_pak_rule(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        raw = archive.read_bytes()+b'x'
        changed_size = selector(io.BytesIO(raw), len(raw), 'zip')
        key = self.file_key(archive, 'zip')
        changed_digest = key[:-1]+('0' if key[-1]!='0' else '1')
        pak_rule = self.ini()
        for key in (changed_size, changed_digest):
            text = self.ini('6391', key=key)
            (self.system / 'AnyBOR.ini').write_text(text+pak_rule)
            self.assertEqual(self.route_content(archive)[0]['engine'], '6330')

    def test_external_zip_descriptor_uses_same_game_and_preserves_validation(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        direct, _ = self.route_content(archive)
        outer = self.descriptor(engine='6330', payload=archive.name)
        routed, log = self.route_content(outer)
        self.assertEqual(routed['ok'], '1', log)
        self.assertEqual(routed['path'], direct['path'])
        self.assertEqual(routed['source'], direct['source'])
        self.assertEqual(routed['engine'], '6330')
        # An outer profile does not resolve multiple games or unsafe archive paths.
        for extra in ({'other.pak': self.pak.read_bytes()}, {'../escape.txt': b'bad'}):
            self.archive(dict({'game.pak': self.pak.read_bytes()}, **extra))
            self.assertEqual(self.route_content(outer)[0]['ok'], '0')

    def test_zip_rule_applies_to_unpacked_game_without_a_pak(self):
        archive = self.archive({'data/models.txt': b'load Block data/chars/block.txt\n',
                                'data/chars/block.txt': b'name Block\ntype player\n'})
        self.ini(key=self.file_key(archive, 'zip'))
        result, log = self.route_content(archive)
        self.assertEqual(result['ok'], '1', log)
        self.assertEqual(result['source'], '')
        self.assertEqual(result['engine'], '6330')

    def test_nested_zip_and_descriptor_targets_remain_rejected_inside_zip(self):
        for payload in ('nested.zip', 'nested.anybor'):
            archive = self.archive({'inside.anybor': f'[anybor]\npayload={payload}\n'.encode(),
                                    payload: b'placeholder', 'game.pak': self.pak.read_bytes()})
            self.assertEqual(self.route_content(archive)[0]['ok'], '0')

    def test_external_zip_descriptor_rejects_links_and_ambiguity(self):
        archive = self.archive({'game.pak': self.pak.read_bytes()})
        link = self.folder / 'linked.zip'
        link.symlink_to(archive)
        outer = self.descriptor(payload=link.name)
        self.assertEqual(self.route_content(outer)[0]['ok'], '0')
        self.descriptor(payload=archive.name)
        self.descriptor(self.folder / 'Second.anybor', payload=archive.name)
        self.assertEqual(self.route_content(archive)[0]['ok'], '0')

    def test_warm_cache_rejects_mutated_descriptor_and_recovers_original(self):
        members = {'x.anybor': b'[anybor]\npayload=game.pak\n[overrides]\nengine=6330\n',
                   'game.pak': self.pak.read_bytes()}
        path = self.archive(members)
        first, _ = self.route_content(path, zip=True)
        cached_descriptor = Path(first['source']).parent / 'x.anybor'
        changed = members['x.anybor'].replace(b'engine=6330', b'engine=7142')
        cached_descriptor.write_bytes(changed)
        second, log = self.route_content(path, zip=True)
        self.assertEqual(second['ok'], '0', log)
        self.assertEqual(cached_descriptor.read_bytes(), changed)
        with zipfile.ZipFile(path) as stream:
            original = stream.read('x.anybor')
        self.assertEqual(original, members['x.anybor'])
        cached_descriptor.write_bytes(original)
        restored, log = self.route_content(path, zip=True)
        self.assertIn('using imohash cache', log)
        self.assertEqual(restored['ok'], '1', log)
        self.assertEqual(restored['engine'], '6330')

    def test_descriptor_control_mapping_labels_and_named_transform(self):
        self.descriptor().write_text('[anybor]\npayload='+self.pak.name+'\n[overrides]\nengine=3143\ntransform=adjustment\n[controls]\nattack=attack4\nspecial=attack3\nattack3=special\nattack4=none\n[labels]\nspecial=Dodge\n')
        ini='[transforms]\nadjustment = buffer adjust() { write8(work,8,76); return slice(0,input_size); }\n'
        (self.system / 'AnyBOR.ini').write_text(ini)
        before=self.pak.read_bytes()
        result,diagnostic=self.route_content(self.folder/'Alias.anybor')
        self.assertEqual(result['ok'],'1',diagnostic);self.assertEqual(result['engine'],'3143')
        self.assertEqual(result['transform'],'adjustment');self.assertEqual(result['mask'],str((1<<7)|(1<<9)))
        self.assertEqual(result['label'],'Dodge')
        self.assertEqual(Path(result['path']).read_bytes()[8],76)
        self.assertEqual(self.pak.read_bytes(),before)
        (self.folder/'Alias.anybor').unlink()
        direct,_=self.route_content()
        self.assertEqual(direct['ok'],'1');self.assertEqual(direct['transform'],'')
        self.assertEqual(Path(direct['path']).read_bytes(),before)

    def test_directives_off_ignore_engine_controls_and_labels_but_keep_payload_and_transform(self):
        descriptor = self.folder / 'Alias.anybor'
        descriptor.write_text('[anybor]\npayload=' + self.pak.name + '\n[overrides]\nengine=3143\ntransform=adjustment\n'
                              '?crt crtmode|256|192|60\n[controls]\nattack=attack4\nspecial=attack3\nattack3=special\nattack4=none\n'
                              '[labels]\nspecial=Dodge\n')
        (self.system / 'AnyBOR.ini').write_text(
            '[transforms]\nadjustment = buffer adjust() { write8(work,8,76); return slice(0,input_size); }\n'
            '[' + self.key + '.overrides]\nengine=6330\n')
        before = self.pak.read_bytes()
        on, _ = self.route_content(descriptor)
        self.assertEqual((on['engine'], on['label']), ('6330', 'Dodge'))
        off, diagnostic = self.route_content(descriptor, off=True)
        self.assertEqual(off['ok'], '1', diagnostic)
        self.assertEqual((off['engine'], off['evidence'], off['label']), ('', '', ''))
        self.assertNotEqual(off['mask'], on['mask'])
        self.assertEqual(off['transform'], 'adjustment')
        self.assertEqual(Path(off['path']).read_bytes()[8], 76)
        self.assertEqual(off['source'], on['source'])
        self.assertIn('Content Override Directives is Off: ignoring the engine', diagnostic)
        self.assertIn('ignoring 1 AnyBOR.ini engine rule', diagnostic)
        self.assertEqual(self.pak.read_bytes(), before)
        plain, _ = self.route_content(self.pak, off=True)
        self.assertEqual(off['mask'], plain['mask'])

    def test_directives_off_ini_rule_and_sibling_descriptor_are_not_read(self):
        self.ini('6330')
        self.assertEqual(self.route_content(off=False)[0]['engine'], '6330')
        off, diagnostic = self.route_content(off=True)
        self.assertEqual((off['ok'], off['engine'], off['evidence']), ('1', '', ''))
        self.assertIn('ignoring 1 AnyBOR.ini engine rule', diagnostic)
        self.descriptor(engine='3143')
        (self.system / 'AnyBOR.ini').unlink()
        self.assertEqual(self.route_content(off=False)[0]['engine'], '3143')
        off, diagnostic = self.route_content(off=True)
        self.assertEqual((off['ok'], off['engine']), ('1', ''))
        self.assertIn('Content Override Directives is Off', diagnostic)

    def test_directives_off_zip_descriptor_selects_payload_and_ignores_engine(self):
        archive = self.archive({'Paks/game.pak': self.pak.read_bytes(), 'other.pak': self.pak.read_bytes(),
                                'Name.anybor': '[anybor]\npayload=Paks/game.pak\n[overrides]\nengine=6330\n'})
        on, _ = self.route_content(archive, zip=True)
        self.assertEqual(on['engine'], '6330')
        off, diagnostic = self.route_content(archive, zip=True, off=True)
        self.assertEqual((off['ok'], off['engine']), ('1', ''))
        self.assertTrue(off['path'].endswith('Paks/game.pak') or off['source'].endswith('Paks/game.pak'), off)
        self.assertIn('Content Override Directives is Off', diagnostic)

    def test_directives_off_keep_descriptor_validation(self):
        descriptor = self.descriptor()
        descriptor.write_text(descriptor.read_text() + '[controls]\nattack=bogus\n')
        self.assertEqual(self.route_content(descriptor, off=False)[0]['ok'], '0')
        self.assertEqual(self.route_content(descriptor, off=True)[0]['ok'], '0')

    def test_requested_transform_missing_or_invalid_is_rejected(self):
        descriptor=self.descriptor()
        descriptor.write_text(descriptor.read_text()+'transform=missing\n')
        result,_=self.route_content(descriptor);self.assertEqual(result['ok'],'0')
        (self.system/'AnyBOR.ini').write_text('[transforms]\nother=buffer pass(){return slice(0,input_size); }\n')
        result,_=self.route_content(descriptor);self.assertEqual(result['ok'],'0')

    def test_descriptor_inline_function_without_system_configuration(self):
        descriptor=self.descriptor(engine=None)
        descriptor.write_text(descriptor.read_text()+'[overrides]\ntransform = buffer local() {\n'
            'parameters("[overrides]\\nengine=7142");\n'
            '/* [controls] is function text, not a descriptor section. */\n'
            'write8(work,8,76); return slice(0,input_size);\n}\n[controls]\nattack=attack4\n')
        before=self.pak.read_bytes()
        result,_=self.route_content(descriptor)
        self.assertEqual(result['ok'],'1');self.assertEqual(result['engine'],'')
        self.assertEqual(Path(result['path']).read_bytes()[8],76)
        self.assertEqual(self.pak.read_bytes(),before)
        # A local function supersedes an INI input transform; engine rules stay independent.
        (self.system/'AnyBOR.ini').write_text('[transforms]\ninput=buffer other(){reject();}\n')
        again,_=self.route_content(descriptor);self.assertEqual(again['ok'],'1')
        self.assertEqual(Path(again['path']).read_bytes(),Path(result['path']).read_bytes())
        descriptor.write_text(descriptor.read_text().replace('work,8,76','work,8,108'))
        changed,_=self.route_content(descriptor);self.assertEqual(changed['ok'],'1')
        self.assertEqual(Path(changed['path']).read_bytes()[8],108)
        self.assertNotEqual(changed['path'],result['path'])

    def test_zip_inline_function_and_outer_transform_priority(self):
        inner='[anybor]\npayload=game.pak\n[overrides]\ntransform=buffer inner(){write8(work,8,76);return slice(0,input_size);}\n'
        archive=self.archive({'game.pak':self.pak.read_bytes(),'inside.anybor':inner.encode()})
        result,_=self.route_content(archive);self.assertEqual(result['ok'],'1')
        self.assertEqual(Path(result['path']).read_bytes()[8],76)
        outer=self.folder/'Outer.anybor'
        outer.write_text('[anybor]\npayload='+archive.name+'\n[overrides]\ntransform=buffer outer(){write8(work,8,108);return slice(0,input_size);}\n')
        result,_=self.route_content(outer);self.assertEqual(result['ok'],'1')
        self.assertEqual(Path(result['path']).read_bytes()[8],108)
        (self.system/'AnyBOR.ini').write_text('[transforms]\nexternal=buffer outer(){write8(work,8,108);return slice(0,input_size);}\n')
        outer.write_text('[anybor]\npayload='+archive.name+'\n[overrides]\ntransform=external\n')
        result,_=self.route_content(outer);self.assertEqual(result['ok'],'1')
        self.assertEqual(Path(result['path']).read_bytes()[8],108)

    def loose_function(self, value=66):
        name='data/chars/block.txt'
        model=b'name Block\ntype player\n# A\n'
        offset=model.index(b'A')
        return model, ('buffer file_adjustment(){parameters("'+name+'");'
            f'if(metadata_size!={len(name)})return slice(0,input_size);'
            'for(uint64_t i=0;i<metadata_size;i=i+1){'
            'if(read8(metadata,i)!=read8(parameters,i))return slice(0,input_size);}'
            f'if(input_size!={len(model)} || read8(input,{offset})!=65)reject();'
            f'write8(work,{offset},{value});return slice(0,input_size);}}')

    def test_packed_recipe_reuses_transformed_and_repaired_results(self):
        write_pak(self.pak, fixture_files())
        original = self.pak.read_bytes()
        rebased = bytearray(original)
        entry = struct.unpack_from('<I', rebased, len(rebased) - 4)[0]
        while entry < len(rebased) - 4:
            length, start = struct.unpack_from('<II', rebased, entry)
            struct.pack_into('<I', rebased, entry + 4, start + 513)
            entry += length
        cases = (
            (b'DEMO' + original,
             '[transforms]\ninput=buffer unwrap(){return slice(4,input_size-4);}\n', '1'),
            (b'BROK' + original[4:], None, '0'),
            (rebased, None, '0'),
        )
        for source, config, calls in cases:
            with self.subTest(prefix=source[:8]):
                settings = self.system / 'AnyBOR.ini'
                if config is None:
                    settings.unlink(missing_ok=True)
                else:
                    settings.write_text(config)
                self.pak.write_bytes(source)
                cold, log = self.route_content()
                self.assertEqual(cold['ok'], '1', log)
                self.assertEqual(cold['transform_calls'], calls)
                self.assertEqual(Path(cold['path']).read_bytes(), original)
                warm, log = self.route_content()
                self.assertEqual(warm['ok'], '1', log)
                self.assertEqual(warm['path'], cold['path'])
                self.assertEqual(warm['transform_calls'], '0')
                self.assertIn('Reusing prepared PACK.', log)

    def test_zip_loose_file_function_preserves_source_and_rebuilds_untrusted_prepared_tree(self):
        model,function=self.loose_function()
        archive=self.archive({'Root/data/models.txt':b'load Block data/chars/block.txt\n',
                              'Root/data/chars/block.txt':model})
        original=archive.read_bytes()
        descriptor=self.descriptor(engine='6330',payload=archive.name)
        descriptor.write_text(descriptor.read_text()+'transform='+function+'\n[controls]\nattack=attack4\n')
        result,log=self.route_content(descriptor)
        self.assertEqual(result['ok'],'1',log)
        self.assertEqual(result['engine'],'6330')
        prepared=Path(result['path']).parents[1]
        self.assertRegex(prepared.name,r'^files-[0-9a-f]{16}$')
        edited=prepared/'data/chars/block.txt'
        self.assertEqual(edited.read_bytes(),model.replace(b'# A',b'# B'))
        self.assertEqual(archive.read_bytes(),original)
        extraction=next((self.folder/'save/AnyBOR-cache/zipcache').glob('authored-????????'))
        self.assertEqual((extraction/'Root/data/chars/block.txt').read_bytes(),model)
        self.assertEqual(result['transform_calls'], '2')
        warm,log=self.route_content(descriptor)
        self.assertEqual(warm['ok'],'1',log)
        self.assertEqual(warm['path'],result['path'])
        self.assertEqual(warm['transform_calls'],'0')
        self.assertIn('Reusing prepared loose files.',log)
        marker=(prepared/'.complete').read_text().splitlines()
        self.assertEqual([row.split(' ',2)[2] for row in marker[1:]],
                         ['data/chars/block.txt','data/models.txt'])
        injected=prepared/'injected.txt'
        expected=model.replace(b'# A',b'# B')
        for fault in ('changed','missing','extra'):
            with self.subTest(fault=fault):
                if fault == 'changed':
                    edited.write_bytes(expected.replace(b'# B',b'# D'))
                elif fault == 'missing':
                    edited.unlink()
                else:
                    injected.write_text('not in the selected game')
                again,log=self.route_content(descriptor)
                self.assertEqual(again['ok'],'1',log)
                self.assertEqual(again['path'],result['path'])
                self.assertEqual(again['transform_calls'],'2')
                self.assertEqual(edited.read_bytes(),expected)
                self.assertFalse(injected.exists())
                self.assertEqual(archive.read_bytes(),original)
        descriptor.write_text(descriptor.read_text().replace(function,self.loose_function(67)[1]))
        changed,log=self.route_content(descriptor)
        self.assertEqual(changed['ok'],'1',log)
        self.assertNotEqual(changed['path'],result['path'])
        self.assertEqual(changed['transform_calls'],'2')
        self.assertEqual((Path(changed['path']).parent/'chars/block.txt').read_bytes(),model.replace(b'# A',b'# C'))

    def test_zip_loose_named_function_is_explicit_and_independent_of_default_input(self):
        model,function=self.loose_function()
        archive=self.archive({'data/models.txt':b'load Block data/chars/block.txt\n',
                              'data/chars/block.txt':model})
        descriptor=self.descriptor(payload=archive.name)
        (self.system/'AnyBOR.ini').write_text('[transforms]\ninput=buffer other(){reject();}\nadjust='+function+'\n')
        unmodified,log=self.route_content(descriptor)
        self.assertEqual(unmodified['ok'],'1',log)
        self.assertEqual((Path(unmodified['path']).parent/'chars/block.txt').read_bytes(),model)
        descriptor.write_text(descriptor.read_text()+'transform=adjust\n')
        result,log=self.route_content(descriptor)
        self.assertEqual(result['ok'],'1',log)
        self.assertEqual((Path(result['path']).parent/'chars/block.txt').read_bytes(),model.replace(b'# A',b'# B'))
        (self.system/'AnyBOR.ini').write_text('[transforms]\ninput=buffer other(){reject();}\n')
        missing,_=self.route_content(descriptor)
        self.assertEqual(missing['ok'],'0')

    def test_zip_loose_function_rejection_cleans_partial_and_keeps_original_zip(self):
        archive=self.archive({'data/models.txt':b'load Block data/chars/block.txt\n',
                              'data/chars/block.txt':b'name Block\ntype player\n'})
        original=archive.read_bytes()
        descriptor=self.descriptor(payload=archive.name)
        descriptor.write_text(descriptor.read_text()+'transform=buffer reject_file(){reject();}\n')
        result,log=self.route_content(descriptor)
        self.assertEqual(result['ok'],'0')
        self.assertIn('File preparation failed',log)
        self.assertFalse(list((self.folder/'save').rglob('.files-partial-*')))
        self.assertEqual(archive.read_bytes(),original)

    def test_inline_function_rejects_duplicate_invalid_and_oversized_programs(self):
        valid='transform=buffer local(){return slice(0,input_size);}\n'
        for body in (valid+valid,valid+'transform=external\n',
                     'transform=external\n'+valid,
                     'transform=buffer broken(){return slice(0,input_size);\n',
                     valid.rstrip()+' trailing\n',
                     'transform=buffer bad(){write8(work,0,1)}\n',
                     'transform=buffer large(){'+('write8(work,8,76);'*1100)+'return slice(0,input_size);}\n'):
            with self.subTest(body=body[:90]):
                descriptor=self.descriptor(engine=None)
                descriptor.write_text(descriptor.read_text()+'[overrides]\n'+body)
                result,_=self.route_content(descriptor);self.assertEqual(result['ok'],'0')

    def test_descriptor_function_requires_an_ordinary_pack(self):
        descriptor=self.descriptor(engine=None)
        descriptor.write_text(descriptor.read_text()+'[overrides]\ntransform=buffer repair(){write32(work,0,0x4b434150);return slice(0,input_size);}\n')
        before=self.pak.read_bytes()
        for header in (b'SPAK',b'xxxx'):
            self.pak.write_bytes(header+before[4:])
            result,log=self.route_content(descriptor)
            self.assertEqual(result['ok'],'0')
            self.assertIn('Descriptor function requires an ordinary PACK input',log)

    def test_outer_settings_win_and_unspecified_inner_controls_survive(self):
        archive=self.archive({'game.pak':self.pak.read_bytes(), 'inside.anybor':
            b'[anybor]\npayload=game.pak\n[controls]\nattack=attack4\n[labels]\nspecial=Inner label\n'})
        outer=self.folder/'Outer.anybor'
        outer.write_text('[anybor]\npayload='+archive.name+'\n[controls]\nattack=attack2\nattack3=special\n[labels]\nspecial=Outer label\n')
        result,_=self.route_content(outer)
        self.assertEqual(result['ok'],'1');self.assertEqual(result['mask'],str((1<<5)|(1<<9)))
        self.assertEqual(result['label'],'Outer label')

    def test_control_and_label_grammar_refuses_ambiguous_declarations(self):
        for extra in ('[controls]\nattack=bad\n', '[controls]\nattack=attack4\nattack=jump\n',
                      '[controls]\nnone=attack\n', '[labels]\nspecial=One\nspecial=Two\n',
                      '[labels]\nspecial=\n', '[overrides]\ntransform=bad name\n'):
            descriptor=self.descriptor(engine=None)
            descriptor.write_text(descriptor.read_text()+extra)
            result,_=self.route_content(descriptor)
            self.assertEqual(result['ok'],'0',extra)


@unittest.skipUnless(os.environ.get('OBOR_TEST_CORE'), 'set OBOR_TEST_CORE for linked-core loading controls')
class ContentOverrideRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from smoke import compile_host
        from test_zip_content import ROOT
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-override-runtime-')
        cls.root = Path(cls.work.name)
        cls.host = cls.root / 'host'
        cls.core = Path(os.environ['OBOR_TEST_CORE']).resolve()
        compile_host(ROOT, cls.host)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.root)
        self.folder = Path(self.case.name)
        self.system = self.folder / 'system'
        self.system.mkdir()
        self.pak = self.folder / 'authored [Build 8023].pak'
        write_pak(self.pak, fixture_files())
        with self.pak.open('rb') as stream:
            self.key = selector(stream, self.pak.stat().st_size)

    def tearDown(self):
        self.case.cleanup()

    def boot(self, content=None, **settings):
        env = {k: v for k, v in os.environ.items() if not k.startswith('OBOR_')}
        env.update(OBOR_SKIP_LOADING='1', OBOR_CHECK_FDS='1', **settings)
        run = subprocess.run([str(self.host), str(self.core), str(content or self.pak),
                              str(self.system), '12'], capture_output=True, text=True,
                             timeout=60, env=env)
        log = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, log)
        self.assertIn('resource initialization complete', log)
        self.assertIn('cwd_restored=1', log)
        self.assertIn('file_descriptors_restored=1', log)
        return log

    def test_linked_core_ini_descriptor_manual_and_save_namespace(self):
        descriptor = self.folder / 'Different alias.anybor'
        descriptor.write_text('[anybor]\npayload=' + self.pak.name + '\n[overrides]\nengine=6391\n')
        (self.system / 'AnyBOR.ini').write_text('[' + self.key + '.overrides]\nengine=v3.0 6330\n')
        self.assertIn('-> profile 6330 -> engine 6391', self.boot(descriptor))
        self.assertTrue((self.system / 'saves/AnyBOR' / self.pak.stem / '6330').is_dir())
        self.assertFalse((self.system / 'saves/AnyBOR' / descriptor.stem).exists())
        self.assertIn('(core option) -> profile 3400', self.boot(descriptor, OBOR_ENGINE='3400'))
        (self.system / 'AnyBOR.ini').unlink()
        self.assertIn('-> profile 6391 -> engine 6391', self.boot(descriptor))

    def test_linked_core_zip_descriptor_and_restart(self):
        archive = self.folder / 'package.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            stream.write(self.pak, 'Paks/game.pak')
            stream.write(self.pak, 'other.pak')
            stream.writestr('Name.anybor', '[anybor]\npayload=Paks/game.pak\n[overrides]\nengine=6330\n')
        log = self.boot(archive, OBOR_RESET_AT='3')
        self.assertGreaterEqual(log.count('descriptor Name.anybor -> profile 6330'), 2, log)
        self.assertTrue((self.system / 'saves/AnyBOR/package/6330').is_dir())

    def test_linked_core_zip_precedence_restart_and_save_namespace(self):
        archive = self.folder / 'package.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            stream.write(self.pak, 'game.pak')
            stream.writestr('inside.anybor', '[anybor]\npayload=game.pak\n[overrides]\nengine=6391\n')
        outer = self.folder / 'Alias.anybor'
        outer.write_text('[anybor]\npayload=package.zip\n[overrides]\nengine=3400\n')
        with archive.open('rb') as stream:
            zip_key = selector(stream, archive.stat().st_size, 'zip')
        ini = self.system / 'AnyBOR.ini'
        pak_rule = '['+self.key+'.overrides]\nengine=6330\n'
        ini.write_text(pak_rule+'['+zip_key+'.overrides]\nengine=3740\n')
        log = self.boot(outer, OBOR_RESET_AT='3')
        self.assertGreaterEqual(log.count('AnyBOR.ini '+zip_key+' -> profile 3740'), 2, log)
        self.assertTrue((self.system / 'saves/AnyBOR/package/3740').is_dir())
        self.assertFalse((self.system / 'saves/AnyBOR/Alias').exists())
        self.assertIn('(core option) -> profile 3400', self.boot(outer, OBOR_ENGINE='3400'))
        ini.write_text(pak_rule)
        self.assertIn('-> profile 6330 -> engine 6391', self.boot(outer))
        ini.unlink()
        self.assertIn('-> profile 3400 -> engine 3400', self.boot(outer))
        outer.write_text('[anybor]\npayload=package.zip\n')
        self.assertIn('descriptor inside.anybor -> profile 6391', self.boot(outer))

    def test_linked_core_directives_off_ignore_engine_rules_and_descriptors(self):
        descriptor = self.folder / 'Different alias.anybor'
        descriptor.write_text('[anybor]\npayload=' + self.pak.name + '\n[overrides]\nengine=6391\n')
        (self.system / 'AnyBOR.ini').write_text('[' + self.key + '.overrides]\nengine=v3.0 6330\n')
        self.assertIn('-> profile 6330 -> engine 6391', self.boot(descriptor, OBOR_CONTENT_OVERRIDES='On'))
        log = self.boot(descriptor, OBOR_CONTENT_OVERRIDES='Off')
        self.assertIn('-> profile 8023 -> engine 8028', log)
        self.assertNotIn('AnyBOR.ini imohash', log)
        self.assertIn('Content Override Directives is Off: ignoring 1 AnyBOR.ini engine rule', log)
        self.assertIn('Content Override Directives is Off: ignoring the engine', log)
        for state in ('On', 'Off'):
            self.assertIn('(core option) -> profile 3400', self.boot(descriptor, OBOR_ENGINE='3400',
                                                                  OBOR_CONTENT_OVERRIDES=state))
        archive = self.folder / 'package.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            stream.write(self.pak, 'Paks/game.pak')
            stream.write(self.pak, 'other.pak')
            stream.writestr('Name.anybor', '[anybor]\npayload=Paks/game.pak\n[overrides]\nengine=6330\n')
        log = self.boot(archive, OBOR_CONTENT_OVERRIDES='Off', OBOR_RESET_AT='3')
        self.assertNotIn('descriptor Name.anybor -> profile 6330', log)
        self.assertGreaterEqual(log.count('Content Override Directives is Off'), 2, log)

    def test_header_repair_keeps_ignoring_unrelated_invalid_transform(self):
        self.pak.write_bytes(b'BROK' + self.pak.read_bytes()[4:])
        (self.system / 'AnyBOR.ini').write_text('[transforms]\ninput=invalid\n')
        self.assertIn('-> profile 8023 -> engine 8028', self.boot())


if __name__ == '__main__':
    unittest.main()
