/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */

/* The interactive player: a libretro session shown through the platform
 * layer. All of it runs on one thread.
 *
 * player_main() reads the command line, prepares the data directories, opens
 * the session, settles the core options and then runs the loop: commands from
 * the user, one run of the core, one present, one wait. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "player_main.h"
#include "player_os.h"
#include "player_platform.h"
#include "player_session.h"

#define STATE_SLOTS 10
#define MAX_OPTION_ARGUMENTS 64
#define DEFAULT_ASPECT (4.0f / 3.0f)
/* Pacing rate while no content has announced its own. */
#define IDLE_FPS 60.0
#define NANOSECONDS_PER_SECOND 1e9
/* Being this many frames late means the loop was stalled, not slow. */
#define STALL_FRAMES 4
/* How long messages stay on screen. */
#define NOTICE_MS 1500u
#define ERROR_MS 5000u
#define UNTIL_REPLACED 0u

/* Exit statuses of the program. */
#define EXIT_OK 0
#define EXIT_FAILED 1
#define EXIT_USAGE 2

/* What the command line asked for. */
typedef struct player_arguments {
    const char *content;       /* game file, or NULL to wait for a dropped one */
    const char *core_file;     /* NULL: the core next to the executable */
    const char *data_dir;      /* NULL: the per-user folder of the platform */
    const char *snapshot_file; /* BMP to save when a scripted run ends */
    char *options[MAX_OPTION_ARGUMENTS]; /* each "KEY=VALUE" */
    size_t option_count;
    long frame_limit;          /* 0: run until the user quits */
    bool list_options, fullscreen, verbose, help;
} player_arguments;

/* Where the player keeps its files, all under one data directory. */
typedef struct player_directories {
    char data[1536];
    char system[2048];
    char saves[2048];
    char states[2048];
    char options_file[2048];
} player_directories;

/* The running player. */
typedef struct player_app {
    player_session *session;
    player_directories directories;
    unsigned state_slot;
    /* How the picture is shown; both follow what the core announces. */
    float aspect;
    unsigned quarter_turns;
    /* Pacing: the core's frame rate and the time the next frame is due. */
    double fps;
    uint64_t next_frame_time;
    bool restart_pacing;
    player_log_level log_threshold;
} player_app;

/* ---- Host callbacks: what the session reports while the core runs. ------ */

static void on_video(void *user, const void *pixels, unsigned width, unsigned height, size_t pitch)
{
    (void)user;
    player_platform_frame(pixels, width, height, pitch);
}

static void on_audio(void *user, const int16_t *frames, size_t count)
{
    (void)user;
    player_platform_audio_queue(frames, count);
}

static void on_poll(void *user)
{
    (void)user;
    player_platform_poll();
}

static bool on_button(void *user, unsigned port, unsigned id)
{
    (void)user;
    return player_platform_button(port, id);
}

/* The core announced a new geometry, and with `timing` a new frame or sample
 * rate too. */
static void on_av(void *user, const player_av *av, bool timing)
{
    player_app *app = user;
    app->aspect = av->aspect;
    player_platform_shape(app->aspect, app->quarter_turns);
    if (!timing) return;
    /* A new rate invalidates what is queued and the next deadline. */
    app->fps = av->fps;
    app->restart_pacing = true;
    player_platform_audio_clear();
    if (!player_platform_audio_rate(av->sample_rate))
        player_platform_message("No audio device accepts the core's sample rate", ERROR_MS, true);
}

/* The player draws the rotation, so the core leaves the picture upright. */
static bool on_rotation(void *user, unsigned quarter_turns)
{
    player_app *app = user;
    app->quarter_turns = quarter_turns;
    player_platform_shape(app->aspect, app->quarter_turns);
    return true;
}

static void on_message(void *user, const char *text, unsigned milliseconds, player_message_level level)
{
    (void)user;
    bool error = level == PLAYER_MESSAGE_ERROR;
    /* An error is also printed: the window may close before it is read. */
    if (error) fprintf(stderr, "%s\n", text);
    player_platform_message(text, milliseconds, error);
}

static bool on_rumble(void *user, unsigned port, bool strong, uint16_t strength)
{
    (void)user;
    return player_platform_rumble(port, strong, strength);
}

static void on_log(void *user, player_log_level level, const char *text)
{
    const player_app *app = user;
    if (level >= app->log_threshold) fputs(text, stderr);
}

/* ---- Command line. -------------------------------------------------------- */

