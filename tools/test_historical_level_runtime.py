"""Probe literal and computed level properties with the actual variant union.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 retrodiv <retrodiv@proton.me>
"""
from contract_fixtures import load_contract_fixture, contract_profiles, contract_revisions
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest
from test_historical_player import function
from native_sanitizers import sanitizer_environment
from native_allocation_policy import bind_named_allocation_support

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
ENGINE = Path(os.environ.get('OBOR_HISTORICAL_ENGINE', ROOT / 'src/engines/3842'))
PROFILES = (3780, 3783, 3787, 3789, 3792, 3793, 3797, 3805, 3814, 3818,
            3819, 3820, 3821, 3822, 3824, 3826, 3829, 3831, 3837, 3839, 3842)


def motion_phase_program(source, revision):
    from test_early_jump_walkoff import braced_statement
    animation = function(source, 'update_animation')
    platform = re.search(r'if\((?:!obor_motion_after_update\(\) && )?other && other != self\s*\)',
                         animation)
    if 'static void obor_apply_entity_motion(' in source:
        motion = function(source, 'obor_motion_after_update')
        post = '\n'.join(function(source, method) for method in
                         ('obor_apply_entity_motion', 'obor_entity_post_update', 'obor_finish_entity_tick'))
    elif 'static void _domove(' in source:
        motion = ''
        post = function(source, '_domove') + function(source, 'ent_post_update')
    else:
        motion = post = ''
    values = dict(MOTION=motion, POST=post, LINK=function(source, 'check_link_move'),
                  AI=function(source, 'check_ai'), ARRANGE=function(source, 'arrange_ents'),
                  UPDATE=function(source, 'update_ents'),
                  FRAME=braced_statement(function(source, 'update_frame'), 'if(level && (anim->move || anim->movez))'),
                  PLATFORM_ANIMATION=braced_statement(animation, platform[0]) if platform else '',
                  REVISION=str(revision))
    template = Path(__file__).with_name('entity_motion_phase_contract.c.in').read_text()
    return re.sub(r'@([A-Z_]+)@', lambda token: values[token[1]], template)


def motion_coefficients_program(source, revision):
    gravity = function(source, 'check_gravity')
    pause = function(source, 'do_attack')
    arrow = function(source, 'arrow_move')
    star = function(source, 'star_move')
    biker = function(source, 'biker_takedamage')

    def pause_update(actor):
        timeline = re.findall(r'(?m)^.*\b' + actor + r'->(?:toss_time|nextmove|nextanim|nextthink)'
                              r'\s*\+= attack->pause_add;[^\n]*', pause)
        if len(timeline) not in (3, 4):
            raise ValueError('Expected the complete native impact clock update')
        return '\n'.join(timeline)

    def projectile_speed(method):
        code = function(source, method)
        return re.search(r'(?m)^\s*e->autokill = e->modeldata.nomove;'
                         r'(?:\n[ \t]*(?:if\(obor_motion_after_update\(\)\) )?'
                         r'e->modeldata.speed \*= 2;)?', code)[0]

    cadence = []
    cadence_checks = []
    for index, method in enumerate(('biker_move', 'arrow_move', 'bomb_move', 'star_move', 'biker_takedamage')):
        clock = re.search(r'(?m)^\s*(?:if\(!obor_motion_after_update\(\)\) )?'
                          r'self->nextthink = time \+ THINK_SPEED(?: / 2)?;', function(source, method))
        cadence.append(f'static void cadence_{index}(void) {{ {clock[0] if clock else ""} }}')
        cadence_checks.append(f'target.nextthink = 0; cadence_{index}(); '
                              f'printf("{"," if index else ""}%u", target.nextthink);')
    values = dict(
        MOTION=function(source, 'obor_motion_after_update') if 'static int obor_motion_after_update(' in source else '',
        TRAP=function(source, 'trap_think'), STEAMER=function(source, 'steamer_think'), BIKE=function(source, 'bike_crash'),
        GRAVITY=gravity[gravity.index('// gravity, antigravity factors'):gravity.index('fmin =')],
        TOSS_TIME=re.search(r'self->toss_time = time \+ [^;]+;', gravity)[0],
        SELF_PAUSE=pause_update('self'), OTHER_PAUSE=pause_update('e'),
        ARROW=arrow.split('self->projectile = 0;', 1)[1].split('self->modeldata.no_adjust_base = 0;', 1)[0],
        STAR=star.split('self->projectile = 0;', 1)[1].split('set_fall(', 1)[0],
        KNIFE_SPEED=projectile_speed('knife_spawn'), BOMB_SPEED=projectile_speed('bomb_spawn'),
        STAR_LAUNCH=re.search(r'e->xdir = [^;]+;', function(source, 'star_spawn'))[0],
        DRIVER=re.search(r'if\(self->takedamage\) self->takedamage\([^;]+;', biker.split('drop_driver(self)', 1)[1])[0],
        CADENCE='\n'.join(cadence), CADENCE_CHECKS='\n'.join(cadence_checks), REVISION=str(revision))
    template = Path(__file__).with_name('entity_motion_coefficients_contract.c.in').read_text()
    return re.sub(r'@([A-Z_]+)@', lambda token: values[token[1]], template)


class ForwardMotionPhaseContracts(unittest.TestCase):
    def test_native_tick_grab_and_platform_displacement(self):
        from test_historical_common_think import native_output
        fixture = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                        'profile-3842-motion-phase.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        engine = ROOT / 'src/engines' / fixture['engine']
        source = (engine / 'openbor.c').read_text(encoding='latin1')
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        for profile in contract_profiles(fixture, profiles):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and revision >= 3880:
                self.assertIn(revision, revisions)
        for row in rows:
            with self.subTest(revision=row['revision']):
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
                actual = native_output(motion_phase_program(source, row['revision']), fixture,
                                       extra_cflags=('-fgnu89-inline',))
                expected = fixture['observations'][row['observations']]
                self.assertEqual([json.loads(line) for line in actual.splitlines()], expected)

    def test_native_gravity_impact_and_projectile_values(self):
        from test_historical_common_think import native_output
        fixture = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                        'profile-3842-motion-phase.json')
        engine = ROOT / 'src/engines' / fixture['engine']
        source = (engine / 'openbor.c').read_text(encoding='latin1')
        for row in fixture['sources']:
            with self.subTest(revision=row['revision']):
                actual = native_output(motion_coefficients_program(source, row['revision']), fixture,
                                       extra_cflags=('-fgnu89-inline',))
                self.assertEqual(json.loads(actual), fixture['coefficients'][row['coefficients']])


def draw_script_program(source, revision):
    values = {
        'REVISION': str(revision),
        'DISPLAY': function(source, 'display_ents'),
        'CALLBACK': function(source, 'execute_ondraw_script') if 'void execute_ondraw_script(' in source else '',
        'CLIP': '\n'.join(function(source, name) for name in
                          ('obor_model_clip_coordinate', 'obor_model_clip_screen'))
                if 'void obor_model_clip_screen(' in source else '',
    }
    template = Path(__file__).with_name('entity_draw_script_contract.c.in').read_text()
    return re.sub(r'@([A-Z_]+)@', lambda token: values[token[1]], template)


class ForwardDrawScriptContracts(unittest.TestCase):
    def test_native_draw_script_order_and_local_self(self):
        from test_historical_common_think import native_output
        fixture = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                        'profile-3842-draw-script.json')
        engine = ROOT / 'src/engines' / fixture['engine']
        source = (engine / 'openbor.c').read_text(encoding='latin1')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(revisions), len(rows))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        for profile in contract_profiles(fixture, profiles):
            revision = int(profile.get('revision', profile['build']))
            if profile['engine'] == fixture['engine'] and revision >= min(revisions):
                self.assertIn(revision, revisions)
        for row in rows:
            with self.subTest(revision=row['revision']):
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
                self.assertRegex(row['source_sha256'], r'^[0-9a-f]{64}$')
                actual = native_output(draw_script_program(source, row['revision']), fixture,
                                       extra_cflags=('-fgnu89-inline',))
                self.assertEqual(json.loads(actual), fixture['observations'][row['observations']])


