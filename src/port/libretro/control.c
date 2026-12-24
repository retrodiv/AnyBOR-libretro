/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me>
 * Earlier incorporated material retains its original authorship notices. */
/*
 * AnyBOR input backend.
 *
 * The glue pushes held-button state into obor_pad[player][button] through
 * the ABI; this file translates it into the engine's keycode/bitmask model.
 */
#include "libretroport.h"
#include "control.h"
#include "anybor_abi.h"

#include <stdio.h>
#include <string.h>

static int key_down(int code)
{
    if (code < OBOR_KEYBASE || code >= OBOR_KEYBASE + 4 * OBOR_KEYSPAN)
        return 0;
    int player = (code - OBOR_KEYBASE) / OBOR_KEYSPAN;
    int button = (code - OBOR_KEYBASE) % OBOR_KEYSPAN;
    return button < 16 && obor_pad[player][button];
}

static unsigned char prev_pad[4][16];
/* The pad state read by the engine's last control_update. The glue refreshes
 * obor_pad before the engine resumes from its frame yield, which comes after
 * that update in the menu loops. The key scan must see the same press as the
 * menu's bothnewkeys, as the original SDL port took both from one event poll:
 * reading the live pad would report a press one loop pass early, so the
 * engine's own bothnewkeys guard would clear the wrong pass and the press
 * would act once more as a menu action. */
static unsigned char scan_pad[4][16];

static void capture_scan_pad(void)
{
    memcpy(scan_pad, obor_pad, sizeof(scan_pad));
}

static int scan_virtual_key(int ports)
{
    int hit = 0;
    for (int port = 0; port < ports && !hit; ++port) {
        for (int button = 0; button < 16; ++button) {
            if (scan_pad[port][button] && !prev_pad[port][button]) {
                hit = OBOR_KEY(port, button);
                break;
            }
        }
    }
    memcpy(prev_pad, scan_pad, sizeof(prev_pad));
    return hit;
}

static char *virtual_key_name(unsigned int keycode)
{
    static const char *btn_names[16] = {
        "Up", "Down", "Left", "Right", "Attack1", "Attack2", "Attack3",
        "Attack4", "Jump", "Special", "Start", "Esc", "Shot", "?", "?", "?",
    };
    static char name[32];
    if (keycode >= OBOR_KEYBASE && keycode < OBOR_KEYBASE + 4 * OBOR_KEYSPAN) {
        int port = ((int)keycode - OBOR_KEYBASE) / OBOR_KEYSPAN;
        int button = ((int)keycode - OBOR_KEYBASE) % OBOR_KEYSPAN;
        snprintf(name, sizeof(name), "P%d %s", port + 1,
                 button < 16 ? btn_names[button] : "?");
        return name;
    }
    return (char *)"None";
}

#if OBOR_ENGINE_BUILD >= 8023 || OBOR_ENGINE_BUILD == 7533

/* The controller branch indexes devices, not a global keyboard keyspace.
 * Each frontend port is a stable device. Mappings contain RetroPad button
 * numbers, and all four devices use the same default layout. */
static int mappings[4][OBOR_INPUT_COUNT];
static int initialized;
static int mapping_ready;
static int remap_device = -1;
static int remap_key = -1;
static unsigned char remap_previous[16];
static const int default_buttons[OBOR_INPUT_COUNT] = {
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 11
};

/* <game>.controls and default.controls as builds 7369, 7391 and 8023-ncc-dev
 * write them: one record for each device name, with the name, a key word for
 * each action and a mark.
 *
 * A port takes the record of a pad in the order of the file, then the port
 * after the last pad takes the keyboard record, as the originals number their
 * devices; the remaining ports have records under the core's own names, which
 * the originals keep and do not use. A key word is translated through the
 * default bindings of its device. One without a RetroPad equivalent stays in
 * the file while its action is not redefined, and the action gets its default
 * button, or another free one. Records of other devices are written back as
 * they were read. */
#define CONTROLS_RECORDS 128
#define CONTROLS_NAME 64
#define CONTROLS_SENTINEL UINT32_C(0x9cf232d4)
/* Key words that no original reads as pressed: a core button without an
 * original key, and no button. */
