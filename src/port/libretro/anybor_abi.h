/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me>
 * Earlier incorporated material retains its original authorship notices. */
/*
 * anybor_abi.h — the stable C ABI between the AnyBOR glue core and
 * an engine runtime (one runtime per pinned OpenBOR build).
 *
 * This header is shared by the core and the prepared engine port layer.
 *
 * Runtime interface:
 *   video is PULL  — obor_get_video returns a pointer to the runtime's own
 *                    XRGB8888 buffer, dimensions can change per frame
 *   audio is PULL  — obor_get_audio mixes and writes interleaved stereo s16
 *   input is PUSH  — obor_set_button sets held state per (player, button)
 *   one frame      = one obor_run_frame() call
 */
#ifndef OBOR_ABI_H
#define OBOR_ABI_H

#include <stdint.h>

#if UINTPTR_MAX < UINT64_MAX
#error AnyBOR requires a 64-bit target
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define OBOR_ABI_VERSION 21u

#define OBOR_EXIT_MEMORY_FAULT (-2)
#define OBOR_LOW_RAM_MESSAGE "Not enough RAM to run this game."
#define OBOR_PROFILE_ATTACK_HISTORY_FOUR (1u << 0)
#define OBOR_PROFILE_SELECTION_ESCAPE_9 (1u << 1)
#define OBOR_PROFILE_LNS_6330 (1u << 2)
#define OBOR_PROFILE_NCC_8023 (1u << 3)
#define OBOR_PROFILE_FAB_8028 (1u << 4)
enum { OBOR_RESOURCE_FILE_OPEN = 1, OBOR_RESOURCE_FILE_CLOSE,
       OBOR_RESOURCE_FD_OPEN, OBOR_RESOURCE_FD_CLOSE };

/* Snapshot-arena fixed virtual address, shared by the glue (which CLAIMS
 * the range in a load-time constructor, before the frontend allocates its
 * own high mappings) and every engine's allocator (which ADOPTS it). The
 * base must be a compile-time constant identical across processes: save
 * states carry absolute dlmalloc chunk pointers into it, so cross-process
 * state load / netplay only work when the base matches. ARM kernels often
 * run 39-bit user VA (512 GiB) where the x86 base would not fit. */
#if defined(__APPLE__) && (defined(__aarch64__) || defined(__arm64__))
/* macOS on Apple silicon keeps anonymous reservations of its own low in
 * the address space: 4 GiB..256 GiB all refused a fixed reservation, and
 * nothing is mapped with a file behind it.  16 TiB is measured free on
 * the runner and inside the 47-bit space macOS allows. */
#define OBOR_ARENA_BASE_VA 0x100000000000ULL  /* 16 TiB */
#elif defined(__aarch64__) || defined(__arm__) || (defined(__riscv) && __riscv_xlen == 64)
#define OBOR_ARENA_BASE_VA 0x2A00000000ULL    /* 168 GiB */
#else
#define OBOR_ARENA_BASE_VA 0x2A000000000ULL   /* ~2.6 TiB */
#endif
#define OBOR_ARENA_MAX_SZ (1536ULL * 1024 * 1024)

/* Runtimes build with -fvisibility=hidden; the ABI surface is the only
 * export. The glue only consumes declarations, where this is harmless. */
#if defined(_WIN32)
#define OBOR_API __declspec(dllexport)
#else
#define OBOR_API __attribute__((visibility("default")))
#endif

/* Buttons per player. Maps onto OpenBOR's default control set. */
enum {
    OBOR_BTN_UP = 0,
    OBOR_BTN_DOWN,
    OBOR_BTN_LEFT,
    OBOR_BTN_RIGHT,
    OBOR_BTN_ATTACK,    /* FIRE1 */
    OBOR_BTN_ATTACK2,
    OBOR_BTN_ATTACK3,
    OBOR_BTN_ATTACK4,
    OBOR_BTN_JUMP,
    OBOR_BTN_SPECIAL,
    OBOR_BTN_START,
    OBOR_BTN_ESC,
    OBOR_BTN_SCREENSHOT, /* engine screenshot key; index 12 of OBOR_KEY(player, n) */
    OBOR_BTN_CREDIT,     /* core action, not an engine key: insert one credit */
    OBOR_BTN_COUNT
};