class ForwardUpdatePhaseContracts(unittest.TestCase):
    def test_input_clock_scrolling_and_status_update_order(self):
        from test_historical_behavior import native
        engine = ROOT / 'src/engines/3842'
        core = (engine / 'openbor.c').read_text()
        header = (engine / 'openbor.h').read_text()
        definitions = '\n'.join(re.search(r'^#define\s+' + name + r'\s+\d+', header, re.M)[0]
                                for name in ('GAME_SPEED', 'MAX_SPECIAL_INPUTS'))
        self.assertIn('#ifndef DISABLE_MOVIE\n#define DISABLE_MOVIE\n#endif', core)
        update = function(core, 'update')
        prefix = update[:update.index('\n\tif(!ingame)')]
        tail = update[update.index('\nupdate_done:'):]
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        revisions = {int(p.get('revision', p['build'])) for p in profiles
                     if p['engine'] == '3842'} | {3866, 3867, 3868}
        code = r'''
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

#define DISABLE_MOVIE 1
@DEFINITIONS@
#define MAX_PLAYERS 4
#define FLAG_MOVELEFT 1
#define FLAG_MOVERIGHT 2
#define FLAG_BACKWARD 4
#define FLAG_FORWARD 8
typedef uint32_t u32;
typedef struct {u32 keyflags,newkeyflags;} controls;
typedef struct {u32 movetime;int direction;} entity;
typedef struct {
    u32 releasekeys,keys,newkeys,playkeys,combokey[MAX_SPECIAL_INPUTS],inputtime[MAX_SPECIAL_INPUTS];
    int joining,credits,combostep;
    entity *ent;
} s_player;
typedef struct {int noslow,settime,type;} level_state;
static level_state scene;
static level_state *level = &scene;
static int current_level = 2;
static s_player player[MAX_PLAYERS];
static controls control[MAX_PLAYERS];
static controls *playercontrolpointers[] = {control,control+1,control+2,control+3};
static int pause,alwaysupdate,selectScreen,level_completed,tospeedup,freezeall,noshare,credits;
static int slowmotion[3];
static u32 time,newtime,interval,timeleft,bothkeys,bothnewkeys;
static uint32_t obor_profile_build;
static unsigned reading;
static char trace[96];
static unsigned length;
static int screen;
#define vscreen (&screen)
static void mark(char code)
{
    assert(length + 1 < sizeof(trace));
    trace[length++] = code;
    trace[length] = 0;
}

/* Nobody waits to start in this update-order contract. */
static int obor_arcade_waiting(int p) { (void)p; return 0; }

static unsigned timer_getinterval(int speed)
{
    assert(speed == GAME_SPEED);
    mark('T');
    return reading;
}

static unsigned obor_play_interval(unsigned speed, int level_index)
{
    assert(level_index == (level ? current_level : -1));
    return timer_getinterval(speed);
}

static void control_update(controls **ports, int count)
{
    assert(ports == playercontrolpointers && count == MAX_PLAYERS);
    mark('I');
}

static void execute_updatescripts(void)
{
    assert(newtime == (obor_profile_build < 3867 ? 0 : 777));
    mark('U');
}

static void execute_keyscripts(void) { assert(newtime == 0); mark('K'); }
static void update_scroller(void) { mark('S'); }
static void update_scrolled_bg(void) { mark('B'); }
static void updatestatus(void) { mark('H'); }
static void update_ents(void) { mark('E'); }
static void time_over(void) { assert(0); }
static void clearscreen(int *buffer) { assert(buffer == vscreen); mark('C'); }
static void draw_scrolled_bg(void) { mark('D'); }
static void predrawstatus(void) { mark('P'); }
static void drawstatus(void) { mark('R'); }
static void draw_textobjs(void) { mark('X'); }
static void vga_vwait(void) { mark('V'); }
static void video_copy_screen(int *buffer) { assert(buffer == vscreen); mark('F'); }
static void spriteq_clear(void) { mark('Q'); }
static void check_music(void) { mark('G'); }
static void sound_update_music(void) { mark('M'); }
@SAMPLE@
@INPUT@
@UPDATE@

static void check(unsigned delta, int type, const char *expected)
{
    freezeall = 1;
    scene.type = type;
    reading = delta;
    time = 20;
    newtime = 777;
    length = trace[0] = 0;
    update(1, 1);
    if(strcmp(trace, expected))
    {
        fprintf(stderr, "update order profile=%u delta=%u type=%d actual=%s expected=%s\n",
                obor_profile_build, delta, type, trace, expected);
        assert(0);
    }
    assert(time == 20 + delta);
    assert(newtime == (obor_profile_build == 3867 && delta == 0 ? 777 : time));
}

int main(void)
{
    const unsigned revisions[] = {@REVISIONS@};
    for(unsigned i = 0; i < sizeof(revisions)/sizeof(*revisions); ++i)
    {
        obor_profile_build = revisions[i];
        int per_tick = obor_profile_build >= 3867;
        check(2, 1, per_tick ? "TIUKSBHESBHECDPRXVFQGM" : "ITUKSESECBHDPRXVFQGM");
        check(2, 2, per_tick ? "TIUKSBESBECDXVFQGM" : "ITUKSESECBDXVFQGM");
        check(0, 1, obor_profile_build == 3867 ? "TVFQGM" :
                      per_tick ? "TIUKCDPRXVFQGM" : "ITUKCBHDPRXVFQGM");
    }
    return 0;
}
'''
        native(code.replace('@SAMPLE@', function(core, 'sample_update_interval'))
                   .replace('@INPUT@', function(core, 'inputrefresh'))
                   .replace('@UPDATE@', prefix + tail)
                   .replace('@DEFINITIONS@', definitions)
                   .replace('@REVISIONS@', ','.join(map(str, sorted(revisions)))))


