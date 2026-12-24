"""Check native control menu selection, rumble and binding transactions.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
import json
import os
from pathlib import Path
import re
import tempfile
import unittest

from contract_fixtures import contract_revisions, load_contract_fixture
from test_early_jump_walkoff import braced_statement
from test_historical_common_think import ROOT, native_output
from test_historical_player import function

FIXTURE = Path(__file__).with_name('fixtures') / 'modern-control-menu-contracts.json'


def program(data, rumble_choice=0):
    engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
    parts = dict(FUNCTION=function((engine / 'openbor.c').read_text(), 'keyboard_setup'),
                 PROFILES=','.join(str(row['revision']) + 'u' for row in data['sources']),
                 RUMBLE_CHOICE=str(rumble_choice))
    code = Path(__file__).with_name('modern_control_menu_contract.c.in').read_text()
    for key, value in parts.items():
        code = code.replace('@' + key + '@', value)
    if re.search(r'@[A-Z_]+@', code):
        raise ValueError('Unresolved control menu input')
    return code


class ModernControlMenuContracts(unittest.TestCase):
    def test_8020_menu_action_and_navigation_order(self):
        data = {'engine': '8028'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        # The master menus accept any button (escape included); the controller
        # branch copies take only a button without escape and check the keys in turn.
        master = function(source, 'menu_options')
        branch = function(source, 'obor_ncc_menu_options')
        self.assertIn('obor_ncc_menu_options();', master)

        def condition(text, expression):
            matching = re.search(r'(?m)^\s*(?:else )?if\((' + expression + r')\)\s*\n\s*\{', text)
            self.assertIsNotNone(matching, expression)
            return matching[1]

        master_up = condition(master, r'bothnewkeys & FLAG_MOVEUP')
        master_down = condition(master, r'bothnewkeys & FLAG_MOVEDOWN')
        master_action = condition(master, re.escape('bothnewkeys & (FLAG_MOVELEFT | FLAG_MOVERIGHT | FLAG_ANYBUTTON)'))
        branch_up = condition(branch, r'bothnewkeys & FLAG_MOVEUP')
        branch_down = condition(branch, r'bothnewkeys & FLAG_MOVEDOWN')
        branch_action = condition(branch, re.escape('any_button_except_esc(bothnewkeys)'))
        self.assertIn('else if(bothnewkeys & FLAG_MOVEUP)', branch)
        self.assertIn('else if(bothnewkeys & FLAG_MOVEDOWN)', branch)
        self.assertIn('else if(any_button_except_esc(bothnewkeys))', branch)
        for name in ('menu_options_config', 'menu_options_system'):
            self.assertIn('if(bothnewkeys & (FLAG_MOVELEFT | FLAG_MOVERIGHT | FLAG_ANYBUTTON))', function(source, name))
            self.assertIn('if(any_button_except_esc(bothnewkeys))', function(source, 'obor_ncc_' + name))
        for name in ('menu_options_sound', 'menu_options_debug', 'menu_options_video'):
            self.assertIn('if(bothnewkeys & (FLAG_MOVELEFT | FLAG_MOVERIGHT | FLAG_ANYBUTTON))', function(source, name))
            self.assertIn('if(bothnewkeys & (FLAG_MOVELEFT | FLAG_MOVERIGHT) || any_button_except_esc(bothnewkeys))',
                          function(source, 'obor_ncc_' + name))
        master_cheats = re.search(r'if \((bothnewkeys & \(FLAG_MOVELEFT \| FLAG_MOVERIGHT \| FLAG_ANYBUTTON\))\)',
                                  function(source, 'menu_options_cheats'))
        branch_cheats = re.search(r'if \((bothnewkeys & \(FLAG_MOVELEFT \| FLAG_MOVERIGHT\) \|\| '
                                  r'any_button_except_esc\(bothnewkeys\))\)',
                                  function(source, 'obor_ncc_menu_options_cheats'))
        self.assertIsNotNone(master_cheats)
        self.assertIsNotNone(branch_cheats)
        for name, text in (('menu_difficulty', 'if(bothnewkeys & FLAG_ANYBUTTON)'),
                           ('choose_mode', 'if(bothnewkeys & FLAG_ANYBUTTON)'),
                           ('openborMain', 'if(bothnewkeys & (FLAG_ANYBUTTON))')):
            self.assertIn(text, function(source, name))
            self.assertIn('if(any_button_except_esc(bothnewkeys))', function(source, 'obor_ncc_' + name))
        self.assertEqual(function(source, 'selectplayer').count('(player[i].newkeys & FLAG_ANYBUTTON)'), 2)
        self.assertEqual(function(source, 'obor_ncc_selectplayer').count('any_button_except_esc(player[i].newkeys)'), 2)
        code = r"""