#define OBOR_MAX_PLAYERS 4

#define OBOR_MAX_ENGINE_REGIONS 16
typedef struct {
    uint64_t begin, end;
    uint32_t engine_build;
} obor_engine_region;

enum obor_presentation_scope {
    OBOR_SCOPE_GAMERES,
    OBOR_SCOPE_CRT,
    OBOR_SCOPE_CRT_HORIZONTAL,
    OBOR_SCOPE_CRT_VERTICAL
};
enum obor_numeric_target {
    OBOR_TARGET_GLOBAL,
    OBOR_TARGET_DRAW,
    OBOR_TARGET_WINDOW_W,
    OBOR_TARGET_WINDOW_H,
    OBOR_TARGET_CROP_LEFT,
    OBOR_TARGET_CROP_TOP,
    OBOR_TARGET_CROP_RIGHT,
    OBOR_TARGET_CROP_BOTTOM,
    OBOR_TARGET_SHIFT_X,
    OBOR_TARGET_SHIFT_Y,
    OBOR_TARGET_COUNT
};
#define OBOR_PRESENTATION_OVERRIDES 64
#define OBOR_PRESENTATION_LEVELS 1024
#define OBOR_PRESENTATION_NAME 64
#define OBOR_PRESENTATION_EXPRESSION 128
typedef struct {
    char name[OBOR_PRESENTATION_NAME];
    char condition[OBOR_PRESENTATION_NAME];
    char expression[OBOR_PRESENTATION_EXPRESSION];
    uint8_t scope;
    uint8_t target;
} obor_numeric_override;

typedef struct {
    const char *name;
    int32_t lives;
    int32_t credits;
} obor_game_mode;

enum {
    OBOR_CHEAT_ENERGY = 1u << 0,
    OBOR_CHEAT_IMPLACABLE = 1u << 1,
    OBOR_CHEAT_MULTIHIT = 1u << 2,
    OBOR_CHEAT_TOD = 1u << 3,
    /* Reported by game_cheats only; their options travel in their own fields. */
    OBOR_CHEAT_HEALTH = 1u << 4,
    OBOR_CHEAT_LIVES = 1u << 5,
    OBOR_CHEAT_CREDITS = 1u << 6
};