#define CONTROLS_PRIVATE 480
#define CONTROLS_UNBOUND (CONTROLS_PRIVATE + 31)
/* A record written by AnyBOR before this format. */
#define CONTROLS_FORMER_SIZE (8 + 4 * OBOR_INPUT_COUNT * 4)

enum { CONTROLS_KEYBOARD, CONTROLS_PAD, CONTROLS_JOYSTICK };

typedef struct {
    char name[CONTROLS_NAME];
    int32_t map[OBOR_INPUT_COUNT];
} controls_record;

static controls_record records[CONTROLS_RECORDS];
static int record_count;
static struct {
    char name[CONTROLS_NAME];
    int kind;
    int base;                       /* first direction of a joystick */
    int assigned[OBOR_INPUT_COUNT]; /* buttons whose key words are current */
} ports[4];

/* SDL_SCANCODE_UP, DOWN, LEFT, RIGHT, A, S, Z, X, D, F, RETURN, F12, ESCAPE */
static const int keyboard_words[OBOR_INPUT_COUNT] = {
    82, 81, 80, 79, 4, 22, 29, 27, 7, 9, 40, 69, 41
};
/* SDL_CONTROLLER_BUTTON_* of a game controller and the buttons of a joystick
 * from Attack1 on, as each build assigns them. */
#if OBOR_ENGINE_BUILD == 7533
static const int pad_words[OBOR_INPUT_COUNT] = {
    11, 12, 13, 14, 0, 2, 9, 10, 1, 3, 6, 4, 1
};
static const int joystick_words[OBOR_INPUT_COUNT - 4] = {
    0, 3, 4, 5, 1, 2, 6, 7, 2
};
#else
static const int pad_words[OBOR_INPUT_COUNT] = {
    11, 12, 13, 14, 0, 3, 10, 9, 1, 2, 6, 4, 41
};
static const int joystick_words[OBOR_INPUT_COUNT - 4] = {
    0, 2, 5, 4, 1, 3, 6, 7, 41
};
#endif

static int default_word(int kind, int base, int action)
{
    if (kind == CONTROLS_KEYBOARD)
        return keyboard_words[action];
    if (kind == CONTROLS_PAD)
        return pad_words[action];
    if (action >= 4)
        return joystick_words[action - 4];
    return base < 0 ? -1 : base + action;
}

/* Core button of a key word, -1 for none, or -2 without an equivalent. */
static int decode_word(int kind, int base, int action, int32_t word)
{
    if (word >= CONTROLS_PRIVATE && word < CONTROLS_PRIVATE + 16)
        return word - CONTROLS_PRIVATE;
    if (word == CONTROLS_UNBOUND)
        return -1;
    if (word < 0)
        return -2;
    if (word == default_word(kind, base, action))
        return default_buttons[action];
    for (int other = 0; other < OBOR_INPUT_COUNT; ++other)
        if (word == default_word(kind, base, other))
            return default_buttons[other];
    return -2;
}

static int32_t encode_button(int kind, int base, int action, int button)
{
    if (button < 0)
        return CONTROLS_UNBOUND;
    for (int other = 0; other < OBOR_INPUT_COUNT; ++other) {
        if (default_buttons[other] != button)
            continue;
        const int word = default_word(kind, base, other);
        if (word >= 0 && decode_word(kind, base, action, word) == button)
            return word;
    }
    return CONTROLS_PRIVATE + button;
}

static controls_record *find_record(const char *name)
{
    for (int i = 0; i < record_count; ++i)
        if (!strcmp(records[i].name, name))
            return &records[i];
    return NULL;
}

static int is_keyboard_name(const char *name)
{
    return !strcmp(name, "Keyboard") || !strcmp(name, "On-Screen Controller");
}

static int is_core_name(const char *name)
{
    return !strncmp(name, "RetroPad ", 9) && name[9] >= '1' &&
        name[9] <= '4' && !name[10];
}

static void forget_assigned(int device)
{
    for (int button = 0; button < OBOR_INPUT_COUNT; ++button)
        ports[device].assigned[button] = -2;
}

