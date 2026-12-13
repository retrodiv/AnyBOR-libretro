#!/usr/bin/env python3
"""Resolve script array handles while many arrays stay alive, across states.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>

The generated content uses no game assets. Its global updated callback creates
COUNT arrays once, keeps each handle in a directory array and then, on every
frame, resolves OPS handles through get(), set() and size(). A checksum that
depends on every resolved value is logged and drawn, and is compared with an
independent model of the script. A state saved after the arrays exist is loaded
later in the same session; the replayed frames must reach the same checksums.

The same content, with a larger COUNT, serves as a lookup benchmark:
`--write-pak PATH --count N --ops K` writes it without running a core.
"""
import argparse
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
import make_fixture
import release

DEFAULT_CORE = release.ROOT / ("anybor_libretro.dylib" if sys.platform == "darwin"
                               else "anybor_libretro.so")
# The array handle registry serves every profile of these engines.
ENGINES = ('7142', '7533', '8028')
STRIDE = 7919
MODULUS = 1000003
LOG_EVERY = 8
ELEMENTS = 4


def script(count, ops):
    return ('''void main() {
    void master;
    void a;
    int i; int k; int tick; int sum;
    if(getglobalvar("al_ready") != 1) {
        master = array(%(count)d);
        for(i = 0; i < %(count)d; i++) {
            a = array(%(elements)d);
            set(a, 0, i);
            set(master, i, a);
        }
        setglobalvar("al_master", master);
        setglobalvar("al_ready", 1);
        setglobalvar("al_tick", 0);
        setglobalvar("al_sum", 0);
        log("ARRAY_LOOKUP_READY " + size(master) + " " + size(get(master, %(last)d)) + "\\n");
        return;
    }
    master = getglobalvar("al_master");
    tick = getglobalvar("al_tick") + 1;
    sum = getglobalvar("al_sum");
    i = (tick * %(stride)d) %% %(count)d;
    for(k = 0; k < %(ops)d; k++) {
        a = get(master, i);
        set(a, 1, get(a, 0) + k);
        sum = (sum + get(a, 1) + size(a)) %% %(modulus)d;
        i = (i + %(stride)d) %% %(count)d;
    }
    setglobalvar("al_tick", tick);
    setglobalvar("al_sum", sum);
    drawstring(8, 8, 0, "ARRAYS " + tick + " " + sum);
    if(tick %% %(every)d == 0) log("ARRAY_LOOKUP " + tick + " " + sum + "\\n");
}
''' % dict(count=count, ops=ops, last=count - 1, stride=STRIDE, modulus=MODULUS,
           elements=ELEMENTS, every=LOG_EVERY)).encode('ascii')


def fixture(count, ops):
    if type(count) is not int or type(ops) is not int or not 1 <= count <= 1000000 or not 1 <= ops <= 100000:
        raise ValueError('Positive bounded array count and operations required')
    members = make_fixture.files()
    members['data/script.txt'] = b'alwaysupdate 1\n'
    members['data/scripts/updated.c'] = script(count, ops)
    return members


def expected_sum(count, ops, tick, previous):
    """Model one frame of the script: element 0 holds the array's index."""
    total, i = previous, (tick * STRIDE) % count
    for k in range(ops):
        total = (total + i + k + ELEMENTS) % MODULUS
        i = (i + STRIDE) % count
    return total


def expected_sums(count, ops, ticks):
    sums, total = {}, 0
    for tick in range(1, ticks + 1):
        total = expected_sum(count, ops, tick, total)
        sums[tick] = total
    return sums


