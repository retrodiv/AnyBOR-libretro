/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
/*
 * <game>.cfg and default.cfg in the format of the original build of the
 * selected profile, as its Windows release writes it.
 *
 * The engine passes its settings "record": the original record without the
 * SDL video block, which the core does not have, with the core's own key codes
 * (100 + port * 32 + RetroPad button). This file inserts that block, keeps its
 * values as they were read, and translates the key words:
 *
 *   keyboard (player 1)  SDL 1.2 keysyms up to build 4107, SDL 2 scancodes
 *                        from build 4111
 *   pads (players 2-4)   JOY_LIST_FIRST + JOY_MAX_INPUTS * player + input,
 *                        500/32 up to 3742, 600/32 up to 6119, 600/64 from
 *                        6175
 *
 * A key word of the file without a RetroPad equivalent is kept in the file
 * while its action is not redefined; the action gets its default button, or
 * another free one. "None" is the original's unbound action and stays unbound,
 * except for a whole row of players 2-4 from build 7123, which is how those
 * originals leave the players they do not bind: the core binds its defaults.
 *
 * No original's clearsettings or "default" key setup touches the Exit word, so
 * it outlives both: a file of another version leaves its Exit keys in place.
 * The builds that bind devices (before 7404) assign no key word at all, and
 * keep every one of them.
 *
 * Settings records written by AnyBOR before this format have no SDL block and
 * hold core codes: a file is such a record when its length is not the length
 * of the original record and every key word is 0, "none" or a core code. The
 * length is what decides, because the SDL 1.2 keysyms of 'd' to 'z' are also
 * core codes.
 */
#ifndef ANYBOR_CFG_H
#define ANYBOR_CFG_H

#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define ANYBOR_CFG_PLAYERS 4
#define ANYBOR_CFG_ACTIONS 13       /* 12 before build 4453: no Exit key */
#define ANYBOR_CFG_ESC 12
#define ANYBOR_CFG_CAPACITY 1024
#define ANYBOR_CFG_CORE_FIRST 100
#define ANYBOR_CFG_CORE_SPAN 32
#define ANYBOR_CFG_CORE_END (ANYBOR_CFG_CORE_FIRST + ANYBOR_CFG_PLAYERS * ANYBOR_CFG_CORE_SPAN)
#define ANYBOR_CFG_NONE (601 + 64 * 99)
/* A core binding to a button without an original key (Select and beyond).
 * Every original ignores a key this large. */
#define ANYBOR_CFG_PRIVATE 0x43520000

/* Flags of the record. */
/* 6330-lns: one word follows the SDL block, and player 1 has other default
 * attack, jump and special keys. */
#define ANYBOR_CFG_TRAILING_VSYNC 1
#define ANYBOR_CFG_DEVICE_KEYS 2    /* the build binds devices: keys are unused */

/* Record of the builds with bit-field settings (before 3761). */
#define ANYBOR_CFG_EARLY_END 237
#define ANYBOR_CFG_EARLY_SIZE 248

typedef struct
{
    int keys_at;    /* offset of keys[0][0] */
    int per_player; /* key words of one player */
    size_t insert;  /* record bytes before the SDL block */
    size_t skip;    /* SDL block and its padding */
    size_t length;  /* original record */
} anybor_cfg_layout;

/* Bytes of the last file read, with the values the core does not keep, and the
 * key words it could not translate. Engine statics: save states cover them. */
static struct
{
    unsigned char image[ANYBOR_CFG_CAPACITY];
    size_t image_length;
    int32_t original[ANYBOR_CFG_PLAYERS][ANYBOR_CFG_ACTIONS];
    int32_t assigned[ANYBOR_CFG_PLAYERS][ANYBOR_CFG_ACTIONS];
    unsigned char kept[ANYBOR_CFG_PLAYERS][ANYBOR_CFG_ACTIONS];
    /* The key words of a build that binds devices: it never assigns them. */
    int32_t device[ANYBOR_CFG_PLAYERS * ANYBOR_CFG_ACTIONS];
} anybor_cfg_state;