static void print_usage(const char *program)
{
    printf("usage: %s [options] [content]\n"
           "  content              a .pak, .spk, .zip, .txt or .anybor file; a file can also\n"
           "                       be dropped on the window\n"
           "  --core FILE          the core to load (default: " PLAYER_CORE_FILE " next to the player)\n"
           "  --data-dir DIR       where options.cfg, system, saves and states live\n"
           "  --option KEY=VALUE   select a core option for this run (repeatable)\n"
           "  --list-options       print the core's options and exit\n"
           "  --fullscreen         start in fullscreen\n"
           "  --verbose            print the core's debug log\n"
           "  --frames N           stop after N runs of the core (scripted runs)\n"
           "  --snapshot FILE      save the last picture shown as a BMP (with --frames)\n"
           "keys: arrows move, A attack, S jump, D special, Q W E attack 2-4, Enter start,\n"
           "      Right Shift insert coin, Escape menu, F12 screenshot\n"
           "      F2 save state, F4 load state, F6/F7 state slot, F5 reset,\n"
           "      F11 or Alt+Enter fullscreen\n", program);
}

/* Fill `arguments` from the command line. False, with a message printed,
 * when an option is unknown or lacks its value. */
static bool parse_arguments(int argc, char **argv, player_arguments *arguments)
{
    memset(arguments, 0, sizeof(*arguments));
    for (int index = 1; index < argc; ++index) {
        const char *word = argv[index];
        /* The value of an option that takes one is the next word. */
        char *value = index + 1 < argc ? argv[index + 1] : NULL;
        bool takes_value = !strcmp(word, "--core") || !strcmp(word, "--data-dir") ||
                           !strcmp(word, "--option") || !strcmp(word, "--frames") ||
                           !strcmp(word, "--snapshot");
        if (takes_value && !value) {
            fprintf(stderr, "%s needs a value\n", word);
            return false;
        }
        if (takes_value) ++index;

        if (!strcmp(word, "--help") || !strcmp(word, "-h")) arguments->help = true;
        else if (!strcmp(word, "--core")) arguments->core_file = value;
        else if (!strcmp(word, "--data-dir")) arguments->data_dir = value;
        else if (!strcmp(word, "--frames")) arguments->frame_limit = atol(value);
        else if (!strcmp(word, "--snapshot")) arguments->snapshot_file = value;
        else if (!strcmp(word, "--list-options")) arguments->list_options = true;
        else if (!strcmp(word, "--fullscreen")) arguments->fullscreen = true;
        else if (!strcmp(word, "--verbose")) arguments->verbose = true;
        else if (!strcmp(word, "--option")) {
            if (arguments->option_count == MAX_OPTION_ARGUMENTS) {
                fprintf(stderr, "Too many --option arguments\n");
                return false;
            }
            arguments->options[arguments->option_count++] = value;
        } else if (word[0] == '-' && word[1] == '-') {
            fprintf(stderr, "Unknown option %s\n", word);
            return false;
        } else {
            arguments->content = word;
        }
    }
    return true;
}

/* ---- Data directories and core options. --------------------------------- */

/* Work out the directory layout under `data_dir` and create it. */
static bool prepare_directories(player_directories *directories, const char *data_dir)
{
    snprintf(directories->data, sizeof(directories->data), "%s", data_dir);
    /* The paths below add their own separator. */
    size_t length = strlen(directories->data);
    while (length > 1 && player_os_is_separator(directories->data[length - 1]))
        directories->data[--length] = 0;
    const char *data = directories->data;
    char separator = PLAYER_PATH_SEPARATOR;
    snprintf(directories->system, sizeof(directories->system), "%s%csystem", data, separator);
    snprintf(directories->saves, sizeof(directories->saves), "%s%csaves", data, separator);
    snprintf(directories->states, sizeof(directories->states), "%s%cstates", data, separator);
    snprintf(directories->options_file, sizeof(directories->options_file), "%s%coptions.cfg", data, separator);
    return player_os_mkdirs(directories->system) && player_os_mkdirs(directories->saves) &&
           player_os_mkdirs(directories->states);
}

/* Select the options before any content loads: the options file first, then
 * the command line, which wins. False when the command line names a value
 * the core does not list. */
static bool settle_options(player_options *options, const char *options_file, const player_arguments *arguments)
{
    bool accepted = true;
    if (options_file && !player_options_read(options, options_file))
        fprintf(stderr, "Some lines of %s were not understood\n", options_file);
    for (size_t index = 0; index < arguments->option_count; ++index) {
        /* Split "KEY=VALUE" in place at the first equals sign. */
        char *key = arguments->options[index];
        char *equals = strchr(key, '=');
        if (equals) *equals = 0;
        if (!equals || !player_options_select(options, key, equals + 1)) {
            fprintf(stderr, "The core does not list this value for %s; see --list-options\n", key);
            accepted = false;
        }
    }
    return accepted;
}