def check_log(text, count, ops):
    """Return the logged ticks; every logged checksum must match the model."""
    if 'exception' in text.lower() or 'Script compile error' in text:
        raise AssertionError('diagnostic script failed: ' + text[-2000:])
    ready = re.findall(r'ARRAY_LOOKUP_READY (-?\d+) (-?\d+)', text)
    if ready[:1] != [(str(count), str(ELEMENTS))]:
        raise AssertionError('arrays were not created as expected: %r' % ready)
    rows = [(int(t), int(s)) for t, s in re.findall(r'ARRAY_LOOKUP (\d+) (-?\d+)', text)]
    if not rows:
        raise AssertionError('no array lookup frames were logged')
    model = expected_sums(count, ops, max(t for t, _ in rows))
    for tick, value in rows:
        if model[tick] != value:
            raise AssertionError('tick %d: checksum %d, expected %d' % (tick, value, model[tick]))
    return [t for t, _ in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--core', default=str(DEFAULT_CORE))
    parser.add_argument('--host', help='precompiled test host')
    parser.add_argument('--runner', default='', help='optional emulator command')
    parser.add_argument('--windows', action='store_true', help='Wine Z: paths')
    parser.add_argument('--profile', action='append', help='limit profile selection')
    parser.add_argument('--count', type=int, default=6000, help='arrays kept alive')
    parser.add_argument('--ops', type=int, default=64, help='handles resolved per frame')
    parser.add_argument('--write-pak', help='only write the content to this path')
    args = parser.parse_args()
    if args.write_pak:
        make_fixture.write_pak(Path(args.write_pak), fixture(args.count, args.ops))
        return
    pin = release.read_json(release.ROOT / 'src/pin.json')
    selected = args.profile or [p['build'] for p in pin['profiles'] if p['engine'] in ENGINES]
    known = {p['build']: p['engine'] for p in pin['profiles']}
    missing = [p for p in selected if known.get(p) not in ENGINES]
    assert not missing, 'Profiles outside the array registry engines: ' + ', '.join(missing)
    frames, save_at, load_at = 520, 360, 440
    with tempfile.TemporaryDirectory(prefix='anybor-array-lookup-') as temp:
        work = Path(temp)
        host = Path(args.host).resolve() if args.host else work / 'host'
        if not args.host:
            subprocess.check_call(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                '-O2', '-I', str(release.ROOT / 'src/third_party'), '-I', str(release.ROOT / 'src/glue'),
                str(release.ROOT / 'tests/host/libretro_host.c'), '-ldl', '-o', str(host)])
        pak = work / 'arraylookup.pak'
        make_fixture.write_pak(pak, fixture(args.count, args.ops))

        def target(path):
            return 'Z:' + str(path).replace('/', '\\') if args.windows else str(path)

        for profile in selected:
            system = work / profile
            system.mkdir()
            state = work / (profile + '.state')
            env = {k: v for k, v in os.environ.items() if not k.startswith('OBOR_')}
            env.update(OBOR_ENGINE=profile, OBOR_SAVE_AT=str(save_at), OBOR_SAVE_STATE=target(state),
                       OBOR_LOAD_AT=str(load_at), OBOR_LOAD_STATE=target(state))
            process = subprocess.Popen(shlex.split(args.runner) + [str(host),
                target(Path(args.core).resolve()), target(pak), target(system), str(frames)],
                env=env, cwd=str(work), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                universal_newlines=True)
            try:
                output, _ = process.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                process.kill()
                output, _ = process.communicate()
                raise AssertionError(profile + ' timed out:\n' + output[-6000:])
            assert process.returncode == 0, profile + ':\n' + output[-6000:]
            assert 'frames=%d' % frames in output and 'cwd_restored=1' in output, output[-6000:]
            assert 'saved state (' in output and 'load state at frame %d: ok' % load_at in output, \
                profile + ': state not saved and restored:\n' + output[-6000:]
            logs = '\n'.join(p.read_text(errors='replace') for p in
                             (system / 'saves/AnyBOR' / pak.stem / profile / 'Logs').glob('*Log.txt'))
            ticks = check_log(logs, args.count, args.ops)
            restored = [b for a, b in zip(ticks, ticks[1:]) if b <= a]
            assert restored, profile + ': restored state did not replay logged frames: %r' % ticks
            assert ticks[-1] > max(restored), profile + ': frames did not continue after the restore'
            print('PASS %s: %d arrays, %d handles per frame, %d checked frames, replayed after restore'
                  % (profile, args.count, args.ops, len(ticks)), flush=True)
    print('Script array lookup regressions: OK', flush=True)


if __name__ == '__main__':
    main()
