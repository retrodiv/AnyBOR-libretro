#!/usr/bin/env python3
"""Check four independent RetroPads through game scripts in every engine.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import argparse
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
import make_fixture
import release

DEFAULT_CORE = release.ROOT / ("anybor_libretro.dylib" if sys.platform == "darwin"
                               else "anybor_libretro.so")

BUTTONS = ('up', 'down', 'left', 'right', 'attack', 'attack2', 'attack3',
           'attack4', 'jump', 'special', 'start')
SCRIPT_KEYS = ('moveup', 'movedown', 'moveleft', 'moveright') + BUTTONS[4:]


def fixture():
    members = make_fixture.files()
    # Exercise action buttons with valid minimal animations in every engine.
    # Disable grabs between the four geometric actors; they are input probes.
    members['data/chars/block.txt'] = members['data/chars/block.txt'].replace(
        b'shadow 0\n', b'shadow 0\nantigrab 100\natchain 1\n')
    for animation in ('jump', 'fall', 'rise', 'pain', 'attack1', 'land'):
        members['data/chars/block.txt'] += (
            ('anim ' + animation + '\nloop 0\ndelay 10\noffset 8 31\n').encode('ascii') +
            b'bbox 0 0 16 32\nframe data/chars/block.png\n')
    members['data/models.txt'] += b'load Target data/chars/target.txt\n'
    members['data/chars/target.txt'] = (members['data/chars/block.txt']
        .replace(b'name TestBlock', b'name Target').replace(b'type player', b'type enemy')
        .replace(b'health 100', b'health 100000').replace(b'speed 2', b'speed 0'))
    members['data/levels.txt'] = (b'set Diagnostics\nmaxplayers 4\n'
        b'skipselect TestBlock TestBlock TestBlock TestBlock\nfile data/levels/room.txt\n')
    # A stationary off-screen target keeps the original diagnostic level open.
    members['data/levels/room.txt'] = (members['data/levels/room.txt']
        .replace(b'order a\n', b'order aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n') +
        b'nopause 1\ngroup 1 1\nspawn Target\ncoords 600 200\nat 0\n')
    script = 'void main() { int p; for(p=0;p<4;p++) { int h=0; int n=0; int r=0;\n'
    for bit, key in enumerate(SCRIPT_KEYS):
        for var, mode in (('h', 0), ('n', 1), ('r', 2)):
            script += 'if(playerkeys(p,%d,"%s")) %s=%s+%d;\n' % (mode, key, var, var, 1 << bit)
    script += ('log("PAD "+p+" "+h+" "+n+" "+r+" "+'
               '(getplayerproperty(p,"entity")!=NULL())+"\\n"); }}\n')
    members['data/scripts/updated.c'] = script.encode('ascii')
    return members


def schedule():
    timelines = [['150-650:start:pulse']] + [['700-705:start:hold'] for _ in range(3)]
    # Synchronization vector, single-player isolation, simultaneous distinct
    # buttons, and four full-stick directions on each player's analog device.
    phases = [[('up',), ('down',), ('left',), ('right',)]]
    for player in range(4):
        for button in BUTTONS:
            phases.append([(button,) if p == player else () for p in range(4)])
    for button in range(len(BUTTONS)):
        phases.append([(BUTTONS[(button + p) % len(BUTTONS)],) for p in range(4)])
    analog = ('analog_up', 'analog_down', 'analog_left', 'analog_right')
    for direction in range(4):
        phases.append([(analog[(direction + p) % 4],) for p in range(4)])
    phases.append([('analog_up', 'right'), ('analog_down', 'left'),
                   ('analog_left', 'down'), ('analog_right', 'up')])
    vectors = []
    for i, phase in enumerate(phases):
        start = 900 + i * 16
        masks = []
        for p, buttons in enumerate(phase):
            mask = 0
            for button in buttons:
                timelines[p].append('%d-%d:%s:hold' % (start, start + 7, button))
                mask |= 1 << BUTTONS.index(button.replace('analog_', ''))
            masks.append(mask)
        vectors.extend([tuple(masks), (0, 0, 0, 0)])
    return [','.join(t) for t in timelines], vectors, 900 + len(phases) * 16 + 30


def remap(vectors, rows):
    result = []
    for vector in vectors:
        translated = []
        for p, mask in enumerate(vector):
            out = 0
            for logical in range(len(BUTTONS)):
                physical = rows[p][logical] - (100 + p * 32)
                if 0 <= physical < len(BUTTONS) and mask & (1 << physical):
                    out |= 1 << logical
            translated.append(out)
        item = tuple(translated)
        if not result or result[-1] != item:
            result.append(item)
    return result


NONE_KEY = 601 + 64 * 99
ROW_KEYS = 12  # bindable rows: the eleven buttons and the screenshot key


def default_row(player):
    return [100 + player * 32 + key for key in list(range(11)) + [12]]


def file_key(build, player, code):
    """The word <game>.cfg holds for a core key code: the key or joystick number
    the original Windows build of the profile uses by default for the action
    whose default RetroPad button it is."""
    if code == NONE_KEY:
        return code
    action = (list(range(11)) + [12, 11]).index(code - 100 - player * 32)
    if not player:
        return ([273, 274, 276, 275, 97, 115, 122, 120, 100, 102, 13, 293, 27] if build < 4111
                else [82, 81, 80, 79, 4, 22, 29, 27, 7, 9, 40, 69, 41])[action]
    return ((500 if build < 3761 else 600) + (32 if build < 6175 else 64) * player
            + [1, 3, 4, 2, 5, 6, 7, 8, 9, 10, 11, 12, 15][action])


def file_row(build, player, row):
    return [file_key(build, player, code) for code in row]


def find_rows(data, build):
    """Locate each player's key row in a settings record written by the engine."""
    first = struct.pack('<%di' % ROW_KEYS, *file_row(build, 0, default_row(0)))
    base = data.find(first)
    assert base >= 0 and data.find(first, base + 1) < 0, 'Player 1 default row not found'
    second = struct.pack('<%di' % ROW_KEYS, *file_row(build, 1, default_row(1)))
    gap = data.find(second, base + 1) - base
    assert 0 < gap < 256, 'Player 2 default row not found beside player 1'
    return [base + p * gap for p in range(4)]


