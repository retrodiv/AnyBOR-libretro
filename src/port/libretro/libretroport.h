/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me>
 * Earlier incorporated material retains its original authorship notices. */
/*
 * AnyBOR platform layer — port header.
 * Included by source/globals.h under #ifdef LIBRETRO (patch 01).
 * Mirrors the role of sdl/sdlport.h without any SDL.
 */
#ifndef LIBRETROPORT_H
#define LIBRETROPORT_H

#include <stdlib.h>
#include <stdarg.h>
#include <stddef.h>
#include <string.h>
#include "anybor_abi.h"
#include "anybor_fault.h"
#include "anybor_content_error.h"
#include "anybor_loading.h"
#include "anybor_pak_name.h"

/* mingw ships a unistd.h too — include it before the usleep macro below so
 * later includes are guard-stopped and never see the macro as a prototype */
#include <unistd.h>
#ifndef _WIN32
#define stricmp strcasecmp
#define strnicmp strncasecmp
#endif

#include "globals.h"

/* Older eras (< ~4700) hardcode 128-byte path buffers and never define
 * MAX_FILENAME_LEN; every engine reference to these globals goes through
 * this header, so one consistent size works across eras. */
#ifndef MAX_FILENAME_LEN
#define MAX_FILENAME_LEN 512
#endif
#ifndef MAX_BUFFER_LEN
#define MAX_BUFFER_LEN 512
#endif

/* All engine sleeps advance the emulated clock (and yield if they pile up
 * past a frame) instead of blocking the frontend thread. */
void obor_port_sleep_us(unsigned long long us);
#undef usleep
#define usleep(us) obor_port_sleep_us((unsigned long long)(us))

unsigned obor_presentation_level_rate(int level);
unsigned obor_presentation_numeric_rules(const obor_numeric_override **rules, unsigned *scopes);
unsigned obor_play_interval(unsigned native, int level);
void obor_content_update(void);
void obor_content_draw(void (*draw)(void));
void obor_content_draw_suspend(void);
void obor_content_draw_resume(void);

void borExit(int reset);
/* A failed historical invariant stops this engine, never its frontend. */
void obor_port_assert(int value, const char *assertion, const char *func,
                      const char *file, int line);
#if defined(OBOR_ENGINE_BUILD) && OBOR_ENGINE_BUILD < 3811 && defined(OBOR_CONTROLLED_ASSERTIONS) && OBOR_CONTROLLED_ASSERTIONS
#undef assert
#ifdef NDEBUG
#define assert(x) ((void)0)
#else
#define assert(x) obor_port_assert((x) ? 1 : 0, #x, __func__, __FILE__, __LINE__)
#endif
#endif

void openborMain(int argc, char **argv);

/* Host paths are independent of the engines' small logical filename fields. */
#define OBOR_CONTENT_PATH_MAX 4096
extern char packfile[OBOR_CONTENT_PATH_MAX];
extern char paksDir[OBOR_CONTENT_PATH_MAX];
extern char savesDir[MAX_FILENAME_LEN];
extern char logsDir[MAX_FILENAME_LEN];
extern char screenShotsDir[MAX_FILENAME_LEN];

/* These locations belong to the current frontend session, not to the
 * serialized world. The saving session's temporary root may be gone. */
typedef struct {
    char cwd[4096];
    char pak[OBOR_CONTENT_PATH_MAX], boot_pak[OBOR_CONTENT_PATH_MAX];
    char paks[OBOR_CONTENT_PATH_MAX], saves[MAX_FILENAME_LEN];
    char logs[MAX_FILENAME_LEN], screenshots[MAX_FILENAME_LEN];
} obor_session_paths;
void obor_session_paths_get(obor_session_paths *paths);
int obor_session_paths_restore(const obor_session_paths *paths);

/* AI calls to libc rand must participate in save states and rewind. */
int obor_rand(void);
void obor_srand(unsigned int seed);
#define rand obor_rand
#define srand obor_srand

/* ---- internal hooks between the libretro platform files ---- */
/* Protected calls may run on the frontend stack (audio/state), as well as
 * inside the engine coroutine. A fault abandons the current world. */
int obor_protect_call(void (*execute)(void *), void *context, const char *phase);
void obor_test_fault_phase(const char *phase);

/* Emulated clock (microseconds). Advanced by frame yields and sleeps. */
extern unsigned long long obor_clock_us;

/* Yield one frame to the frontend (called by video_copy_screen / the
 * sleep-liveness path). Never returns until the frontend asks for the
 * next frame. */