static void name_port(int device, const char *name, int kind)
{
    snprintf(ports[device].name, sizeof(ports[device].name), "%s", name);
    ports[device].kind = kind;
    ports[device].base = -1;
    forget_assigned(device);
}

/* A joystick record matches the joystick defaults better than a controller's. */
static void classify_pad(int device, const controls_record *record)
{
    int directions = 0, base = -1, pad = 0, joystick;
    for (int action = 0; action < 4; ++action) {
        /* Bounded: no joystick has thousands of inputs. */
        const int first = record->map[action] >= action && record->map[action] < 4096
            ? record->map[action] - action : -1;
        int agree = 0;
        for (int other = 0; other < 4; ++other)
            agree += first >= 0 && record->map[other] == first + other;
        if (agree > directions) {
            directions = agree;
            base = first;
        }
    }
    joystick = directions;
    for (int action = 0; action < OBOR_INPUT_COUNT - 1; ++action) {
        pad += record->map[action] == pad_words[action];
        if (action >= 4)
            joystick += record->map[action] == joystick_words[action - 4];
    }
    if (joystick > pad) {
        ports[device].kind = CONTROLS_JOYSTICK;
        ports[device].base = base;
    }
}

/* Give the actions of a record's port their buttons. */
static void apply_record(int device, const controls_record *record)
{
    static const unsigned char order[OBOR_INPUT_COUNT] = {
        4, 5, 6, 7, 8, 9, 10, 0, 1, 2, 3, 12, 11
    };
    unsigned char used[16] = {0};
    int *map = mappings[device];
    for (int action = 0; action < OBOR_INPUT_COUNT; ++action) {
        map[action] = decode_word(ports[device].kind, ports[device].base,
                                  action, record->map[action]);
        if (map[action] >= 0)
            used[map[action]] = 1;
    }
    for (int other = 0; other < 2; ++other)
        for (int action = 0; action < OBOR_INPUT_COUNT; ++action) {
            int button = default_buttons[action];
            if (map[action] != -2)
                continue;
            if (other) {
                int i = 0;
                while (i < OBOR_INPUT_COUNT && used[order[i]])
                    ++i;
                button = i < OBOR_INPUT_COUNT ? order[i] : -1;
            } else if (used[button])
                continue;
            if (button >= 0)
                used[button] = 1;
            map[action] = button;
        }
    memcpy(ports[device].assigned, map, sizeof(ports[device].assigned));
}

static void defaults(int device)
{
    memcpy(mappings[device], default_buttons, sizeof(default_buttons));
}

bool control_isvaliddevice(int deviceID)
{
    return deviceID >= 0 && deviceID < 4;
}

static void begin_device_input(void)
{
    if (initialized)
        return;
    if (!mapping_ready)
        control_clearmappings();
    initialized = 1;
    remap_device = -1;
    remap_key = -1;
}

static void end_device_input(void)
{
    initialized = 0;
    mapping_ready = 0;
    remap_device = -1;
    remap_key = -1;
}

/* The ports of a file that was not read: every record is written anew. */
static void name_default_ports(void)
{
    static const char *names[4] = {
        "Keyboard", "RetroPad 2", "RetroPad 3", "RetroPad 4"
    };
    for (int device = 0; device < 4; ++device)
        name_port(device, names[device],
                  device ? CONTROLS_PAD : CONTROLS_KEYBOARD);
}

static void bind_records(void)
{
    const controls_record *keyboard = find_record("Keyboard");
    int device = 0;
    if (!keyboard)
        keyboard = find_record("On-Screen Controller");
    for (int i = 0; i < record_count && device < 4; ++i) {
        if (is_keyboard_name(records[i].name) || is_core_name(records[i].name))
            continue;
        name_port(device, records[i].name, CONTROLS_PAD);
        classify_pad(device, &records[i]);
        ++device;
    }
    if (device < 4)
        name_port(device++, keyboard ? keyboard->name : "Keyboard",
                  CONTROLS_KEYBOARD);
    for (; device < 4; ++device) {
        char name[24];
        snprintf(name, sizeof(name), "RetroPad %d", device + 1);
        name_port(device, name, CONTROLS_PAD);
    }
    for (device = 0; device < 4; ++device) {
        const controls_record *record = find_record(ports[device].name);
        defaults(device);
        if (record)
            apply_record(device, record);
        else
            memcpy(ports[device].assigned, mappings[device],
                   sizeof(ports[device].assigned));
    }
}

