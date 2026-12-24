"""Check complete profile registration and the actual option getter with native C++.

No engine or frontend is launched. Synthetic profile lists exercise the ABI boundary.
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
import tempfile
import unittest

from test_historical_player import function
from runtime_evidence import record_process

ROOT = Path(os.environ.get('OBOR_TEST_SOURCE', Path(__file__).resolve().parents[1]))
GLUE = Path(os.environ.get('OBOR_OPTIONS_GLUE', ROOT / 'src/glue/libretro.cpp'))
HEADER = Path(os.environ.get('OBOR_OPTIONS_HEADER', ROOT / 'src/glue/anybor_engines.h'))
STATE = Path(os.environ.get('OBOR_STATE_CONFIG_HEADER',
                            ROOT / 'src/port/libretro/anybor_state_config.h'))


def program(glue, header):
    capacity = re.search(r'^#define RETRO_NUM_CORE_OPTION_VALUES_MAX\s+(\d+)\s*$',
                         (ROOT / 'src/third_party/libretro.h').read_text(), re.M)
    assert capacity is not None
    capacity = int(capacity[1])
    assert capacity >= 4
    start = header.index('typedef struct { int build; const char *name; const char *disp;')
    actual = header[start:header.index('\n};', start) + 3]
    macro = glue[glue.index('#define ENGINE_OPT_INFO '):
                 glue.index('\nvoid retro_set_environment(')]
    registration = function(glue, 'retro_set_environment')
    helpers = glue[glue.index('struct engine_option_group {'):glue.index('static bool g_analog')]
    # The System Type value reader, its per-set value lists and its republication.
    publish = function(glue, 'publish_system_type_sets')
    system_type = (function(glue, 'option_value') + '\n' +
                   glue[glue.index('/* DIP Switches System Type.'):glue.index(publish) + len(publish)])
    option_readers = system_type + '\n' + '\n'.join(function(glue, name)
                               for name in ('opt_is_on', 'state_option', 'update_option_visibility'))
    fixtures = [('actual', actual)]
    for count in (0, 1, capacity - 3, capacity - 2):
        # Exercise empty groups and the last usable ABI slot, with long labels.
        entries = []
        for first in (3000, 3500, 3750, 4000, 5001):
            for i in range(count):
                build = first + i
                label = ('profile-' + str(build)).ljust(47, 'x')
                entries.append('{' + str(build) + ', "' + str(build) + '", ' + json.dumps(label) + '}')
        if not entries:
            entries = ['{3000, "3000", "only-first-group"}']
        declarations = ('struct profile_entry { int build; const char *name, *disp; };\n'
                        'static const profile_entry kProfiles[] = {\n' +
                        ',\n'.join(entries) + '\n};')
        fixtures.append(('list_' + str(count), declarations))
    fixtures.append(('endpoints', 'struct profile_entry { int build; const char *name, *disp; };\n'
        'static const profile_entry kProfiles[] = {' + ','.join(
            '{' + str(b) + ',"' + str(b) + '","boundary-' + str(b) + '"}'
            for b in (3000, 3499, 3500, 3749, 3750, 3999, 4000, 4999, 5001, 2147483647)) + '};'))
    source = r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <algorithm>
#include <string>
#include <vector>
#include "libretro.h"
#include STATE_HEADER
#include ABI_HEADER

struct option_snapshot {
    std::string key, default_value;
    std::vector<std::string> values;
    bool operator==(const option_snapshot &other) const {
        return key==other.key && default_value==other.default_value && values==other.values;
    }
};
struct frontend_fixture {
    unsigned version;
    bool version_available, categories, v2_expected;
    unsigned queries, registrations;
    std::vector<std::string> profiles;
    std::vector<option_snapshot> options;
    const retro_core_options_v2 *retained_v2;
    const retro_variable *retained_legacy;
    const char *selected, *option_value, *crt, *allow_coins, *groups[5];
    std::vector<int> builds;
    bool cheat_visible[4], rumble_visible, visible[5], width_visible, height_visible, orientation_visible, dip_visible[5], display_supported;
    unsigned display_calls;
    bool (*update_display)(void);
    // A frontend may ignore every request while it calls retro_set_environment again.
    bool ignoring;
    unsigned ignored_calls;
};
static frontend_fixture *active;
static unsigned registration_checks, selection_checks;
static const char *const expected_keys[]={
    "anybor_crt_tv","anybor_crt_oversize_canvas_width",
    "anybor_crt_oversize_canvas_height","anybor_os_screen_orientation","anybor_image_rotation",
    "anybor_analog","anybor_rumble","anybor_macros","anybor_engine",
    "anybor_engine_3000_3499","anybor_engine_3500_3749","anybor_engine_3750_3999",
    "anybor_engine_4000_4999","anybor_engine_5000_plus",
    "anybor_state_content","anybor_state_compression","anybor_screenshot_files","anybor_file_logging","anybor_gamelog",
    "anybor_system_type","anybor_coins_per_credit","anybor_unlock_all_secrets","anybor_allow_inserting_coins", "anybor_coin_slots","anybor_lives","anybor_credits","anybor_health","anybor_energy","anybor_implacable_march","anybor_multihit_glitch","anybor_touch_of_death","anybor_content_overrides","anybor_zip_content_loading_mode","anybor_clear_local_data","anybor_clear_game_cache","anybor_clear_all_caches"
};

static std::vector<std::string> split(const char *text) {
    assert(text && *text);
    std::vector<std::string> result;
    const char *begin=text;
    for (;;) {
        const char *end=strchr(begin,'|');
        result.push_back(end?std::string(begin,end):std::string(begin));
        assert(!result.back().empty());
        if (!end) return result;
        begin=end+1;
    }
}
static int group_for(int build) {
    if (build>=3000 && build<=3499) return 0;
    if (build>=3500 && build<=3749) return 1;
    if (build>=3750 && build<=3999) return 2;
    if (build>=4000 && build<=4999) return 3;
    if (build>5000) return 4;
    assert(!"unassigned profile");return -1;
}
static int group_key(const char *key) {
    for (unsigned i=0;i<5;++i) if (!strcmp(key,expected_keys[9+i])) return (int)i;
    return -1;
}
static void check_values(const option_snapshot &option) {
    assert(!option.key.empty() && !option.values.empty());
    assert(option.key.compare(0,7,"anybor_")==0);
    assert(option.default_value==option.values[0]);
    if (option.key=="anybor_engine") {
        assert(option.default_value=="On");
        assert(option.values==std::vector<std::string>({"On","Off"}));
    }
    int group=group_key(option.key.c_str());
    if (group>=0) {
        std::vector<std::string> expected={"None"};
        for (size_t i=0;i<active->profiles.size();++i)
            if (group_for(active->builds[i])==group) expected.push_back(active->profiles[i]);
        if (expected.size() >= RETRO_NUM_CORE_OPTION_VALUES_MAX) {
            fprintf(stderr, "%s has too many profiles for one core option\n", option.key.c_str());
            abort();
        }
        assert(option.default_value=="None" && option.values==expected);
    }
    if (option.key=="anybor_file_logging") {
        assert(option.default_value=="On");
        assert(option.values==std::vector<std::string>({"On","Off"}));
    }
    if (option.key=="anybor_implacable_march" || option.key=="anybor_multihit_glitch" ||
        option.key=="anybor_touch_of_death") {
        assert(option.default_value=="Game-Defined");
        assert(option.values==std::vector<std::string>({"Game-Defined","Enabled","Disabled"}));
    }
    if (option.key=="anybor_rumble") {
        assert(option.default_value=="Game-Defined");
        assert(option.values==std::vector<std::string>({"Game-Defined","Enabled","Disabled"}));
    }
    if (option.key=="anybor_unlock_all_secrets") {
        assert(option.default_value=="Off");
        assert(option.values==std::vector<std::string>({"Off","On"}));
    }
    if (option.key=="anybor_lives" || option.key=="anybor_credits") {
        assert(option.default_value=="Game-Defined");
        assert(option.values==std::vector<std::string>({"Game-Defined","1","2","3","4","5","6","7","8","9","Infinite"}));
    }
    if (option.key=="anybor_health" || option.key=="anybor_energy") {
        assert(option.default_value=="Game-Defined");
        assert(option.values==std::vector<std::string>({"Game-Defined","Normal","Infinite"}));
    }
    if (option.key=="anybor_system_type") {
        // Default, Arcade Machine and, once the game's sets are known, one value per set.
        assert(option.default_value=="Default" && option.values.size()>=2);
        assert(option.values[0]=="Default" && option.values[1]=="Arcade Machine");
        for (size_t v=2;v<option.values.size();++v) assert(option.values[v]=="Arcade Machine "+std::to_string(v-1));
    }
    if (option.key=="anybor_coins_per_credit") {
        // Stored in the order 1/4, 1/2, 0, 1..9 with 1 the default; compared from the default on.
        assert(option.default_value=="1");
        assert(option.values==std::vector<std::string>({"1","2","3","4","5","6","7","8","9","1/4","1/2","0"}));
    }
    if (option.key=="anybor_coin_slots") {
        assert(option.default_value=="Game-Defined");
        assert(option.values==std::vector<std::string>({"Game-Defined","Shared","Individual"}));
    }
    if (option.key=="anybor_allow_inserting_coins") {
        assert(option.default_value=="Off");
        assert(option.values==std::vector<std::string>({"Off","On"}));
    }
    if (option.key=="anybor_clear_game_cache" || option.key=="anybor_clear_all_caches") {
        assert(option.default_value=="On");
        assert(option.values==std::vector<std::string>({"On","Off"}));
    }
    if (option.key=="anybor_state_content") assert(option.default_value==OBOR_STATE_CONTENT_DEFAULT);
    if (option.key=="anybor_state_compression") assert(option.default_value==OBOR_STATE_COMPRESSION_DEFAULT);
    if (option.key=="anybor_crt_oversize_canvas_width")
        assert(option.values==std::vector<std::string>({"Keep Game Width","320px","512px","640px"}));
    if (option.key=="anybor_crt_oversize_canvas_height") {
        assert(option.default_value=="480px");
        assert(option.values==std::vector<std::string>({"480px","Keep Game Height","240px","384px"}));
    }
    if (option.key=="anybor_os_screen_orientation")
        assert(option.values==std::vector<std::string>({"Horizontal","Vertical"}));
    if (option.key=="anybor_image_rotation")
        assert(option.values==std::vector<std::string>({"None","Left","Right","Upside Down"}));
}
static void read_v2(const retro_core_options_v2 *options) {
    assert(options && options->definitions && options->categories);
    static const char *categories[]={"video","input","system","dip_switches","development"};
    for (size_t i=0;i<sizeof(categories)/sizeof(*categories);++i)
        assert(options->categories[i].key && !strcmp(options->categories[i].key,categories[i]));
    assert(!options->categories[5].key);
    for (const retro_core_option_v2_definition *def=options->definitions;def->key;++def) {
        assert(def->desc && def->info && def->default_value);
        option_snapshot option; option.key=def->key; option.default_value=def->default_value;
        size_t i=0;
        for (;i<RETRO_NUM_CORE_OPTION_VALUES_MAX && def->values[i].value;++i)
            option.values.push_back(def->values[i].value);
        assert(i<RETRO_NUM_CORE_OPTION_VALUES_MAX && !def->values[i].label);
        if (option.key=="anybor_crt_oversize_canvas_height") {
            assert(!strcmp(def->desc,"CRT Oversize Canvas Height"));
            assert(option.values==std::vector<std::string>({"Keep Game Height","240px","384px","480px"}));
            std::rotate(option.values.begin(),option.values.end()-1,option.values.end());
        }
        if (option.key=="anybor_crt_oversize_canvas_width")
            assert(!strcmp(def->desc,"CRT Oversize Canvas Width"));
        if (option.key=="anybor_coins_per_credit") {
            assert(option.values==std::vector<std::string>({"1/4","1/2","0","1","2","3","4","5","6","7","8","9"}));
            assert(def->values[2].label && !strcmp(def->values[2].label,"0 (Free Play)"));
            for (int v=0;v<12;++v) assert(v==2 || !def->values[v].label);
            std::rotate(option.values.begin(),option.values.begin()+3,option.values.end());
        }
        assert(def->category_key);
        if (option.key=="anybor_system_type") {
            assert(def->values[0].label && !strcmp(def->values[0].label,"Game-Defined (Game Console)"));
            assert(!def->values[1].label);
        }
        if (option.key=="anybor_credits") {
            assert(def->values[10].label && !strcmp(def->values[10].label,"Infinite (Free Play)"));
            for (int v=1;v<10;++v) assert(!def->values[v].label);
        }
        const char *category = active->options.size()<5 ? "video" :
            (!strcmp(def->key,"anybor_analog") || !strcmp(def->key,"anybor_rumble") || !strcmp(def->key,"anybor_macros")) ? "input" :
            (!strncmp(def->key,"anybor_clear_",13) || (!strcmp(def->key,"anybor_content_overrides") || !strcmp(def->key,"anybor_zip_content_loading_mode"))) ? "development" :
            (!strcmp(def->key,"anybor_system_type") || !strcmp(def->key,"anybor_coins_per_credit") ||
             !strcmp(def->key,"anybor_coin_slots") ||
             !strcmp(def->key,"anybor_allow_inserting_coins") || !strcmp(def->key,"anybor_unlock_all_secrets") ||
             !strcmp(def->key,"anybor_lives") || !strcmp(def->key,"anybor_credits") ||
             !strcmp(def->key,"anybor_health") || !strcmp(def->key,"anybor_energy") ||
             !strcmp(def->key,"anybor_implacable_march") || !strcmp(def->key,"anybor_multihit_glitch") ||
             !strcmp(def->key,"anybor_touch_of_death")) ? "dip_switches" : "system";
        assert(!strcmp(def->category_key,category));
        if (!strcmp(def->key,"anybor_engine")) {
            assert(!strcmp(def->desc,"Automatic Engine Selection"));
            assert(!strcmp(def->desc_categorized,"Automatic Engine Selection"));
            assert(!def->values[0].label && !def->values[1].label);
        }
        if (group_key(def->key)>=0) {
            assert(!strcmp(def->default_value,"None") && !strcmp(def->values[0].value,"None"));
            assert(def->values[0].label && !strcmp(def->values[0].label,"-"));
        }
        check_values(option);
        active->options.push_back(option);
    }
    for (const auto &option : active->options) check_values(option);
}
static void read_legacy(const retro_variable *variables) {
    assert(variables);
    for (const retro_variable *var=variables;var->key;++var) {
        assert(var->value);
        const char *values=strstr(var->value,"; ");assert(values);
        option_snapshot option;option.key=var->key;option.values=split(values+2);
        // v0 has no separate labels; verify its visible spelling, then compare
        // the logical choices with v2's stable stored values.
        if (option.key=="anybor_engine")
            assert(option.values==std::vector<std::string>({"On","Off"}));
        if (group_key(var->key)>=0) {
            assert(option.values[0]=="-");option.values[0]="None";
        }
        if (option.key=="anybor_credits") {
            assert(option.values.back()=="Infinite (Free Play)");option.values.back()="Infinite";
        }
        if (option.key=="anybor_coins_per_credit") {
            assert(option.values.back()=="0 (Free Play)");option.values.back()="0";
        }
        if (option.key=="anybor_system_type") {
            assert(option.values[0]=="Game-Defined (Game Console)");option.values[0]="Default";
            // "Arcade Machine N: <set>" selects the stored value "Arcade Machine N".
            for (size_t v=2;v<option.values.size();++v) option.values[v]=option.values[v].substr(0,option.values[v].find(':'));
        }
        option.default_value=option.values[0];check_values(option);active->options.push_back(option);
    }
}
// A frontend's system info callback answers no option request.
static unsigned probe_calls;
static bool probe_environment(unsigned command,void *data) {
    (void)command;(void)data;++probe_calls;return false;
}
static bool environment(unsigned command,void *data) {
    assert(active);
    if (active->ignoring) {++active->ignored_calls;return false;}
    if (command==RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION) {
        ++active->queries;*(unsigned*)data=active->version;return active->version_available;
    }
    if (command==RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2) {
        assert(active->v2_expected);++active->registrations;
        active->options.clear();
        active->retained_v2=(const retro_core_options_v2*)data;
        read_v2(active->retained_v2);
        // False means categories unsupported, not registration failure.
        return active->categories;
    }
    if (command==RETRO_ENVIRONMENT_SET_VARIABLES) {
        assert(!active->v2_expected);++active->registrations;
        active->options.clear();
        active->retained_legacy=(const retro_variable*)data;
        read_legacy(active->retained_legacy);return true;
    }
    if (command==RETRO_ENVIRONMENT_GET_VARIABLE) {
        retro_variable *var=(retro_variable*)data;
        bool known=false;
        for (size_t i=0;i<sizeof(expected_keys)/sizeof(*expected_keys);++i)
            if (!strcmp(var->key,expected_keys[i])) known=true;
        int group=group_key(var->key);
        if (group>=0) {var->value=active->groups[group];return var->value!=NULL;}
        assert(known);
        if (!strcmp(var->key,"anybor_allow_inserting_coins") && active->allow_coins) {
            var->value=active->allow_coins;
            return true;
        }
        var->value=!strcmp(var->key,"anybor_engine")?active->selected:
                   !strcmp(var->key,"anybor_crt_tv") && active->crt?active->crt:active->option_value;
        return true;
    }
    if (command==RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK) {
        active->update_display=((retro_core_options_update_display_callback*)data)->callback;
        return active->display_supported;
    }
    if (command==RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY) {
        const retro_core_option_display *display=(const retro_core_option_display*)data;
        int group=group_key(display->key);
        if (group>=0) active->visible[group]=display->visible;
        else if (!strcmp(display->key,"anybor_crt_oversize_canvas_width")) active->width_visible=display->visible;
        else if (!strcmp(display->key,"anybor_crt_oversize_canvas_height")) active->height_visible=display->visible;
        else if (!strcmp(display->key,"anybor_os_screen_orientation")) active->orientation_visible=display->visible;
        else if (!strcmp(display->key,"anybor_unlock_all_secrets")) active->dip_visible[0]=display->visible;
        else if (!strcmp(display->key,"anybor_allow_inserting_coins")) active->dip_visible[1]=display->visible;
        else if (!strcmp(display->key,"anybor_credits")) active->dip_visible[2]=display->visible;
        else if (!strcmp(display->key,"anybor_coins_per_credit")) active->dip_visible[3]=display->visible;
        else if (!strcmp(display->key,"anybor_coin_slots")) active->dip_visible[4]=display->visible;
        else if (!strcmp(display->key,"anybor_rumble")) active->rumble_visible=display->visible;
        else if (!strcmp(display->key,"anybor_energy")) active->cheat_visible[0]=display->visible;
        else if (!strcmp(display->key,"anybor_implacable_march")) active->cheat_visible[1]=display->visible;
        else if (!strcmp(display->key,"anybor_multihit_glitch")) active->cheat_visible[2]=display->visible;
        else if (!strcmp(display->key,"anybor_touch_of_death")) active->cheat_visible[3]=display->visible;
        else assert(!"unexpected visibility hint");
        ++active->display_calls;
        return active->display_supported;
    }
    assert(!"unexpected environment call");return false;
}
'''.replace('STATE_HEADER', json.dumps(STATE.resolve().as_posix())).replace(
        'ABI_HEADER', json.dumps(GLUE.with_name('anybor_abi.h').resolve().as_posix()))
    source += '\n' + macro + '\n'
    calls = []
    for name, declarations in fixtures:
        source += '\nnamespace ' + name + ' {\n' + declarations + '\n'
        source += 'static retro_environment_t env_cb;\n' + helpers + '\n' + option_readers + '\n' + registration
        source += r'''
void run(void) {
    char output[48];get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
    std::vector<std::string> profiles;
    std::vector<int> builds;
    for (size_t i=0;i<sizeof(kProfiles)/sizeof(*kProfiles);++i) {
        assert(strlen(kProfiles[i].disp)<sizeof(output));profiles.push_back(kProfiles[i].disp);builds.push_back(kProfiles[i].build);
    }
    std::vector<option_snapshot> baseline;
    // The first frontend does not answer the version: a callback that answered
    // keeps its declaration through later calls that do not.
    static const unsigned versions[]={2,0,1,2,9};
    for (unsigned test=0;test<sizeof(versions)/sizeof(*versions);++test) {
        for (unsigned repeat=0;repeat<2;++repeat) {
            frontend_fixture fixture={};fixture.version=versions[test];
            fixture.version_available=test!=0;fixture.categories=test==3;fixture.profiles=profiles;
            fixture.builds=builds;fixture.display_supported=test!=2;
            fixture.v2_expected=test!=0 && versions[test]>=2;
            const char *manual="Off";
            const char *empty=fixture.v2_expected?"None":"-";
            for (unsigned g=0;g<5;++g) fixture.groups[g]=empty;
            fixture.selected=repeat?manual:"On";
            active=&fixture;retro_set_environment(environment);
            assert(fixture.queries==1 && fixture.registrations==1);
            assert(!fixture.options.empty());
            assert(fixture.options.size()==sizeof(expected_keys)/sizeof(*expected_keys));
            for (size_t i=0;i<fixture.options.size();++i) assert(fixture.options[i].key==expected_keys[i]);
            if (baseline.empty()) baseline=fixture.options;else assert(fixture.options==baseline);
            std::vector<option_snapshot> captured=fixture.options;fixture.options.clear();
            // Storage remains valid after registration returns and on repeated registration.
            if (fixture.retained_v2) read_v2(fixture.retained_v2);else read_legacy(fixture.retained_legacy);
            assert(fixture.options==captured);
            // Three CRT hints, five engine groups, the three options System Type hides and Coins Per Credit and
            // Coin Slots, four profile-specific cheats and Rumble.
            assert(fixture.update_display && fixture.display_calls==18);
            assert(fixture.dip_visible[0] && fixture.dip_visible[1] && fixture.dip_visible[2]);
            assert(!fixture.dip_visible[3] && !fixture.dip_visible[4]);
            fixture.allow_coins="On";
            assert(fixture.update_display()==fixture.display_supported);
            assert(!fixture.dip_visible[3] && fixture.dip_visible[4]);
            fixture.allow_coins="Off";
            assert(fixture.update_display()==fixture.display_supported);
            assert(!fixture.dip_visible[3] && !fixture.dip_visible[4]);
            fixture.allow_coins=NULL;
            assert(!fixture.width_visible && !fixture.height_visible && !fixture.orientation_visible);
            fixture.crt="On";
            assert(fixture.update_display()==fixture.display_supported);
            assert(fixture.width_visible && fixture.height_visible && fixture.orientation_visible);
            fixture.crt="Off";
            assert(fixture.update_display()==fixture.display_supported);
            assert(!fixture.width_visible && !fixture.height_visible && !fixture.orientation_visible);
            fixture.crt=NULL;
            for (unsigned g=0;g<5;++g) assert(fixture.visible[g]==(repeat!=0));
            assert(!fixture.update_display());
            fixture.selected="On";fixture.update_display();
            fixture.selected=manual;
            assert(fixture.update_display()==fixture.display_supported);
            for (unsigned g=0;g<5;++g) assert(fixture.visible[g]);
            assert(!fixture.update_display());
            get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
            for (size_t i=0;i<profiles.size();++i) {
                int group=group_for(builds[i]);fixture.groups[group]=profiles[i].c_str();
                get_engine_option(output,sizeof(output));assert(profiles[i]==output);++selection_checks;
                fixture.groups[group]=kProfiles[i].name;
                get_engine_option(output,sizeof(output));assert(profiles[i]==output);
                // On always wins over hidden retained range values.
                fixture.selected="On";assert(fixture.update_display()==fixture.display_supported);
                for (unsigned g=0;g<5;++g) assert(!fixture.visible[g]);
                get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
                fixture.selected=manual;fixture.update_display();fixture.groups[group]=empty;
            }
            // Conflicting selections choose the lowest occupied selector.
            for (size_t i=0;i<profiles.size();++i) {
                fixture.groups[group_for(builds[i])]=profiles[i].c_str();
                size_t winner=i;
                for (size_t j=0;j<i;++j) if(group_for(builds[j])>group_for(builds[winner])) winner=j;
                get_engine_option(output,sizeof(output));assert(profiles[winner]==output);
            }
            // Remove occupied groups from the bottom, checking each earlier choice survives.
            for (int group=4;group>=0;--group) {
                const char *expected="Auto";
                for (size_t i=0;i<profiles.size();++i)
                    if (group_for(builds[i])<=group) expected=profiles[i].c_str();
                get_engine_option(output,sizeof(output));assert(!strcmp(output,expected));
                fixture.groups[group]=empty;
            }
            // Older saved manual tokens retain their visibility semantics.
            for (const char *old : {"More", "More..."}) {
                fixture.selected=old;
                get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
                assert(!fixture.update_display());
            }
            fixture.selected=manual;
            fixture.groups[0]="unknown";fixture.groups[1]=NULL;
            fixture.groups[2]="On";fixture.groups[3]="Off";fixture.groups[4]=empty;
            get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
            // A profile stored in the wrong range is ignored.
            fixture.groups[(group_for(builds[0])+1)%5]=profiles[0].c_str();
            get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
            fixture.selected=NULL;get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
            fixture.selected="obsolete-value";get_engine_option(output,sizeof(output));assert(!strcmp(output,"Auto"));
            get_engine_option(output,1);assert(!output[0]);get_engine_option(NULL,0);
            for (size_t i=0;i<fixture.options.size();++i) {
                const option_snapshot &option=fixture.options[i];
                if (option.key.compare(0,13,"anybor_engine")==0) continue;
                const bool state=option.key=="anybor_state_content" || option.key=="anybor_state_compression";
                fixture.option_value=NULL;
                if (state) {
                    assert(state_option(option.key.c_str(),option.values[0].c_str(),option.values[1].c_str())==OBOR_STATE_SETTING_DEFAULT);
                    fixture.option_value=option.values[0].c_str();
                    assert(state_option(option.key.c_str(),option.values[0].c_str(),option.values[1].c_str())==OBOR_STATE_SETTING_ON);
                    fixture.option_value=option.values[1].c_str();
                    assert(state_option(option.key.c_str(),option.values[0].c_str(),option.values[1].c_str())==OBOR_STATE_SETTING_OFF);
                    fixture.option_value="unknown";
                    assert(state_option(option.key.c_str(),option.values[0].c_str(),option.values[1].c_str())==OBOR_STATE_SETTING_DEFAULT);
                } else {
                    assert(opt_is_on(option.key.c_str(),true) && !opt_is_on(option.key.c_str(),false));
                    fixture.option_value="On";assert(opt_is_on(option.key.c_str(),false));
                    fixture.option_value="Off";assert(!opt_is_on(option.key.c_str(),true));
                }
            }
            // The game's sets declare the options again, with one System Type value per set.
            {
                fixture.option_value=NULL;
                const obor_game_mode modes[]={{"Alpha",0,6},{"Be|ta",3,8}};
                const unsigned before=fixture.registrations;
                fixture.options.clear();engine_sets_loaded(2,modes,0);publish_system_type_sets();
                assert(fixture.registrations==before+1 && fixture.options.size()==captured.size());
                publish_system_type_sets();assert(fixture.registrations==before+1);
                if (fixture.retained_v2) {
                    const retro_core_option_v2_definition *def=fixture.retained_v2->definitions;
                    while (strcmp(def->key,"anybor_system_type")) ++def;
                    assert(!strcmp(def->values[2].value,"Arcade Machine 1") && !strcmp(def->values[2].label,"Arcade Machine: Alpha"));
                    assert(!strcmp(def->values[3].value,"Arcade Machine 2") && !strcmp(def->values[3].label,"Arcade Machine: Be ta"));
                    assert(!def->values[4].value);
                } else {
                    const retro_variable *var=fixture.retained_legacy;
                    while (strcmp(var->key,"anybor_system_type")) ++var;
                    assert(!strcmp(var->value,"System Type; Game-Defined (Game Console)|Arcade Machine|"
                                   "Arcade Machine 1: Alpha|Arcade Machine 2: Be ta"));
                }
            }
            // A frontend may read the running core's system info by calling retro_set_environment
            // with its system info callback, then with its own callback while ignoring every
            // request. The declaration in force stays, and the next declaration of the sets
            // keeps the same form: categorized when the version answered 2 or more.
            {
                const unsigned before=fixture.registrations,queries=fixture.queries,probes=probe_calls;
                retro_set_environment(probe_environment);
                fixture.ignoring=true;retro_set_environment(environment);fixture.ignoring=false;
                assert(probe_calls>probes && fixture.ignored_calls>0);
                assert(fixture.registrations==before && fixture.queries==queries);
                const obor_game_mode modes[]={{"Alpha",0,6},{"Be|ta",3,8},{"Gamma",2,4}};
                const unsigned hints=fixture.display_calls;
                fixture.options.clear();fixture.retained_v2=NULL;fixture.retained_legacy=NULL;
                engine_sets_loaded(3,modes,1);publish_system_type_sets();
                assert(fixture.registrations==before+1 && fixture.options.size()==captured.size());
                assert(fixture.v2_expected ? fixture.retained_v2 && !fixture.retained_legacy :
                                             fixture.retained_legacy && !fixture.retained_v2);
                // Every display hint is sent again for the new declaration.
                assert(fixture.display_calls==hints+18);
                if (fixture.retained_v2) {
                    const retro_core_option_v2_definition *def=fixture.retained_v2->definitions;
                    while (strcmp(def->key,"anybor_system_type")) ++def;
                    assert(!strcmp(def->values[4].value,"Arcade Machine 3") && !strcmp(def->values[4].label,"Arcade Machine: Gamma"));
                    assert(!def->values[5].value);
                } else {
                    const retro_variable *var=fixture.retained_legacy;
                    while (strcmp(var->key,"anybor_system_type")) ++var;
                    assert(!strcmp(var->value,"System Type; Game-Defined (Game Console)|Arcade Machine|"
                                   "Arcade Machine 1: Alpha|Arcade Machine 2: Be ta|Arcade Machine 3: Gamma"));
                }
            }
            auto check_label = [&](const char *key, const char *label) {
                if (!fixture.retained_v2) return;
                const auto *def=fixture.retained_v2->definitions;
                while (def->key && strcmp(def->key,key)) ++def;
                assert(def->key && !strcmp(def->values[0].value,"Game-Defined"));
                assert(label ? def->values[0].label && !strcmp(def->values[0].label,label) :
                               !def->values[0].label);
            };
            check_label("anybor_coin_slots","Game-Defined (Individual)");
            check_label("anybor_lives",NULL);
            check_label("anybor_credits",NULL);
            fixture.option_value="Arcade Machine 1";
            fixture.update_display();
            publish_system_type_sets();
            check_label("anybor_lives","Game-Defined (3)");
            check_label("anybor_credits","Game-Defined (6)");
            engine_set_selected(2);
            publish_system_type_sets();
            check_label("anybor_lives","Game-Defined (2)");
            check_label("anybor_credits","Game-Defined (4)");
            // The amounts a level-start script sets replace the declared ones
            // until another game starts.
            engine_start_amount(0,2);engine_start_amount(1,1);
            publish_system_type_sets();
            check_label("anybor_lives","Game-Defined (2)");
            check_label("anybor_credits","Game-Defined (1)");
            engine_set_selected(2);
            publish_system_type_sets();
            check_label("anybor_credits","Game-Defined (4)");
            engine_set_selected(-1);
            fixture.option_value=NULL;
            const obor_game_mode second_game[]={{"Gamma",0,0},{"Delta",3,5}};
            engine_sets_loaded(2,second_game,0);
            publish_system_type_sets();
            check_label("anybor_coin_slots","Game-Defined (Shared)");
            check_label("anybor_lives","Game-Defined (3)");
            check_label("anybor_credits","Game-Defined (5)");
            // The cheat options name the loaded game's own setting; an engine that
            // reports nothing has every cheat off.
            check_label("anybor_health","Game-Defined (Normal)");
            check_label("anybor_energy","Game-Defined (Normal)");
            check_label("anybor_implacable_march","Game-Defined (Disabled)");
            check_label("anybor_multihit_glitch","Game-Defined (Disabled)");
            check_label("anybor_touch_of_death","Game-Defined (Disabled)");
            engine_game_cheats(OBOR_CHEAT_HEALTH|OBOR_CHEAT_IMPLACABLE|OBOR_CHEAT_TOD|OBOR_CHEAT_LIVES);
            publish_system_type_sets();
            check_label("anybor_health","Game-Defined (Infinite)");
            check_label("anybor_energy","Game-Defined (Normal)");
            check_label("anybor_implacable_march","Game-Defined (Enabled)");
            check_label("anybor_multihit_glitch","Game-Defined (Disabled)");
            check_label("anybor_touch_of_death","Game-Defined (Enabled)");
            // A game's own infinite lives or credits are named instead of the amount.
            check_label("anybor_lives","Game-Defined (Infinite)");
            check_label("anybor_credits","Game-Defined (5)");
            engine_game_cheats(OBOR_CHEAT_ENERGY|OBOR_CHEAT_MULTIHIT|OBOR_CHEAT_CREDITS);
            publish_system_type_sets();
            check_label("anybor_health","Game-Defined (Normal)");
            check_label("anybor_energy","Game-Defined (Infinite)");
            check_label("anybor_multihit_glitch","Game-Defined (Enabled)");
            check_label("anybor_lives","Game-Defined (3)");
            check_label("anybor_credits","Game-Defined (Infinite)");
            // Repeating the same report declares nothing again.
            {
                const unsigned before=fixture.registrations;
                engine_game_cheats(OBOR_CHEAT_ENERGY|OBOR_CHEAT_MULTIHIT|OBOR_CHEAT_CREDITS);
                publish_system_type_sets();
                assert(fixture.registrations==before);
            }
            for (unsigned build : {7142u,7369u,7391u}) {
                g_cheat_options=profile_cheat_options(build);
                fixture.update_display();
                assert(fixture.cheat_visible[0]==(build==7391u));
                assert(fixture.cheat_visible[1]==(build==7391u));
                assert(fixture.cheat_visible[2]==(build>=7369u));
                assert(fixture.cheat_visible[3]==(build>=7369u));
            }
            // Rumble names the game's per-player settings once the engine reports them.
            check_label("anybor_rumble",NULL);
            const struct { uint32_t players; const char *label; } rumbles[]={
                {0u,"Game-Defined (Disabled)"},{15u,"Game-Defined (Enabled)"},
                {1u,"Game-Defined (Per Player)"},{14u,"Game-Defined (Per Player)"}};
            for (const auto &rumble : rumbles) {
                engine_game_rumble(rumble.players);
                publish_system_type_sets();
                check_label("anybor_rumble",rumble.label);
            }
            assert(fixture.rumble_visible);
            // A build without vibration does not offer the option.
            g_rumble_absent=true;
            g_sets_pending=true;
            publish_system_type_sets();
            assert(!fixture.rumble_visible);
            check_label("anybor_rumble",NULL);
            fixture.option_value="Arcade Machine 2";
            reset_game_option_metadata();
            publish_system_type_sets();
            assert(system_type_option()==2 && g_published_set_count==2);
            check_label("anybor_coin_slots",NULL);
            check_label("anybor_lives",NULL);
            check_label("anybor_credits",NULL);
            for (const char *key : {"anybor_health","anybor_energy","anybor_implacable_march",
                                    "anybor_multihit_glitch","anybor_touch_of_death"})
                check_label(key,NULL);
            for (bool visible : fixture.cheat_visible) assert(!visible);
            assert(fixture.rumble_visible);
            check_label("anybor_rumble",NULL);
            fixture.option_value=NULL;
            engine_sets_loaded(0,NULL,-1);
            publish_system_type_sets();
            ++registration_checks;
        }
    }
    env_cb=NULL;active=NULL;
}
}
'''
        calls.append(name + '::run();')
    source += '\nint main(void){\n' + '\n'.join(calls) + r'''
printf("registrations=%u selections=%u\n",registration_checks,selection_checks);
}
'''
    return source, len(fixtures) * 10


class CoreOptionTests(unittest.TestCase):
    def test_crt_option_order_checks_complete_grouped_registration(self):
        from test_crt import check_option_order
        keys = ['anybor_crt_tv', 'anybor_crt_oversize_canvas_width', 'anybor_crt_oversize_canvas_height',
                'anybor_os_screen_orientation',
                'anybor_image_rotation', 'anybor_analog', 'anybor_rumble', 'anybor_macros',
                'anybor_engine', 'anybor_engine_3000_3499', 'anybor_engine_3500_3749',
                'anybor_engine_3750_3999', 'anybor_engine_4000_4999', 'anybor_engine_5000_plus',
                'anybor_state_content', 'anybor_state_compression', 'anybor_screenshot_files', 'anybor_file_logging', 'anybor_gamelog',
                'anybor_system_type', 'anybor_coins_per_credit', 'anybor_unlock_all_secrets', 'anybor_allow_inserting_coins', 'anybor_coin_slots', 'anybor_lives', 'anybor_credits', 'anybor_health', 'anybor_energy', 'anybor_implacable_march', 'anybor_multihit_glitch', 'anybor_touch_of_death', 'anybor_content_overrides', 'anybor_zip_content_loading_mode', 'anybor_clear_local_data', 'anybor_clear_game_cache', 'anybor_clear_all_caches']
        for version in (0, 1, 2, 9):
            check_option_order('option_order=' + '|'.join(keys) + '\n', 252, 128, version)
            for bad in (keys[:-1], keys + ['unexpected'], keys[:4] + keys[5:],
                        keys[:5] + list(reversed(keys[5:])), keys + [keys[-1]]):
                with self.assertRaises(AssertionError):
                    check_option_order('option_order=' + '|'.join(bad) + '\n', 252, 128, version)
        with self.assertRaises(AssertionError):
            check_option_order('', 252, 128, 2)

    def test_complete_lists_defaults_lifetimes_and_getter_across_interface_boundary(self):
        inputs = [GLUE, GLUE.with_name('anybor_abi.h'), HEADER, STATE, ROOT / 'src/third_party/libretro.h',
                  Path(__file__), Path(function.__code__.co_filename)]
        identities = {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
        source, registrations = program(GLUE.read_text(), HEADER.read_text())
        result, retired = None, []
        try:
            with tempfile.TemporaryDirectory(prefix='anybor-core-options-') as temp:
                work = Path(temp)
                try:
                    path = work / 'probe.cpp'
                    path.write_text(source)
                    result = subprocess.run(shlex.split(os.environ.get('HOST_CXX', 'c++')) + [
                        '-std=c++11', '-Wall', '-Wextra', '-Werror', '-g',
                        '-Wno-error=deprecated-declarations', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=undefined', '-I', str(ROOT / 'src/third_party'),
                        str(path), '-o', str(work / 'probe')], capture_output=True,
                        text=True, timeout=60)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    result = subprocess.run([str(work / 'probe')], capture_output=True,
                                            text=True, timeout=20, cwd=work)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertRegex(result.stdout, r'^registrations=' + str(registrations) + r' selections=[1-9][0-9]*\n$')
                    self.assertEqual(result.stderr, '')
                    self.assertTrue(all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest
                                        for p, digest in identities.items()), 'Probe inputs changed')
                    print(result.stdout.strip())
                finally:
                    retired = [dict(path=str(p), bytes=p.stat().st_size,
                                    sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                               for p in sorted(work.iterdir()) if p.is_file()]
        finally:
            self.assertTrue(all(not Path(row['path']).exists() for row in retired))
            if result is not None:
                record_process('core-options', 'catalogue-boundary', result,
                               dict(inputs=identities, temporary_files=retired,
                                    temporary_files_retired=True, full_engine_acceptance=False))


if __name__ == '__main__':
    unittest.main()