/* One line per option, in the format of the options file, with the label and
 * the values the core lists as a comment. */
static void print_options(const player_options *options)
{
    for (size_t index = 0; index < options->count; ++index) {
        const player_option *option = &options->items[index];
        printf("%s = \"%s\"  # %s:", option->key, option->value, option->label);
        for (size_t value = 0; value < option->value_count; ++value)
            printf(" \"%s\"", option->values[value]);
        printf("\n");
    }
}

/* ---- States and content. -------------------------------------------------- */

/* The state file of the current game and slot: the game's file name, without
 * its directory, plus ".state" and the slot number. */
static void state_file(const player_app *app, char *path, size_t size)
{
    const char *content = player_session_content(app->session);
    const char *file_name = content;
    for (const char *character = content; *character; ++character)
        if (player_os_is_separator(*character)) file_name = character + 1;
    snprintf(path, size, "%s%c%s.state%u", app->directories.states, PLAYER_PATH_SEPARATOR,
             file_name, app->state_slot);
}

/* Save or load the current slot and tell the user how it went. */
static void save_or_load_state(player_app *app, bool save)
{
    char path[4096], error[512], text[640];
    if (!player_session_loaded(app->session)) return;
    state_file(app, path, sizeof(path));
    bool done = save ? player_session_save_state(app->session, path, error, sizeof(error))
                     : player_session_load_state(app->session, path, error, sizeof(error));
    if (done) snprintf(text, sizeof(text), "State %u %s", app->state_slot, save ? "saved" : "loaded");
    else snprintf(text, sizeof(text), "State %u: %s", app->state_slot, error);
    if (!done) fprintf(stderr, "%s\n", text);
    player_platform_message(text, done ? NOTICE_MS : ERROR_MS, !done);
    /* Saving or loading takes time the pacing clock must not try to catch up,
     * and audio queued before a load belongs to another moment. */
    app->restart_pacing = true;
    if (!save && done) player_platform_audio_clear();
}

/* Replace the running game with `path`. The core stays loaded. */
static void open_content(player_app *app, const char *path)
{
    player_platform_audio_clear();
    /* The new game announces its own rotation, if any. */
    app->quarter_turns = 0;
    if (!player_session_load(app->session, path)) {
        char text[4352];
        snprintf(text, sizeof(text), "The core did not accept %s", path);
        fprintf(stderr, "%s\n", text);
        player_platform_message(text, ERROR_MS, true);
    }
    app->restart_pacing = true;
}

/* ---- The loop. ------------------------------------------------------------ */

/* Carry out every command the user gave since the last turn. False when the
 * user asked to quit. */
static bool handle_commands(player_app *app)
{
    char dropped_file[4096], text[64];
    player_command command;
    while ((command = player_platform_command(dropped_file, sizeof(dropped_file))) != PLAYER_COMMAND_NONE) {
        switch (command) {
        case PLAYER_COMMAND_QUIT:
            return false;
        case PLAYER_COMMAND_SAVE_STATE:
            save_or_load_state(app, true);
            break;
        case PLAYER_COMMAND_LOAD_STATE:
            save_or_load_state(app, false);
            break;
        case PLAYER_COMMAND_NEXT_SLOT:
        case PLAYER_COMMAND_PREVIOUS_SLOT: {
            /* Adding STATE_SLOTS - 1 steps back without going below zero. */
            unsigned step = command == PLAYER_COMMAND_NEXT_SLOT ? 1 : STATE_SLOTS - 1;
            app->state_slot = (app->state_slot + step) % STATE_SLOTS;
            snprintf(text, sizeof(text), "State slot %u", app->state_slot);
            player_platform_message(text, NOTICE_MS, false);
            break;
        }
        case PLAYER_COMMAND_RESET:
            player_session_request_reset(app->session);
            break;
        case PLAYER_COMMAND_FULLSCREEN:
            player_platform_fullscreen_toggle();
            break;
        case PLAYER_COMMAND_OPEN:
            open_content(app, dropped_file);
            break;
        default:
            break;
        }
    }
    return true;
}

/* Wait until the next frame is due. One clock paces the loop: the core's
 * frame rate against a monotonic counter. */
