"""Recognize a unique ZIP game from references, retaining bounded extraction.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import struct
import subprocess
import sys
import tempfile
import shutil
import unittest
import zipfile
import zlib
from native_sanitizers import sanitizer_environment
from make_fixture import write_pak, files as diagnostic_files

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
GLUE = Path(os.environ.get('OBOR_GLUE_DIR', ROOT / 'src/glue'))
THIRD = Path(os.environ.get('OBOR_THIRD_PARTY', ROOT / 'src/third_party'))


def build_probe(directory, *, synthetic=True, program=None, archive_reader=None, defines=()):
    source = directory / 'zip-probe.cpp'
    table = ''
    if synthetic:
        rows = sorted((hashlib.sha256(value).hexdigest(), build)
                      for value, build in ((b'engine A', 4000), (b'engine B', 4100)))
        table = '''#define OBOR_ENGINE_EXECUTABLES_H
typedef struct {const char *sha256; int build; const char *variant; unsigned bytes;} obor_engine_executable;
static const obor_engine_executable obor_engine_executables[] = {''' + ','.join(
            '{"%s",%d,"",8}' % row for row in rows) + '};'
    source.write_text((program or r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdarg>
#include <strings.h>
#include <filesystem>
#define RETRO_LOG_ERROR 1
#define RETRO_LOG_INFO 0
static void log_cb(int,const char *format,...) {
    va_list args;va_start(args,format);vfprintf(stderr,format,args);va_end(args);
}
static void mkdir_p(const char *path) { std::filesystem::create_directories(path); }
@TABLE@
#include "anybor_zip.h"
static unsigned checkpoints;
static int checkpoint(void) { return ++checkpoints<(unsigned)atoi(getenv("OBOR_TEST_CANCEL_AFTER")); }
int main(int argc, char **argv) {
    if(getenv("OBOR_TEST_CANCEL_AFTER")) obor_prepare_progress=checkpoint;
    if(argc!=3 && argc!=4) return 2;
    char path[4096] = "";
    obor_engine_identity identity = {};
    if(!obor_storage_begin(argv[2],false,false)) return 3;
    obor_content_choice choice = {};
    bool direct = getenv("OBOR_TEST_DIRECT_STORE") != NULL;
    int ok=obor_zip_prepare(argv[1],argv[2],path,sizeof(path),argc==4?argv[3]:NULL,&identity,&choice,direct);
    if (ok && obor_pak_source_for(path)) {
        obor_pak_stream *file = obor_pak_stream_open(path);
        const auto *source = obor_pak_source_for(path);
        unsigned char footer[8];
        if (!file || obor_pak_stream_seek(file,-4,SEEK_END) ||
            obor_pak_stream_read(footer,1,sizeof(footer),file) != 4 ||
            obor_pak_stream_tell(file) != source->size || obor_pak_stream_getc(file) != EOF ||
            obor_pak_stream_seek(file,1,SEEK_END) ||
            obor_pak_stream_read(footer,1,sizeof(footer),file) != 0 ||
            obor_pak_stream_seek(file,-1,SEEK_SET) == 0) return 4;
        obor_pak_stream_close(file);
    }
    printf("%d %d %d %s\n",ok,identity.status,
        identity.status==OBOR_ENGINE_IDENTIFIED?identity.engine->build:0,path);
    if (ok && obor_zip_loose_current()) {
        const obor_zip_loose *loose = obor_zip_loose_current();
        printf("loose %u %s\n", loose->count, loose->path);
        for (uint32_t i = 0; i < loose->count; ++i) {
            char member[4200];
            snprintf(member, sizeof(member), "%s/%s", loose->path, loose->entries[i].name);
            obor_pak_stream *file = obor_pak_stream_open(member);
            if (!file) return 5;
            unsigned long crc = mz_crc32(MZ_CRC32_INIT, NULL, 0);
            unsigned char block[257];
            size_t got, total = 0;
            while ((got = obor_pak_stream_read(block, 1, sizeof(block), file)) != 0) {
                crc = mz_crc32(crc, block, got); total += got;
            }
            if ((int64_t)total != loose->entries[i].size || obor_pak_stream_getc(file) != EOF ||
                obor_pak_stream_tell(file) != loose->entries[i].size ||
                obor_pak_stream_seek(file, -1, SEEK_SET) == 0) return 6;
            obor_pak_stream_close(file);
            printf("%s %zu %08lx\n", loose->entries[i].name, total, crc);
        }
        char key[64];
        if (!obor_zip_loose_key(loose, "Data\\Chars/./BLOCK.TXT", key, sizeof(key), 1) ||
            strcmp(key, "data/chars/block.txt") || !obor_zip_loose_find(loose, key) ||
            obor_zip_loose_key(loose, "data/../models.txt", key, sizeof(key), 1) ||
            obor_zip_loose_key(loose, "/etc/passwd", key, sizeof(key), 1) ||
            obor_zip_loose_key(loose, "data/models.txt", key, sizeof(key), 0) ||
            !obor_zip_loose_key(loose, "data", key, sizeof(key), 1) ||
            !obor_zip_loose_is_directory(loose, "data") || obor_zip_loose_is_directory(loose, "dat") ||
            obor_zip_loose_is_directory(loose, "data/models.txt") ||
            obor_pak_stream_open("/missing/data/models.txt")) return 7;
        obor_zip_loose_release();
    }
}
''').replace('@TABLE@', table))
    flags = ['-g', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
    flags += list(defines)
    objects = []
    for name, path in (('miniz', THIRD / 'miniz.c'),
                       ('anybor_transform_vm', GLUE / 'anybor_transform_vm.c'),
                       ('anybor_transform_source', GLUE / 'anybor_transform_source.c')):
        obj = directory / (name + '.o')
        subprocess.run([*shlex.split(os.environ.get('HOST_CC', 'cc')), '-std=gnu99',
                        *flags, '-c', str(path), '-o', str(obj)], check=True, timeout=60)
        objects.append(str(obj))
    if archive_reader:
        include,library=archive_reader
        flags += ['-DOBOR_WITH_RAR5=1','-I',str(include)]
        objects.append(str(library))
    binary = directory / 'zip-probe'
    subprocess.run([*shlex.split(os.environ.get('HOST_CXX', 'c++')), '-std=c++17',
        '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', *flags,
        '-I', str(GLUE), '-I', str(THIRD), str(source), *objects, '-o', str(binary)],
        check=True, timeout=60)
    return binary


class ZipContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-zip-content-')
        cls.directory = Path(cls.work.name)
        cls.binary = build_probe(cls.directory)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.directory)
        self.folder = Path(self.case.name)

    def tearDown(self):
        self.case.cleanup()

    def game(self, prefix=''):
        return {prefix + 'data/models.txt': b'# authored\nload Block data/chars/block.txt\n',
                prefix + 'data/chars/block.txt': b'name Block\ntype player\n'}

    def pak(self):
        path = self.folder / 'authored.pak'
        write_pak(path, self.game())
        return path.read_bytes()

    def run_zip(self, members, *, system=None):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as stream:
            for name, data in (members.items() if isinstance(members, dict) else members):
                stream.writestr(name, data)
        command = [str(self.binary), str(archive), str(self.folder / 'save')]
        if system: command.append(str(system))
        run = subprocess.run(command, capture_output=True, text=True, check=True,
                             timeout=30, env=sanitizer_environment())
        fields = run.stdout.rstrip('\n').split(' ', 3)
        return tuple(map(int, fields[:3])), fields[3], run.stderr

    def test_stored_pak_in_place_with_deflated_companion(self):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            stream.writestr('folder/game.pak', self.pak(), zipfile.ZIP_STORED)
            stream.writestr('readme.txt', b'About the game ' * 100, zipfile.ZIP_DEFLATED)
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
        self.assertIn('reading stored PAK in place', run.stderr)
        self.assertEqual(run.stdout.rstrip().split(' ', 3)[3],
                         str(archive / 'folder/game.pak'))
        self.assertFalse(any((self.folder / 'save').rglob('*.pak')))

    def loose_members(self):
        track = bytes((i * 7 + 3) & 255 for i in range(3000))
        return [('Data/Models.TXT', b'# authored\nload Block DATA/chars/Block.txt\n'),
                ('DATA/Chars/block.txt', b'name Block\ntype player\n'),
                ('data/music/Track.bin', track),
                ('Docs/readme.txt', b'About the game\n')]

    def run_loose(self, members, *, direct=True, compression=zipfile.ZIP_STORED, patch=None):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=compression) as stream:
            for name, data in members:
                # A fixed date: tests compare the content digests of repeated builds.
                entry = zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
                entry.external_attr = 0o600 << 16
                stream.writestr(entry, data, compression)
        if patch: patch(archive)
        env = dict(sanitizer_environment())
        if direct: env['OBOR_TEST_DIRECT_STORE'] = '1'
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30, env=env)
        return archive, run

    def cached_files(self):
        return [path for path in (self.folder / 'save').rglob('*') if path.is_file()]

    def test_stored_loose_game_is_indexed_without_extraction(self):
        members = self.loose_members()
        archive, run = self.run_loose(members)
        lines = run.stdout.splitlines()
        status, path = lines[0].split(' ', 3)[0], lines[0].split(' ', 3)[3]
        self.assertEqual(status, '1', run.stderr)
        self.assertIn('reading 4 stored loose files in place', run.stderr)
        # The virtual root takes the extraction slot's name, so name-based
        # detection sees the same string on both routes.
        root = Path(path).parents[1]
        self.assertRegex(root.name, r'^content-[0-9a-f]{8}$')
        self.assertEqual(root.parent.name, 'zipcache')
        self.assertFalse(root.exists())
        self.assertEqual(self.cached_files(), [])
        self.assertEqual(lines[1], 'loose 4 ' + str(root))
        expected = sorted((name.lower(), len(data), '%08x' % (zlib.crc32(data) & 0xffffffff))
                          for name, data in members)
        self.assertEqual(sorted((a, int(b), c) for a, b, c in (line.split(' ') for line in lines[2:])),
                         expected)
        self.assertTrue(archive.is_file())

    def test_stored_loose_game_with_many_small_files_is_read_in_place(self):
        # More members than the shared quota for nested archives: a large game
        # is mostly small files, and reading it in place needs no such bound.
        members = self.loose_members() + [('data/sprites/frame-%d.gif' % i, b'GIF89a%d' % i)
                                          for i in range(9000)]
        _, run = self.run_loose(members)
        self.assertEqual(run.stdout.split(' ', 1)[0], '1', run.stderr)
        self.assertIn('reading %d stored loose files in place' % len(members), run.stderr)
        self.assertEqual(self.cached_files(), [])
        shutil.rmtree(self.folder / 'save', ignore_errors=True)
        _, cached = self.run_loose(members, direct=False)
        self.assertEqual(cached.stdout.split(' ', 1)[0], '1', cached.stderr)
        self.assertIn('extracted %d files' % len(members), cached.stderr)

    def test_empty_pak_beside_loose_game_is_not_a_candidate(self):
        # Packaging tools leave a zero-byte PAK beside the data folder; the
        # engine then loads the folder, so the loose game is the one game.
        members = self.loose_members() + [('Paks/Game.pak', b''), ('Tool.exe', b'plain bytes')]
        for label, direct, compression in (('in place', True, zipfile.ZIP_STORED),
                                           ('stored, extracted', False, zipfile.ZIP_STORED),
                                           ('deflated', False, zipfile.ZIP_DEFLATED)):
            with self.subTest(label=label):
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                _, run = self.run_loose(members, direct=direct, compression=compression)
                self.assertEqual(run.stdout.split(' ', 1)[0], '1', run.stderr)
                self.assertNotIn('unrecognizable', run.stderr)
                if direct:
                    self.assertIn('reading %d stored loose files in place' % len(members), run.stderr)
                else:
                    self.assertIn('ignoring empty Paks/Game.pak', run.stderr)

    def test_empty_pak_beside_a_real_pak_is_ignored_in_place(self):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            stream.writestr('Paks/Real.pak', self.pak(), zipfile.ZIP_STORED)
            stream.writestr('Paks/Empty.pak', b'', zipfile.ZIP_STORED)
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
        self.assertIn('reading stored PAK in place', run.stderr)
        self.assertTrue(run.stdout.split(' ', 3)[3].startswith(str(archive / 'Paks/Real.pak')))

    def test_zip_with_only_an_empty_pak_names_the_missing_game(self):
        status, _, stderr = self.run_zip([('Paks/Game.pak', b'')])
        self.assertEqual(status[0], 0)
        self.assertIn('holds no data/models.txt or PAK game', stderr)

    def non_utf8_members(self):
        # '#' stands for the byte 0xF3 of a name written in a legacy code page.
        return self.loose_members() + [('data/chars/pal02 - c#pia.gif', b'GIF89a')]

    @staticmethod
    def legacy_name(archive):
        data = archive.read_bytes().replace(b'c#pia', b'c\xf3pia')
        archive.write_bytes(data)

    def test_non_utf8_member_name_is_extracted_where_the_host_needs_utf8(self):
        directory = self.directory / 'utf8-host'
        directory.mkdir()
        binary = build_probe(directory, defines=['-DOBOR_ZIP_UTF8_HOST=1'])
        for compression in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            with self.subTest(compression=compression):
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                archive = self.folder / 'content.zip'
                with zipfile.ZipFile(archive, 'w', compression=compression) as stream:
                    for name, data in self.non_utf8_members():
                        stream.writestr(name, data, compression)
                self.legacy_name(archive)
                run = subprocess.run([str(binary), str(archive), str(self.folder / 'save')],
                                     capture_output=True, text=True, check=True, timeout=30,
                                     env=sanitizer_environment())
                self.assertEqual(run.stdout.split(' ', 1)[0], '1', run.stderr)
                # CP437 maps 0xF3 to U+2264.
                found = [path.name for path in (self.folder / 'save').rglob('*.gif')]
                self.assertEqual(found, ['pal02 - c\u2264pia.gif'])

    def test_non_utf8_member_name_is_read_in_place_with_the_same_name(self):
        directory = self.directory / 'utf8-host-direct'
        directory.mkdir()
        binary = build_probe(directory, defines=['-DOBOR_ZIP_UTF8_HOST=1'])
        members = self.non_utf8_members()
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as stream:
            for name, data in members:
                stream.writestr(name, data, zipfile.ZIP_STORED)
        self.legacy_name(archive)
        run = subprocess.run([str(binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
        self.assertIn('reading %d stored loose files in place' % len(members), run.stderr)
        self.assertIn('data/chars/pal02 - c\u2264pia.gif', run.stdout)

    def test_default_host_member_name_encoding(self):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as stream:
            for name, data in self.non_utf8_members():
                stream.writestr(name, data)
        self.legacy_name(archive)
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=sanitizer_environment())
        self.assertEqual(run.stdout.split(' ', 1)[0], '1', run.stderr)
        found = [path.name for path in (self.folder / 'save').rglob('*.gif')]
        expected = 'pal02 - c\u2264pia.gif' if sys.platform == 'darwin' or os.name == 'nt' else 'pal02 - c\udcf3pia.gif'
        self.assertEqual(found, [expected])

    def test_forced_extraction_of_loose_game_matches_in_place_route(self):
        members = self.loose_members()
        _, direct = self.run_loose(members)
        _, cached = self.run_loose(members, direct=False)
        self.assertNotIn('loose', cached.stdout)
        self.assertIn('extracted 4 files', cached.stderr)
        root = Path(direct.stdout.split(' ', 3)[3].splitlines()[0]).parents[1]
        extracted = Path(cached.stdout.split(' ', 3)[3].splitlines()[0]).parents[1]
        self.assertEqual(root, extracted)
        # Extraction spells each directory once; the lookup ignores case.
        found = {path.relative_to(extracted).as_posix().lower(): path.read_bytes()
                 for path in extracted.rglob('*') if path.is_file() and path.name != '.complete'}
        self.assertEqual(found, {name.lower(): data for name, data in members})

    def test_loose_game_with_other_requirements_keeps_extraction(self):
        for label, members, compression in (
                ('deflated', self.loose_members(), zipfile.ZIP_DEFLATED),
                ('nested root', [('mod/' + name, data) for name, data in self.loose_members()],
                 zipfile.ZIP_STORED),
                ('payload archive', self.loose_members() + [('extra.pak', b'PACK' + bytes(64))],
                 zipfile.ZIP_STORED),
                ('descriptor', self.loose_members() + [('game.anybor', b'payload=extra.pak\n')],
                 zipfile.ZIP_STORED),
                ('nested zip', self.loose_members() + [('bonus.zip', b'PK\x05\x06' + bytes(18))],
                 zipfile.ZIP_STORED)):
            with self.subTest(label=label):
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                _, run = self.run_loose(members, compression=compression)
                self.assertNotIn('in place', run.stderr)
                self.assertNotIn('loose', run.stdout)

    def test_engine_program_beside_stored_content_identifies_the_build_in_place(self):
        # Programs among the members are hashed as they are checked, so the
        # in-place route names the same build the extraction route does.
        cases = (('one program', [('OpenBOR.exe', b'engine A')], '1 1 4000'),
                 ('two builds', [('one.exe', b'engine A'), ('tools/two.exe', b'engine B')], '1 2 0'),
                 ('not an engine', [('tools/converter.exe', b'some tool')], '1 0 0'))
        for label, extra, expected in cases:
            with self.subTest(label=label, content='loose'):
                members = self.loose_members() + extra
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                _, direct = self.run_loose(members)
                self.assertIn('stored loose files in place', direct.stderr)
                self.assertEqual(' '.join(direct.stdout.split(' ', 3)[:3]), expected)
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                _, cached = self.run_loose(members, direct=False)
                self.assertEqual(' '.join(cached.stdout.split(' ', 3)[:3]), expected)
            with self.subTest(label=label, content='pak'):
                archive = self.folder / 'content.zip'
                with zipfile.ZipFile(archive, 'w') as stream:
                    stream.writestr('folder/game.pak', self.pak(), zipfile.ZIP_STORED)
                    for name, data in extra:
                        stream.writestr(name, data, zipfile.ZIP_STORED)
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                                     capture_output=True, text=True, check=True, timeout=30,
                                     env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
                self.assertIn('reading stored PAK in place', run.stderr)
                self.assertEqual(' '.join(run.stdout.split(' ', 3)[:3]), expected)
                shutil.rmtree(self.folder / 'save', ignore_errors=True)
                forced = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                                        capture_output=True, text=True, check=True, timeout=30,
                                        env=sanitizer_environment())
                self.assertEqual(' '.join(forced.stdout.split(' ', 3)[:3]), expected)

    def test_damaged_program_member_is_not_read_in_place(self):
        def damage(archive):
            data = bytearray(archive.read_bytes())
            data[data.index(b'engine A')] ^= 1
            archive.write_bytes(bytes(data))
        _, run = self.run_loose(self.loose_members() + [('OpenBOR.exe', b'engine A')], patch=damage)
        self.assertTrue(run.stdout.startswith('0 '), run.stdout)
        self.assertNotIn('in place', run.stderr)

    def test_loose_game_rejects_damaged_members(self):
        def damage(archive):
            data = bytearray(archive.read_bytes())
            at = data.index(b'About the game')
            data[at] ^= 1
            archive.write_bytes(data)
        _, run = self.run_loose(self.loose_members(), patch=damage)
        self.assertTrue(run.stdout.startswith('0 '), run.stdout)
        self.assertNotIn('in place', run.stderr)
        self.assertEqual(self.cached_files(), [])

    def test_loose_game_that_is_not_recognizable_is_not_read_in_place(self):
        _, run = self.run_loose([('data/models.txt', b'load Block data/chars/missing.txt\n'),
                                 ('data/chars/other.txt', b'name Other\n')])
        self.assertTrue(run.stdout.startswith('0 '), run.stdout)
        self.assertNotIn('in place', run.stderr)

    def test_deflated_pak_keeps_extraction(self):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as stream:
            stream.writestr('game.pak', self.pak())
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
        self.assertTrue(run.stdout.startswith('1 '), run.stderr)
        self.assertTrue(Path(run.stdout.rstrip().split(' ', 3)[3]).is_file())

    def test_standard_imohash_vectors_and_bounded_reads_in_c_and_cpp(self):
        source = Path(__file__).with_name('imohash_contract.c')
        for language, compiler, standard in (
                ('c', os.environ.get('HOST_CC', 'cc'), '-std=c99'),
                ('c++', os.environ.get('HOST_CXX', 'c++'), '-std=c++11')):
            with self.subTest(language=language):
                binary = self.folder / ('imohash-' + language)
                subprocess.run([*shlex.split(compiler), '-x', language, standard,
                    '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-I', str(GLUE), str(source), '-o', str(binary)], check=True, timeout=60)
                subprocess.run([str(binary)], check=True, timeout=30,
                               env=sanitizer_environment())

    def test_imohash_cache_reuse_and_sample_changes(self):
        # Stored ZIP keeps the sample changes directly observable in archive bytes.
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as stream:
            for name, data in self.game().items():
                stream.writestr(name, data)
            stream.writestr('padding.bin', bytes(range(256)) * 1024)
        command = [str(self.binary), str(archive), str(self.folder / 'save')]
        def run():
            return subprocess.run(command, capture_output=True, text=True, check=True,
                                  timeout=30, env=sanitizer_environment())
        first = run()
        self.assertTrue(first.stdout.startswith('1 '), first.stderr)
        chosen = Path(first.stdout.rstrip().split(' ', 3)[3])
        cache = chosen.parents[1]
        self.assertRegex(cache.name, r'^content-[0-9a-f]{8}$')
        self.assertRegex((cache / '.complete').read_text(),
                         r'^oborzip-imohash-v2 [0-9a-f]{32}\n$')
        sentinel = cache / 'reuse-sentinel'
        sentinel.write_text('keep')
        second = run()
        self.assertEqual(first.stdout, second.stdout)
        self.assertIn('using imohash cache', second.stderr)
        self.assertTrue(sentinel.is_file())
        # A rejected occupied slot must survive loading and select a stable alternative.
        marker = cache / '.complete'
        original_marker = marker.read_bytes()
        for bad_marker in (b'unreadable marker\n', b'oborzip-imohash-v2 ' + b'0' * 32 + b'\n'):
            marker.write_bytes(bad_marker)
            alternative = run()
            self.assertTrue(alternative.stdout.startswith('1 '), alternative.stderr)
            self.assertNotEqual(first.stdout, alternative.stdout)
            self.assertEqual(alternative.stdout, run().stdout)
            self.assertEqual(marker.read_bytes(), bad_marker)
            self.assertTrue(sentinel.is_file())
        marker.write_bytes(original_marker)
        self.assertEqual(first.stdout, run().stdout)
        # Same size, changed middle sample, unchanged central directory.
        with zipfile.ZipFile(archive) as stream:
            padding = bytearray(stream.read('padding.bin'))
        padding[len(padding) // 2] ^= 1
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as stream:
            for name, data in self.game().items():
                stream.writestr(name, data)
            stream.writestr('padding.bin', padding)
        changed = run()
        self.assertTrue(changed.stdout.startswith('1 '), changed.stderr)
        self.assertNotEqual(first.stdout, changed.stdout)
        self.assertNotIn('using imohash cache', changed.stderr)
        self.assertTrue(sentinel.is_file())

    def test_single_real_pak_and_data_tree_load(self):
        result, path, _ = self.run_zip({'Paks/game.pak': self.pak()})
        self.assertEqual(result, (1, 0, 0)); self.assertTrue(path.endswith('/Paks/game.pak'))
        result, path, _ = self.run_zip(self.game('bundle/'))
        self.assertEqual(result, (1, 0, 0)); self.assertTrue(path.endswith('/bundle/data/models.txt'))

    def test_multiplatform_engine_names_inside_one_game_package(self):
        members=self.game('bundle/')
        members.update({'bundle/linux/OpenBOR':b'engine A',
                        'bundle/android/engine.apk':b'engine A',
                        'bundle/wii/boot.dol':b'engine A',
                        'bundle/tools/utility.exe':b'unknown tool'})
        result,path,_=self.run_zip(members)
        self.assertEqual(result,(1,1,4000))
        self.assertTrue(path.endswith('/bundle/data/models.txt'))

    def test_core_zip_helper_needs_no_cpp_runtime_library(self):
        source = self.folder / 'runtime-imports.cpp'
        source.write_text(r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#define RETRO_LOG_ERROR 1
#define RETRO_LOG_INFO 0
static void log_cb(int,const char *,...) {}
static void mkdir_p(const char *) {}
#include "anybor_zip.h"
extern "C" int zip_game_probe(const char *path,const char *save,char *out,size_t cap) {
    return obor_zip_prepare(path,save,out,cap);
}
''')
        obj = self.folder / 'runtime-imports.o'
        subprocess.run([*shlex.split(os.environ.get('HOST_CXX', 'c++')), '-std=c++11',
            '-O1', '-fno-exceptions', '-fno-rtti', '-I', str(GLUE), '-I', str(THIRD),
            '-c', str(source), '-o', str(obj)], check=True, timeout=60)
        imports = subprocess.check_output([os.environ.get('NM', 'nm'), '-u', str(obj)],
                                          text=True, timeout=20)
        cpp = [line.strip() for line in imports.splitlines() if line.split() and
               line.split()[-1].startswith(('_Z', '__Z', '__cxa', '___cxa',
                                           '__gxx_personality', '___gxx_personality'))]
        self.assertEqual(cpp, [], '\n'.join(cpp))

    def test_wave_with_pak_extension_is_auxiliary_beside_real_game(self):
        pcm = b'\0' * 14
        wave = b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVEfmt ' + struct.pack(
            '<IHHIIHH', 16, 1, 1, 22050, 44100, 2, 16) + b'data' + struct.pack('<I', len(pcm)) + pcm
        self.assertEqual(len(wave), 58)
        members = self.game(); members['Paks/audio.pak'] = wave
        members['OpenBOR.exe'] = b'engine A'; members['Paks/utility.exe'] = b'not an engine'
        result, path, log = self.run_zip(members)
        self.assertEqual(result, (1, 1, 4000)); self.assertTrue(path.endswith('/data/models.txt'))
        self.assertIn('auxiliary RIFF/WAVE', log)

    def test_case_and_quoted_model_paths_are_recognized(self):
        members = {'bundle/DATA/MODELS.TXT': b'\xef\xbb\xbfload "Block" "data/Chars/block one.txt"\r\n',
                   'bundle/DATA/chars/Block One.txt': b'name Block\ntype player\n'}
        self.assertEqual(self.run_zip(members)[0], (1, 0, 0))

    def test_external_preparation_and_structural_header_repair_are_retained(self):
        system = self.folder / 'system'; system.mkdir()
        (system / 'AnyBOR.ini').write_text(
            '[transforms]\ninput=buffer unwrap(){return slice(4,input_size-4);}\n')
        self.assertEqual(self.run_zip({'Paks/game.pak': b'TEST' + self.pak()}, system=system)[0], (1, 0, 0))
        path = self.folder / 'diagnostic.pak'; write_pak(path, diagnostic_files())
        damaged = b'BAD!' + path.read_bytes()[4:]
        self.assertEqual(self.run_zip({'Paks/game.pak': damaged})[0], (1, 0, 0))

    def test_two_games_or_unrecognized_candidates_are_rejected(self):
        cases = [dict(self.game(), **{'Paks/game.pak': self.pak()}),
                 dict(self.game(), **{'Paks/unknown.pak': b'unknown'}),
                 {'Paks/unknown.pak': b'unknown'}, {'data/models.txt': b'# no models\n'},
                 {'data/models.txt': b'load Block data/missing.txt\n'}]
        for members in cases:
            with self.subTest(names=list(members)):
                self.assertEqual(self.run_zip(members)[0][0], 0)

    def test_distinct_engine_builds_fall_back_without_rejecting_one_game(self):
        members = self.game(); members['one.exe'] = b'engine A'; members['tools/two.exe'] = b'engine B'
        self.assertEqual(self.run_zip(members)[0], (1, 2, 0))

    def test_unsafe_paths_links_collisions_and_incomplete_wave_are_rejected(self):
        link = zipfile.ZipInfo('link'); link.create_system = 3; link.external_attr = 0o120777 << 16
        cases = [[('../escape', b'bad'), *self.game().items()],
                 [(link, b'data/models.txt'), *self.game().items()],
                 [*self.game().items(), ('DATA/models.txt', b'load X data/no.txt')],
                 [('data', b'file'), *self.game().items()],
                 [*self.game().items(), ('Paks/audio.pak', b'RIFF\0\0\0\0WAVE')]]
        for members in cases:
            with self.subTest(names=[row[0] for row in members]):
                self.assertEqual(self.run_zip(members)[0][0], 0)

    def test_extraction_ratio_and_entry_limits_are_retained(self):
        self.assertEqual(self.run_zip(dict(self.game(), **{'padding.bin': b'\0' * (2 << 20)}))[0][0], 0)
        # A game of many small files is not refused for its entry count; only
        # an archive beyond the archive limit is.
        members = self.game()
        members.update(('entry-%d' % i, b'') for i in range(8193))
        self.assertEqual(self.run_zip(members)[0][0], 1)
        members = self.game()
        members.update(('entry-%d' % i, b'') for i in range(131073))
        status, _, log = self.run_zip(members)
        self.assertEqual(status[0], 0)
        self.assertIn('The ZIP has %d entries; the limit is 131072.' % len(members), log)

    def test_refusals_state_their_reason(self):
        link = zipfile.ZipInfo('link'); link.create_system = 3; link.external_attr = 0o120777 << 16
        cases = [([('../escape', b'bad'), *self.game().items()], "'../escape' has an unsafe or unsupported path"),
                 ([(link, b'data/models.txt'), *self.game().items()], "'link' is a link"),
                 ([*self.game().items(), ('DATA/models.txt', b'load X data/no.txt')],
                  'two entries named'),
                 ([('data', b'file'), *self.game().items()], "'data' is both a file and a folder"),
                 ([('docs/readme.txt', b'nothing here')], 'holds no data/models.txt or PAK game'),
                 ([*self.game().items(), ('Paks/unknown.pak', b'unknown')],
                  'an OpenBOR game and 1 unrecognizable'),
                 ([*self.game().items(), ('Paks/game.pak', self.pak())],
                  'holds 2 OpenBOR games')]
        for members, reason in cases:
            with self.subTest(reason=reason):
                status, _, log = self.run_zip(members)
                self.assertEqual(status[0], 0)
                self.assertIn(reason, log)

    def test_inconclusive_model_reference_observation_is_bounded(self):
        members = self.game()
        members['data/models.txt'] = b'know Missing data/no.txt\n' * 32 + members['data/models.txt']
        self.assertEqual(self.run_zip(members)[0][0], 0)


class LooseZipInPlaceChecks(unittest.TestCase):
    """Validation done before extraction applies equally to the in-place route."""
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-loose-direct-')
        cls.directory = Path(cls.work.name)
        cls.binary = build_probe(cls.directory)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.directory)
        self.folder = Path(self.case.name)

    def tearDown(self):
        self.case.cleanup()

    def game(self):
        return [('data/models.txt', b'load Block data/chars/block.txt\n'),
                ('data/chars/block.txt', b'name Block\ntype player\n'),
                ('docs/readme.txt', b'About the game\n')]

    def run_stored(self, members, patch=None):
        archive = self.folder / 'content.zip'
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as stream:
            for name, data in members:
                stream.writestr(name, data, zipfile.ZIP_STORED)
        if patch: patch(archive)
        run = subprocess.run([str(self.binary), str(archive), str(self.folder / 'save')],
                             capture_output=True, text=True, check=True, timeout=30,
                             env=dict(sanitizer_environment(), OBOR_TEST_DIRECT_STORE='1'))
        return run

    def test_paths_collisions_and_limits_are_rejected_before_any_index(self):
        cases = [[('../escape', b'bad'), *self.game()],
                 [*self.game(), ('DATA/models.txt', b'load X data/no.txt')],
                 [('data', b'file'), *self.game()],
                 [*self.game(), *(('entry-%d' % i, b'') for i in range(131073))]]
        for members in cases:
            with self.subTest(names=len(members)):
                run = self.run_stored(members)
                self.assertTrue(run.stdout.startswith('0 '), run.stdout)
                self.assertNotIn('in place', run.stderr)

    def test_member_range_outside_the_file_data_is_not_indexed(self):
        def lengthen_extra_field(archive):
            data = bytearray(archive.read_bytes())
            local = data.rfind(b'PK\x03\x04', 0, data.index(b'docs/readme.txt'))
            data[local + 28:local + 30] = (0xffff).to_bytes(2, 'little')
            archive.write_bytes(data)
        run = self.run_stored(self.game(), lengthen_extra_field)
        self.assertTrue(run.stdout.startswith('0 '), run.stdout)
        self.assertNotIn('in place', run.stderr)

    def test_central_directory_size_disagreeing_with_the_local_header_is_not_indexed(self):
        def shorten_central_size(archive):
            data = bytearray(archive.read_bytes())
            central = data.index(b'PK\x01\x02', data.index(b'docs/readme.txt'))
            for offset in (20, 24):
                data[central + offset:central + offset + 4] = (3).to_bytes(4, 'little')
            archive.write_bytes(data)
        run = self.run_stored(self.game(), shorten_central_size)
        self.assertTrue(run.stdout.startswith('0 '), run.stdout)
        self.assertNotIn('in place', run.stderr)


@unittest.skipUnless(os.environ.get('OBOR_TEST_CORE'), 'requires OBOR_TEST_CORE, a built core')
class LooseZipRuntimeTests(unittest.TestCase):
    """The same loose game, read in place and extracted, behaves identically."""
    ENGINES = (3400, 6391, 8028)

    @classmethod
    def setUpClass(cls):
        from smoke import compile_host
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-loose-runtime-')
        cls.root = Path(cls.work.name)
        cls.host = cls.root / 'host'
        cls.core = Path(os.environ['OBOR_TEST_CORE']).resolve()
        compile_host(ROOT, cls.host)
        members = diagnostic_files()
        cls.stored = cls.root / 'stored.zip'
        cls.deflated = cls.root / 'deflated.zip'
        for path, method in ((cls.stored, zipfile.ZIP_STORED), (cls.deflated, zipfile.ZIP_DEFLATED)):
            with zipfile.ZipFile(path, 'w', method) as stream:
                for name, data in members.items():
                    # Mixed case: the engines look members up ignoring case.
                    spelled = name.replace('data/chars/block.png', 'Data/Chars/BLOCK.PNG')
                    stream.writestr(spelled.replace('data/models.txt', 'DATA/Models.txt'), data)
        pak = cls.root / 'authored.pak'
        write_pak(pak, members)
        cls.pak_zip = cls.root / 'pak.zip'
        with zipfile.ZipFile(cls.pak_zip, 'w') as stream:
            stream.writestr('authored.pak', pak.read_bytes(), zipfile.ZIP_STORED)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def run_host(self, archive, mode, engine=None, frames=260, lifecycle=True):
        folder = Path(tempfile.mkdtemp(dir=self.root))
        env = dict(os.environ, OBOR_REPLAY_TRACE='0,%d' % (frames - 1), OBOR_CHECK_FDS='1',
                   OBOR_CHECK_THREADS='1', OBOR_CLEAR_GAME_CACHE='Off', OBOR_CLEAR_ALL_CACHES='Off',
                   OBOR_INPUT='20-30:start:pulse,60-70:attack:pulse,100-110:start:pulse',
                   OBOR_ZIP_CONTENT_LOADING_MODE=mode)
        if engine: env['OBOR_ENGINE'] = str(engine)
        if lifecycle:
            env.update(OBOR_SAVE_AT='90', OBOR_SAVE_STATE=str(folder / 'state.bin'),
                       OBOR_LOAD_AT='170', OBOR_LOAD_STATE=str(folder / 'state.bin'),
                       OBOR_RESET_AT='220')
        run = subprocess.run([str(self.host), str(self.core), str(archive), str(folder / 'system'),
                              str(frames)], capture_output=True, text=True, timeout=240, env=env)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        replay = [line for line in run.stdout.splitlines() if line.startswith('replay_frame')]
        self.assertEqual(len(replay), frames)
        cache = [path for path in (folder / 'system/saves/AnyBOR-cache').rglob('*') if path.is_file()]
        return run, replay, cache

    def test_loose_game_matches_extraction_in_each_engine_family(self):
        for engine in self.ENGINES:
            with self.subTest(engine=engine):
                direct, direct_replay, direct_cache = self.run_host(self.stored, 'Read Stored ZIP Content In Place', engine)
                cached, cached_replay, cached_cache = self.run_host(self.stored, 'Always Extract to Cache', engine)
                self.assertEqual(direct.stderr.count('stored loose files in place'), 2, direct.stderr)
                self.assertEqual(direct_cache, [])
                self.assertIn('extracted', cached.stderr)
                self.assertTrue(cached_cache)
                self.assertEqual(direct_replay, cached_replay)
                for run in (direct, cached):
                    self.assertIn('load state at frame 170: ok', run.stdout)
                    self.assertIn('file_descriptors_restored=1', run.stdout)
                    self.assertIn('arena_released=1', run.stdout)

    def test_deflated_loose_game_keeps_extraction_in_both_modes(self):
        for mode in ('Read Stored ZIP Content In Place', 'Always Extract to Cache'):
            with self.subTest(mode=mode):
                run, replay, cache = self.run_host(self.deflated, mode, lifecycle=False, frames=60)
                self.assertNotIn('in place', run.stderr)
                self.assertIn('extracted', run.stderr)
                self.assertTrue(cache)

    def test_stored_pak_keeps_its_direct_route_until_extraction_is_forced(self):
        run, replay, cache = self.run_host(self.pak_zip, 'Read Stored ZIP Content In Place', lifecycle=False, frames=60)
        self.assertIn('reading stored PAK in place', run.stderr)
        self.assertEqual(cache, [])
        forced, forced_replay, forced_cache = self.run_host(self.pak_zip, 'Always Extract to Cache', lifecycle=False, frames=60)
        self.assertNotIn('in place', forced.stderr)
        self.assertTrue(forced_cache)
        self.assertEqual(replay, forced_replay)


class LooseCasePathTests(unittest.TestCase):
    def test_nested_asset_lookup_preserves_directory_prefix_by_profile(self):
        from test_historical_player import function
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        with tempfile.TemporaryDirectory(prefix='anybor-loose-case-') as temporary:
            work = Path(temporary)
            case = work / 'content'
            case.mkdir()
            (case / 'Leaf.GIF').write_bytes(b'leaf')
            nested = case / 'Assets/Actors/Player'
            nested.mkdir(parents=True)
            (nested / 'Frame.GIF').write_bytes(b'authored')
            parts = [letter * 190 for letter in 'ABCDEFGHIJKL']
            # Create the fixture one component at a time on hosts with a
            # shorter maximum path than the query passed to the engine.
            directory = os.open(case, os.O_RDONLY | os.O_DIRECTORY)
            try:
                for part in parts:
                    os.mkdir(part, dir_fd=directory)
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY, dir_fd=directory)
                    os.close(directory)
                    directory = child
                file = os.open('Frame.GIF', os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                               0o600, dir_fd=directory)
                with os.fdopen(file, 'wb') as fixture:
                    fixture.write(b'authored')
            finally:
                os.close(directory)
            long_query = '/'.join(parts + ['Frame.GIF']).lower()
            for entry in pin['engines']:
                engine = entry['build']
                unit = ROOT / 'src/engines' / engine / 'source/gamelib/packfile.c'
                packfile = unit.read_text(encoding='latin1')
                body = function(packfile, 'casesearch')
                if 'packfile_path_capacity()' in body:
                    capacity = function(packfile, 'packfile_path_capacity')
                    if 'PACKFILE_PATH_STORAGE' in capacity:
                        storage = next(line for line in packfile.splitlines()
                                       if line.startswith('#define PACKFILE_PATH_STORAGE '))
                        capacity = storage + '\n' + capacity
                    body = capacity + '\n' + body
                source, binary = work / (engine + '.c'), work / engine
                source.write_text(r'''
#include <assert.h>
#include <stdint.h>
#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#define PACKFILE_PATH_MAX 512
#define stricmp strcasecmp
uint32_t obor_profile_build;
static void obor_profile_casesearch_assert(void) { abort(); }
static unsigned port_assertions;
static void obor_port_assert(int value, const char *expression, const char *function,
                             const char *file, int line) {
    (void)expression; (void)function; (void)file; (void)line;
    if (!value) ++port_assertions;
}
static unsigned open_directories;
static DIR *counted_opendir(const char *path) {
    DIR *dir = opendir(path);
    if(dir) ++open_directories;
    return dir;
}
static int counted_closedir(DIR *dir) {
    assert(open_directories > 0);
    --open_directories;
    return closedir(dir);
}
#define opendir counted_opendir
#define closedir counted_closedir
@FUNCTION@
#undef opendir
#undef closedir
int main(int argc, char **argv) {
    assert(argc == 3);
    obor_profile_build = (uint32_t)strtoul(argv[1], NULL, 10);
    char query[] = "assets/actors/player/frame.gif";
    char *path = casesearch(".", "leaf.gif");
    assert(path && !strcmp(path, "./Leaf.GIF"));
    path = casesearch(".", query);
    assert(path && !strcmp(path, "./Assets/Actors/Player/Frame.GIF"));
    assert(!strcmp(query, "assets/actors/player/frame.gif"));
    FILE *file = fopen(path, "rb");
    char bytes[8];
    assert(file && fread(bytes, 1, sizeof(bytes), file) == sizeof(bytes));
    assert(!memcmp(bytes, "authored", sizeof(bytes)) && !fclose(file));
    assert(casesearch(".", "assets/actors/missing/frame.gif") == NULL);
    assert(casesearch(".", argv[2]) == NULL);
    char oversized[1024], nested_oversized[1034];
    memset(oversized, 'Q', sizeof(oversized) - 1);
    oversized[sizeof(oversized) - 1] = 0;
    int length = snprintf(nested_oversized, sizeof(nested_oversized), "%s/leaf.gif", oversized);
    assert(length > 0 && (size_t)length < sizeof(nested_oversized));
    assert(casesearch(".", oversized) == NULL);
    assert(casesearch(".", nested_oversized) == NULL);
    assert(casesearch(NULL, "leaf.gif") == NULL);
    assert(casesearch(".", NULL) == NULL);
#if OBOR_ENGINE_BUILD == 3842
    assert(open_directories == 0);
    assert(casesearch(".", "/leaf.gif") == NULL);
    assert(port_assertions == (obor_profile_build >= 3761u && obor_profile_build < 3814u));
    assert(open_directories == 0);
    assert(casesearch(".", "assets//actors/player/frame.gif") == NULL);
    assert(open_directories == 0);
#endif
    puts(argv[1]);
    return 0;
}
'''.replace('@FUNCTION@', body))
                command = shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                    '-std=gnu99', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-DOBOR_ENGINE_BUILD=' + engine,
                    '-Wno-unused-function', '-Wno-error=deprecated-declarations',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    str(source), '-o', str(binary)]
                subprocess.run(command, check=True, timeout=45)
                profiles = [row['build'] for row in pin['profiles']
                            if row['engine'] == engine]
                self.assertTrue(profiles)
                for profile in profiles:
                    with self.subTest(profile=profile, engine=engine):
                        result = subprocess.check_output(
                            [str(binary), profile, long_query], cwd=case, text=True,
                            timeout=10, env=sanitizer_environment())
                        self.assertEqual(result.strip(), profile)


if __name__ == '__main__':
    unittest.main()