def read_row(data, offset):
    return list(struct.unpack_from('<%di' % ROW_KEYS, data, offset))


def check_saved_rows(run, engine, system, config):
    """Players 2-4 own their defaults in the settings record; saved rows stay as stored."""
    build = int(engine.split('-')[0])
    data = config.read_bytes()
    offsets = find_rows(data, build)
    for player in range(1, 4):
        assert read_row(data, offsets[player]) == file_row(build, player, default_row(player)), (
            engine, player)
    # A saved row with no binding stays empty, as in the original engine:
    # players 2-4 cannot join and their buttons never reach the game. From
    # 7123 the originals leave exactly those rows unbound themselves, so the
    # core plays them with its defaults and keeps the file's rows.
    rows = [default_row(0)] + [[NONE_KEY] * ROW_KEYS for _ in range(3)]
    empty = bytearray(data)
    for player in range(1, 4):
        struct.pack_into('<%di' % ROW_KEYS, empty, offsets[player], *rows[player])
    config.write_bytes(bytes(empty))
    if build < 7123:
        run(engine, 'empty saved rows kept', system, remap(schedule()[1], rows), (1, 0, 0, 0))
    else:
        run(engine, 'unbound original rows play the defaults', system,
            remap(schedule()[1], [default_row(p) for p in range(4)]))
    kept = config.read_bytes()
    for player in range(1, 4):
        assert read_row(kept, offsets[player]) == rows[player], (engine, player, 'empty row changed')
    # A partly bound row stays as saved: player 3 keeps only start and an
    # attack on the jump button.
    rows = [default_row(p) for p in range(4)]
    custom = [NONE_KEY] * ROW_KEYS
    custom[10] = default_row(2)[10]
    custom[4] = default_row(2)[8]
    rows[2] = custom
    partial = bytearray(data)
    struct.pack_into('<%di' % ROW_KEYS, partial, offsets[2], *file_row(build, 2, custom))
    config.write_bytes(bytes(partial))
    run(engine, 'partially bound row kept', system, remap(schedule()[1], rows))
    kept = config.read_bytes()
    assert read_row(kept, offsets[2]) == file_row(build, 2, custom), (engine, 'partial row changed')
    for player in (1, 3):
        assert read_row(kept, offsets[player]) == file_row(build, player, default_row(player)), (
            engine, player)