/* RetroPad button of each action, in the order of the keys array: Up, Down,
 * Left, Right, Attack1-4, Jump, Special, Start, Screenshot, Exit. */
static const unsigned char anybor_cfg_buttons[ANYBOR_CFG_ACTIONS] = {
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 11
};

/* clearsettings: everything but the Exit words (and the device builds' key
 * words) is forgotten. */
static inline void anybor_cfg_reset(void)
{
    anybor_cfg_state.image_length = 0;
    for (int player = 0; player < ANYBOR_CFG_PLAYERS; ++player)
        memset(anybor_cfg_state.kept[player], 0, ANYBOR_CFG_ESC);
}

/* The menu bound this action: its key of the file is replaced. */
static inline void anybor_cfg_redefined(int player, int action)
{
    if (player >= 0 && player < ANYBOR_CFG_PLAYERS &&
        action >= 0 && action < ANYBOR_CFG_ACTIONS)
        anybor_cfg_state.kept[player][action] = 0;
}

/* The menu restored the defaults of a player, which leave Exit as it was. */
static inline void anybor_cfg_forget(int player)
{
    if (player >= 0 && player < ANYBOR_CFG_PLAYERS)
        memset(anybor_cfg_state.kept[player], 0, ANYBOR_CFG_ESC);
}

/* Key word the original Windows build uses by default for an action. */
static inline int32_t anybor_cfg_original_key(unsigned build, unsigned flags,
                                              int player, int action)
{
    /* SDLK_UP ... and SDL_SCANCODE_UP ... */
    static const int16_t sdl1[ANYBOR_CFG_ACTIONS] = {
        273, 274, 276, 275, 'a', 's', 'z', 'x', 'd', 'f', 13, 293, 27
    };
    static const int16_t sdl2[ANYBOR_CFG_ACTIONS] = {
        82, 81, 80, 79, 4, 22, 29, 27, 7, 9, 40, 69, 41
    };
    /* 6330-lns (SDL 2): Attack2 f, Jump s, Special d. */
    static const int16_t lns[ANYBOR_CFG_ACTIONS] = {
        82, 81, 80, 79, 4, 9, 29, 27, 22, 7, 40, 69, 41
    };
    /* CONTROL_DEFAULT2_*: up, right, down and left are inputs 1 to 4. */
    static const unsigned char pad[ANYBOR_CFG_ACTIONS] = {
        1, 3, 4, 2, 5, 6, 7, 8, 9, 10, 11, 12, 15
    };
    const int first = build < 3761u ? 500 : 600;
    const int span = build < 6175u ? 32 : 64;
    if (!player)
    {
        if (flags & ANYBOR_CFG_TRAILING_VSYNC)
            return lns[action];
        return build < 4111u ? sdl1[action] : sdl2[action];
    }
    return first + span * player + pad[action];
}

static inline int anybor_cfg_is_core(int32_t key)
{
    return key >= ANYBOR_CFG_CORE_FIRST && key < ANYBOR_CFG_CORE_END;
}

static inline int32_t anybor_cfg_encode(unsigned build, unsigned flags, int32_t key)
{
    if (!anybor_cfg_is_core(key))
        return key;
    const int port = (key - ANYBOR_CFG_CORE_FIRST) / ANYBOR_CFG_CORE_SPAN;
    const int button = (key - ANYBOR_CFG_CORE_FIRST) % ANYBOR_CFG_CORE_SPAN;
    for (int action = 0; action < ANYBOR_CFG_ACTIONS; ++action)
        if (anybor_cfg_buttons[action] == button)
            return anybor_cfg_original_key(build, flags, port, action);
    return ANYBOR_CFG_PRIVATE | key;
}

/* Core code of a key word of the file, or -1 without an equivalent. */
static inline int32_t anybor_cfg_decode(unsigned build, unsigned flags, int32_t key)
{
    if ((key & ~0xffff) == ANYBOR_CFG_PRIVATE && anybor_cfg_is_core(key & 0xffff))
        return key & 0xffff;
    for (int port = 0; port < ANYBOR_CFG_PLAYERS; ++port)
        for (int action = 0; action < ANYBOR_CFG_ACTIONS; ++action)
            if (anybor_cfg_original_key(build, flags, port, action) == key)
                return ANYBOR_CFG_CORE_FIRST + port * ANYBOR_CFG_CORE_SPAN +
                       anybor_cfg_buttons[action];
    return -1;
}