#include "openbor.h"
#undef assert
#include <assert.h>

uint32_t obor_profile_build;

static unsigned master_events(int bothnewkeys)
{
    unsigned result = (bothnewkeys & FLAG_ESC) ? 1u : 0u;
    if (@MASTER_UP@) result |= 2u;
    if (@MASTER_DOWN@) result |= 4u;
    if (@MASTER_ACTION@) result |= 8u;
    return result;
}

static unsigned branch_events(int bothnewkeys)
{
    if (bothnewkeys & FLAG_ESC) return 1u;
    else if (@BRANCH_UP@) return 2u;
    else if (@BRANCH_DOWN@) return 4u;
    else if (@BRANCH_ACTION@) return 8u;
    return 0u;
}

static unsigned original_master(int keys)
{
    unsigned result = 0;
    if (keys & FLAG_ESC) result |= 1u;
    if (keys & FLAG_MOVEUP) result |= 2u;
    if (keys & FLAG_MOVEDOWN) result |= 4u;
    if (keys & (FLAG_MOVELEFT | FLAG_MOVERIGHT | FLAG_ANYBUTTON)) result |= 8u;
    return result;
}

static unsigned original_branch(int keys)
{
    if (keys & FLAG_ESC) return 1u;
    if (keys & FLAG_MOVEUP) return 2u;
    if (keys & FLAG_MOVEDOWN) return 4u;
    if (any_button_except_esc(keys)) return 8u;
    return 0u;
}

