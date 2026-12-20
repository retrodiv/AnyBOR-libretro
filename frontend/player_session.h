/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#ifndef PLAYER_SESSION_H
#define PLAYER_SESSION_H

/* One libretro session with the AnyBOR core.
 *
 * The session loads the core once, from a file, and keeps it loaded until
 * player_session_close(). It owns every call into the core and has no window,
 * audio device or input device of its own: it reports to a host, which is the
 * interactive player or a scripted test.
 *
 * Threading: the thread that opens the session owns it. Every function here
 * must be called from that thread, and the host callbacks run on it too.
 * Requests made from inside a host callback (shutdown, new content, reset)
 * are carried out after the current call into the core has returned. */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "player_options.h"

#define PLAYER_PORTS 4

typedef struct player_av {
    unsigned base_width, base_height;
    unsigned max_width, max_height;
    float aspect;          /* width / height of the picture before rotation */
    double fps;
    double sample_rate;
} player_av;

typedef enum player_message_level {
    PLAYER_MESSAGE_INFO,
    PLAYER_MESSAGE_WARNING,
    PLAYER_MESSAGE_ERROR
} player_message_level;

/* Same order and values as libretro's retro_log_level. */
typedef enum player_log_level {
    PLAYER_LOG_DEBUG,
    PLAYER_LOG_INFO,
    PLAYER_LOG_WARNING,
    PLAYER_LOG_ERROR
} player_log_level;

typedef struct player_host {
    void *user;
    /* XRGB8888 rows of `pitch` bytes; a row can be longer than width * 4.
     * pixels == NULL repeats the previous picture. */
    void (*video)(void *user, const void *pixels, unsigned width, unsigned height, size_t pitch);
    /* Interleaved stereo, signed 16-bit, at the current sample rate. */
    void (*audio)(void *user, const int16_t *frames, size_t count);
    void (*poll)(void *user);
    /* Joypad button `id` (RETRO_DEVICE_ID_JOYPAD_*) of a port; non-zero when held. */
    bool (*button)(void *user, unsigned port, unsigned id);
    /* The geometry changed; `timing` is true when fps or sample rate changed
     * as well, which invalidates queued audio and the pacing clock. */
    void (*av)(void *user, const player_av *av, bool timing);
    /* Quarter turns counter-clockwise. Return false when it cannot be shown;
     * the core then rotates the picture itself. */
    bool (*rotation)(void *user, unsigned quarter_turns);
    void (*message)(void *user, const char *text, unsigned milliseconds, player_message_level level);
    bool (*rumble)(void *user, unsigned port, bool strong, uint16_t strength);
    void (*log)(void *user, player_log_level level, const char *text);
} player_host;

typedef struct player_session_config {
    const char *core_path;     /* NULL: PLAYER_CORE_FILE next to the executable */
    const char *system_dir;
    const char *save_dir;
} player_session_config;

typedef enum player_run {
    PLAYER_RUN_CONTINUE,
    PLAYER_RUN_IDLE,           /* no content is loaded */
    PLAYER_RUN_SHUTDOWN        /* the core or the host asked to stop */
} player_run;

typedef struct player_session player_session;

player_session *player_session_open(const player_session_config *config, const player_host *host,
                                    char *error, size_t error_size);
void player_session_close(player_session *session);

player_options *player_session_options(player_session *session);
/* Tell the core that option values changed; it reads them at its next run. */
void player_session_options_changed(player_session *session);

/* Unloads the current content first. True only means the core accepted the
 * content: loading continues inside player_session_run() and can still end on
 * the core's error screen, so keep running and presenting. */
bool player_session_load(player_session *session, const char *path);
void player_session_unload(player_session *session);
bool player_session_loaded(const player_session *session);
const char *player_session_content(const player_session *session);
const player_av *player_session_av(const player_session *session);

/* Safe inside a host callback. */
void player_session_request_load(player_session *session, const char *path);
void player_session_request_reset(player_session *session);
void player_session_request_shutdown(player_session *session);

/* One call to retro_run, then any pending request. */
player_run player_session_run(player_session *session);

/* While true the core is told that the frontend plays backwards, so it shows
 * a restored snapshot without advancing a tick. */
void player_session_set_reversing(player_session *session, bool reversing);

/* A state file holds the captured bytes with their length. Saving leaves an
 * existing file untouched unless the new one is complete on storage. On
 * failure `error` explains why and nothing else changes; a state the core
 * rejects is never deleted. */
bool player_session_save_state(player_session *session, const char *path,
                               char *error, size_t error_size);
bool player_session_load_state(player_session *session, const char *path,
                               char *error, size_t error_size);

/* Totals since the session opened, for tests and diagnostics. */
typedef struct player_session_counters {
    uint64_t runs, pictures, repeated_pictures, audio_frames;
    uint64_t av_updates, geometry_updates, messages, loads;
} player_session_counters;
const player_session_counters *player_session_count(const player_session *session);

#endif