def check_inputs(text, expected, joined=(1, 1, 1, 1)):
    if 'exception' in text.lower() or 'Script compile error' in text:
        raise AssertionError('Diagnostic game script failed: ' + text[-2000:])
    rows = [tuple(map(int, r)) for r in re.findall(r'PAD (\d+) (\d+) (\d+) (\d+) (\d+)', text)]
    assert rows and len(rows) % 4 == 0, 'Missing four-player game reports'
    snapshots = []
    for offset in range(0, len(rows), 4):
        group = rows[offset:offset + 4]
        assert [r[0] for r in group] == list(range(4)), group
        snapshots.append(tuple(tuple(r[column] for r in group) for column in range(1, 5)))
    # Ignore only the title/join sequence. Swapped ports cannot pass: the full
    # ordered sequence and every press/release edge must match afterwards.
    start = next((i for i, s in enumerate(snapshots) if s[0] == expected[0]), None)
    assert start is not None, 'Four-player synchronization vector never reached the game'
    actual, previous = [], (0, 0, 0, 0)
    for held, pressed, released, active in snapshots[start:]:
        assert active == joined, ('Players did not join/stay in the game as expected', active, joined)
        assert pressed == tuple(h & ~p for h, p in zip(held, previous)), ('press edge', held, pressed, previous)
        assert released == tuple(p & ~h for h, p in zip(held, previous)), ('release edge', held, released, previous)
        if not actual or actual[-1] != held:
            actual.append(held)
        previous = held
    assert actual == expected, ('Game-visible input sequence differs', actual, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', default=str(DEFAULT_CORE))
    parser.add_argument('--host', help='precompiled test host')
    parser.add_argument('--runner', default='', help='optional emulator command')
    parser.add_argument('--windows', action='store_true', help='Wine Z: paths')
    parser.add_argument('--engine', action='append', help='limit engine selection')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='anybor-multiplayer-') as temp:
        work = Path(temp)
        host = Path(args.host).resolve() if args.host else work / 'host'
        if not args.host:
            subprocess.check_call(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                '-O2', '-I', str(release.ROOT / 'src/third_party'), '-I', str(release.ROOT / 'src/glue'),
                str(release.ROOT / 'tests/host/libretro_host.c'), '-ldl', '-o', str(host)])
        pak = work / 'fourpads.pak'
        make_fixture.write_pak(pak, fixture())
        # Saved state, logs and paks live under the content's own namespace:
        # saves/AnyBOR/<content>/<engine>/ (docs/INSTALLATION.md).
        game = pak.stem
        timelines, vectors, frames = schedule()

        def target(path):
            return 'Z:' + str(path).replace('/', '\\') if args.windows else str(path)

        def run(engine, label, system, expected=vectors, joined=(1, 1, 1, 1)):
            system.mkdir(exist_ok=True)
            env = {k: v for k, v in os.environ.items() if not k.startswith('OBOR_')}
            env['OBOR_ENGINE'] = engine
            for p, timeline in enumerate(timelines):
                env['OBOR_INPUT_P%d' % (p + 1)] = timeline
            process = subprocess.Popen(shlex.split(args.runner) + [str(host),
                target(Path(args.core).resolve()), target(pak), target(system), str(frames)],
                env=env, cwd=str(work), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            try:
                output, _ = process.communicate(timeout=90)
            except subprocess.TimeoutExpired:
                process.kill()
                output, _ = process.communicate()
                raise AssertionError(engine + ' ' + label + ' timed out:\n' + output[-6000:])
            assert process.returncode == 0, engine + ' ' + label + ':\n' + output[-6000:]
            assert 'frames=%d' % frames in output and 'cwd_restored=1' in output, output
            logs = system / 'saves/AnyBOR' / game / engine / 'Logs'
            text = '\n'.join(p.read_text(errors='replace') for p in logs.glob('*Log.txt'))
            check_inputs(text, expected, joined)
            print('PASS ' + engine + ' ' + label + ': %d joined players, ordered buttons/sticks and press/release edges'
                  % sum(joined), flush=True)
            return system / 'saves/AnyBOR' / game / engine / 'Saves' / (game + '.cfg')

        pin = release.read_json(release.ROOT / 'src/pin.json')
        # The 8028 engine runs four independent pads through its controller
        # branch profile; its master profiles keep upstream's gamepad toggle
        # and bind each pad's own default row in the settings record, as do
        # all profiles of the 7142 and 7533 engines. Each of those profiles
        # checks its saved rows, unless it keeps per-device mappings instead.
        ncc = [p for p in pin['profiles'] if 'ncc_8023' in p.get('features', [])]
        ncc_engines = {p['engine'] for p in ncc}
        keyed_engines = ncc_engines | {'7142', '7533'}
        keyed = [p['build'] for p in pin['profiles']
                 if p['engine'] in keyed_engines and p not in ncc]
        engines = [e['build'] for e in pin['engines'] if e['build'] not in keyed_engines] + keyed + [
            p['build'] for p in ncc]
        for engine in args.engine or engines:
            system = work / engine
            config = run(engine, 'fresh defaults', system)
            run(engine, 'saved configuration', system)
            if engine == '8023-ncc-dev':
                controls = config.with_suffix('.controls')
                original = controls.read_bytes()
                assert len(original) == 4 * 120, 'Unexpected 8023-ncc-dev controls format'
                custom = bytearray(original)
                for p in range(4):
                    row = list(struct.unpack_from('<13i', custom, p * 120 + 64))
                    row[4], row[8] = row[8], row[4]
                    struct.pack_into('<13i', custom, p * 120 + 64, *row)
                custom = bytes(custom)
                controls.write_bytes(custom)
                buttons = list(range(11)) + [12, 11]
                buttons[4], buttons[8] = buttons[8], buttons[4]
                virtual_rows = [[100 + p * 32 + key for key in buttons] for p in range(4)]
                run(engine, 'saved per-device remapping', system, remap(vectors, virtual_rows))
                assert controls.read_bytes() == custom, '8023-ncc-dev overwrote custom per-device mappings'
                controls.write_bytes(custom[:119])
                run(engine, 'truncated controls reset to defaults', system)
                continue
            if engine in keyed:
                if config.with_suffix('.controls').exists():
                    print('NOTE ' + engine + ': per-device mappings; no key rows in the settings record', flush=True)
                else:
                    check_saved_rows(run, engine, system, config)
    print('Four-player runtime regressions: OK', flush=True)


if __name__ == '__main__':
    main()