int main(void)
{
    static const int buttons[] = {FLAG_ESC, FLAG_MOVEUP, FLAG_MOVEDOWN, FLAG_MOVELEFT,
                                 FLAG_MOVERIGHT, FLAG_START, FLAG_ATTACK, FLAG_ATTACK2,
                                 FLAG_ATTACK3, FLAG_ATTACK4, FLAG_SPECIAL, FLAG_JUMP, FLAG_SCREENSHOT};
    for (unsigned combination = 0; combination < (1u << (sizeof(buttons) / sizeof(*buttons))); ++combination)
    {
        int keys = 0;
        for (size_t button = 0; button < sizeof(buttons) / sizeof(*buttons); ++button)
        {
            if (combination & (1u << button)) keys |= buttons[button];
        }
        assert(master_events(keys) == original_master(keys));
        assert(branch_events(keys) == original_branch(keys));
        int bothnewkeys = keys;
        assert(!!(@MASTER_CHEAT@) == !!(keys & (FLAG_MOVELEFT | FLAG_MOVERIGHT | FLAG_ANYBUTTON)));
        assert(!!(@BRANCH_CHEAT@) == ((keys & (FLAG_MOVELEFT | FLAG_MOVERIGHT)) != 0 || any_button_except_esc(keys)));
    }
    return 0;
}
"""
        inputs = dict(MASTER_UP=master_up, MASTER_DOWN=master_down, MASTER_ACTION=master_action,
                      BRANCH_UP=branch_up, BRANCH_DOWN=branch_down, BRANCH_ACTION=branch_action,
                      MASTER_CHEAT=master_cheats[1], BRANCH_CHEAT=branch_cheats[1])
        for name, value in inputs.items():
            code = code.replace('@' + name + '@', value)
        self.assertEqual(native_output(code, data, engine_source=engine), '')

    def test_8020_settings_use_player_keys_in_the_main_record(self):
        data = {'engine': '8028'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        # Master settings keep the player keys in the main record; the
        # controller-branch copies also read and write a separate mappings file.
        for name, operation in (('savesettings', 'control_savemappings'), ('saveasdefault', 'control_savemappings'),
                                ('loadsettings', 'control_loadmappings'), ('loadfromdefault', 'control_loadmappings')):
            master = function(source, name)
            branch = function(source, 'obor_ncc_' + name)
            self.assertIn('if (obor_profile_is_ncc())', master)
            self.assertIn('obor_ncc_' + name + '();', master)
            self.assertNotIn(operation, master)
            self.assertIn(operation + '(path)', branch)
        control_source = (ROOT / 'src/port/libretro/control.c').resolve()
        code = r'''
#include @CONTROL@
#include "openbor.h"
#include "anybor_master_revision.h"
#undef assert
#include <assert.h>

uint32_t obor_profile_build = 8020;
uint32_t obor_profile_features;
unsigned char obor_pad[4][16];
s_savedata savedata;
s_global_config global_config;
static void obor_ncc_clearsettings(void);
static void obor_ncc_apply_controls(void);

void obor_poll_tick(void) { }

@SETTINGS@

int main(void)
{
    const uint32_t features[] = {0, OBOR_PROFILE_NCC_8023};
    for (size_t i = 0; i < sizeof(features) / sizeof(*features); ++i)
    {
        obor_profile_features = features[i];
        const bool legacy = !obor_profile_is_ncc();
        memset(&savedata, 0, sizeof(savedata));
        memset(obor_pad, 0, sizeof(obor_pad));
        clearsettings();
        apply_controls();
        s_playercontrols first = {.deviceID = 0};
        s_playercontrols second = {.deviceID = 1};
        s_playercontrols *players[] = {&first, &second};
        obor_pad[0][4] = obor_pad[1][4] = 1;
        control_update(players, 2);
        assert(first.keyflags == FLAG_ATTACK && first.newkeyflags == FLAG_ATTACK);
        assert(second.keyflags == FLAG_ATTACK);
        control_update(players, 2);
        assert(!first.newkeyflags && !second.newkeyflags);
        if (legacy)
        {
            assert(savedata.keys[0][SDID_ATTACK] == OBOR_KEY(0, 4));
            assert(savedata.keys[1][SDID_ATTACK] == OBOR_KEY(1, 4));
            savedata.keys[0][SDID_JUMP] = OBOR_KEY(1, 9);
            apply_controls();
            obor_pad[0][4] = obor_pad[1][4] = 0;
            obor_pad[1][9] = 1;
            control_update(players, 2);
            assert(first.newkeyflags == FLAG_JUMP && !(second.keyflags & FLAG_JUMP));
            savedata.usejoy = 0;
            apply_controls();
            control_update(players, 2);
            assert(!first.keyflags && !second.keyflags);
            obor_pad[0][11] = 1;
            control_update(players, 2);
            assert(first.newkeyflags == FLAG_ESC && second.newkeyflags == FLAG_ESC);

            // The key scan reads the pads of the last input update, as the
            // menu's own keys do: a press the frontend reports after that
            // update waits for the next one.
            memset(obor_pad, 0, sizeof(obor_pad));
            obor_pad[0][4] = 1;
            control_update(players, 2);
            control_legacy_begin_scan();
            assert(control_legacy_scan_key() == 0);
            obor_pad[1][6] = 1;
            control_update(players, 2);
            assert(control_legacy_scan_key() == 0);
            obor_pad[0][6] = 1;
            assert(control_legacy_scan_key() == 0);
            control_update(players, 2);
            assert(first.newkeyflags == FLAG_ATTACK3);
            assert(control_legacy_scan_key() == OBOR_KEY(0, 6));
            assert(control_legacy_scan_key() == 0);
            assert(!strcmp(control_legacy_key_name(OBOR_KEY(0, 6)), "P1 Attack3"));
            control_legacy_usejoy(1);
            obor_pad[1][9] = 1;
            assert(control_legacy_scan_key() == 0);
            control_update(players, 2);
            assert(control_legacy_scan_key() == OBOR_KEY(1, 9));
        }
    }
    return 0;
}
'''
        control_functions = ('clearbuttons', 'obor_ncc_clearsettings', 'clearsettings',
                             'obor_ncc_apply_controls', 'apply_controls')
        replacements = dict(CONTROL=json.dumps(str(control_source)),
                            SETTINGS='\n'.join(function(source, name) for name in control_functions))
        for name, value in replacements.items():
            code = code.replace('@' + name + '@', value)
        self.assertEqual(native_output(code, data, engine_source=engine), '')

    def test_8020_player_binding_editor_confirmation_and_cancellation(self):
        data = {'engine': '8028'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()

        def master(name, dispatch):
            # The master routine follows its controller-branch copy dispatch.
            text = function(source, name)
            branch = braced_statement(text, 'if (obor_profile_is_ncc())')
            self.assertIn(dispatch, branch)
            return text.replace(branch, '', 1)

        editor = master('keyboard_setup', 'obor_ncc_keyboard_setup(player);')
        options = master('menu_options_input', 'obor_ncc_menu_options_input();')
        self.assertIn('control_legacy_scan_key()', editor)
        self.assertIn('keyboard_setup(0);', options)
        code = Path(__file__).with_name('modern_8020_control_editor_contract.c.in').read_text()
        code = (code.replace('@FUNCTIONS@', function(source, 'safe_set') + '\n' + editor)
                    .replace('@OPTIONS@', options)
                    .replace('@MENU_CALL@', 'menu_options_input'))
        self.assertEqual(native_output(code, data, engine_source=engine), '')

    def test_8020_startup_victory_and_video_rows(self):
        data = {'engine': '8028'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()

        def section(name):
            startup = function(source, name)
            begin = startup.index('    init_input_recorder();')
            end = startup.index('    printf("Loading translation', begin)
            return startup[begin:end], braced_statement(startup, 'if(savedata.logo++ > 10)')

        master_startup, master_logo = section('startup')
        branch_startup, branch_logo = section('obor_ncc_startup')
        positions = {}
        for name in ('menu_options_video', 'obor_ncc_menu_options_video'):
            positions[name] = [int(row) for row in re.findall(
                r'_menutext(?:m\([^,]+, |\([^,]+, col[12], )(-?\d+)', function(source, name))]
        self.assertEqual(positions['menu_options_video'], [-5, -3, -3, -2, -2, -1, -1, 9, 0, 0, 1, 1, 2, 2, 2,
                                                           3, 3, 4, 4, 5, 5, 6, 6, 9])
        self.assertEqual(positions['obor_ncc_menu_options_video'], [-7, -5, -5, -4, -4, -3, -3, 7, -2, -2, -1, -1,
                                                                    0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 7])
        victory = function(source, 'tryvictorypose')
        self.assertIn('obor_ncc_tryvictorypose(ent);', victory)
        victory = victory.replace(braced_statement(victory, 'if (obor_profile_is_ncc())'), '', 1)
        code = r"""