void control_clearmappings(void)
{
    for (int device = 0; device < 4; ++device)
        defaults(device);
    record_count = 0;
    name_default_ports();
    mapping_ready = 1;
}

void control_resetmappings(int deviceID)
{
    if (control_isvaliddevice(deviceID)) {
        defaults(deviceID);
        forget_assigned(deviceID);
    }
}

int *control_getmappings(int deviceID)
{
    static int none[OBOR_INPUT_COUNT];
    return control_isvaliddevice(deviceID) ? mappings[deviceID] : none;
}

void control_remapdevice(int deviceID)
{
    remap_device = control_isvaliddevice(deviceID) ? deviceID : -1;
    remap_key = -1;
    if (remap_device >= 0)
        memcpy(remap_previous, obor_pad[remap_device], sizeof(remap_previous));
}

int control_getremappedkey(void)
{
    return remap_key;
}

static void update_device_input(s_playercontrols **players, int count)
{
    obor_poll_tick();
    if (remap_device >= 0 && remap_key < 0) {
        for (int button = 0; button < 16; ++button) {
            if (obor_pad[remap_device][button] && !remap_previous[button]) {
                remap_key = button;
                /* The menu binds this button: its action is redefined even
                 * when it already has it. */
                for (int action = 0; action < OBOR_INPUT_COUNT; ++action)
                    if (mappings[remap_device][action] == button)
                        ports[remap_device].assigned[action] = -2;
                break;
            }
        }
        memcpy(remap_previous, obor_pad[remap_device], sizeof(remap_previous));
    }
    for (int i = 0; i < count; ++i) {
        s_playercontrols *player = players[i];
        uint32_t flags = 0;
        int device = player->deviceID;
        if (control_isvaliddevice(device)) {
            for (int button = 0; button < OBOR_INPUT_COUNT; ++button) {
                int mapped = mappings[device][button];
                if (mapped >= 0 && mapped < 16 && obor_pad[device][mapped])
                    flags |= UINT32_C(1) << button;
            }
        }
        player->newkeyflags = flags & ~player->keyflags;
        player->keyflags = flags;
#if OBOR_ENGINE_BUILD == 7533
        player->kb_break = 0;
#endif
    }
}

static const char *device_key_name(int keycode)
{
    static const char *names[16] = {
        "Up", "Down", "Left", "Right", "Attack 1", "Attack 2",
        "Attack 3", "Attack 4", "Jump", "Special", "Start", "Exit",
        "Screenshot", "Button 13", "Button 14", "Button 15"
    };
    return keycode >= 0 && keycode < 16 ? names[keycode] : "None";
}

const char *control_getdevicename(int deviceID)
{
    static const char *names[4] = {
        "RetroPad 1", "RetroPad 2", "RetroPad 3", "RetroPad 4"
    };
    return control_isvaliddevice(deviceID) ? names[deviceID] : "None";
}

/* The record AnyBOR wrote before it used the originals' format. */
static bool load_former_mappings(FILE *file)
{
    unsigned char input[CONTROLS_FORMER_SIZE + 1];
    int32_t saved[4][OBOR_INPUT_COUNT];
    if (fread(input, 1, sizeof(input), file) != CONTROLS_FORMER_SIZE)
        return false;
    memcpy(saved, input + 8, sizeof(saved));
    for (int device = 0; device < 4; ++device)
        for (int button = 0; button < OBOR_INPUT_COUNT; ++button)
            if (saved[device][button] < -1 || saved[device][button] >= 16)
                return false;
    record_count = 0;
    name_default_ports();
    for (int device = 0; device < 4; ++device)
        for (int button = 0; button < OBOR_INPUT_COUNT; ++button)
            mappings[device][button] = saved[device][button];
    return true;
}