static inline anybor_cfg_layout anybor_cfg_layout_of(unsigned build, size_t size,
                                                     unsigned flags)
{
    anybor_cfg_layout layout;
    layout.per_player = build < 4453u ? 12 : 13;
    if (build < 3761u)
    {
        layout.keys_at = 24;
        layout.insert = ANYBOR_CFG_EARLY_END;
        layout.length = ANYBOR_CFG_EARLY_SIZE;
        layout.skip = layout.length - layout.insert;
        return layout;
    }
    /* usesound, soundrate and soundbits left the record before 6997. */
    layout.keys_at = build < 6997u ? 52 : 40;
    layout.insert = size - (flags & ANYBOR_CFG_TRAILING_VSYNC ? 4 : 0);
    /* usegl[2], glscale, glfilter[2]; one word each from 4574. */
    layout.skip = build < 4574u ? 20 : 12;
    layout.length = size + layout.skip;
    return layout;
}

static inline void anybor_cfg_word(unsigned char *at, int32_t value)
{
    memcpy(at, &value, sizeof(value));
}

static inline int32_t anybor_cfg_read_word(const unsigned char *at)
{
    int32_t value;
    memcpy(&value, at, sizeof(value));
    return value;
}

/* The original record with the SDL block of its clearsettings and, over it,
 * what the last file held. */
static inline void anybor_cfg_template(unsigned char *full, unsigned build,
                                       const anybor_cfg_layout *layout)
{
    const float scale = 1.0f;
    memset(full, 0, ANYBOR_CFG_CAPACITY);
    if (build < 3384u)
    {
        memcpy(full + 240, &scale, sizeof(scale));
    }
    else if (build < 3761u)
    {
        full[238] = 1;          /* usegl[1] */
        memcpy(full + 240, &scale, sizeof(scale));
        full[244] = 1;          /* glfilter[0] */
    }
    else if (build < 4574u)
    {
        unsigned char *block = full + layout->insert;
        anybor_cfg_word(block + 4, 1);
        memcpy(block + 8, &scale, sizeof(scale));
        anybor_cfg_word(block + 12, 1);
    }
    else
    {
        unsigned char *block = full + layout->insert;
        anybor_cfg_word(block, 1);
        memcpy(block + 4, &scale, sizeof(scale));
        anybor_cfg_word(block + 8, 1);
    }
    memcpy(full, anybor_cfg_state.image, anybor_cfg_state.image_length);
}

/* Record bytes into their places of the original record. The two bytes of
 * padding before the keys of the bit-field record are the file's. */
static inline void anybor_cfg_spread(unsigned char *full, const unsigned char *record,
                                     size_t size, unsigned build,
                                     const anybor_cfg_layout *layout)
{
    if (build < 3761u)
    {
        memcpy(full, record, 22);
        memcpy(full + 24, record + 24, layout->insert - 24);
        return;
    }
    memcpy(full, record, layout->insert);
    memcpy(full + layout->insert + layout->skip, record + layout->insert,
           size - layout->insert);
}

/* Key word of the file for an action the record binds to "key". */
static inline int32_t anybor_cfg_file_word(unsigned build, unsigned flags,
                                           int player, int action, int32_t key)
{
    if (anybor_cfg_state.kept[player][action] &&
        anybor_cfg_state.assigned[player][action] == key)
        return anybor_cfg_state.original[player][action];
    anybor_cfg_state.kept[player][action] = 0;
    return anybor_cfg_encode(build, flags, key);
}

