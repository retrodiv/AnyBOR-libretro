#!/usr/bin/env python3
"""Bind RetroPad buttons through the engine's own control menu in every engine.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>

The host drives the real menus: title, main menu, Options, Control Options and
the player 1 key setup. Each row opens with a held button that must not be
bound to it: the engines discard the pending key when a row opens, as the
desktop builds did. While a row waits for a key, the escape button cancels
that row and keeps the menu open, as in the original engines. The attack 4
button is then bound to the Jump row and to the Screenshot row. After OK the
settings record holds the new row, and a second boot reads the bound buttons
through playerkeys(..., "screenshot"), "jump" and "attack4" in a level.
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
import test_multiplayer

DEFAULT_CORE = release.ROOT / ("anybor_libretro.dylib" if sys.platform == "darwin"
                               else "anybor_libretro.so")

# Native RetroPad layout in the engine's button numbering (OBOR_BTN_*).
UP, DOWN, LEFT, RIGHT, ATTACK, ATTACK2, ATTACK3, ATTACK4 = range(8)
JUMP, SPECIAL, START, ESC, SCREENSHOT = 8, 9, 10, 11, 12
ROW_JUMP, ROW_SCREENSHOT = 8, 11
DEFAULT_ROW = [UP, DOWN, LEFT, RIGHT, ATTACK, ATTACK2, ATTACK3, ATTACK4,
               JUMP, SPECIAL, START, SCREENSHOT]
# After the menu: Jump took attack 4 (attack 4 kept the old jump button), then
# Screenshot took attack 4 (Jump kept the old screenshot button).
BOUND_ROW = [UP, DOWN, LEFT, RIGHT, ATTACK, ATTACK2, ATTACK3, JUMP,
             SCREENSHOT, SPECIAL, START, ATTACK4]
TITLE = 450          # the title blinks from frame 370 in every engine
GAP = 12             # frames between two presses inside a menu
SCREEN = 40          # frames for a new menu to open
ENTRY = 6            # a row opens with a press held over several frames

PROFILES = (
    # Physical engine anchors.
    '3400', '3741', '3842', '4086', '4432', '6391', '7142', '7533', '8028',
    # 3400 engine: Options follows Start Game directly from 3449.
    '3482',
    # 4086 engine around the upstream 4146 edit of the binding entry.
    '4129', '4153',
    # 7533 engine: first profile on the native key rows after the device menu.
    '7420',
)
# The per-device menus keep their own remap path and are controls.
DEVICE_PROFILES = ('7369', '7391', '8023-ncc-dev')


def fixture():
    members = test_multiplayer.fixture()
    members['data/scripts/updated.c'] = (
        b'void main() { int h=0;\n'
        b'if(playerkeys(0,0,"screenshot")) h=h+1;\n'
        b'if(playerkeys(0,0,"attack4")) h=h+2;\n'
        b'if(playerkeys(0,0,"jump")) h=h+4;\n'
        b'log("KEYS "+h+" "+(getplayerproperty(0,"entity")!=NULL())+"\\n"); }\n')
    return members


class Timeline:
    def __init__(self, start):
        self.frame = start
        self.items = []

    def press(self, button, hold=1, gap=GAP):
        self.items.append('%d-%d:%s:hold' % (self.frame, self.frame + hold - 1, button))
        self.frame += hold + gap

    def wait(self, frames):
        self.frame += frames

    def text(self):
        return ','.join(self.items)


def menu_schedule(build, device):
    """Title -> main menu -> Options -> Control Options -> player 1 keys."""
    timeline = Timeline(TITLE)
    timeline.press('start', 2)
    timeline.wait(SCREEN)
    # Before 3449 the main menu lists Movie Mode above Options.
    for _ in range(2 if build.isdigit() and int(build) < 3449 else 1):
        timeline.press('down')
    timeline.press('attack')
    timeline.wait(SCREEN)
    for _ in range(2):
        timeline.press('down')
    timeline.press('attack')
    timeline.wait(SCREEN)
    # The per-device menus list the player devices before Setup Player 1.
    for _ in range(4 if device else 0):
        timeline.press('down')
    timeline.press('attack')
    timeline.wait(SCREEN)
    for _ in range(ROW_JUMP):
        timeline.press('down')
    if not device:
        # Escape while the Jump row waits: the row keeps its key and the menu
        # stays open.
        timeline.press('attack', ENTRY)
        timeline.press('esc', 6)
        timeline.press('attack', ENTRY)
        timeline.press('attack4', 6)
    for _ in range(ROW_SCREENSHOT - ROW_JUMP):
        timeline.press('down')
    timeline.press('attack', ENTRY)
    timeline.press('attack4', 6)
    # Builds from 6229 list the game's rumble row between the keys and OK.
    for _ in range(2 if int(build.split('-')[0]) >= 6229 else 1):
        timeline.press('down')
    timeline.press('attack', 2)     # OK: apply and save
    timeline.wait(SCREEN)
    return timeline.text(), timeline.frame + 60


def game_schedule():
    timeline = Timeline(900)
    for button in ('attack4', 'r2', 'jump'):
        timeline.press(button, 8, 12)
    return '150-650:start:pulse,' + timeline.text(), timeline.frame + 30


def key(button, player=0):
    return 100 + player * 32 + button


def check_row(data, expected, label):
    build = int(label)
    """The settings record holds player 1's row once and player 2's default."""
    row = struct.pack('<12i', *test_multiplayer.file_row(build, 0, [key(b) for b in expected]))
    second = struct.pack('<12i', *test_multiplayer.file_row(
        build, 1, [key(b, 1) for b in DEFAULT_ROW]))
    first = data.find(row)
    assert first >= 0 and data.find(row, first + 1) < 0, (label, 'player 1 row not saved')
    assert 0 < data.find(second, first + 1) - first < 256, (label, 'player 2 row moved')


def check_controls(data, label):
    """Device profiles save one record per device name, in the originals'
    key words; player 1 is the keyboard, with SDL 2 scancodes."""
    assert len(data) == 4 * 120, (label, 'controls format')
    records = [struct.unpack_from('<64s13iI', data, at) for at in range(0, len(data), 120)]
    names = [record[0].split(b'\0')[0] for record in records]
    assert names == [b'Keyboard', b'RetroPad 2', b'RetroPad 3', b'RetroPad 4'], (label, names)
    assert all(record[-1] == 0x9cf232d4 for record in records), (label, 'record mark')
    first = list(records[0][1:14])
    expected = [82, 81, 80, 79, 4, 22, 29, 27, 7, 9, 40, 69, 41]
    expected[ATTACK4], expected[ROW_SCREENSHOT] = expected[ROW_SCREENSHOT], expected[ATTACK4]
    assert first == expected, (label, first, expected)


def check_game(text, label, expected):
    if 'exception' in text.lower() or 'Script compile error' in text:
        raise AssertionError(label + ': diagnostic script failed: ' + text[-2000:])
    rows = [(int(h), int(e)) for h, e in re.findall(r'KEYS (\d+) (\d+)', text)]
    held = [h for h, entity in rows if entity]
    assert held, (label, 'player 1 never reached the level')
    sequence = []
    for value in held:
        if not sequence or sequence[-1] != value:
            sequence.append(value)
    while sequence and sequence[0] == 0:
        sequence.pop(0)
    assert sequence == expected, (label, 'game-visible keys', sequence, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', default=str(DEFAULT_CORE))
    parser.add_argument('--host', help='precompiled test host')
    parser.add_argument('--runner', default='', help='optional emulator command')
    parser.add_argument('--windows', action='store_true', help='Wine Z: paths')
    parser.add_argument('--profile', action='append', help='limit profile selection')
    args = parser.parse_args()
    pin = release.read_json(release.ROOT / 'src/pin.json')
    known = {p['build'] for p in pin['profiles']}
    selected = args.profile or list(PROFILES + DEVICE_PROFILES)
    missing = [p for p in selected if p not in known]
    assert not missing, 'Unknown profiles: ' + ', '.join(missing)
    with tempfile.TemporaryDirectory(prefix='anybor-key-setup-') as temp:
        work = Path(temp)
        host = Path(args.host).resolve() if args.host else work / 'host'
        if not args.host:
            subprocess.check_call(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                '-O2', '-I', str(release.ROOT / 'src/third_party'), '-I', str(release.ROOT / 'src/glue'),
                str(release.ROOT / 'tests/host/libretro_host.c'), '-ldl', '-o', str(host)])
        pak = work / 'keysetup.pak'
        make_fixture.write_pak(pak, fixture())
        game = pak.stem

        def target(path):
            return 'Z:' + str(path).replace('/', '\\') if args.windows else str(path)

        def run(profile, label, system, timeline, frames):
            env = {k: v for k, v in os.environ.items() if not k.startswith('OBOR_')}
            env['OBOR_ENGINE'] = profile
            env['OBOR_INPUT_P1'] = timeline
            process = subprocess.Popen(shlex.split(args.runner) + [str(host),
                target(Path(args.core).resolve()), target(pak), target(system), str(frames)],
                env=env, cwd=str(work), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                universal_newlines=True)
            try:
                output, _ = process.communicate(timeout=120)
            except subprocess.TimeoutExpired:
                process.kill()
                output, _ = process.communicate()
                raise AssertionError(profile + ' ' + label + ' timed out:\n' + output[-6000:])
            assert process.returncode == 0, profile + ' ' + label + ':\n' + output[-6000:]
            assert 'frames=%d' % frames in output and 'cwd_restored=1' in output, output[-6000:]
            base = system / 'saves/AnyBOR' / game / profile
            logs = '\n'.join(p.read_text(errors='replace') for p in (base / 'Logs').glob('*Log.txt'))
            return base / 'Saves' / (game + '.cfg'), logs

        for profile in selected:
            device = profile in DEVICE_PROFILES
            system = work / profile
            system.mkdir()
            timeline, frames = menu_schedule(profile, device)
            config, logs = run(profile, 'control menu', system, timeline, frames)
            assert logs.count('Loading control settings') == 1, (profile, 'key setup not entered once')
            if device:
                check_controls(config.with_suffix('.controls').read_bytes(), profile)
            else:
                check_row(config.read_bytes(), BOUND_ROW, profile)
            timeline, frames = game_schedule()
            _, logs = run(profile, 'bound keys in a level', system, timeline, frames)
            # attack 4 reaches the screenshot key; the old screenshot button
            # reaches Jump (or attack 4 on the device menus) and jump reaches
            # attack 4 (or Jump).
            check_game(logs, profile, [1, 0, 2 if device else 4, 0, 4 if device else 2, 0])
            print('PASS ' + profile + ': %s bound through the control menu, saved and read by scripts'
                  % ('device mapping' if device else 'key row'), flush=True)
    print('Control menu key binding regressions: OK', flush=True)


if __name__ == '__main__':
    main()