/* As the originals: the known devices are replaced by those of the file, a
 * truncated record ends it and a wrong mark fails without applying it. */
bool control_loadmappings(const char *filename)
{
    char magic[8] = {0};
    bool valid = true;
    FILE *file = fopen(filename, "rb");
    if (!file)
        return false;
    if (fread(magic, 1, sizeof(magic), file) == sizeof(magic) &&
        !memcmp(magic, "ABCTRL01", sizeof(magic))) {
        rewind(file);
        valid = load_former_mappings(file);
        fclose(file);
        return valid;
    }
    rewind(file);
    record_count = 0;
    while (record_count < CONTROLS_RECORDS) {
        controls_record *record = &records[record_count];
        uint32_t mark;
        if (fread(record->name, 1, sizeof(record->name), file) != sizeof(record->name) ||
            fread(record->map, 1, sizeof(record->map), file) != sizeof(record->map) ||
            fread(&mark, 1, sizeof(mark), file) != sizeof(mark))
            break;
        if (mark != CONTROLS_SENTINEL) {
            valid = false;
            break;
        }
        record->name[sizeof(record->name) - 1] = '\0';
        ++record_count;
    }
    fclose(file);
    if (valid)
        bind_records();
    else
        name_default_ports();
    return valid;
}

bool control_savemappings(const char *filename)
{
    const int fresh = !record_count;
    for (int device = 0; device < 4; ++device) {
        controls_record *record = find_record(ports[device].name);
        if (!record) {
            /* A device the file does not have, still at its defaults, needs
             * no record beside those of the file. */
            if (record_count == CONTROLS_RECORDS ||
                (!fresh && !memcmp(mappings[device], default_buttons,
                                   sizeof(default_buttons))))
                continue;
            record = &records[record_count++];
            memset(record, 0, sizeof(*record));
            memcpy(record->name, ports[device].name, sizeof(record->name));
            forget_assigned(device);
        }
        for (int action = 0; action < OBOR_INPUT_COUNT; ++action) {
            if (mappings[device][action] == ports[device].assigned[action])
                continue;
            record->map[action] = encode_button(ports[device].kind,
                ports[device].base, action, mappings[device][action]);
            ports[device].assigned[action] = mappings[device][action];
        }
    }
    FILE *file = fopen(filename, "wb");
    if (!file)
        return false;
    const uint32_t mark = CONTROLS_SENTINEL;
    bool valid = true;
    for (int i = 0; i < record_count && valid; ++i)
        valid = fwrite(records[i].name, 1, sizeof(records[i].name), file) == sizeof(records[i].name) &&
            fwrite(records[i].map, 1, sizeof(records[i].map), file) == sizeof(records[i].map) &&
            fwrite(&mark, 1, sizeof(mark), file) == sizeof(mark);
    if (fclose(file) != 0)
        valid = false;
    return valid;
}
#endif

#if OBOR_ENGINE_BUILD >= 8023

static int legacy_keys[4][OBOR_INPUT_COUNT];
static int legacy_usejoy;

void control_legacy_default_keys(int player, int *keys)
{
    for (int button = 0; button < OBOR_INPUT_COUNT - 1; ++button)
        keys[button] = OBOR_KEY(player, default_buttons[button]);
}

void control_legacy_apply_keys(int player, const int *keys)
{
    if (!control_isvaliddevice(player))
        return;
    memcpy(legacy_keys[player], keys, sizeof(legacy_keys[player]));
    legacy_keys[player][OBOR_INPUT_COUNT - 1] = OBOR_KEY(0, default_buttons[OBOR_INPUT_COUNT - 1]);
}

void control_legacy_usejoy(int enabled)
{
    legacy_usejoy = enabled;
}

void control_legacy_begin_scan(void)
{
    memcpy(prev_pad, scan_pad, sizeof(prev_pad));
}

int control_legacy_scan_key(void)
{
    return scan_virtual_key(legacy_usejoy ? 4 : 1);
}