static inline void anybor_cfg_write(FILE *file, const void *data, size_t size,
                                    unsigned build, unsigned flags)
{
    const unsigned char *record = (const unsigned char *)data;
    const anybor_cfg_layout layout = anybor_cfg_layout_of(build, size, flags);
    unsigned char full[ANYBOR_CFG_CAPACITY];
    if (layout.length > ANYBOR_CFG_CAPACITY)
        return;
    anybor_cfg_template(full, build, &layout);
    anybor_cfg_spread(full, record, size, build, &layout);
    for (int player = 0; player < ANYBOR_CFG_PLAYERS; ++player)
        for (int action = 0; action < layout.per_player; ++action)
        {
            const int at = (player * layout.per_player + action) * 4;
            int32_t key = anybor_cfg_read_word(record + layout.keys_at + at);
            if (flags & ANYBOR_CFG_DEVICE_KEYS)
                key = anybor_cfg_state.device[player * layout.per_player + action];
            else
                key = anybor_cfg_file_word(build, flags, player, action, key);
            anybor_cfg_word(full + layout.keys_at + at, key);
        }
    fwrite(full, 1, layout.length, file);
}

/* Give every action without an equivalent a button of its own player: the
 * default one if it is free, and otherwise another free one. */
static inline void anybor_cfg_assign(unsigned char *keys, int per_player)
{
    static const unsigned char order[ANYBOR_CFG_ACTIONS] = {
        4, 5, 6, 7, 8, 9, 10, 0, 1, 2, 3, 12, 11
    };
    unsigned char used[ANYBOR_CFG_PLAYERS][16] = {{0}};
    for (int i = 0; i < ANYBOR_CFG_PLAYERS * per_player; ++i)
    {
        const int32_t key = anybor_cfg_read_word(keys + i * 4);
        if (!anybor_cfg_state.kept[i / per_player][i % per_player] && anybor_cfg_is_core(key))
        {
            const int button = (key - ANYBOR_CFG_CORE_FIRST) % ANYBOR_CFG_CORE_SPAN;
            if (button < 16)
                used[(key - ANYBOR_CFG_CORE_FIRST) / ANYBOR_CFG_CORE_SPAN][button] = 1;
        }
    }
    /* All free defaults first, so no other choice takes one of them. */
    for (int other = 0; other < 2; ++other)
        for (int player = 0; player < ANYBOR_CFG_PLAYERS; ++player)
            for (int action = 0; action < per_player && action < ANYBOR_CFG_ESC; ++action)
            {
                unsigned char *at = keys + (player * per_player + action) * 4;
                int button = anybor_cfg_buttons[action];
                if (!anybor_cfg_state.kept[player][action] || anybor_cfg_read_word(at))
                    continue;
                if (other)
                {
                    int i = 0;
                    while (i < ANYBOR_CFG_ACTIONS && used[player][order[i]])
                        ++i;
                    if (i == ANYBOR_CFG_ACTIONS)
                        continue;
                    button = order[i];
                }
                else if (used[player][button])
                    continue;
                used[player][button] = 1;
                anybor_cfg_word(at, ANYBOR_CFG_CORE_FIRST +
                                    player * ANYBOR_CFG_CORE_SPAN + button);
            }
}

/* Every bound action of a row is "none"; Exit is never bound. */
static inline int anybor_cfg_unbound_row(const unsigned char *row)
{
    for (int action = 0; action < ANYBOR_CFG_ESC; ++action)
        if (anybor_cfg_read_word(row + action * 4) != ANYBOR_CFG_NONE)
            return 0;
    return 1;
}

/* "record" holds the current defaults on entry. Returns 0, with the file at
 * its start, for a record AnyBOR wrote in its former format; otherwise the
 * record holds the settings of the file. As the original's fread, a shorter
 * file leaves the rest at the defaults. */