#include "openbor.h"
#include <string.h>
#undef assert
#include <assert.h>
#undef printf

uint32_t obor_profile_build;
s_savedata savedata;
static char events[16];
static size_t event_count;
static int victory_frames;

static void mark(char event)
{
    assert(event_count + 1 < sizeof(events));
    events[event_count++] = event;
    events[event_count] = '\0';
}
static void victory_animation(entity *ent, int animation, int reset)
{
    assert(ent->idling == IDLING_NONE && animation == ANI_VICTORY && reset == 0);
    ++victory_frames;
}

#define init_input_recorder() mark('I')
#define load_all_fonts() mark('F')
#define load_special_sprites() mark('S')
#define load_levelorder() mark('L')
#define load_model_constants() mark('C')
#define load_menu_txt() mark('U')
#define load_script_setting() mark('T')
#define load_scripts() mark('R')
#define load_models() mark('M')
#define alloc_ents() (mark('E'), 1)
#define borShutdown(...) abort()
#define printf(...) ((void)0)
#define ent_set_anim victory_animation

static void obor_ncc_tryvictorypose(entity *ent);
@FUNCTIONS@

static void load_startup_items_master(void)
{
@MASTER_STARTUP@
@MASTER_LOGO@
}

static void load_startup_items_branch(void)
{
@BRANCH_STARTUP@
@BRANCH_LOGO@
}