typedef struct {
    uint8_t     state_build_identity[32];
    uint32_t    abi_version;   /* glue sets = OBOR_ABI_VERSION */
    const char *pak_path;      /* absolute path to the .pak — or, with
                                * raw_dir, to the mod ROOT (the directory
                                * that contains data/) */
    const struct obor_pak_source *pak_source; /* Optional read-only view of a ZIP member. */
    const struct obor_zip_loose *zip_loose;   /* Optional read-only view of a loose game in a ZIP (raw_dir). */
    const char *save_dir;      /* required per-game writable root; engine appends <profile_key>/ */
    const char *log_dir;       /* writable dir for Logs/  (may be NULL -> save_dir) */
    int32_t     arena_reserved; /* 1 only if this loaded core owns the entire range */
    int32_t     sample_rate;   /* requested mixer rate (44100) */
    int32_t     raw_dir;       /* 1 = unpacked mod: chdir to pak_path and let
                                * the engine's isRawData() read loose files;
                                * Logs/Saves are redirected to the frontend
                                * save directory */
    const obor_engine_region *engine_regions; /* copied during boot */
    uint32_t engine_region_count;
    uint32_t profile_build; /* upstream revision for historical boundaries */
    const char *profile_key; /* unique bounded storage and selection identity */
    uint32_t profile_features; /* behavior flags from the generated profile table */
    /* Frontend-owned resource ledger survives abandoning a damaged arena. */
    void (*resource_event)(uint32_t kind, uintptr_t handle);
    /* Session writer options: 0 = platform default, 1 = Smart/On, 2 = Full/Off.
     * Passed at boot; these frontend preferences are not part of a savestate. */
    int32_t state_content;
    int32_t state_compression;
    /* Model progress, sampled by the frontend at existing startup yields. */
    void (*startup_progress)(int completed, int total);
    /* Presentation policy is owned by the current frontend session. */
    unsigned (*content_level_rate)(int level);
    unsigned (*content_numeric_overrides)(const obor_numeric_override **rules,
                                          unsigned *active_scopes);
    /* Session option, not part of a savestate: 1 = the engine's screenshot key
     * saves images as the original does (default), 0 = screenshot() writes
     * nothing. The key itself remains readable either way. */
    int32_t screenshot_files;
    /* Session option, not part of a savestate: 1 = OpenBorLog.txt and
     * ScriptLog.txt are written as the original does (default), 0 = the
     * engine creates and writes neither file. */
    int32_t log_files;
    /* Receives every OpenBorLog text the engine prints, whatever log_files is;
     * the host keeps the most recent text in memory. May be NULL. */
    void (*log_write)(const char *text, uint32_t length);
    /* Session option, not part of a savestate: 1 = the credit button adds one
     * credit while a level is played and the continue countdown lasts its full
     * length, 0 = the engine behaves as the original (default). */
    int32_t allow_credits;
    /* DIP Switches options, session values that are not part of a savestate.
     * unlock_all_modes: 1 = the game counts as completed in memory only.
     * lives and credits: 0 = the game's own value and cheat, 1..9 = replaces the
     * per-set value, -1 = the engine's infinite cheat. health and energy:
     * 0 = the game's own cheat, 1 = infinite, -1 = not infinite (energy only in
     * engines that have it). */
    int32_t unlock_all_modes;
    int32_t lives;
    int32_t credits;
    int32_t health;
    int32_t energy;
    /* DIP Switches System Type, a session value that is not part of a savestate:
     * 0 = Game-Defined (Game Console), the game as its original build runs it;
     * -1 = Arcade Machine with the game's set menu; n > 0 = Arcade Machine
     * started directly in the n-th set of levels.txt (the set menu when the game
     * has fewer sets). */
    int32_t system_type;
    /* Receives the game's native settings, in levels.txt order, once the
     * engine has read levels.txt. The strings are valid only during the call.
     * May be NULL. */
    void (*sets_loaded)(uint32_t count, const obor_game_mode *modes, int32_t noshare);
    /* DIP Switches Coins Per Credit, a session value that is not part of a
     * savestate and is used only with an Arcade Machine System Type: n > 0 =
     * n coins for each credit, 0 = free play, -n = n credits for each coin. */
    int32_t coins_per_credit;
    /* DIP Switches Coin Slots, a session value that is not part of a savestate.
     * With coins enabled: 0 = the game's noshare, 1 = one shared credit pool,
     * 2 = one credit pool per player. */
    int32_t coin_slots;
    /* Zero-based active mode, or -1 on return to the menu. May be NULL. */
    void (*set_selected)(int32_t index);
    uint32_t extra_cheats;
    /* The lives (kind 0) or credits (kind 1) a game starts with, when its
     * level-start script sets them over the values of levels.txt. May be NULL. */
    void (*start_amount)(int32_t kind, int32_t value);
    /* extra_cheats forces those OBOR_CHEAT_* on; these are forced off. */
    uint32_t extra_cheats_off;
    /* The OBOR_CHEAT_* the game itself turns on, whatever the options force.
     * Called repeatedly; engines whose content cannot set them never call it.
     * May be NULL. */
    void (*game_cheats)(uint32_t flags);
    /* The Rumble option, read at every use so that a change applies at once:
     * 0 = Game-Defined (the game's own per-player vibration setting and its
     * menu row), 1 = always on, -1 = off. May be NULL (Game-Defined). */
    const int32_t *rumble;
    /* The game's per-player vibration settings, one bit per player. Called
     * after each frame by the engines whose builds have the setting.
     * May be NULL. */
    void (*game_rumble)(uint32_t players);
} obor_boot_info;

/* Every function below is implemented by each linked engine object and wired
 * through the per-build vtable generated in anybor_engines.h. */

OBOR_API uint32_t obor_abi_version(void);

/* 1 = ok, 0 = failure (details on the engine log). Must be called once. */
OBOR_API int32_t obor_boot(const obor_boot_info *info);