void obor_yield_frame(void);

/* Let the frontend consume audio while the coroutine awaits decoded video. */
void obor_wait_frame(void);
void obor_worker_pause(void);

/* Explicit model-list/level preparation may recurse through model loaders.
 * Keep those intermediate parsers out of snapshots and yield only while this
 * context is active, leaving ordinary scripted gameplay loads synchronous. */
void obor_preload_begin(void);
void obor_preload_end(void);
int obor_preload_active(void);

/* Liveness for input-poll loops: engines wait on button state in tight
 * loops without sleeping or rendering, but pad state only changes when the
 * frontend runs between frames. control.c calls this per poll; after many
 * polls without a yield it re-presents the last frame. Count-based, so
 * still deterministic. */
void obor_poll_tick(void);

/* Sleep replacement: advances the emulated clock; yields duplicate frames
 * if the engine sleeps past a frame's worth without rendering. */
void obor_port_sleep_us(unsigned long long us);

/* Held-button state pushed by the glue through the ABI. */
extern unsigned char obor_pad[4][16];

/* Present a finished frame (XRGB8888) to the ABI side. Called by video.c. */
void obor_port_submit_frame(const unsigned int *px, int w, int h, int pitch_px);
void obor_port_startup_progress(int completed, int total);

/* Mixer parameters recorded by sblaster.c. */
extern int obor_snd_bits, obor_snd_rate, obor_snd_started;

/* Number of live engine-created threads (webm playback); snapshots are
 * refused while nonzero. Maintained by threads.c. */
extern int obor_live_threads;


/* Bind snapshot bookkeeping to the frontend's absolute save directory. */
int obor_state_set_save_dir(const char *dir, uint32_t profile_build, const char *profile_key);
int obor_state_set_regions(const obor_boot_info *info);
void obor_state_owned_discard(void);
/* End all write protection before teardown, including ordinary coded states. */
int32_t obor_state_tracking_end(void);
extern uint32_t obor_profile_build;
extern uint32_t obor_profile_features;
/* DIP Switches options and the credit button (libretroport.c); read by the engines. */
extern int obor_allow_credits;
extern int obor_unlock_all_modes;
extern int obor_lives_option;
extern int obor_credits_option;
extern int obor_health_option;
extern int obor_energy_option;
extern uint32_t obor_extra_cheats;
extern uint32_t obor_extra_cheats_off;
void obor_report_cheats(uint32_t flags);
/* The Rumble option: 0 = Game-Defined, 1 = on, -1 = off. */
int obor_rumble_choice(void);
/* Whether a vibration of player p is played: the game's own per-player setting
 * decides unless the option forces it. */
#define OBOR_RUMBLE(p) (obor_rumble_choice() ? obor_rumble_choice() > 0 : savedata.joyrumble[p])
/* The key setup menu offers its rumble row only when the game's setting decides,
 * in the builds that vibrate. */
#define OBOR_RUMBLE_ROW() (!obor_rumble_choice() && (!obor_profile_build || obor_profile_build >= 6229))
int obor_rumble_players(void);
extern int obor_system_type;
/* getplayerproperty "credits": player p's credits, with waiting coins. */
int obor_arcade_held_credits(int p);
extern int obor_coins_per_credit;
extern int obor_coin_slots;
int obor_credit_take(int player);
void obor_report_sets(int count, const obor_game_mode *modes, int32_t noshare);
void obor_report_set(int32_t index);
void obor_report_start(int32_t kind, int32_t value);

/* Snapshot arena (anybor_alloc.c). */
int obor_arena_init(void);
char *obor_arena_base(void);
char *obor_stack_ptr(void);
size_t obor_stack_size(void);

/* Saved stack pointer of the parked engine coroutine (only meaningful
 * between frames, which is when serialize runs). Everything below it is
 * ABI-dead: snapshots save just [sp-redzone, stack top]. */
void *obor_engine_sp(void);

/* Some mods verify their own archive through a relative Paks/<original>.pak
 * name. Frontends are free to rename content, so a missing basename-only PAK
 * probe may read the active prepared archive without creating a second copy. */
int obor_buffer_content_alias(const char *requested, char **buffer,
                              size_t *size);

/* Does any file inside the .pak start with this prefix? (case-insensitive,
 * slashes normalized). Used by era patches to drop video.txt overrides that
 * point at files a template line invented (v2-era paks). */
int obor_pak_has_prefix(const char *pakpath, const char *prefix);

void obor_video_prepare_state(void);
#endif /* LIBRETROPORT_H */