static void check_victory(bool legacy)
{
    static entity actor;
    for (int pain = 0; pain <= 1; ++pain)
    {
        actor.inpain = pain ? IN_PAIN_HIT : IN_PAIN_NONE;
        actor.idling = IDLING_ACTIVE;
        victory_frames = 0;
        if (legacy) tryvictorypose(&actor);
        else obor_ncc_tryvictorypose(&actor);
        assert(victory_frames == (legacy ? pain : !pain));
    }
}

int main(void)
{
    event_count = 0;
    savedata.logo = 11;
    load_startup_items_master();
    assert(!strcmp(events, "IFSLCTRMEU"));
    assert(savedata.logo == 0);
    check_victory(true);

    event_count = 0;
    savedata.logo = 11;
    load_startup_items_branch();
    assert(!strcmp(events, "ISLCUFTRME"));
    assert(savedata.logo == 1);
    check_victory(false);
    return 0;
}
"""
        functions = '\n'.join((victory, function(source, 'obor_ncc_tryvictorypose')))
        replacements = dict(FUNCTIONS=functions, MASTER_STARTUP=master_startup, MASTER_LOGO=master_logo,
                            BRANCH_STARTUP=branch_startup, BRANCH_LOGO=branch_logo)
        for key, value in replacements.items():
            code = code.replace('@' + key + '@', value)
        self.assertEqual(native_output(code, data, engine_source=engine), '')

    def test_original_credits_and_video_on_menu_return(self):
        data = {'engine': '7533'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        shutdown = function(source, 'borShutdown')
        start = shutdown.index('savesettings();') + len('savesettings();')
        credits = shutdown[start:shutdown.index('if(startup_done)', start)]
        main = function(source, 'openborMain')
        translation = main.rindex('ob_inittrans();')
        opening = main.index('{', main.rindex('if(started)', 0, translation)) + 1
        restored = 'screen_status &= ~IN_SCREEN_TITLE;'
        menu = main[opening:main.index(restored, translation) + len(restored)]
        code = r'''
#include "openbor.h"
#include <stdlib.h>

uint32_t obor_profile_build;
static unsigned screen_status;
static int credits_calls, video_calls, translations;
static s_videomodes videomodes;

void display_credits(void)
{
    if (!(screen_status & IN_SCREEN_ENGINE_CREDIT))
    {
        abort();
    }
    ++credits_calls;
}

int video_set_mode(s_videomodes mode)
{
    if (translations || mode.hRes != videomodes.hRes)
    {
        abort();
    }
    ++video_calls;
    return 1;
}

void ob_inittrans(void) { ++translations; }

static void shutdown_credits(int status)
{
@CREDITS@
}

static void return_to_menu(void)
{
@MENU@
}

int main(void)
{
    static const unsigned builds[] = {7369, 7391, 7406, 7409, 7420, 7439, 7440, 7533};
    videomodes.hRes = 320;
    for (size_t i = 0; i < sizeof(builds) / sizeof(*builds); ++i)
    {
        obor_profile_build = builds[i];
        for (int status = 0; status <= 2; ++status)
        {
            screen_status = 0;
            credits_calls = 0;
            shutdown_credits(status);
            if (credits_calls != (builds[i] < 7409u && status != 2) ||
                !!(screen_status & IN_SCREEN_ENGINE_CREDIT) != (builds[i] < 7409u))
            {
                abort();
            }
        }

        screen_status = IN_SCREEN_TITLE;
        video_calls = translations = 0;
        return_to_menu();
        if (video_calls != (builds[i] >= 7440u) || translations != 1 || screen_status != IN_SCREEN_MENU)
        {
            abort();
        }
    }
    return 0;
}
'''
        self.assertEqual(native_output(code.replace('@CREDITS@', credits).replace('@MENU@', menu),
                                       data, engine_source=engine), '')

    def test_original_separate_device_mapping_files(self):
        data = {'engine': '7533'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        paths = ('savesettings', 'saveasdefault', 'loadsettings', 'loadfromdefault')
        cases = []
        for operation, name in enumerate(paths):
            routine = function(source, name)
            gate = re.search(r'(?m)^    (if \([^\n]+\))\n    \{\n        obor_device_settings_io\(', routine)
            self.assertIsNotNone(gate)
            cases.append(f'case {operation}: {braced_statement(routine, gate[1])} break;')
        code = r'''
#include "openbor.h"
#include <stdlib.h>

uint32_t obor_profile_build;
static int calls, written, defaults_path;

bool control_uses_device_mappings(void)
{
    return obor_profile_build < 7404u;
}

static void obor_device_settings_io(int write, int defaults)
{
    ++calls;
    written = write;
    defaults_path = defaults;
}

static void dispatch(unsigned operation)
{
    switch (operation)
    {
@DISPATCH@
    }
}

int main(void)
{
    static const unsigned builds[] = {7369, 7391, 7402, 7403, 7404, 7420, 7533};
    for (size_t i = 0; i < sizeof(builds) / sizeof(*builds); ++i)
    {
        obor_profile_build = builds[i];
        for (unsigned operation = 0; operation < 4; ++operation)
        {
            calls = 0;
            dispatch(operation);
            if (calls != (builds[i] < 7403u) ||
                (calls && (written != (operation < 2) || defaults_path != (int)(operation % 2))))
            {
                abort();
            }
        }
    }
    return 0;
}
'''
        self.assertEqual(native_output(code.replace('@DISPATCH@', '\n'.join(cases)), data,
                                       engine_source=engine), '')

    def test_original_hall_of_fame_exit_keys(self):
        data = {'engine': '7533'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        hall = function((engine / 'openbor.c').read_text(), 'hallfame')
        exit_checks = re.search(r'(?m)^        done \|= \(_time[^\n]*\n'
                                r'        done \|= \(bothnewkeys[^;]*;', hall)
        self.assertIsNotNone(exit_checks)
        code = r'''
#include "openbor.h"
#include <stdlib.h>

uint32_t obor_profile_build;

static int should_exit(u32 _time, uint64_t bothnewkeys)
{
    int done = 0;
@EXIT_CHECKS@
    return done != 0;
}

int main(void)
{
    static const unsigned builds[] = {7369, 7391, 7420, 7427, 7428, 7533};
    for (size_t i = 0; i < sizeof(builds) / sizeof(*builds); ++i)
    {
        obor_profile_build = builds[i];
        if (should_exit(0, FLAG_ATTACK) != (builds[i] >= 7428u) ||
            !should_exit(0, FLAG_START) || !should_exit(0, FLAG_ESC) ||
            should_exit(0, FLAG_MOVELEFT) || should_exit(GAME_SPEED * 8, 0) ||
            !should_exit(GAME_SPEED * 8 + 1, 0))
        {
            abort();
        }
    }
    return 0;
}
'''
        self.assertEqual(native_output(code.replace('@EXIT_CHECKS@', exit_checks[0]), data,
                                       engine_source=engine), '')

    def test_original_video_mode_message(self):
        data = {'engine': '7533'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        log_line = re.findall(r'(?m)^        printf\([^;]*Initialized video[^;]*;', source)
        self.assertEqual(len(log_line), 1)
        code = r'''
#include "openbor.h"
#include <stdio.h>
#undef printf

int main(void)
{
    static const unsigned builds[] = {7369, 7391, 7406, 7409, 7420, 7533};
    const struct { int hRes, vRes; } videomodes = {320, 240};
    const int videoMode = 2;
    for (size_t i = 0; i < sizeof(builds) / sizeof(*builds); ++i)
    {
        const unsigned obor_profile_build = builds[i];
@LOG@
    }
    return 0;
}
'''
        observed = native_output(code.replace('@LOG@', log_line[0]), data, engine_source=engine)
        self.assertEqual(observed, ''.join(
            f'Initialized video{"." * n}\t320x240 (Mode: 2)\n\n' for n in (13, 13, 13, 12, 12, 12)))

    def test_original_device_assignment_and_mapping_transactions(self):
        data = {'engine': '7533'}
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / data['engine']))
        source = (engine / 'openbor.c').read_text()
        methods = ('safe_set', 'obor_keyboard_setup_devices', 'keyboard_setup',
                   'obor_assign_input_device', 'obor_menu_input_devices', 'menu_options_input')
        template = Path(__file__).with_name('legacy_device_menu_contract.c.in').read_text()
        code = template.replace('@MENUS@', '\n'.join(function(source, name) for name in methods))
        defaults = ('libretro_default_buttons', 'clearbuttons', 'clearsettings', 'apply_controls')
        code = code.replace('@DEFAULTS@', '\n'.join(function(source, name) for name in defaults))
        with tempfile.TemporaryDirectory(prefix='anybor-device-menu-') as directory:
            code = code.replace('@MAP_PATH@', json.dumps(str(Path(directory) / 'mappings.controls')))
            self.assertEqual(native_output(code, data, engine_source=engine), 'PASS\n')

    def test_native_menu_commit_cancel_and_default_follow_the_rumble_option(self):
        data = load_contract_fixture(FIXTURE)
        self.assertEqual({row['revision'] for row in data['sources']},
                         contract_revisions(data, data['expected_revisions']))
        # The recorded originals are built without SDL, where only builds from 7690
        # have the rumble row; the SDL builds of every revision here show it.
        with_row = next(row['contract'] for row in data['sources'] if row['revision'] >= 7690)
        without_row = next(row['contract'] for row in data['sources'] if row['revision'] < 7690)
        for choice, contract in ((0, with_row), (1, without_row), (-1, without_row)):
            with self.subTest(rumble=choice):
                expected = dict(status='PASS', profiles=[dict(revision=row['revision'],
                    cases=data['contracts'][contract]) for row in data['sources']])
                self.assertEqual(json.loads(native_output(program(data, choice), data)), expected)


    def test_rumble_strength_and_live_stop_across_engine_families(self):
        port = (ROOT / 'src/port/libretro/control.c').read_text()
        glue = (ROOT / 'src/glue/libretro.cpp').read_text()
        first = port.index('static int rumble_ratio[4]')
        last = port.rindex('static int rumble_ratio[4]')
        code = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include "libretro.h"
#define OBOR_MAX_PLAYERS 4
static uint32_t obor_profile_build;
static long g_frame_no;
static bool g_rumble_have = true;
static int32_t g_rumble_mode;
static uint64_t g_rumble_off_at[4];
static struct retro_rumble_interface g_rumble_if;
static int last_strength[2], events;

typedef struct { int deviceID; } s_playercontrols;
static s_playercontrols controls[4];
static s_playercontrols *playercontrolpointers[] = {
    &controls[0], &controls[1], &controls[2], &controls[3]
};
static bool control_uses_device_mappings(void) { return false; }
static bool control_isvaliddevice(int id) { return id >= 0 && id < 4; }

@PORT@
#define p_get_rumble obor_get_rumble
@FRAME@

static bool record(unsigned port, enum retro_rumble_effect effect, uint16_t strength)
{
    assert(port == 0);
    assert(effect == RETRO_RUMBLE_STRONG || effect == RETRO_RUMBLE_WEAK);
    last_strength[effect] = strength;
    ++events;
    return true;
}

static void hit(void)
{
#if OBOR_ENGINE_BUILD >= 5000
    control_rumble(0, 1, 34);
#else
    control_rumble(0, 34);
#endif
    rumble_frame();
}

int main(void)
{
    g_rumble_if.set_rumble_state = record;
#if OBOR_ENGINE_BUILD == 6391
    obor_profile_build = 6228;
    hit();
    assert(!events);
    obor_profile_build = 6229;
#endif
    hit();
#if OBOR_ENGINE_BUILD < 5000
    /* These builds did not vibrate. */
    assert(!events && !g_rumble_off_at[0]);
    return 0;
#endif
    assert(events == 2 && last_strength[0] == UINT16_MAX && last_strength[1] == UINT16_MAX);
    g_frame_no = 1;
    g_rumble_mode = -1;
    hit();
    assert(events == 4 && !last_strength[0] && !last_strength[1]);
    hit();
    assert(events == 4);
    g_rumble_mode = 0;
    hit();
    assert(events == 6 && last_strength[0] == UINT16_MAX && last_strength[1] == UINT16_MAX);
    g_frame_no = 3;
    rumble_frame();
    assert(events == 6);
    g_frame_no = 4;
    rumble_frame();
    assert(events == 8 && !last_strength[0] && !last_strength[1]);
    return 0;
}
"""
        for build in ('4432', '6391', '7142', '7533', '8028'):
            with self.subTest(build=build):
                if build == '8028':
                    events = port[first:port.index('\n#else\n', first)]
                else:
                    events = port[last:port.rindex('#endif /* OBOR_ENGINE_BUILD')]
                source = code.replace('@PORT@', events).replace('@FRAME@', function(glue, 'rumble_frame'))
                self.assertEqual(native_output(source, {'engine': build},
                    extra_includes=(ROOT / 'src/third_party',)), '')