const char *control_legacy_key_name(int keycode)
{
    return virtual_key_name(keycode);
}

static void update_legacy_input(s_playercontrols **players, int count)
{
    obor_poll_tick();
    capture_scan_pad();
    for (int i = 0; i < count; ++i) {
        s_playercontrols *player = players[i];
        const int device = player->deviceID;
        uint32_t primary = 0;
        uint32_t other = 0;
        if (control_isvaliddevice(device)) {
            for (int button = 0; button < OBOR_INPUT_COUNT; ++button) {
                const int code = legacy_keys[device][button];
                if (!key_down(code))
                    continue;
                if (code < OBOR_KEY(1, 0))
                    primary |= UINT32_C(1) << button;
                else if (legacy_usejoy)
                    other |= UINT32_C(1) << button;
            }
            /* The primary RetroPad stands in for the original keyboard. */
            if (device == 0 && !primary) {
                for (int button = 0; button < OBOR_INPUT_COUNT; ++button) {
                    if (obor_pad[0][default_buttons[button]])
                        primary |= UINT32_C(1) << button;
                }
            }
        }
        const uint32_t flags = primary | other;
        player->newkeyflags = flags & ~player->keyflags;
        player->keyflags = flags;
    }
}

void control_init(void)
{
    begin_device_input();
}

void control_exit(void)
{
    end_device_input();
}

void control_update(s_playercontrols **players, int count)
{
    if (control_uses_master_controls())
        update_legacy_input(players, count);
    else
        update_device_input(players, count);
}

void control_update_keyboard(s_playercontrols *player)
{
    s_playercontrols *one[] = {player};
    control_update(one, 1);
}

const char *control_getkeyname(int deviceID, int keycode)
{
    (void)deviceID;
    return device_key_name(keycode);
}

static int rumble_ratio[4], rumble_ms[4];

void obor_get_rumble(int32_t player, int32_t *ratio, int32_t *msec)
{
    *ratio = 0;
    *msec = 0;
    if (!control_isvaliddevice(player))
        return;
    *ratio = rumble_ratio[player];
    *msec = rumble_ms[player];
    rumble_ratio[player] = 0;
    rumble_ms[player] = 0;
}

void control_rumble(int deviceID, int ratio, int msec)
{
    if (!control_isvaliddevice(deviceID) || ratio <= 0 || msec <= 0)
        return;
    rumble_ratio[deviceID] = 100;
    rumble_ms[deviceID] = msec;
}

#else

static int usejoy = 1;

#if OBOR_ENGINE_BUILD == 7533
extern s_playercontrols *playercontrolpointers[];

bool control_uses_device_mappings(void)
{
    return obor_profile_build && obor_profile_build < 7404u;
}

const char *control_getdevicekeyname(int keycode)
{
    return device_key_name(keycode);
}
#endif

void control_init(int joy_enable)
{
    usejoy = joy_enable;
    memset(prev_pad, 0, sizeof(prev_pad));
    memset(scan_pad, 0, sizeof(scan_pad));
#if OBOR_ENGINE_BUILD == 7533
    if (control_uses_device_mappings() && !initialized) {
        begin_device_input();
        for (int player = 0; player < 4; ++player)
            playercontrolpointers[player]->deviceID = player;
    }
#endif
}

void control_exit(void)
{
#if OBOR_ENGINE_BUILD == 7533
    end_device_input();
#endif
}

int control_usejoy(int enable)
{
    usejoy = enable;
    return usejoy;
}

int control_getjoyenabled(void)
{
    return usejoy;
}

static int flag_to_index(unsigned int flag)
{
    int index = 0;
    unsigned int bit = 1;
    while (!(bit & flag) && index < 31) {
        bit <<= 1;
        index++;
    }
    return index;
}

void control_setkey(s_playercontrols *pcontrols, unsigned int flag, int key)
{
    if (!pcontrols)
        return;
    pcontrols->settings[flag_to_index(flag)] = key;
    pcontrols->keyflags = pcontrols->newkeyflags = 0;
}

