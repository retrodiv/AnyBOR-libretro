/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#include "player_session.h"

#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "libretro.h"
#include "player_os.h"

/* The functions of the core this player calls, resolved from the loaded file. */
typedef struct core_api {
    void (*set_environment)(retro_environment_t);
    void (*set_video_refresh)(retro_video_refresh_t);
    void (*set_audio_sample)(retro_audio_sample_t);
    void (*set_audio_sample_batch)(retro_audio_sample_batch_t);
    void (*set_input_poll)(retro_input_poll_t);
    void (*set_input_state)(retro_input_state_t);
    void (*init)(void);
    void (*deinit)(void);
    unsigned (*api_version)(void);
    void (*get_system_info)(struct retro_system_info *);
    void (*get_system_av_info)(struct retro_system_av_info *);
    void (*set_controller_port_device)(unsigned, unsigned);
    void (*reset)(void);
    void (*run)(void);
    size_t (*serialize_size)(void);
    bool (*serialize)(void *, size_t);
    bool (*unserialize)(const void *, size_t);
    bool (*load_game)(const struct retro_game_info *);
    void (*unload_game)(void);
} core_api;

struct player_session {
    void *library;
    core_api core;
    player_host host;
    player_options options;
    retro_core_options_update_display_callback_t update_display;
    char *system_dir, *save_dir, *content, *pending_content;
    player_av av;
    player_session_counters count;
    uint64_t owner;
    unsigned depth;            /* calls into the core in progress */
    bool initialized, loaded, reversing;
    bool pending_load, pending_reset, pending_shutdown;
};

/* libretro callbacks carry no context, and the core is loaded once. */
static player_session *g_session;

/* What this frontend implements of the versioned libretro interfaces. */
#define CORE_OPTIONS_VERSION 2u
#define MESSAGE_INTERFACE_VERSION 1u
/* Rotation is counted in quarter turns, 0 to 3. */
#define ROTATION_MASK 3u
/* Used to convert a duration in frames before the core announced its rate. */
#define FALLBACK_FPS 60.0
#define REJECTED_CONTENT_MESSAGE_MS 5000u

/* A state file: an 8 byte magic, then two little-endian 64-bit numbers (the
 * file format version and the length of the capture), then the capture. */
#define STATE_MAGIC "ANYBORPS"
#define STATE_MAGIC_SIZE 8
#define STATE_VERSION 1u
#define STATE_VERSION_OFFSET 8
#define STATE_LENGTH_OFFSET 16
#define STATE_HEADER_SIZE 24
#define STATE_TEMPORARY_SUFFIX ".tmp"

/* A heap copy of `text`, or NULL when memory is exhausted. */
static char *copy_text(const char *text)
{
    size_t length = strlen(text) + 1;
    char *copy = malloc(length);
    if (copy) memcpy(copy, text, length);
    return copy;
}

/* Every entry point checks that the caller is the thread that opened the
 * session: the core is not safe to enter from two threads. */
static void assert_owner_thread(const player_session *session)
{
    assert(session && session->owner == player_os_thread());
    (void)session;
}

/* Forward a log line to the host, if it wants them. */
static void host_log(player_session *session, int level, const char *text)
{
    /* retro_log_level and player_log_level share their values. */
    if (session->host.log) session->host.log(session->host.user, (player_log_level)level, text);
}

/* Show a message to the player through the host. */
static void host_message(player_session *session, const char *text, unsigned milliseconds,
                         player_message_level level)
{
    ++session->count.messages;
    if (session->host.message) session->host.message(session->host.user, text, milliseconds, level);
}

/* retro_log_printf_t: the core formats like printf; the host gets the text. */
static void core_log(enum retro_log_level level, const char *format, ...)
{
    char text[2048];
    va_list arguments;
    va_start(arguments, format);
    vsnprintf(text, sizeof(text), format, arguments);
    va_end(arguments);
    if (g_session) host_log(g_session, (int)level, text);
}

/* retro_set_rumble_state_t: one of the two motors of a port's controller. */
static bool core_rumble(unsigned port, enum retro_rumble_effect effect, uint16_t strength)
{
    player_session *session = g_session;
    return session && session->host.rumble && port < PLAYER_PORTS &&
           session->host.rumble(session->host.user, port, effect == RETRO_RUMBLE_STRONG, strength);
}