class PanelOptionalContracts(unittest.TestCase):
    def test_native_optional_layers_continue_at_the_own_boundary(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-panel-optionals-contracts.json')
        rows = data['sources']
        revisions = {r['revision'] for r in rows}
        self.assertEqual(revisions, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(data['boundary_controls']) <= revisions)
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        load = function(core, 'load_level')
        start = load.index('case CMD_LEVEL_PANEL:')
        end = load.index('case CMD_LEVEL_', start+len('case CMD_LEVEL_PANEL:'))
        plain = re.findall(r'const s_drawmethod plainmethod\s*=\s*{[^;]+;', core)
        self.assertEqual(len(plain), 1)
        depth = []
        for name in ('PLAYER_MIN_Z', 'PLAYER_MAX_Z'):
            declaration = re.findall(r'(?m)^int\s+'+name+r'\s*=\s*[^;]+;', core)
            self.assertEqual(len(declaration), 1)
            depth.append(declaration[0])
        values = dict(PLAIN=plain[0], DEPTH='\n'.join(depth), CASE=load[start:end],
                      PROFILES=','.join(str(r['revision'])+'u' for r in rows),
                      CASES=',\n'.join('{'+','.join(str(c[k]) for k in data['case_fields'])+'}'
                                        for c in data['cases']))
        text = Path(__file__).with_name('panel_optionals_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], results=data['contracts'][row['contract']]))


class RangeHitContracts(unittest.TestCase):
    def test_native_equal_range_and_hit_depth_endpoints(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-range-hit-contracts.json')
        rows = data['sources']
        revisions = {r['revision'] for r in rows}
        self.assertEqual(revisions, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(revisions), len(rows))
        self.assertTrue(set(data['boundary_controls']) <= revisions)
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        load = function(core, 'load_cached_model')
        start = load.index('case CMD_MODEL_RANGE:')
        values = dict(CASE=load[start:load.index('case CMD_MODEL_RANGEZ:', start)],
                      FUNCTIONS='\n'.join(function(core, name) for name in ('diff', 'checkhit')),
                      PROFILES=','.join(str(r['revision'])+'u' for r in rows))
        for name in ('range', 'hit'):
            values[name.upper()+'_CASES'] = ',\n'.join('{'+','.join(str(c[k]) for k in
                data[name+'_fields'])+'}' for c in data[name+'_cases'])
        text = Path(__file__).with_name('range_hit_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], **data['contracts'][row['contract']]))


class FrontpanelNormalization(unittest.TestCase):
    def test_native_panel_dimensions_and_vertical_frontpanel_ratio(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-frontpanel-normalization-contracts.json')
        rows = data['sources']
        revisions = {r['revision'] for r in rows}
        self.assertEqual(revisions, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(revisions), len(rows))
        self.assertTrue(set(data['boundary_controls']) <= revisions)
        load = function((ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text(), 'load_level')
        start = load.index('case bgt_panel:')
        values = dict(REGION=load[start:load.index('case bgt_background:', start)],
                      PROFILES=','.join(str(r['revision'])+'u' for r in rows),
                      CASES=',\n'.join('{'+','.join(str(c[k]) for k in data['case_fields'])+'}'
                                        for c in data['cases']))
        text = Path(__file__).with_name('frontpanel_normalization_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], results=data['contracts'][row['contract']]))


class LevelLifecycleContracts(unittest.TestCase):
    def test_3842_joining_reset_credits_and_shutdown(self):
        from test_historical_behavior import native
        source = (ROOT / 'src/engines/3842/openbor.c').read_text()
        credits = function(source, 'display_credits')
        first = credits.index('if(savedata.logo != 1) return;')
        last = credits.index('bothnewkeys = 0;', first)
        shutdown = function(source, 'shutdown')
        shutdown = shutdown[shutdown.index('freeModelList();'):shutdown.index('freefilenamecache();')
                            + len('freefilenamecache();')]
        play = function(source, 'playlevel')
        first_player = play.index('for(i=0; i<levelsets[current_set].maxplayers; i++)',
                                  play.index('type = level->type;'))
        last_player = play.index('//execute a script when level started', first_player)
        profiles = json.loads((ROOT / 'src/pin.json').read_text())['profiles']
        revisions = {int(p.get('revision', p['build'])) for p in profiles
                     if p['engine'] == '3842'} | {3844, 3845, 3862, 3863, 3875, 3876}
        program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static uint32_t obor_profile_build;
static struct { int logo; } savedata;
static char trace[16];
static unsigned length;
static int *savelevel;

static void record(char value)
{
    assert(length + 1 < sizeof(trace));
    trace[length++] = value;
    trace[length] = 0;
}

static void fade_out(int sound, int duration) { assert(!sound && !duration); record('F'); }
static void kill_all(void) { record('K'); }
static void unload_level(void) { record('L'); }
static void unload_background(void) { record('B'); }
static void freeModelList(void) { record('M'); }
static void freefilenamecache(void) { record('N'); }
static void release_save(int *slot) { assert(slot == savelevel); record('S'); free(slot); }
static void credits_prefix(void) { @CREDITS@ }
#define free release_save
static void shutdown_resources(void) { @SHUTDOWN@ }
#undef free

typedef struct { int rush[2]; } entity;
typedef struct {
    int lives, newkeys, playkeys, weapnum, joining;
    char name[8];
    entity *ent;
} Player;
static Player player[2];
static entity actor;
static struct { int maxplayers; } levelsets[] = {{2}};
typedef struct { int setweap; } Level;
static Level scene = {7}, *level = &scene;
static int current_set;
static void spawnplayer(int player_index)
{
    assert(player_index == 0);
    player[player_index].ent = &actor;
    record('P');
}

static void level_players(void) { int i; @PLAYERS@ }

int main(void)
{
    const unsigned revisions[] = {@REVISIONS@};
    for(unsigned p = 0; p < sizeof(revisions)/sizeof(*revisions); ++p)
    {
        obor_profile_build = revisions[p];
        length = trace[0] = 0;
        savedata.logo = 0;
        credits_prefix();
        assert(length == 0);
        savedata.logo = 1;
        credits_prefix();
        assert(!strcmp(trace, obor_profile_build >= 3876 ? "FKLB" : "FB"));

        length = trace[0] = 0;
        savelevel = malloc(sizeof(*savelevel));
        assert(savelevel);
        shutdown_resources();
        assert(!savelevel && !strcmp(trace, "MSN"));
        length = trace[0] = 0;
        shutdown_resources();
        assert(!strcmp(trace, "MN"));

        length = trace[0] = 0;
        player[0] = (Player){.lives=1,.newkeys=3,.playkeys=5,.joining=1,.name="player"};
        player[1] = (Player){.lives=2,.joining=1};
        actor.rush[1] = 17;
        level_players();
        assert(!strcmp(trace, "P") && player[0].ent == &actor && actor.rush[1] == 0);
        assert(player[0].newkeys == 0 && player[0].playkeys == 0 && player[0].weapnum == 7);
        assert(player[0].joining == (obor_profile_build < 3845));
        assert(!player[1].ent && player[1].joining == 1);
    }
    return 0;
}
'''
        native(program.replace('@CREDITS@', credits[first:last]).replace('@SHUTDOWN@', shutdown)
                      .replace('@PLAYERS@', play[first_player:last_player])
                      .replace('@REVISIONS@', ','.join(map(str, sorted(revisions)))))

    def test_native_playable_resets_offsets_and_level_exit_order(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-level-lifecycle-contracts.json')
        rows = data['sources']
        revisions = {r['revision'] for r in rows}
        self.assertEqual(revisions, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(data['boundary_controls']) <= revisions)
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        load = function(core, 'load_level')
        calls = [line.strip() for line in load.splitlines() if 'reset_playable_list(1);' in line]
        self.assertEqual(len(calls), 1)
        unload = function(core, 'unload_level').removesuffix('\n')
        tail = unload[unload.index('cameratype = 0;'):unload.rindex('}')]
        play = function(core, 'playlevel')
        start = play.rindex('if(!musicoverlap)')
        end = play.index('unload_level();', start) + len('unload_level();')
        values = dict(RESET=function(core, 'reset_playable_list'), LOAD=calls[0],
                      UNLOAD=tail, AUDIO=play[start:end],
                      PROFILES=','.join(str(r['revision'])+'u' for r in rows))
        text = Path(__file__).with_name('level_lifecycle_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], **data['contracts'][row['contract']]))


class ScrollLimitContracts(unittest.TestCase):
    def test_native_scroll_defaults_and_rocking_camera_margin(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / 'profile-scroll-limit-contracts.json')
        rows = data['sources']
        self.assertEqual({r['revision'] for r in rows}, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(data['boundary_controls']) <= {r['revision'] for r in rows})
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        load = function(core, 'load_level')
        start = load.index('case CMD_LEVEL_SCROLLZ:')
        case = load[start:load.index('case CMD_LEVEL_BLOCKADE:', start)]
        camera = re.findall(r'if\(advancey > panel_height[^\n]+\n\s*if\(advancey < 0\) advancey = 0;',
                            function(core, 'update_scroller'))
        self.assertEqual(len(camera), 1)
        values = dict(CASE=case, CAMERA=camera[0], PROFILES=','.join(str(r['revision'])+'u' for r in rows))
        for name in ('parser', 'camera'):
            values[name.upper()+'_CASES'] = ',\n'.join('{'+','.join(str(c[k]) for k in
                data[name+'_fields'])+'}' for c in data[name+'_cases'])
        text = Path(__file__).with_name('scroll_limit_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], **data['contracts'][row['contract']]))


class HudFpsContracts(unittest.TestCase):
    def test_native_fps_text_matches_own_minimum_width(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') / 'profile-hud-fps-contracts.json')
        rows = data['sources']
        self.assertEqual({r['revision'] for r in rows}, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(data['boundary_controls']) <= {r['revision'] for r in rows})
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        values = dict(PROFILES=','.join('{%du,%d}' % (r['revision'],
            r['native_owner']=='obor_legacy_predrawstatus') for r in rows),
            VALUES=','.join(map(str, data['fps_values'])))
        for key, name in [('LEGACY_CALL', 'obor_legacy_predrawstatus'), ('CURRENT_CALL', 'predrawstatus')]:
            calls = [line.strip() for line in function(core, name).splitlines()
                     if 'font_printf' in line and 'FPS:' in line]
            self.assertEqual(len(calls), 1)
            values[key] = calls[0]
        text = Path(__file__).with_name('hud_fps_contract.c.in').read_text()
        for key, value in values.items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], results=data['contracts'][row['contract']]))


class OffscreenLossContracts(unittest.TestCase):
    def test_native_depth_projection_and_termination_callback(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-offscreen-loss-contracts.json')
        rows = data['sources']
        self.assertEqual({r['revision'] for r in rows}, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(data['boundary_controls']) <= {r['revision'] for r in rows})
        core = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        body = function(core, 'check_lost')
        declaration = re.findall(r'int osk = [^;]+;', body)
        default = re.findall(r'(?m)^static int DEFAULT_OFFSCREEN_KILL\s*=\s*[^;]+;', core)
        self.assertEqual(len(declaration), 1)
        self.assertEqual(len(default), 1)
        region = body[body.index('if((self->z'):body.index('// fall in to a pit')]
        text = Path(__file__).with_name('offscreen_loss_contract.c.in').read_text()
        for key, value in dict(DEFAULT_DECLARATION=default[0], DECLARATION=declaration[0], REGION=region,
                              PROFILES=','.join(str(r['revision'])+'u' for r in rows),
                              CASES=',\n'.join('{'+','.join(str(c[k]) for k in data['case_fields'])+'}'
                                              for c in data['cases'])).items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(len(actual), len(rows))
        for row, result in zip(rows, actual):
            with self.subTest(revision=row['revision']):
                self.assertEqual(result, dict(revision=row['revision'], results=data['contracts'][row['contract']]))


class NullableLevelBackground(unittest.TestCase):
    def test_native_background_copy_and_missing_background(self):
        from test_historical_common_think import native_output
        data = load_contract_fixture(Path(__file__).with_name('fixtures') /
                                     'profile-level-background-guard-contracts.json')
        rows = data['sources']
        self.assertEqual({r['revision'] for r in rows}, contract_revisions(data, data['expected_revisions']))
        self.assertEqual(len(rows), len({r['revision'] for r in rows}))
        self.assertTrue(set(data['boundary_controls']) <= {r['revision'] for r in rows})
        source = (ROOT / 'src/engines' / data['engine'] / 'openbor.c').read_text()
        load = function(source, 'load_level')
        blocks = re.findall(r'if\(level->background\)\s*\{\s*'
                            r'__realloc\(level->layersref,level->numlayersref\);[\s\S]*?\}', load)
        self.assertEqual(len(blocks), 1)
        text = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "openbor.h"
#undef printf
#undef assert
uint32_t obor_profile_build;
#define assert(c) do {if(!(c)){fprintf(stderr,"Background copy revision=%u line=%d\n",obor_profile_build,__LINE__);abort();}}while(0)
static s_level storage,*level=&storage;
@ENCODE@
@DECODE@
static void append_background(void){@BLOCK@}
int main(void){
 const unsigned profiles[]={@PROFILES@};
 for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p){
  obor_profile_build=profiles[p];
  for(int count=0;count<3;++count)for(int present=0;present<2;++present){
   memset(level,0,sizeof(*level));s_layer background;memset(&background,0,sizeof(background));
   background.width=917;background.height=71;background.xratio=1.25f;background.z=-3;
   if(count){level->layersref=calloc((size_t)count,sizeof(*level->layersref));assert(level->layersref);}
   for(int i=0;i<count;++i){level->layersref[i].width=100+i;level->layersref[i].height=200+i;}
   level->numlayersref=count;level->background=present?&background:NULL;
   s_layer *before=level->layersref;append_background();
   assert(level->numlayersref==count+present);
   for(int i=0;i<count;++i)assert(level->layersref[i].width==100+i && level->layersref[i].height==200+i);
   if(present){
    assert(!memcmp(level->layersref+count,&background,sizeof(background)));
    assert(obor_layer_decode(level,level->background)==level->layersref+count);
   }else assert(!level->background && level->layersref==before);
   free(level->layersref);level->layersref=NULL;
  }
  printf("{\"revision\":%u,\"present_cases\":3,\"missing_cases\":3}\n",obor_profile_build);
 }
 return 0;
}
'''
        for key, value in dict(ENCODE=function(source, 'obor_layer_encode'),
                               DECODE=function(source, 'obor_layer_decode'), BLOCK=blocks[0],
                               PROFILES=','.join(str(r['revision'])+'u' for r in rows)).items():
            text = text.replace('@'+key+'@', value)
        self.assertIsNone(re.search(r'@[A-Z_]+@', text))
        actual = [json.loads(line) for line in native_output(text, data).splitlines()]
        self.assertEqual(actual, [dict(revision=r['revision'], present_cases=3, missing_cases=3) for r in rows])


def level_runtime_program(script, header, variants, utils, profiles, original=False):
    """Use an engine's own API bodies; private oracles can supply upstream blobs.

    The cache has authored entries with controlled indices. Allocation ownership
    is observed through collect calls; no engine allocator or game is required.
    """
    records = []
    for name, alias in (('VariantType', 'VARTYPE'), ('ScriptVariant', 'ScriptVariant')):
        start = header.index('typedef ' + ('enum ' if name == 'VariantType' else 'struct ') + name)
        end = re.search(r'\}\s*' + alias + r'\s*;', header[start:])
        if end is None:
            raise AssertionError('Missing complete native type ' + name)
        records.append(header[start:start + end.end()])
    declarations = []
    enum_names = ['levelproperty_enum', 'drawmethod_enum']
    if 'enum basemap_enum {' in script:
        enum_names.append('basemap_enum')
    for name in enum_names:
        start = script.index('enum ' + name)
        declarations.append(script[start:script.index('};', start) + 2])
    start = script.index('#define MAPSTRINGS(')
    macro = script[start:script.index('\n\n', start)]
    helper_names = ('obor_level_property_native', 'obor_getlevelproperty_before_mapper',
                    'obor_changelevelproperty_before_mapper')
    helpers = '' if original else '\n'.join(function(script, name) for name in helper_names
        if re.search(r'(?m)^static[^\n]*\b' + name + r'\(', script))
    methods = '\n'.join(function(script, name) for name in (
        'mapstrings_levelproperty', 'mapstrings_drawmethodproperty',
        'openbor_getlevelproperty', 'openbor_changelevelproperty'))
    if 'change_level_basemap(' in methods:
        helpers += ('\nstatic int change_level_basemap(ScriptVariant **args, int count)\n'
                    '{ (void)args; (void)count; abort(); }\n')
    converters = '\n'.join(function(variants, name) for name in (
        'ScriptVariant_ChangeType', 'ScriptVariant_IntegerValue', 'ScriptVariant_DecimalValue'))
    lowering = function(script, 'Script_GetStringMapFunction')
    for name in ('getlevelproperty', 'changelevelproperty'):
        if re.search(r'functionRef\s*==\s*\(\(void\*\)openbor_' + name +
                     r'\)\)\s*return\s*\(void\*\)mapstrings_levelproperty', lowering) is None:
            raise AssertionError('Compiler literal mapper changed for ' + name)
    return r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
typedef int32_t LONG;
typedef double DOUBLE;
typedef void VOID;
typedef int HRESULT;
#define S_OK 0
#define E_FAIL (-1)
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define stricmp strcasecmp
RECORDS
static uint32_t obor_profile_build;
static char *cache[64];
static int collects;
static char *StrCache_Get(int index) { assert(index>=0 && index<64 && cache[index]); return cache[index]; }
static void StrCache_Collect(int index) { assert(index>=0 && index<64 && cache[index]); ++collects; }
static int StrCache_Pop(void) { abort(); }
CONVERTERS
void ScriptVariant_ToString(ScriptVariant *v,char *out) {
    if(v->vt==VT_STR) snprintf(out,64,"%s",StrCache_Get(v->strVal));
    else snprintf(out,64,"<type %d>",v->vt);
}
SEARCH
MACRO
#define __reallocto(P,OLD,N) do { assert((N)>=(OLD) && (N)<=4); \
    (P)=realloc((P),(N)*sizeof(*(P))); assert(P); \
    memset((P)+(OLD),0,((N)-(OLD))*sizeof(*(P))); } while(0)
typedef struct { int rocking,type,cameraxoffset,camerazoffset,quake;
    float bgspeed,scrollspeed,gravity,maxfallspeed,maxtossspeed;
    int numholes,numwalls; float (*holes)[7],(*walls)[8]; } Level;
static Level storage,*level=&storage;
DECLARATIONS
HELPERS
METHODS
static ScriptVariant integer(int value) { ScriptVariant v={0};v.vt=VT_INTEGER;v.lVal=value;return v; }
static ScriptVariant string(int index,char *text) { ScriptVariant v={0};v.vt=VT_STR;v.strVal=index;cache[index]=text;return v; }
static void reset(void) {
    free(storage.holes);free(storage.walls);memset(&storage,0,sizeof(storage));
    storage.bgspeed=21;storage.cameraxoffset=22;storage.camerazoffset=23;
    storage.gravity=24.5f;storage.maxfallspeed=25.5f;storage.maxtossspeed=26.5f;
    storage.quake=27;storage.scrollspeed=28.5f;storage.rocking=29;storage.type=30;
    collects=0;
}
static void trace(const char *name,int hr,ScriptVariant *out,ScriptVariant *a) {
    printf("LEVEL_RUNTIME %u %s hr=%d out=%d type=%d value=%.2f quake=%d bg=%.2f a0=%d/%d a1=%d/%d collects=%d\n",
        obor_profile_build,name,hr,out!=NULL,out?(int)out->vt:-1,
        out?(out->vt==VT_DECIMAL?out->dblVal:(double)out->lVal):0,
        storage.quake,storage.bgspeed,(int)a[0].vt,a[0].lVal,(int)a[1].vt,a[1].lVal,collects);
}
static void exercise(unsigned profile) {
    obor_profile_build=profile;
    ScriptVariant a[10],result,*out,*v[10];
    for(int i=0;i<10;++i) {a[i]=integer(0);v[i]=a+i;}
    /* Compiler literals map property zero before runtime, in every build. */
    reset();a[0]=string(40,"quake");mapstrings_levelproperty(v,1);
    assert(a[0].vt==VT_INTEGER && a[0].lVal==7 && collects==1);
    result=integer(111);out=&result;
    int hr=openbor_getlevelproperty(v,&out,1);
    assert(hr==S_OK && out==&result && out->vt==VT_INTEGER && out->lVal==27);
    trace("literal_get",hr,out,a);
    /* A computed name retains its cache index before the getter repair. */
    reset();a[0]=string(0,"quake");result=integer(111);out=&result;
    hr=openbor_getlevelproperty(v,&out,1);
    assert(hr==S_OK && out==&result && out->lVal==(profile<3820?21:27));
    assert(a[0].vt==(profile<3820?VT_STR:VT_INTEGER));
    trace("computed_get_low_cache",hr,out,a);
    reset();a[0]=string(40,"quake");result=integer(111);out=&result;
    hr=openbor_getlevelproperty(v,&out,1);
    assert(profile<3820?(hr==E_FAIL && out==NULL):(hr==S_OK && out->lVal==27));
    trace("computed_get_high_cache",hr,out,a);
    /* Even the repaired mapper leaves unknown text in the union. Its safe
       scalar cache-index alias was observable in the original API. */
    reset();a[0]=string(0,"unknown");result=integer(111);out=&result;
    hr=openbor_getlevelproperty(v,&out,1);
    assert(hr==S_OK && out && out->lVal==21 && a[0].vt==VT_STR);
    trace("unmapped_get_low_cache",hr,out,a);
    reset();a[0]=string(40,"unknown");result=integer(111);out=&result;
    hr=openbor_getlevelproperty(v,&out,1);assert(hr==E_FAIL && out==NULL);
    trace("unmapped_get_high_cache",hr,out,a);
    /* The old drawmethod mapper consumes parameter ONE, not the selector.
       An extra getter argument is therefore mutated even when not used. */
    reset();a[0]=integer(7);a[1]=string(41,"alpha");result=integer(111);out=&result;
    hr=openbor_getlevelproperty(v,&out,2);
    assert(hr==S_OK && out && out->lVal==27);
    assert(a[1].vt==(profile<3820?VT_INTEGER:VT_STR));
    trace("getter_second_argument",hr,out,a);
    /* A literal selector remains valid, but a computed setter value can be
       converted by the wrong mapper until the distinct 3821 repair. */
    reset();a[0]=string(40,"quake");a[1]=string(41,"alpha");mapstrings_levelproperty(v,2);
    result=integer(111);out=&result;hr=openbor_changelevelproperty(v,&out,2);
    assert(profile<3821?(hr==S_OK && storage.quake==0):(hr==E_FAIL && storage.quake==27));
    assert(profile<3820?(out==&result && result.lVal==111):out==NULL);
    assert(a[1].vt==(profile<3821?VT_INTEGER:VT_STR));
    trace("literal_set_string_value",hr,out,a);
    reset();a[0]=string(0,"quake");a[1]=integer(17);result=integer(111);out=&result;
    hr=openbor_changelevelproperty(v,&out,2);
    assert(hr==S_OK && storage.bgspeed==(profile<3821?17:21) && storage.quake==(profile<3821?27:17));
    trace("computed_set_low_cache",hr,out,a);
    reset();a[0]=string(40,"quake");a[1]=integer(17);result=integer(111);out=&result;
    hr=openbor_changelevelproperty(v,&out,2);
    assert(profile<3821?(hr==E_FAIL && out==NULL):(hr==S_OK && storage.quake==17));
    trace("computed_set_high_cache",hr,out,a);
    reset();a[0]=integer(7);a[1]=integer(18);result=integer(111);out=&result;
    hr=openbor_changelevelproperty(v,&out,2);assert(hr==S_OK && storage.quake==18);
    assert(profile<3820?(out==&result && result.lVal==111):out==NULL);
    trace("numeric_set",hr,out,a);
    const char *scalar_names[]={"bgspeed","cameraxoffset","camerazoffset","gravity",
        "maxfallspeed","maxtossspeed","quake","rocking","scrollspeed","type"};
    for(unsigned field=0;field<sizeof(scalar_names)/sizeof(*scalar_names);++field) {
        reset();
        a[0]=string(40,(char*)scalar_names[field]);
        mapstrings_levelproperty(v,1);
        a[1]=(ScriptVariant){.vt=VT_DECIMAL,.dblVal=51.75};
        result=integer(111);out=&result;
        hr=openbor_changelevelproperty(v,&out,2);
        int supported=field!=9 || profile>=3820;
        int fractional=field>=3 && field<=5;
        double after[]={storage.bgspeed,storage.cameraxoffset,storage.camerazoffset,
            storage.gravity,storage.maxfallspeed,storage.maxtossspeed,storage.quake,
            storage.rocking,storage.scrollspeed,storage.type};
        assert(hr==(supported?S_OK:E_FAIL));
        assert(after[field]==(supported?(fractional?51.75:51):30));
        assert(profile<3820 && supported?(out==&result && result.lVal==111):out==NULL);
        if(field==9) {
            result=integer(111);out=&result;
            hr=openbor_getlevelproperty(v,&out,1);
            assert(supported?(hr==S_OK && out==&result && result.lVal==51):(hr==E_FAIL && !out));
        }
        if(supported) {
            a[1]=(ScriptVariant){0};result=integer(111);out=&result;
            hr=openbor_changelevelproperty(v,&out,2);
            assert(hr==(profile<3820?S_OK:E_FAIL));
            assert(profile<3820?(out==&result && result.lVal==0):out==NULL);
            double unchanged[]={storage.bgspeed,storage.cameraxoffset,storage.camerazoffset,
                storage.gravity,storage.maxfallspeed,storage.maxtossspeed,storage.quake,
                storage.rocking,storage.scrollspeed,storage.type};
            assert(unchanged[field]==after[field]);
        }
    }
    /* Original bulk setters read varlist[3] for every slot. Successful array
       getters fall through to E_FAIL; do not accidentally repair either. */
    const char *names[]={"hole","wall"};
    for(int k=0;k<2;++k) {
        reset();a[0]=string(40,(char*)names[k]);mapstrings_levelproperty(v,1);
        for(int i=1;i<10;++i)a[i]=integer(i+20);
        a[1]=integer(0);result=integer(111);out=&result;
        hr=openbor_changelevelproperty(v,&out,9+k);assert(hr==S_OK);
        for(int i=0;i<7+k;++i)assert((k?storage.walls[0][i]:storage.holes[0][i])==23);
        trace(k?"bulk_wall":"bulk_hole",hr,out,a);
        a[1]=integer(0);a[2]=integer(0);result=integer(111);out=&result;
        hr=openbor_getlevelproperty(v,&out,3);assert(hr==E_FAIL && out==NULL);
        trace(k?"get_wall_fallthrough":"get_hole_fallthrough",hr,out,a);
    }
    reset();free(storage.holes);free(storage.walls);
}
int main(void) {
    const unsigned profiles[]={PROFILES};
    for(unsigned i=0;i<sizeof(profiles)/sizeof(*profiles);++i)exercise(profiles[i]);
    return 0;
}
'''.replace('RECORDS', '\n'.join(records)).replace('CONVERTERS', converters).replace(
        'SEARCH', function(utils, 'searchList')).replace('MACRO', macro).replace(
        'DECLARATIONS', '\n'.join(declarations)).replace('HELPERS', helpers).replace(
        'METHODS', methods).replace('PROFILES', ','.join(map(str, profiles)))


class HistoricalLevelRuntimeTests(unittest.TestCase):
    def test_each_own_source_level_property_domain_and_runtime(self):
        from test_historical_behavior import native
        fixture = load_contract_fixture(Path(__file__).parent /
            'fixtures/profile-level-property-contracts.json')
        rows = fixture['sources']
        revisions = {row['revision'] for row in rows}
        self.assertEqual(len(rows), len(revisions))
        self.assertTrue(set(fixture['boundary_controls']) <= revisions)
        for control in fixture['namespace_only_boundary_sources']:
            self.assertEqual(control['revision'], 3739)
            self.assertTrue({'hole', 'wall'} <= set(control['property_names']))
            self.assertRegex(control['commit'], r'^[0-9a-f]{40}$')
        for profile in contract_profiles(fixture, json.loads((ROOT / 'src/pin.json').read_text())['profiles']):
            revision = int(profile.get('revision', profile['build']))
            if any(span['engine'] == profile['engine'] and span['first'] <= revision <= span['last']
                   for span in fixture['coverage']):
                self.assertIn(revision, revisions)
        groups = {}
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertTrue(row['getter_and_setter_registered'])
            for digest in row['source_sha256'].values():
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
            groups.setdefault(row['engine'], []).append(row)
        for engine, contexts in groups.items():
            with self.subTest(engine=engine):
                root = ROOT / 'src/engines' / engine
                script = (root / 'openborscript.c').read_text()
                registry = function(script, 'Script_LoadSystemFunctions')
                self.assertIn('openbor_getlevelproperty', registry)
                self.assertIn('openbor_changelevelproperty', registry)
                base = level_runtime_program(script,
                    (root / 'source/scriptlib/ScriptVariant.h').read_text(),
                    (root / 'source/scriptlib/ScriptVariant.c').read_text(),
                    (root / 'source/utils.c').read_text(), ())
                prefix = base[:base.index('static void exercise(')]
                diagnostics = r'''
#include <stdarg.h>
static char diagnostic[2048];
static int record_diagnostic(const char *format,...) {
    size_t n=strlen(diagnostic);va_list args;va_start(args,format);
    int result=vsnprintf(diagnostic+n,sizeof(diagnostic)-n,format,args);va_end(args);
    assert(result>=0 && (size_t)result<sizeof(diagnostic)-n);return result;
}
#define printf record_diagnostic
'''
                prefix = prefix.replace('#include <strings.h>', '#include <strings.h>' + diagnostics, 1)
                router = function(script, 'Script_GetStringMapFunction')
                branches = re.findall(r'else if[^\n]*openbor_(?:getlevelproperty|changelevelproperty)[^\n]*;', router)
                self.assertEqual(len(branches), 2)
                branches[0] = branches[0].replace('else if', 'if', 1)
                route = 'static void *compiler_mapper(void *functionRef) {\n' + '\n'.join(branches) + '\nreturn NULL;\n}\n'
                tables, checks = {}, []
                total = 0
                for row in contexts:
                    names = tuple(row['property_names'])
                    if names not in tables:
                        tables[names] = 'names_%d' % len(tables)
                    checks.append('obor_profile_build=%d;check(%d,%s,%d,%d);' % (
                        row['revision'], row['legacy_string_only_api'], tables[names],
                        len(names), row['draw_enabled_index']))
                    total += 640 + 4 * (len(names) + 3) + 3 + (4 if len(names) == 11 else 0)
                definitions = '\n'.join('static const char *%s[]={%s};' % (
                    name, ','.join(json.dumps(s) for s in values)) for values, name in tables.items())
                if engine == '3842':
                    for control in fixture['diagnostic_boundary_controls']:
                        self.assertRegex(control['commit'], r'^[0-9a-f]{40}$')
                        message = ('Property is not supported by function getlevelproperty yet. 99\n'
                            if control['message_includes_property_id'] else
                            'Property is not supported by function getlevelproperty yet.\n')
                        checks.append('obor_profile_build=%d;diagnostic_boundary(%s,%s);' % (
                            control['revision'], json.dumps(message), json.dumps(control['setter_message'])))
                        total += 1
                        checks.append('type_boundary(%d);' % control['has_type_property'])
                        total += 1
                program = prefix + route + r'''
static unsigned cases;
#undef assert
#define assert(c) do {if(!(c)){fprintf(stderr,"Level property: revision=%u case=%u line=%d\n",obor_profile_build,cases,__LINE__);abort();}}while(0)
enum {F_BG,F_CAMX,F_CAMZ,F_GRAVITY,F_FALL,F_TOSS,F_QUAKE,F_ROCK,F_SCROLL,F_TYPE,F_HOLE,F_WALL,F_INVALID};
static const char *queries[]={"bgspeed","BGSPEED","cameraxoffset","camerazoffset","gravity",
 "maxfallspeed","maxtossspeed","quake","rock","rocking","scrollspeed","type","hole","wall","invalid","ROCK"};
static int field(const char *name) {
 const char *names[]={"bgspeed","cameraxoffset","camerazoffset","gravity","maxfallspeed",
  "maxtossspeed","quake","rocking","scrollspeed","type","hole","wall"};
 for(int i=0;i<F_INVALID;++i)if(!strcmp(name,names[i]))return i;
 return F_INVALID;
}
static int logical(const char *name,const char **names,int count) {
 for(int i=0;i<count;++i)if(!strcasecmp(name,names[i]))return i;
 return -1;
}
static double scalar(const Level *v,int key) {
 switch(key) {
 case F_BG:return v->bgspeed;case F_CAMX:return v->cameraxoffset;case F_CAMZ:return v->camerazoffset;
 case F_GRAVITY:return v->gravity;case F_FALL:return v->maxfallspeed;case F_TOSS:return v->maxtossspeed;
 case F_QUAKE:return v->quake;case F_ROCK:return v->rocking;case F_SCROLL:return v->scrollspeed;case F_TYPE:return v->type;
 default:abort();
 }
}
static void assign(Level *v,int key,double value) {
 switch(key) {
 case F_BG:v->bgspeed=value;break;case F_CAMX:v->cameraxoffset=(int)value;break;case F_CAMZ:v->camerazoffset=(int)value;break;
 case F_GRAVITY:v->gravity=value;break;case F_FALL:v->maxfallspeed=value;break;case F_TOSS:v->maxtossspeed=value;break;
 case F_QUAKE:v->quake=(int)value;break;case F_ROCK:v->rocking=(int)value;break;case F_SCROLL:v->scrollspeed=value;break;
 default:abort();
 }
}
static void same_fields(const Level *expected) {
 for(int f=0;f<=F_TYPE;++f)assert(scalar(&storage,f)==scalar(expected,f));
 assert(storage.numholes==expected->numholes && storage.numwalls==expected->numwalls);
}
static void level_warning(char *out,const char *name) {
 snprintf(out+strlen(out),512-strlen(out),"Level property '%s' is not supported.\n",name);
}
static ScriptVariant selector(int mode,const char *name,int index) {
 return mode==2?integer(index):string(index,(char*)name);
}
static void map_literal(ScriptVariant **args,int mode,int count,void *function) {
 if(!mode) {
  @MAPPER_RETURN@ (*mapper)(ScriptVariant**,int)=(@MAPPER_RETURN@(*)(ScriptVariant**,int))compiler_mapper(function);
  if(mapper)mapper(args,count);
 }
}
static void getter(int legacy,const char **names,int count,const char *name,int mode,int index) {
 ++cases;reset();*diagnostic=0;Level expected=storage;
 ScriptVariant result=integer(911),*out=&result,a=selector(mode,name,index),*v[]={&a};
 int named=logical(name,names,count),mapped=!legacy && mode==0 && named>=0;
 int property=mapped?named:index,key=F_INVALID;
 if(legacy && mode!=2)key=named>=0?field(names[named]):F_INVALID;
 if(!legacy && property>=0 && property<count)key=field(names[property]);
 int good=key!=F_INVALID && key!=F_ROCK && key!=F_HOLE && key!=F_WALL;
 if(legacy && mode==2)good=0;
 char wanted[512]={0};
 if(!legacy && mode==0 && named<0)level_warning(wanted,name);
 if(legacy && mode==2)strcat(wanted,"Function getlevelproperty must have a string property name.\n");
 else if(legacy && key==F_INVALID)snprintf(wanted,sizeof(wanted),"Property name '%s' is not supported by function getlevelproperty.\n",name);
 else if(!legacy && (key==F_INVALID || key==F_ROCK))strcat(wanted,"Property is not supported by function getlevelproperty yet.\n");
 map_literal(v,mode,1,(void*)openbor_getlevelproperty);
 assert(openbor_getlevelproperty(v,&out,1)==(good?S_OK:E_FAIL));
 assert(out==(good?&result:NULL));
 if(good) {
  int decimal=key==F_GRAVITY || key==F_FALL || key==F_TOSS || key==F_SCROLL;
  assert(result.vt==(decimal?VT_DECIMAL:VT_INTEGER));
  assert((decimal?result.dblVal:(double)result.lVal)==scalar(&expected,key));
 } else assert(result.vt==VT_INTEGER && result.lVal==911);
 assert(a.vt==((mode==2 || mapped)?VT_INTEGER:VT_STR));
 assert(a.lVal==(mapped?named:index) && collects==mapped && !strcmp(diagnostic,wanted));
 same_fields(&expected);
}
static void setter(int legacy,const char **names,int count,int enabled,const char *name,int mode,int index,int value_kind) {
 ++cases;reset();*diagnostic=0;Level expected=storage;
 ScriptVariant result=integer(911),*out=&result,a=selector(mode,name,index),value=integer(2);
 if(value_kind==1){value.vt=VT_DECIMAL;value.dblVal=2.5;}
 if(value_kind>=2)value=string(61,value_kind==3?"enabled":"invalid_value");
 ScriptVariant *v[]={&a,&value};int named=logical(name,names,count),mapped=!legacy && mode==0 && named>=0;
 int property=mapped?named:index,key=F_INVALID;
 if(!legacy && property>=0 && property<count)key=field(names[property]);
 if(legacy && mode!=2) {
  if(!strcmp(name,"rock"))key=F_ROCK;
  else if(!strcmp(name,"bgspeed") || !strcmp(name,"scrollspeed") || !strcmp(name,"cameraxoffset") || !strcmp(name,"camerazoffset"))key=field(name);
 }
 int mapped_value=!legacy && value_kind==3;
 int convertible=value_kind<2 || mapped_value;
 double number=value_kind==1?2.5:mapped_value?enabled:2;
 int good=legacy?mode!=2:key!=F_INVALID;
 int rv=legacy?1:911;
 if(!good)rv=911;
 else if(key==F_HOLE || key==F_WALL) {
  if(convertible){if(key==F_HOLE)expected.numholes=(int)number+1;else expected.numwalls=(int)number+1;}
  rv=0;
 } else if(key!=F_INVALID) {
  if(convertible)assign(&expected,key,(key==F_GRAVITY || key==F_FALL || key==F_TOSS)?number:(int)number);
  else rv=0;
 }
 char wanted[512]={0};
 if(!legacy && mode==0 && named<0)level_warning(wanted,name);
 if(!legacy && value_kind==2)strcat(wanted,"Property name 'invalid_value' is not supported by drawmethod.\n");
 if(!legacy && !good)strcat(wanted,"The level property is read-only.\n");
 map_literal(v,mode,2,(void*)openbor_changelevelproperty);
 assert(openbor_changelevelproperty(v,&out,2)==(good?S_OK:E_FAIL));
 assert(out==(good?&result:NULL) && result.vt==VT_INTEGER && result.lVal==rv);
 assert(a.vt==((mode==2 || mapped)?VT_INTEGER:VT_STR) && a.lVal==(mapped?named:index));
 assert(collects==mapped+mapped_value && !strcmp(diagnostic,wanted));
 if(value_kind==3)assert(value.vt==(legacy?VT_STR:VT_INTEGER) && value.lVal==(legacy?61:enabled));
 same_fields(&expected);
 for(int i=0;i<storage.numholes;++i)for(int j=0;j<7;++j)assert(!storage.holes[i][j]);
 for(int i=0;i<storage.numwalls;++i)for(int j=0;j<8;++j)assert(!storage.walls[i][j]);
}
static void table_roundtrip(int wall,int bulk) {
 ++cases;reset();*diagnostic=0;
 const char *name=wall?"wall":"hole";int fields=wall?8:7;
 ScriptVariant a[10],*v[10],result=integer(911),*out=&result;
 for(int i=0;i<10;++i){a[i]=integer(i);v[i]=&a[i];}
 a[0]=string(40,(char*)name);a[1]=integer(1);a[2]=integer(2);a[3].vt=VT_DECIMAL;a[3].dblVal=4.5;
 int params=bulk?(wall?10:9):4;
 map_literal(v,0,params,(void*)openbor_changelevelproperty);
 assert(openbor_changelevelproperty(v,&out,params)==S_OK && out==&result && result.vt==VT_INTEGER && result.lVal==911);
 assert(collects==1 && !*diagnostic && (wall?storage.numwalls:storage.numholes)==2);
 for(int j=0;j<fields;++j)assert((wall?storage.walls[1][j]:storage.holes[1][j])==(bulk || j==2?4.5f:0));
 result=integer(911);out=&result;collects=0;*diagnostic=0;
 assert(openbor_getlevelproperty(v,&out,3)==E_FAIL && !out && result.vt==VT_DECIMAL && result.dblVal==4.5);
 assert(!strcmp(diagnostic,wall?"Property is not supported by function getlevelproperty yet.\n":"") && !collects);
 a[1]=integer(-1);result=integer(911);out=&result;*diagnostic=0;
 assert(openbor_getlevelproperty(v,&out,3)==E_FAIL && !out && result.vt==VT_INTEGER && result.lVal==911 && !*diagnostic);
 a[1]=integer(1);a[2]=integer(fields);result=integer(911);out=&result;
 assert(openbor_changelevelproperty(v,&out,4)==S_OK && out==&result && result.lVal==0 && !*diagnostic);
 for(int j=0;j<fields;++j)assert((wall?storage.walls[1][j]:storage.holes[1][j])==(bulk || j==2?4.5f:0));
}
static void check(int legacy,const char **names,int count,int enabled) {
 assert((compiler_mapper((void*)openbor_getlevelproperty)!=NULL)==!legacy);
 assert((compiler_mapper((void*)openbor_changelevelproperty)!=NULL)==!legacy);
 const int indices[]={0,3,8,10,13};
 for(unsigned q=0;q<sizeof(queries)/sizeof(*queries);++q)for(int mode=0;mode<2;++mode)
 for(unsigned k=0;k<sizeof(indices)/sizeof(*indices);++k) {
  getter(legacy,names,count,queries[q],mode,indices[k]);
  for(int value=0;value<3;++value)setter(legacy,names,count,enabled,queries[q],mode,indices[k],value);
 }
 for(int index=-1;index<=count+1;++index) {
  getter(legacy,names,count,"",2,index);
  for(int value=0;value<3;++value)setter(legacy,names,count,enabled,"",2,index,value);
 }
 setter(legacy,names,count,enabled,"bgspeed",0,0,3);
 if(count==11)for(int wall=0;wall<2;++wall)for(int bulk=0;bulk<2;++bulk)table_roundtrip(wall,bulk);
 for(int params=0;params<2;++params) {
  ++cases;reset();*diagnostic=0;
  ScriptVariant property=integer(0),result=integer(911),*out=&result,*v[]={&property};
  assert(openbor_changelevelproperty(v,&out,params)==E_FAIL && !out);
  assert(result.vt==VT_INTEGER && result.lVal==911 && !*diagnostic);
 }
 reset();
}
static void diagnostic_boundary(const char *message,const char *setter_message) {
 ++cases;reset();*diagnostic=0;
 ScriptVariant property=integer(99),result=integer(911),*out=&result,*v[]={&property};
 assert(openbor_getlevelproperty(v,&out,1)==E_FAIL && !out);
 assert(result.vt==VT_INTEGER && result.lVal==911 && !strcmp(diagnostic,message));
 ScriptVariant value=integer(2),*args[]={&property,&value};result=integer(911);out=&result;*diagnostic=0;
 assert(openbor_changelevelproperty(args,&out,2)==E_FAIL && !out);
 assert(result.vt==VT_INTEGER && result.lVal==911 && !strcmp(diagnostic,setter_message));
}
static void type_boundary(int available) {
 ++cases;reset();*diagnostic=0;
 ScriptVariant property=string(40,"type"),result=integer(911),*out=&result,*v[]={&property};
 map_literal(v,0,1,(void*)openbor_getlevelproperty);
 assert(openbor_getlevelproperty(v,&out,1)==(available?S_OK:E_FAIL));
 if(!available) {
  assert(out==NULL && property.vt==VT_STR && strstr(diagnostic,"Level property 'type' is not supported."));
  return;
 }
 assert(!*diagnostic && property.vt==VT_INTEGER && property.lVal==10);
 assert(out==&result && result.vt==VT_INTEGER && result.lVal==storage.type);
 ScriptVariant value=integer(2),*args[]={&property,&value};
 assert(openbor_changelevelproperty(args,&out,2)==S_OK && storage.type==2 && !*diagnostic);
}
@DEFINITIONS@
int main(void) {@CHECKS@assert(cases==@TOTAL@);return 0;}
'''
                mapper_return = re.search(r'\b(void|int) mapstrings_levelproperty\(', prefix)[1]
                program = program.replace('@MAPPER_RETURN@', mapper_return)
                program = program.replace('@DEFINITIONS@', definitions).replace('@CHECKS@', '\n'.join(checks)).replace('@TOTAL@', str(total))
                program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4),
                                 program, flags=re.MULTILINE)
                native(program, extra_flags=('-Wno-unused-variable', '-Wno-unused-function',
                       '-Wno-unused-parameter', '-Wno-unused-local-typedefs', '-Wno-implicit-fallthrough'))

    def test_initial_level_physics_matches_each_source_profile(self):
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures' /
            'profile-level-initial-physics-contracts.json')
        rows, cases = fixture['sources'], fixture['cases']
        self.assertEqual(len({row['revision'] for row in rows}), len(rows))
        known = {row['revision']: row for row in rows}
        pin = json.loads((ROOT / 'src/pin.json').read_text())
        for profile in contract_profiles(fixture, pin['profiles']):
            revision = int(profile.get('revision', profile['build']))
            for span in fixture['coverage']:
                if profile['engine'] == span['engine'] and span['first'] <= revision <= span['last']:
                    self.assertEqual(known[revision]['engine'], profile['engine'])
        fields = ('maxtossspeed', 'maxfallspeed', 'gravity')
        definitions = []
        for engine in sorted({row['engine'] for row in rows}):
            self.assertRegex(engine, r'^[0-9]+$')
            root = ROOT / 'src/engines' / engine
            text = (root / 'openbor.c').read_bytes().decode('utf-8', 'surrogateescape')
            body = function(text, 'load_level')
            assignments = re.findall(
                r'(?m)^[ \t]*level->maxtossspeed[^\r\n]*;\r?\n'
                r'[ \t]*level->maxfallspeed[^\r\n]*;\r?\n'
                r'[ \t]*level->gravity[^\r\n]*;', body)
            self.assertEqual(len(assignments), 1)
            header = (root / 'openbor.h').read_bytes().decode('utf-8', 'surrogateescape')
            for field in fields:
                self.assertRegex(header, r'(?m)^\s*float\s+' + field + r'\s*;')
            definitions.append('static void initialize_' + engine + '(void) {\n' +
                               assignments[0] + '\n}\n')
        profiles = []
        for row in rows:
            self.assertRegex(row['commit'], r'^[0-9a-f]{40}$')
            self.assertRegex(row['assignments_sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(row['field_types'], dict.fromkeys(fields, 'float'))
            self.assertIn(row['contract'], ('fixed', 'configured'))
            profiles.append('{%d,initialize_%s,%d}' %
                            (row['revision'], row['engine'], row['contract'] == 'configured'))
        def floats(values):
            self.assertEqual(len(values), 3)
            return '{' + ','.join('(float)' + repr(value) for value in values) + '}'
        case_rows = ['{' + floats(case['configured_values']) + ',{' +
                     floats(case['expected']['fixed']) + ',' +
                     floats(case['expected']['configured']) + '}}' for case in cases]
        program = r'''
#include <stdint.h>
#include <stdio.h>
static uint32_t obor_profile_build;
static float default_level_maxtossspeed,default_level_maxfallspeed,default_level_gravity;
static struct {float maxtossspeed,maxfallspeed,gravity;} storage,*level=&storage;
@DEFINITIONS@
static const struct {uint32_t revision;void (*initialize)(void);unsigned contract;} profiles[]={@PROFILES@};
static const struct {float configured[3],expected[2][3];} cases[]={@CASES@};
int main(void) {
 for(unsigned p=0;p<sizeof(profiles)/sizeof(*profiles);++p) {
  obor_profile_build=profiles[p].revision;
  for(unsigned c=0;c<sizeof(cases)/sizeof(*cases);++c) {
   default_level_maxtossspeed=cases[c].configured[0];
   default_level_maxfallspeed=cases[c].configured[1];
   default_level_gravity=cases[c].configured[2];
   storage.maxtossspeed=storage.maxfallspeed=storage.gravity=1234.0f;
   profiles[p].initialize();
   const float actual[]={storage.maxtossspeed,storage.maxfallspeed,storage.gravity};
   for(unsigned f=0;f<3;++f) if(actual[f]!=cases[c].expected[profiles[p].contract][f]) {
    fprintf(stderr,"Level defaults differ: profile=%u case=%u field=%u\n",obor_profile_build,c,f);
    return 1;
   }
  }
 }
 return 0;
}
'''.replace('@DEFINITIONS@', '\n'.join(definitions)).replace(
            '@PROFILES@', ','.join(profiles)).replace('@CASES@', ','.join(case_rows))
        with tempfile.TemporaryDirectory(prefix='historical-level-defaults-') as temp:
            source = Path(temp) / 'probe.c'
            executable = Path(temp) / 'probe'
            source.write_text(program)
            subprocess.run(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                '-std=c11', '-Wall', '-Wextra', '-Werror', '-g',
                '-fsanitize=address,undefined,pointer-overflow', '-fno-sanitize-recover=all',
                str(source), '-o', str(executable)], check=True, timeout=45)
            subprocess.run([str(executable)], check=True, timeout=20,
                           env=sanitizer_environment())

    def test_literal_computed_and_numeric_level_property_contracts(self):
        program = level_runtime_program(
            (ENGINE/'openborscript.c').read_text(),
            (ENGINE/'source/scriptlib/ScriptVariant.h').read_text(),
            (ENGINE/'source/scriptlib/ScriptVariant.c').read_text(),
            (ENGINE/'source/utils.c').read_text(), PROFILES)
        # Imported historical bodies mix tabs and spaces. Normalize only
        # leading indentation so compiler diagnostics see the same columns;
        # retain every C token and all warning checks.
        program = re.sub(r'^[ \t]+', lambda m: m.group(0).expandtabs(4),
                         program, flags=re.MULTILINE)
        with tempfile.TemporaryDirectory(prefix='historical-level-runtime-') as temp:
            work = Path(temp)
            source = work/'probe.c'
            source.write_text(program)
            subprocess.run(shlex.split(os.environ.get('HOST_CC', 'cc')) + [
                '-std=c11', '-Wall', '-Wextra', '-Werror', '-Wno-error=deprecated-declarations',
                '-Wno-unused-variable', '-Wno-implicit-fallthrough',
                '-g', '-fsanitize=address,undefined', str(source), '-o', str(work/'probe')],
                check=True, timeout=45)
            subprocess.run([str(work/'probe')], check=True, timeout=20,
                           stdout=subprocess.DEVNULL,
                           env=sanitizer_environment())


    def test_early_camera_command_and_property_availability(self):
        from historical_camera import render_camera_options
        import sys
        fixture = load_contract_fixture(Path(__file__).parent / 'fixtures/profile-early-camera-options.json')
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
            for name in ['command', 'setter', 'getter']:
                self.assertIn(row[name], (0, 1))
        engine = Path(os.environ.get('OBOR_EARLY_TEXT_ENGINE', ROOT / 'src/engines' / fixture['engine']))
        with tempfile.TemporaryDirectory(prefix='early-camera-options-') as folder:
            work = Path(folder)
            unit, obj, binary = work / 'probe.c', work / 'list.o', work / 'probe'
            unit.write_text(bind_named_allocation_support(render_camera_options(engine, rows), engine))
            cc = shlex.split(os.environ.get('HOST_CC', 'cc'))
            includes = [engine, engine / 'source', engine / 'source/gamelib',
                        engine / 'source/scriptlib', ROOT / 'src/port/libretro', ROOT / 'src/glue']
            common = ['-std=gnu99', '-O1', '-g', '-UNDEBUG', '-DUNIT_TEST=1',
                      '-Dstricmp=strcasecmp', '-Dstrnicmp=strncasecmp',
                      '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                      '-fno-omit-frame-pointer', *['-I' + str(p) for p in includes]]
            build = subprocess.run(cc + common + ['-c', str(engine / 'source/scriptlib/List.c'), '-o', str(obj)],
                                   capture_output=True, text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            build = subprocess.run(cc + common + [
                '-Wall', '-Wextra', '-Werror', '-Wno-error=deprecated-declarations',
                '-Wno-unused-parameter', '-Wno-unused-variable', '-Wno-sign-compare',
                '-Wno-misleading-indentation', '-Wno-implicit-fallthrough',
                str(unit), str(obj), *([] if sys.platform == 'darwin' else ['-no-pie']), '-o', str(binary)],
                capture_output=True, text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=15,
                                 env=sanitizer_environment())
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('camera_options=1', run.stdout)


if __name__ == '__main__':
    unittest.main()
