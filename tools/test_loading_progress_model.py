"""The preparation progress follows the byte work it measures from start to end.

The loading screen reports how much of the preparation work is done. The work is
the extraction (or the byte comparison that vouches for an earlier extraction)
of an archive and the copy that repairs a damaged PACK. Their stages must take
the share of the bar that this work occupies: a range reserved for work that
does not happen makes the bar crawl to a fraction of its width and then jump.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import os
import random
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from make_fixture import write_pak, files as fixture_files
from native_sanitizers import sanitizer_environment
from test_zip_content import build_probe, GLUE, ROOT

PAYLOAD = 3 << 20

PROGRAM = r'''
#define OBOR_TRANSFORM_EAGER_BYTES (1u << 20)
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
#include "anybor_zip.h"
static int checkpoint(void) {
    /* One record per repaint opportunity: the value the bar would show, and
     * the byte work of the stage that is running. */
    printf("P %u %llu %llu\n", obor_prepare_value(),
           (unsigned long long)obor_prepare_done, (unsigned long long)obor_prepare_total);
    return 1;
}
static unsigned long long characters_read(void) {
    FILE *io = fopen("/proc/self/io", "r");
    char line[128];
    unsigned long long value = 0;
    while (io && fgets(line, sizeof(line), io))
        if (sscanf(line, "rchar: %llu", &value) == 1) break;
    if (io) fclose(io);
    return value;
}
int main(int argc, char **argv) {
    if(argc!=4 && argc!=5) return 2;
    unsigned long long before = characters_read();
    const obor_prepare_range total = {0, 1000};
    char out[4096] = "";
    obor_prepare_reset();
    obor_prepare_progress = checkpoint;
    if(!obor_storage_begin(argv[3],false,false)) return 3;
    int ok;
    if(!strcmp(argv[1],"zip")) {
        obor_prepare_plan_archive(total);
        ok = obor_zip_prepare(argv[2],argv[3],out,sizeof(out));
    } else {
        obor_prepare_plan_packed(total,0);
        ok = obor_packed_prepare(argv[2],argv[3],argc==5?argv[4]:NULL,out,sizeof(out));
    }
    printf("R %d %u %llu %s\n", ok, obor_prepare_value(), characters_read() - before, out);
    return 0;
}
'''


class ProgressModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix='anybor-progress-model-')
        cls.directory = Path(cls.work.name)
        cls.probe = build_probe(cls.directory, synthetic=False, program=PROGRAM)

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.directory)
        self.folder = Path(self.case.name)
        members = fixture_files()
        members['data/blob.bin'] = random.Random(7).randbytes(PAYLOAD)
        self.pak = self.folder / 'authored.pak'
        write_pak(self.pak, members)
        self.size = self.pak.stat().st_size

    def tearDown(self):
        self.case.cleanup()

    def run_probe(self, mode, source, save=None, system=None):
        command = [str(self.probe), mode, str(source), str(save or self.folder / 'save')]
        if system:
            command.append(str(system))
        run = subprocess.run(command,
                             capture_output=True, text=True, timeout=60, check=True,
                             env=sanitizer_environment())
        records = [tuple(map(int, line.split()[1:])) for line in run.stdout.splitlines()
                   if line.startswith('P ')]
        fields = next(line.split(' ', 4)[1:] for line in run.stdout.splitlines()
                      if line.startswith('R '))
        result = tuple(map(int, fields[:3]))
        self.assertEqual(result[0], 1, run.stderr)
        self.read = result[2]
        self.prepared = fields[3] if len(fields) > 3 else ''
        return records, result[1]

    def bulk(self, records, size):
        """Records taken while the byte-measured stage runs."""
        return [value for value, done, total in records if total == size and done]

    def assert_follows_the_work(self, records, size, label):
        samples = [(value, done) for value, done, total in records if total == size and done]
        values = [value for value, _ in samples]
        self.assertGreater(len({done for _, done in samples}), 20, label)
        self.assertEqual(values, sorted(values), label)
        # By the last measured byte the bar is where the work says it is.
        # An earlier plan reserved most of the bar for work that never ran and
        # stopped here near a third of it.
        self.assertGreaterEqual(values[-1], 850, label)
        # It moves steadily, not in one step at the end of the stage.
        self.assertLessEqual(max(b - a for a, b in zip(values, values[1:])), 40, label)
        # Flush and sync can repaint without moving any bytes. Pick the
        # checkpoint by completed bytes so those repaints cannot bias it.
        midpoint, done = min(samples, key=lambda sample: abs(2 * sample[1] - size))
        self.assertLessEqual(abs(2 * done - size), size // 10, label)
        self.assertTrue(350 <= midpoint <= 600, (label, done, size, midpoint))

    def zip_file(self, name='content.zip'):
        archive = self.folder / name
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as stream:
            stream.write(self.pak, 'authored.pak')
        return archive

    def test_cold_archive_extraction_spans_the_bar(self):
        archive = self.zip_file()
        records, end = self.run_probe('zip', archive)
        self.assert_follows_the_work(records, self.size, 'cold extraction')
        self.assertGreaterEqual(end, 900)  # the final bookkeeping stage begins here

    def test_warm_archive_verification_is_measured(self):
        archive = self.zip_file()
        self.run_probe('zip', archive)
        records, end = self.run_probe('zip', archive)
        self.assert_follows_the_work(records, self.size, 'warm verification')
        self.assertGreaterEqual(end, 900)  # the final bookkeeping stage begins here

    def test_pack_repair_copy_spans_the_bar(self):
        self.pak.write_bytes(b'BROK' + self.pak.read_bytes()[4:])
        records, end = self.run_probe('pak', self.pak)
        self.assert_follows_the_work(records, self.size, 'repair copy')
        last_copy = next(row for row in reversed(records) if row[2] == self.size)
        self.assert_follows_the_work(records + [last_copy] * len(records), self.size,
                                     'repair copy with extra sync repaints')
        self.assertGreaterEqual(end, 900)  # the final bookkeeping stage begins here

    def transform(self, body):
        system = self.folder / 'system'
        system.mkdir(exist_ok=True)
        (system / 'AnyBOR.ini').write_text('[transforms]\ninput=buffer ' + body + '\n')
        return system

    @unittest.skipUnless(Path('/proc/self/io').exists(), 'needs per-process read accounting')
    def test_declining_transform_does_not_read_the_whole_pack(self):
        system = self.transform('''decline() {
            if (input_size < 8) reject();
            if (read32(input, 0) == 0) reject();
            return slice(0, input_size);
        }''')
        records, end = self.run_probe('pak', self.pak, system=system)
        # The program looked at the header and declined: the archive is not
        # read through once more, as it was before, on every launch.
        self.assertLess(self.read, self.size // 4, 'read %d of %d bytes' % (self.read, self.size))

    @unittest.skipUnless(Path('/proc/self/io').exists(), 'needs per-process read accounting')
    def test_identity_after_a_header_check_costs_what_no_transform_costs(self):
        # A program that checks the magic and returns the whole input: only
        # the header block is read, the full-size slice is the identity (the
        # original file is served, nothing is copied) and the launch costs the
        # same as without any transformation.
        self.run_probe('pak', self.pak)
        plain_read = self.read
        self.assertEqual(self.prepared, str(self.pak))
        system = self.transform('''pass_through() {
            if (input_size < 4 || read32(input, 0) != 0x4b415053) {
                return slice(0, input_size);
            }
            reject();
        }''')
        records, end = self.run_probe('pak', self.pak, system=system)
        self.assertEqual(self.prepared, str(self.pak), 'a copy was prepared')
        self.assertFalse(any((self.folder / 'save').rglob('*.pak')), 'the pack was written out')
        self.assertLess(self.read, plain_read + (256 << 10),
                        'read %d with the program, %d without' % (self.read, plain_read))
        self.assertLess(self.read, self.size // 4)

    def test_transform_that_reads_everything_spans_the_bar(self):
        system = self.transform('''checksum() {
            uint64_t total = 0;
            for (uint64_t offset = 0; input_size - offset >= 4; offset += 4)
                total += read32(input, offset);
            return slice(0, input_size);
        }''')
        records, end = self.run_probe('pak', self.pak, system=system)
        values = self.bulk(records, self.size)
        self.assertGreater(len(values), 20)
        self.assertEqual(values, sorted(values))
        self.assertGreaterEqual(values[-1], 400)
        self.assertLessEqual(max(b - a for a, b in zip(values, values[1:])), 40)
        self.assertTrue(150 <= values[len(values) // 2] <= 300)

    def test_every_stage_width_comes_from_the_plan(self):
        """No preparation stage keeps a literal width that outlives its work."""
        text = (GLUE / 'libretro.cpp').read_text(encoding='utf-8')
        self.assertIn('obor_prepare_plan_archive(total_progress)', text)
        self.assertIn('obor_prepare_plan_packed(total_progress, packed_start)', text)
        # Engine selection alone keeps its own fixed slice of the bar.
        self.assertEqual(re.findall(r'obor_prepare_stage\(total_progress,\s*(\d+,\s*\d+)', text),
                         ['950, 990'])


if __name__ == '__main__':
    unittest.main()