/* Advance exactly one video frame (1/60 s of emulated time).
 * Returns 1 while the engine is alive, 0 once it exited (user quit). */
OBOR_API int32_t obor_run_frame(void);

/* Query a live numeric script global without executing game code. */
OBOR_API int32_t obor_get_content_number(const char *name, double *value);

/* Resource initialization is cooperative and may span loading frames. */
OBOR_API int32_t obor_startup_complete(void);

/* -1 while running, 0 for a normal quit, positive for an engine-reported
 * failure, OBOR_EXIT_MEMORY_FAULT for a contained synchronous memory fault. */
OBOR_API int32_t obor_get_exit_status(void);
OBOR_API int32_t obor_get_fault_message(char *out, uint32_t capacity);
/* Discard a faulted coroutine without normal engine teardown. Movie workers
 * are stopped under a separate guard first; 0 requires retaining the arena. */
OBOR_API int32_t obor_abandon(void);

/* Framebuffer of the last completed frame, XRGB8888. Pointer owned by the
 * engine, valid until the next obor_run_frame call. Dimensions may change
 * between frames (OpenBOR games switch video modes). */
OBOR_API void obor_get_video(const uint32_t **pixels, int32_t *width,
                        int32_t *height, int32_t *pitch_pixels);

OBOR_API void obor_set_button(int32_t player, int32_t button, int32_t down);

/* Mix and write up to max_frames interleaved stereo s16 frames.
 * Returns frames written (the engine produces 1/60 s worth per video frame). */
OBOR_API int32_t obor_get_audio(int16_t *out, int32_t max_frames);

/* Save states.
 * obor_serialize_size: stable upper bound (never grows while a game runs).
 * obor_serialize: returns bytes written (<= size), 0 on failure.
 * obor_unserialize: 1 = ok, 0 = rejected (bad magic/version/context). */
OBOR_API uint32_t obor_serialize_size(void);
OBOR_API uint32_t obor_serialize(void *buf, uint32_t size);
OBOR_API int32_t obor_unserialize(const void *buf, uint32_t size);

/* Optional owned rewind transport. Caller guarantees no direct writes to
 * engine memory and keeps both nonoverlapping buffers alive and immutable
 * between captures. End the session BEFORE mutating/freeing either buffer or
 * writing through a frontend memory map. Ordinary serialize stays independent.
 * A load invalidates cached images; the next capture fully initializes them.
 * Ranges conservatively cover changes against the preceding successful capture.
 * They are offsets within the complete ordinary portable state, never deltas. */
#define OBOR_STATE_RANGE_MAX 1024u
typedef struct { uint32_t offset, length; } obor_state_range;
typedef struct {
    uint32_t count;
    obor_state_range ranges[OBOR_STATE_RANGE_MAX];
} obor_state_ranges;
OBOR_API int32_t obor_owned_begin(void *first, void *second, uint32_t size);
OBOR_API uint32_t obor_owned_serialize(void *buf, uint32_t size, obor_state_ranges *ranges);
OBOR_API int32_t obor_owned_end(void);

/* Optional preparation of the existing current coded image. No frontend
 * buffer or additional history is retained. A later serialize still checks
 * current bytes and writes a complete independent state. Zero is a harmless
 * inability to prepare, unless the engine reports a contained memory fault. */
OBOR_API uint32_t obor_prepare_state(void);

OBOR_API void obor_shutdown(void);

/* --- v2 queries (poll-style; the engine never calls out) ---------------- */

/* Consume the pending rumble request for a player: *ratio in 0..100
 * (0 = none pending), *msec its duration. */
OBOR_API void obor_get_rumble(int32_t player, int32_t *ratio, int32_t *msec);

/* Snapshot arena location: fixed base + bytes currently in use. For the
 * frontend's memory map (cheat search); grows monotonically per session. */
OBOR_API void obor_get_arena(void **base, uint32_t *used);

/* Active character of a player slot: model name + facing (1 = right).
 * Returns 1 if the slot has a live entity. */
OBOR_API int32_t obor_get_player_state(int32_t player, char *name,
                                       int32_t cap, int32_t *facing);

#ifdef __cplusplus
}
#endif

#endif /* OBOR_ABI_H */