static inline int anybor_cfg_read(FILE *file, void *data, size_t size,
                                  unsigned build, unsigned flags)
{
    unsigned char *record = (unsigned char *)data;
    const anybor_cfg_layout layout = anybor_cfg_layout_of(build, size, flags);
    const int keys = ANYBOR_CFG_PLAYERS * layout.per_player;
    unsigned char input[ANYBOR_CFG_CAPACITY + 1], full[ANYBOR_CFG_CAPACITY];
    size_t length;
    int former = 1;
    if (layout.length > ANYBOR_CFG_CAPACITY)
        return 0;
    length = fread(input, 1, sizeof(input), file);
    for (int i = 0; i < keys && (size_t)(layout.keys_at + (i + 1) * 4) <= length; ++i)
    {
        const int32_t key = anybor_cfg_read_word(input + layout.keys_at + i * 4);
        former &= !key || key == ANYBOR_CFG_NONE || anybor_cfg_is_core(key);
    }
    anybor_cfg_reset();
    if (length != layout.length && former)
    {
        rewind(file);
        return 0;
    }
    if (length > layout.length)
        length = layout.length;
    anybor_cfg_template(full, build, &layout);
    anybor_cfg_spread(full, record, size, build, &layout);
    for (int i = 0; i < keys; ++i)
    {
        unsigned char *at = full + layout.keys_at + i * 4;
        anybor_cfg_word(at, anybor_cfg_file_word(build, flags, i / layout.per_player,
                                                 i % layout.per_player,
                                                 anybor_cfg_read_word(at)));
    }
    memcpy(full, input, length);
    if (flags & ANYBOR_CFG_DEVICE_KEYS)
        for (int i = 0; i < keys; ++i)
            anybor_cfg_state.device[i] = anybor_cfg_read_word(full + layout.keys_at + i * 4);
    memcpy(anybor_cfg_state.image, full, layout.length);
    anybor_cfg_state.image_length = layout.length;

    if (build < 3761u)
        memcpy(record, full, layout.insert);
    else
    {
        unsigned char defaults[ANYBOR_CFG_PLAYERS * ANYBOR_CFG_ACTIONS * 4];
        memcpy(defaults, record + layout.keys_at, (size_t)keys * 4);
        memcpy(record, full, layout.insert);
        memcpy(record + layout.insert, full + layout.insert + layout.skip,
               size - layout.insert);
        memcpy(record + layout.keys_at, defaults, (size_t)keys * 4);
    }
    if (flags & ANYBOR_CFG_DEVICE_KEYS)
        return 1;
    for (int i = 0; i < keys; ++i)
    {
        const int player = i / layout.per_player, action = i % layout.per_player;
        const int32_t key = anybor_cfg_read_word(full + layout.keys_at + i * 4);
        int32_t code = anybor_cfg_decode(build, flags, key);
        if (key == ANYBOR_CFG_NONE &&
            !(player && build >= 7123u &&
              anybor_cfg_unbound_row(full + layout.keys_at +
                                     (size_t)player * layout.per_player * 4)))
            code = ANYBOR_CFG_NONE;
        anybor_cfg_state.kept[player][action] = code < 0;
        if (code < 0)
        {
            anybor_cfg_state.original[player][action] = key;
            code = 0;
        }
        anybor_cfg_word(record + layout.keys_at + i * 4, code);
    }
    anybor_cfg_assign(record + layout.keys_at, layout.per_player);
    for (int i = 0; i < keys; ++i)
        anybor_cfg_state.assigned[i / layout.per_player][i % layout.per_player] =
            anybor_cfg_read_word(record + layout.keys_at + i * 4);
    return 1;
}

/* Builds up to 3742 save bit fields laid out by their own GCC. The record is
 * built at those offsets, whatever layout the core's compiler gives the
 * structure (MinGW differs). Offset and width of every scalar field: */
#define ANYBOR_CFG_EARLY_SCALARS(X) \
    X(compatibleversion, 0, 4) X(gamma, 4, 2) X(brightness, 6, 2) \
    X(usesound, 8, 1) X(soundrate, 9, 2) X(soundvol, 11, 2) X(usemusic, 13, 1) \
    X(musicvol, 14, 2) X(effectvol, 16, 2) X(soundbits, 18, 1) X(usejoy, 19, 1) \
    X(mode, 20, 1) X(windowpos, 21, 1) X(showtitles, 216, 1) \
    X(videoNTSC, 217, 1) X(logo, 232, 1) X(uselog, 233, 1) \
    X(debuginfo, 234, 1) X(fullscreen, 235, 1) X(stretch, 236, 1)

#endif