/* Copy a geometry the core announced. libretro allows an aspect ratio of
 * zero or less to mean "width / height", and a maximum below the base size is
 * raised to it so the host can size its buffers from the maximum alone. */
static void take_geometry(player_av *av, const struct retro_game_geometry *geometry)
{
    av->base_width = geometry->base_width;
    av->base_height = geometry->base_height;
    av->max_width = geometry->max_width > geometry->base_width ? geometry->max_width : geometry->base_width;
    av->max_height = geometry->max_height > geometry->base_height ? geometry->max_height : geometry->base_height;
    av->aspect = geometry->aspect_ratio > 0.0f ? geometry->aspect_ratio :
        (geometry->base_height ? (float)geometry->base_width / (float)geometry->base_height : 4.0f / 3.0f);
}

/* Copy geometry and timing, and tell the host whether the timing changed:
 * only then must it drop queued audio and restart its pacing clock. */
static void take_av(player_session *session, const struct retro_system_av_info *info)
{
    bool timing = info->timing.fps != session->av.fps ||
                  info->timing.sample_rate != session->av.sample_rate;
    take_geometry(&session->av, &info->geometry);
    session->av.fps = info->timing.fps;
    session->av.sample_rate = info->timing.sample_rate;
    ++session->count.av_updates;
    if (session->host.av) session->host.av(session->host.user, &session->av, timing);
}

/* The environment callback is split by subject. Each part returns true when
 * the command was its own and stores the answer for the core in `*answer`. */

/* Core options: declaration, values, visibility. */
static bool options_environment(player_session *session, unsigned command, void *data, bool *answer)
{
    switch (command) {
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
        *(unsigned *)data = CORE_OPTIONS_VERSION;
        *answer = true;
        return true;
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2:
        *answer = player_options_declare(&session->options, data);
        return true;
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK: {
        const struct retro_core_options_update_display_callback *callback = data;
        session->update_display = callback ? callback->callback : NULL;
        *answer = true;
        return true;
    }
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY: {
        const struct retro_core_option_display *display = data;
        *answer = display && display->key &&
                  player_options_show(&session->options, display->key, display->visible);
        return true;
    }
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *variable = data;
        *answer = false;
        if (variable && variable->key) {
            variable->value = player_options_value(&session->options, variable->key);
            *answer = variable->value != NULL;
        }
        return true;
    }
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
        /* Reported once: the core reads every value when it sees true. */
        *(bool *)data = session->options.dirty;
        session->options.dirty = false;
        *answer = true;
        return true;
    default:
        return false;
    }
}