class ClassicControlMenuContracts(unittest.TestCase):
    def check_control_menu(self, engine_id):
        data = load_contract_fixture(FIXTURE.with_name('classic-control-menu-contracts.json'))
        rows = [row for row in data['sources'] if row['engine'] == engine_id]
        revisions = [row['revision'] for row in rows]
        self.assertEqual(revisions, sorted(contract_revisions(data, data['expected_revisions'][engine_id])))
        engine = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines' / engine_id))
        source = (engine / 'openbor.c').read_text(encoding='latin-1')
        fields = ('revision', 'has_default', 'has_default_keyboard', 'label_input_length',
                  'label_display_length', 'stretch_default')
        values = dict(MENU=function(source, 'keyboard_setup'),
                      TRANSLATE=function(source, 'translate_SDID'),
                      DEFAULTS=function(source, 'clearbuttons') if engine_id == '6391' else '',
                      CLEAR_SETTINGS=function(source, 'clearsettings'),
                      ROWS=',\n'.join('{' + ','.join(str(row[k]) for k in fields) + '}' for row in rows))
        template = Path(__file__).with_name('classic_control_menu_contract.c.in').read_text()
        code = re.sub(r'@([A-Z_]+)@', lambda match: values[match[1]], template)
        output = native_output(code, {'engine': engine_id}, engine_source=engine,
                               extra_cflags=('-DLINUX=1', '-fgnu89-inline'))
        self.assertEqual([int(line) for line in output.splitlines()], revisions)

    def test_4432_control_menu(self):
        self.check_control_menu('4432')

    def test_6391_control_menu(self):
        self.check_control_menu('6391')


if __name__ == '__main__':
    unittest.main()