static void wait_for_next_frame(player_app *app)
{
    uint64_t now = player_platform_now();
    uint64_t frame_time = (uint64_t)(NANOSECONDS_PER_SECOND / (app->fps > 1.0 ? app->fps : IDLE_FPS));
    bool stalled = now > app->next_frame_time + STALL_FRAMES * frame_time;
    if (app->restart_pacing || stalled) {
        /* After a stall (a suspended machine, a dragged window) the schedule
         * restarts from now instead of running a burst of frames to catch
         * up, and what is queued for the sound card is stale as well. */
        if (stalled && !app->restart_pacing) player_platform_audio_clear();
        app->next_frame_time = now;
        app->restart_pacing = false;
    }
    app->next_frame_time += frame_time;
    player_platform_sleep_until(app->next_frame_time);
}

/* Run until the user quits, the core asks to stop or the frame limit of a
 * scripted run is reached. */
static void run_loop(player_app *app, const player_arguments *arguments)
{
    long frames_shown = 0;
    app->restart_pacing = true;
    for (;;) {
        if (!handle_commands(app)) return;
        player_run run = player_session_run(app->session);
        if (run == PLAYER_RUN_SHUTDOWN) return;
        /* Without content the core does not poll, so the player does. */
        if (run == PLAYER_RUN_IDLE) player_platform_poll();

        bool last_frame = arguments->frame_limit && ++frames_shown >= arguments->frame_limit;
        if (last_frame && arguments->snapshot_file) player_platform_snapshot(arguments->snapshot_file);
        player_platform_present();
        if (last_frame) return;
        wait_for_next_frame(app);
    }
}

/* Open the session on the core file and settle its options. On failure a
 * message has been printed and `*status` holds the exit status. */
static bool open_session(player_app *app, const player_arguments *arguments, bool have_directories, int *status)
{
    char error[1024];
    player_host host = {app, on_video, on_audio, on_poll, on_button, on_av, on_rotation,
                        on_message, on_rumble, on_log};
    player_session_config config = {arguments->core_file,
                                    have_directories ? app->directories.system : NULL,
                                    have_directories ? app->directories.saves : NULL};
    app->session = player_session_open(&config, &host, error, sizeof(error));
    if (!app->session) {
        fprintf(stderr, "%s\n", error);
        *status = EXIT_FAILED;
        return false;
    }
    const char *options_file = have_directories ? app->directories.options_file : NULL;
    if (!settle_options(player_session_options(app->session), options_file, arguments)) {
        player_session_close(app->session);
        app->session = NULL;
        *status = EXIT_USAGE;
        return false;
    }
    return true;
}

/* --list-options: needs the core but no window, and no data directory unless
 * one was given. */
static int list_options(player_app *app, const player_arguments *arguments)
{
    int status = EXIT_OK;
    bool have_directories = arguments->data_dir && prepare_directories(&app->directories, arguments->data_dir);
    if (!open_session(app, arguments, have_directories, &status)) return status;
    print_options(player_session_options(app->session));
    player_session_close(app->session);
    return EXIT_OK;
}

int player_main(int argc, char **argv)
{
    player_arguments arguments;
    player_app app;
    char error[1024], default_data_dir[1536];
    int status = EXIT_OK;

    if (!parse_arguments(argc, argv, &arguments)) {
        print_usage(argv[0]);
        return EXIT_USAGE;
    }
    if (arguments.help) {
        print_usage(argv[0]);
        return EXIT_OK;
    }
    memset(&app, 0, sizeof(app));
    app.aspect = DEFAULT_ASPECT;
    app.fps = IDLE_FPS;
    app.log_threshold = arguments.verbose ? PLAYER_LOG_DEBUG : PLAYER_LOG_INFO;
    if (arguments.list_options) return list_options(&app, &arguments);

    if (!player_platform_open("AnyBOR", arguments.fullscreen, error, sizeof(error))) {
        fprintf(stderr, "%s\n", error);
        return EXIT_FAILED;
    }
    const char *data_dir = arguments.data_dir;
    if (!data_dir && player_platform_data_dir(default_data_dir, sizeof(default_data_dir)))
        data_dir = default_data_dir;
    if (!data_dir) {
        fprintf(stderr, "No writable data directory; use --data-dir\n");
        status = EXIT_FAILED;
    } else if (!prepare_directories(&app.directories, data_dir)) {
        fprintf(stderr, "Cannot create the data directories under %s\n", data_dir);
        status = EXIT_FAILED;
    }
    if (status == EXIT_OK && open_session(&app, &arguments, true, &status)) {
        player_platform_shape(app.aspect, 0);
        if (arguments.content) open_content(&app, arguments.content);
        else player_platform_message("Drop a game file on this window", UNTIL_REPLACED, false);
        run_loop(&app, &arguments);
        player_platform_audio_clear();
        player_session_close(app.session);
    }
    player_platform_close();
    return status;
}