/* Picture, timing, rotation and on-screen messages. */
static bool presentation_environment(player_session *session, unsigned command, void *data, bool *answer)
{
    switch (command) {
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        /* The only format the core produces and the host is given. */
        *answer = *(const enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_XRGB8888;
        return true;
    case RETRO_ENVIRONMENT_GET_CAN_DUPE:
        /* A NULL picture means "show the previous one again". */
        *(bool *)data = true;
        *answer = true;
        return true;
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
        /* Size or aspect only: audio and pacing continue undisturbed. */
        take_geometry(&session->av, data);
        ++session->count.geometry_updates;
        if (session->host.av) session->host.av(session->host.user, &session->av, false);
        *answer = true;
        return true;
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
        take_av(session, data);
        *answer = true;
        return true;
    case RETRO_ENVIRONMENT_SET_ROTATION:
        /* When the host shows the rotation, the core must not rotate too. */
        *answer = session->host.rotation &&
                  session->host.rotation(session->host.user, *(const unsigned *)data & ROTATION_MASK);
        return true;
    case RETRO_ENVIRONMENT_GET_THROTTLE_STATE: {
        struct retro_throttle_state *throttle = data;
        throttle->mode = session->reversing ? RETRO_THROTTLE_REWINDING : RETRO_THROTTLE_NONE;
        throttle->rate = (float)session->av.fps;
        *answer = true;
        return true;
    }
    case RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION:
        *(unsigned *)data = MESSAGE_INTERFACE_VERSION;
        *answer = true;
        return true;
    case RETRO_ENVIRONMENT_SET_MESSAGE: {
        /* The old message call gives its duration in frames. */
        const struct retro_message *message = data;
        double fps = session->av.fps > 0.0 ? session->av.fps : FALLBACK_FPS;
        *answer = message && message->msg;
        if (*answer)
            host_message(session, message->msg, (unsigned)(message->frames * 1000.0 / fps),
                         PLAYER_MESSAGE_INFO);
        return true;
    }
    case RETRO_ENVIRONMENT_SET_MESSAGE_EXT: {
        const struct retro_message_ext *message = data;
        *answer = message && message->msg;
        if (!*answer) return true;
        /* A message goes to the log, to the screen, or to both. */
        if (message->target != RETRO_MESSAGE_TARGET_OSD)
            host_log(session, (int)message->level, message->msg);
        if (message->target != RETRO_MESSAGE_TARGET_LOG)
            host_message(session, message->msg, message->duration,
                         message->level == RETRO_LOG_ERROR ? PLAYER_MESSAGE_ERROR :
                         message->level == RETRO_LOG_WARN ? PLAYER_MESSAGE_WARNING : PLAYER_MESSAGE_INFO);
        return true;
    }
    default:
        return false;
    }
}

/* Directories, logging, input, states and the session's lifetime. */
static bool system_environment(player_session *session, unsigned command, void *data, bool *answer)
{
    *answer = true;
    switch (command) {
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
        *(const char **)data = session->system_dir;
        *answer = session->system_dir != NULL;
        return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
        *(const char **)data = session->save_dir;
        *answer = session->save_dir != NULL;
        return true;
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
        ((struct retro_log_callback *)data)->log = core_log;
        return true;
    case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:
        /* input_state() answers RETRO_DEVICE_ID_JOYPAD_MASK. */
        return true;
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
    case RETRO_ENVIRONMENT_SET_MEMORY_MAPS:
        /* Accepted and unused in this phase. */
        return true;
    case RETRO_ENVIRONMENT_GET_RUMBLE_INTERFACE:
        *answer = session->host.rumble != NULL;
        if (*answer) ((struct retro_rumble_interface *)data)->set_rumble_state = core_rumble;
        return true;
    case RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS:
        /* Tell the core that this frontend asks the state size again before
         * every capture and accepts a different answer each time. */
        *(uint64_t *)data |= RETRO_SERIALIZATION_QUIRK_FRONT_VARIABLE_SIZE;
        return true;
    case RETRO_ENVIRONMENT_GET_SAVESTATE_CONTEXT:
        /* States are only written to and read from files of this player. */
        *(int *)data = RETRO_SAVESTATE_CONTEXT_NORMAL;
        return true;
    case RETRO_ENVIRONMENT_SHUTDOWN:
        /* We are inside a call into the core: stop after it returns. */
        session->pending_shutdown = true;
        return true;
    default:
        return false;
    }
}

/* retro_environment_t. A command no part recognises is reported as
 * unsupported, which is what the core expects from a frontend that lacks it. */
static bool environment(unsigned command, void *data)
{
    player_session *session = g_session;
    bool answer = false;
    if (!session) return false;
    if (options_environment(session, command, data, &answer) ||
        presentation_environment(session, command, data, &answer) ||
        system_environment(session, command, data, &answer))
        return answer;
    return false;
}

/* retro_video_refresh_t. */
static void video_refresh(const void *data, unsigned width, unsigned height, size_t pitch)
{
    player_session *session = g_session;
    if (!session) return;
    if (data) ++session->count.pictures;
    else ++session->count.repeated_pictures;
    if (session->host.video) session->host.video(session->host.user, data, width, height, pitch);
}

/* retro_audio_sample_t: one stereo frame. The core uses the batch call; this
 * exists because a frontend must provide both. */
static void audio_sample(int16_t left, int16_t right)
{
    player_session *session = g_session;
    int16_t frame[2] = {left, right};
    if (!session) return;
    ++session->count.audio_frames;
    if (session->host.audio) session->host.audio(session->host.user, frame, 1);
}

/* retro_audio_sample_batch_t. Always reports every frame as taken: whether
 * to keep or drop late audio is the host's decision, not the core's. */
static size_t audio_sample_batch(const int16_t *data, size_t frames)
{
    player_session *session = g_session;
    if (!session) return frames;
    session->count.audio_frames += frames;
    if (session->host.audio && data && frames) session->host.audio(session->host.user, data, frames);
    return frames;
}

/* retro_input_poll_t: the host samples its devices once per run. */
static void input_poll(void)
{
    player_session *session = g_session;
    if (session && session->host.poll) session->host.poll(session->host.user);
}

/* retro_input_state_t. The core reads joypads only; `id` is one button, or
 * RETRO_DEVICE_ID_JOYPAD_MASK for all buttons as one bit each. */
static int16_t input_state(unsigned port, unsigned device, unsigned index, unsigned id)
{
    player_session *session = g_session;
    if (!session || !session->host.button || port >= PLAYER_PORTS || index ||
        (device & RETRO_DEVICE_MASK) != RETRO_DEVICE_JOYPAD)
        return 0;
    if (id == RETRO_DEVICE_ID_JOYPAD_MASK) {
        int16_t mask = 0;
        for (unsigned button = 0; button <= RETRO_DEVICE_ID_JOYPAD_R3; ++button)
            if (session->host.button(session->host.user, port, button)) mask |= (int16_t)(1 << button);
        return mask;
    }
    return id <= RETRO_DEVICE_ID_JOYPAD_R3 && session->host.button(session->host.user, port, id);
}

/* Look up every function of core_api in the loaded library. A function
 * pointer cannot be converted from void * in standard C, hence the memcpy. */
static bool resolve_core_functions(player_session *session, char *error, size_t error_size)
{
    core_api *core = &session->core;
#define SYMBOL(member) \
    do { \
        void *address = player_os_library_symbol(session->library, "retro_" #member); \
        if (!address) { \
            snprintf(error, error_size, "The core does not export retro_" #member); \
            return false; \
        } \
        memcpy(&core->member, &address, sizeof(address)); \
    } while (0)
    SYMBOL(set_environment);
    SYMBOL(set_video_refresh);
    SYMBOL(set_audio_sample);
    SYMBOL(set_audio_sample_batch);
    SYMBOL(set_input_poll);
    SYMBOL(set_input_state);
    SYMBOL(init);
    SYMBOL(deinit);
    SYMBOL(api_version);
    SYMBOL(get_system_info);
    SYMBOL(get_system_av_info);
    SYMBOL(set_controller_port_device);
    SYMBOL(reset);
    SYMBOL(run);
    SYMBOL(serialize_size);
    SYMBOL(serialize);
    SYMBOL(unserialize);
    SYMBOL(load_game);
    SYMBOL(unload_game);
#undef SYMBOL
    return true;
}

player_session *player_session_open(const player_session_config *config, const player_host *host,
                                    char *error, size_t error_size)
{
    char path[4608];
    if (error_size) error[0] = 0;
    if (g_session) {
        snprintf(error, error_size, "A session is already open");
        return NULL;
    }
    if (config->core_path) {
        snprintf(path, sizeof(path), "%s", config->core_path);
    } else {
        char directory[4096];
        if (!player_os_app_dir(directory, sizeof(directory))) {
            snprintf(error, error_size, "The application's own path is not available");
            return NULL;
        }
        snprintf(path, sizeof(path), "%s%c%s", directory, PLAYER_PATH_SEPARATOR, PLAYER_CORE_FILE);
    }
    player_session *session = calloc(1, sizeof(*session));
    if (!session) {
        snprintf(error, error_size, "Out of memory");
        return NULL;
    }
    session->host = *host;
    session->owner = player_os_thread();
    session->system_dir = config->system_dir ? copy_text(config->system_dir) : NULL;
    session->save_dir = config->save_dir ? copy_text(config->save_dir) : NULL;
    char reason[512] = "";
    session->library = player_os_library_open(path, reason, sizeof(reason));
    if (!session->library) {
        snprintf(error, error_size, "Cannot load the core %s: %s", path, reason);
    } else if (resolve_core_functions(session, error, error_size)) {
        if (session->core.api_version() != RETRO_API_VERSION) {
            snprintf(error, error_size, "The core uses libretro API %u, the player %u",
                     session->core.api_version(), (unsigned)RETRO_API_VERSION);
        } else {
            /* The core declares its options during set_environment, so
             * they are known before any content is chosen. */
            g_session = session;
            session->core.set_environment(environment);
            session->core.set_video_refresh(video_refresh);
            session->core.set_audio_sample(audio_sample);
            session->core.set_audio_sample_batch(audio_sample_batch);
            session->core.set_input_poll(input_poll);
            session->core.set_input_state(input_state);
            return session;
        }
    }
    if (session->library) player_os_library_close(session->library);
    free(session->system_dir);
    free(session->save_dir);
    free(session);
    return NULL;
}

void player_session_unload(player_session *session)
{
    assert_owner_thread(session);
    assert(!session->depth);
    /* The reverse of player_session_load(): content first, then the core's
     * own state. The library itself stays loaded. */
    if (session->loaded) {
        session->core.unload_game();
        session->loaded = false;
    }
    if (session->initialized) {
        session->core.deinit();
        session->initialized = false;
    }
    free(session->content);
    session->content = NULL;
    session->reversing = false;
}

void player_session_close(player_session *session)
{
    if (!session) return;
    player_session_unload(session);
    /* The core is unloaded only here, after its last call has returned. */
    player_os_library_close(session->library);
    g_session = NULL;
    player_options_free(&session->options);
    free(session->pending_content);
    free(session->system_dir);
    free(session->save_dir);
    free(session);
}

player_options *player_session_options(player_session *session) { return &session->options; }

void player_session_options_changed(player_session *session)
{
    assert_owner_thread(session);
    session->options.dirty = true;
    if (session->update_display && !session->depth) session->update_display();
}

bool player_session_load(player_session *session, const char *path)
{
    assert_owner_thread(session);
    assert(!session->depth);
    player_session_unload(session);
    char *content = copy_text(path);
    if (!content) return false;
    /* The same sequence a libretro frontend runs for each content: init,
     * load, then the timing and the controllers. The core needs the full
     * path and reads the file itself, so no data is passed. */
    ++session->depth;
    session->core.init();
    session->initialized = true;
    struct retro_game_info game = {content, NULL, 0, NULL};
    session->options.dirty = false;
    bool loaded = session->core.load_game(&game);
    if (loaded) {
        struct retro_system_av_info info;
        memset(&info, 0, sizeof(info));
        session->loaded = true;
        session->content = content;
        memset(&session->av, 0, sizeof(session->av));
        session->core.get_system_av_info(&info);
        take_av(session, &info);
        for (unsigned port = 0; port < PLAYER_PORTS; ++port)
            session->core.set_controller_port_device(port, RETRO_DEVICE_JOYPAD);
        ++session->count.loads;
    }
    --session->depth;
    if (!loaded) {
        /* Leave the core deinitialised, as it was before the attempt. */
        free(content);
        player_session_unload(session);
    }
    return loaded;
}

bool player_session_loaded(const player_session *session) { return session->loaded; }
const char *player_session_content(const player_session *session) { return session->content; }
const player_av *player_session_av(const player_session *session) { return &session->av; }
const player_session_counters *player_session_count(const player_session *session) { return &session->count; }

void player_session_request_load(player_session *session, const char *path)
{
    char *copy = copy_text(path);
    if (!copy) return;
    free(session->pending_content);
    session->pending_content = copy;
    session->pending_load = true;
}

void player_session_request_reset(player_session *session) { session->pending_reset = true; }
void player_session_request_shutdown(player_session *session) { session->pending_shutdown = true; }
void player_session_set_reversing(player_session *session, bool reversing) { session->reversing = reversing; }

player_run player_session_run(player_session *session)
{
    assert_owner_thread(session);
    assert(!session->depth);
    /* A request that arrived between two runs is carried out first. */
    if (session->loaded && !session->pending_shutdown && !session->pending_load) {
        ++session->depth;
        if (session->pending_reset) {
            session->pending_reset = false;
            session->core.reset();
        }
        session->core.run();
        ++session->count.runs;
        --session->depth;
    }
    /* The call into the core has returned: requests made inside it are safe
     * to carry out now. Shutdown wins over a new game. */
    if (session->pending_shutdown) {
        session->pending_shutdown = session->pending_load = session->pending_reset = false;
        player_session_unload(session);
        return PLAYER_RUN_SHUTDOWN;
    }
    if (session->pending_load) {
        char *path = session->pending_content;
        session->pending_content = NULL;
        session->pending_load = false;
        if (!player_session_load(session, path)) {
            char text[512];
            snprintf(text, sizeof(text), "The core did not accept %s", path);
            host_message(session, text, REJECTED_CONTENT_MESSAGE_MS, PLAYER_MESSAGE_ERROR);
        }
        free(path);
    }
    return session->loaded ? PLAYER_RUN_CONTINUE : PLAYER_RUN_IDLE;
}

/* Numbers in the state header are little-endian on every host, so a file
 * reads the same wherever it was written. */
static void put_u64(unsigned char *out, uint64_t value)
{
    for (int i = 0; i < 8; ++i) out[i] = (unsigned char)(value >> (8 * i));
}

static uint64_t get_u64(const unsigned char *in)
{
    uint64_t value = 0;
    for (int i = 0; i < 8; ++i) value |= (uint64_t)in[i] << (8 * i);
    return value;
}

bool player_session_save_state(player_session *session, const char *path,
                               char *error, size_t error_size)
{
    assert_owner_thread(session);
    assert(!session->depth);
    if (!session->loaded) {
        snprintf(error, error_size, "No content is loaded");
        return false;
    }
    /* The size can change between captures; never reuse an earlier answer. */
    size_t size = session->core.serialize_size();
    if (!size) {
        snprintf(error, error_size, "The core has no state to save at this moment");
        return false;
    }
    /* Zeroed: the core asks for an initialised buffer (MUST_INITIALIZE). */
    void *data = calloc(1, size);
    if (!data) {
        snprintf(error, error_size, "Not enough memory for a %zu byte state", size);
        return false;
    }
    bool ok = session->core.serialize(data, size);
    if (!ok) snprintf(error, error_size, "The core refused to capture a state");
    char *temporary = ok ? malloc(strlen(path) + sizeof(STATE_TEMPORARY_SUFFIX)) : NULL;
    if (ok && !temporary) {
        snprintf(error, error_size, "Out of memory");
        ok = false;
    }
    if (ok) {
        unsigned char header[STATE_HEADER_SIZE];
        memcpy(header, STATE_MAGIC, STATE_MAGIC_SIZE);
        put_u64(header + STATE_VERSION_OFFSET, STATE_VERSION);
        put_u64(header + STATE_LENGTH_OFFSET, size);
        /* The state at `path` is replaced only by a complete new file. */
        sprintf(temporary, "%s" STATE_TEMPORARY_SUFFIX, path);
        FILE *stream = player_os_fopen(temporary, "wb");
        ok = stream && fwrite(header, sizeof(header), 1, stream) == 1 &&
             fwrite(data, 1, size, stream) == size;
        if (ok) {
            ok = player_os_commit(stream, temporary, path);
        } else if (stream) {
            fclose(stream);
            player_os_remove(temporary);
        }
        if (!ok) snprintf(error, error_size, "Cannot write %s; an earlier state there is unchanged", path);
    }
    free(temporary);
    free(data);
    return ok;
}

bool player_session_load_state(player_session *session, const char *path,
                               char *error, size_t error_size)
{
    assert_owner_thread(session);
    assert(!session->depth);
    if (!session->loaded) {
        snprintf(error, error_size, "No content is loaded");
        return false;
    }
    FILE *stream = player_os_fopen(path, "rb");
    if (!stream) {
        snprintf(error, error_size, "There is no state at %s", path);
        return false;
    }
    unsigned char header[STATE_HEADER_SIZE];
    uint64_t size = 0;
    bool ok = fread(header, sizeof(header), 1, stream) == 1 &&
              !memcmp(header, STATE_MAGIC, STATE_MAGIC_SIZE) &&
              get_u64(header + STATE_VERSION_OFFSET) == STATE_VERSION;
    if (ok) size = get_u64(header + STATE_LENGTH_OFFSET);
    /* The core takes state sizes as 32-bit numbers. */
    ok = ok && size && size <= UINT32_MAX;
    void *data = ok ? malloc((size_t)size) : NULL;
    if (ok && !data) {
        fclose(stream);
        snprintf(error, error_size, "Not enough memory for a %llu byte state", (unsigned long long)size);
        return false;
    }
    /* The file must hold exactly the announced length, no less and no more. */
    ok = ok && fread(data, 1, (size_t)size, stream) == (size_t)size && fgetc(stream) == EOF;
    fclose(stream);
    if (!ok) {
        snprintf(error, error_size, "%s is not a complete state file of this player", path);
    } else if (!session->core.unserialize(data, (size_t)size)) {
        /* A state belongs to the exact core build that wrote it. */
        snprintf(error, error_size,
                 "The core rejected this state; it may come from another core build. The file is kept.");
        ok = false;
    }
    free(data);
    return ok;
}