#if OBOR_ENGINE_BUILD >= 6391
#if OBOR_ENGINE_BUILD == 6391
extern s_playercontrols default_control;
#define OBOR_DEFAULT_CONTROLS (&default_control)
#else
/* The engine stores the address when it fills its default controls. */
s_playercontrols *obor_default_controls;
#define OBOR_DEFAULT_CONTROLS obor_default_controls
#endif
#if OBOR_ENGINE_BUILD == 6391
extern int allow_default_keys(void);
#define OBOR_DEFAULT_KEYS() ((obor_profile_features & OBOR_PROFILE_LNS_6330) ? allow_default_keys() : \
                             (obor_profile_build >= 6250 && obor_profile_build <= 6510))
#elif OBOR_ENGINE_BUILD == 7533
/* Player one falls back to the default keys from 7420. */
#define OBOR_DEFAULT_KEYS() (obor_default_controls && obor_profile_build >= 7420)
#else
#define OBOR_DEFAULT_KEYS() (obor_default_controls != 0)
#endif
#endif

void control_update(s_playercontrols **playercontrols, int numplayers)
{
#if OBOR_ENGINE_BUILD == 7533
    if (control_uses_device_mappings()) {
        update_device_input(playercontrols, numplayers);
        return;
    }
#endif
    obor_poll_tick();
    capture_scan_pad();
    for (int player = 0; player < numplayers; player++) {
        s_playercontrols *pcontrols = playercontrols[player];
        u64 k = 0;
        for (int i = 0; i < JOY_MAX_INPUTS; i++) {
            if (key_down(pcontrols->settings[i]))
                k |= ((u64)1 << i);
        }
#if OBOR_ENGINE_BUILD >= 6391
        if (player == 0 && !k && OBOR_DEFAULT_KEYS()) {
            for (int i = 0; i < JOY_MAX_INPUTS; i++) {
                if (key_down(OBOR_DEFAULT_CONTROLS->settings[i]))
                    k |= ((u64)1 << i);
            }
        }
#endif
#if OBOR_ENGINE_BUILD == 6391
        if (obor_profile_build && obor_profile_build < 6173)
            k &= UINT32_MAX;
#endif
        pcontrols->kb_break = 0;
        pcontrols->newkeyflags = k & (~pcontrols->keyflags);
        pcontrols->keyflags = k;
    }
}

/* Newly pressed (edge) pad button -> its virtual keycode. Used by the
 * in-game control-binding menu. */
int control_scankey(void)
{
    return scan_virtual_key(4);
}

int keyboard_getlastkey(void)
{
    return control_scankey();
}

char *control_getkeyname(unsigned int keycode)
{
    return virtual_key_name(keycode);
}

/* Rumble: the engine pushes requests here; the glue polls them out once
 * per frame (obor_get_rumble) and drives the frontend's rumble interface. */
static int rumble_ratio[4], rumble_ms[4];

void obor_get_rumble(int32_t player, int32_t *ratio, int32_t *msec)
{
    *ratio = 0;
    *msec = 0;
    if (player < 0 || player >= 4)
        return;
    *ratio = rumble_ratio[player];
    *msec = rumble_ms[player];
    rumble_ratio[player] = 0;
    rumble_ms[player] = 0;
}

#if OBOR_ENGINE_BUILD >= 5000
void control_rumble(int port, int ratio, int msec)
{
#if OBOR_ENGINE_BUILD == 6391
    if (obor_profile_build && obor_profile_build < 6229)
        return;
#endif
#if OBOR_ENGINE_BUILD == 7533
    if (control_uses_device_mappings() && port >= 0 && port < 4)
        port = playercontrolpointers[port]->deviceID;
#endif
    if (port < 0 || port >= 4 || ratio <= 0 || msec <= 0)
        return;
    /* The source engines pass integer 1 as SDL's normalized full strength. */
    rumble_ratio[port] = 100;
    rumble_ms[port] = msec;
}
#else
/* Builds up to 4905 call this but their desktop control_rumble is empty. */
void control_rumble(int port, int msec)
{
    (void)port;
    (void)msec;
}
#endif

#endif /* OBOR_ENGINE_BUILD >= 8023 */
