/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */

/* Scripted run of the player's session code against a core file, without a
 * window or an audio device.
 *
 *   session_smoke CORE CONTENT WORKDIR [FRAMES [WAIT_SECONDS]]
 *
 * It loads the core once, runs CONTENT, saves and loads a state, changes the
 * content from inside a callback, asks for shutdown from inside a callback
 * and checks what the host was told on the way. Exit status 0 means every
 * check passed.
 *
 * The core loads content in stages over real time. With WAIT_SECONDS the
 * test keeps running, at about real time, until the core can capture a state
 * or that many seconds have passed; a playable game then also proves audio
 * and a state round trip. Without it, a state the core is not ready to
 * capture is an accepted outcome. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "player_os.h"
#include "player_session.h"

#define DEFAULT_FRAMES 600
#define BYTES_PER_PIXEL 4
/* Audio may run ahead of video by less than this many seconds. */
#define AUDIO_LEAD_SECONDS 0.5
/* While waiting for a playable game: one run every few milliseconds, which
 * is about real time, and one capture attempt every tenth of a second. */
#define WAIT_STEP_MS 4
#define WAIT_STEPS_PER_SECOND (1000 / WAIT_STEP_MS)
#define WAIT_STEPS_PER_CAPTURE 25
/* Requests made from a callback are made this many polls from now. */
#define POLLS_UNTIL_REQUEST 3
#define RUNS_AFTER_CONTENT_CHANGE 120
#define RUNS_ALLOWED_FOR_SHUTDOWN 10
/* The header of a state file: magic, version, length. */
#define STATE_HEADER_SIZE 24
#define STATE_MAGIC "ANYBORPS"
#define EXIT_USAGE 2

/* What the test host saw, and what it was asked to do from its callbacks. */
typedef struct smoke_test {
    player_session *session;
    const char *content;
    char state_file[2048], options_file[2048];
    long frames;               /* runs of the first part */
    long wait_seconds;         /* 0: do not wait for a playable game */

    /* Recorded by the callbacks. */
    uint64_t pictures, malformed_pictures, polls, error_messages;
    double sample_rate, fps;

    /* Poll numbers at which the poll callback makes a request; 0: never. */
    uint64_t load_content_at_poll, shut_down_at_poll;

    int failed_checks;
} smoke_test;

/* Print one check and count it when it fails. */
static void check(smoke_test *test, bool passed, const char *what)
{
    printf("%s: %s\n", passed ? "ok" : "FAILED", what);
    if (!passed) ++test->failed_checks;
}

/* ---- Host callbacks. ------------------------------------------------------ */

/* A picture must fit the announced maximum and its rows must hold a full
 * line of pixels. */
static void on_video(void *user, const void *pixels, unsigned width, unsigned height, size_t pitch)
{
    smoke_test *test = user;
    const player_av *av = player_session_av(test->session);
    if (!pixels) return;
    ++test->pictures;
    bool well_formed = width && height && pitch >= (size_t)width * BYTES_PER_PIXEL &&
                       width <= av->max_width && height <= av->max_height;
    if (!well_formed) {
        ++test->malformed_pictures;
        return;
    }
    /* Read the first and the last byte of the picture: a wrong size or pitch
     * from the core shows up as a fault here instead of going unnoticed. */
    const unsigned char *bytes = pixels;
    size_t last_byte = (size_t)(height - 1) * pitch + (size_t)width * BYTES_PER_PIXEL - 1;
    volatile unsigned char touched = bytes[0];
    touched = bytes[last_byte];
    (void)touched;
}

static void on_audio(void *user, const int16_t *frames, size_t count)
{
    (void)user;
    (void)frames;
    (void)count;
}

/* The poll callback runs inside retro_run, which makes it the place to test
 * requests made while the core is executing. */
static void on_poll(void *user)
{
    smoke_test *test = user;
    ++test->polls;
    if (test->polls == test->load_content_at_poll) player_session_request_load(test->session, test->content);
    if (test->polls == test->shut_down_at_poll) player_session_request_shutdown(test->session);
}

static bool on_button(void *user, unsigned port, unsigned id)
{
    (void)user;
    (void)port;
    (void)id;
    return false;
}

static void on_av(void *user, const player_av *av, bool timing)
{
    smoke_test *test = user;
    if (!timing) return;
    test->sample_rate = av->sample_rate;
    test->fps = av->fps;
}

static bool on_rotation(void *user, unsigned quarter_turns)
{
    (void)user;
    (void)quarter_turns;
    return true;
}

static void on_message(void *user, const char *text, unsigned milliseconds, player_message_level level)
{
    smoke_test *test = user;
    if (level == PLAYER_MESSAGE_ERROR) ++test->error_messages;
    printf("message (%u ms, level %d): %s\n", milliseconds, (int)level, text);
}

static bool on_rumble(void *user, unsigned port, bool strong, uint16_t strength)
{
    (void)user;
    (void)port;
    (void)strong;
    (void)strength;
    return true;
}

/* Warnings and errors of the core are shown; PLAYER_SMOKE_VERBOSE shows all. */
static void on_log(void *user, player_log_level level, const char *text)
{
    (void)user;
    player_log_level threshold = getenv("PLAYER_SMOKE_VERBOSE") ? PLAYER_LOG_DEBUG : PLAYER_LOG_WARNING;
    if (level >= threshold) fprintf(stderr, "core: %s", text);
}

/* ---- Helpers. ------------------------------------------------------------- */

/* Size of a file in bytes, or -1 when it does not exist. */
static long file_size(const char *path)
{
    FILE *stream = player_os_fopen(path, "rb");
    long size = -1;
    if (stream && !fseek(stream, 0, SEEK_END)) size = ftell(stream);
    if (stream) fclose(stream);
    return size;
}

/* Run the core up to `runs` times; returns how many runs continued. */
static long run_session(smoke_test *test, long runs)
{
    long completed = 0;
    while (completed < runs && player_session_run(test->session) == PLAYER_RUN_CONTINUE) ++completed;
    return completed;
}

/* ---- The parts of the test, in order. ------------------------------------- */

/* Options exist before any content, hold their declared defaults, refuse a
 * value the core does not list and survive a write and a read. */
static void check_options(smoke_test *test)
{
    player_options *options = player_session_options(test->session);
    bool all_default = options->count > 0;
    const player_option *with_choices = NULL;
    for (size_t index = 0; index < options->count; ++index) {
        const player_option *option = &options->items[index];
        if (strcmp(option->value, option->default_value)) all_default = false;
        if (!with_choices && option->value_count > 1) with_choices = option;
    }
    check(test, all_default, "version 2 options declared with their defaults");
    if (!with_choices) return;

    /* Copies: selecting a value can replace the strings the option holds. */
    char key[256], default_value[256], other_value[256];
    bool first_is_default = !strcmp(with_choices->values[0], with_choices->default_value);
    snprintf(key, sizeof(key), "%s", with_choices->key);
    snprintf(default_value, sizeof(default_value), "%s", with_choices->default_value);
    snprintf(other_value, sizeof(other_value), "%s", with_choices->values[first_is_default ? 1 : 0]);

    check(test, !player_options_select(options, key, "\001not a value"), "an undeclared value is refused");
    check(test, player_options_select(options, key, other_value) &&
                player_options_write(options, test->options_file), "a changed option is written");
    check(test, player_options_select(options, key, default_value) &&
                player_options_read(options, test->options_file) &&
                !strcmp(player_options_value(options, key), other_value), "and read back");
    /* The rest of the test runs with the core's defaults. */
    player_options_select(options, key, default_value);
    player_os_remove(test->options_file);
}

/* The content loads, announces its timing and then runs: pictures, input
 * polls and audio arrive as a frontend expects. */
static void check_running(smoke_test *test)
{
    check(test, player_session_run(test->session) == PLAYER_RUN_IDLE, "idle without content");
    check(test, player_session_load(test->session, test->content), "the core accepts the content");
    const player_av *av = player_session_av(test->session);
    check(test, av->fps > 1.0 && av->sample_rate > 1000.0 && av->base_width && av->base_height &&
                av->aspect > 0.0f, "timing and geometry announced at load");
    printf("av: %ux%u (max %ux%u) aspect %.4f, %.3f fps, %.0f Hz\n", av->base_width, av->base_height,
           av->max_width, av->max_height, av->aspect, av->fps, av->sample_rate);

    const player_session_counters *count = player_session_count(test->session);
    check(test, run_session(test, test->frames) == test->frames, "the content keeps running");
    check(test, test->pictures > 0 && !test->malformed_pictures,
          "pictures are XRGB8888 rows inside the announced maximum");
    check(test, count->pictures + count->repeated_pictures >= (uint64_t)test->frames,
          "one picture or repeat per run");
    check(test, test->polls >= (uint64_t)test->frames, "input is polled on every run");

    double video_seconds = test->fps > 0.0 ? (double)count->runs / test->fps : 0.0;
    double audio_seconds = test->sample_rate > 0.0 ? (double)count->audio_frames / test->sample_rate : 0.0;
    printf("ran %.2f s of video, received %.2f s of audio, %llu pictures, %llu repeats\n",
           video_seconds, audio_seconds, (unsigned long long)count->pictures,
           (unsigned long long)count->repeated_pictures);
    check(test, audio_seconds <= video_seconds + AUDIO_LEAD_SECONDS, "audio does not outrun video");
}

/* Try to capture a state, waiting for the game to become playable when the
 * test was asked to. True when a state file was written. */
static bool capture_state(smoke_test *test, char *error, size_t error_size)
{
    bool saved = player_session_save_state(test->session, test->state_file, error, error_size);
    long steps = test->wait_seconds * WAIT_STEPS_PER_SECOND;
    for (long step = 0; !saved && step < steps; ++step) {
        player_os_sleep(WAIT_STEP_MS);
        if (player_session_run(test->session) != PLAYER_RUN_CONTINUE) break;
        if (step % WAIT_STEPS_PER_CAPTURE == WAIT_STEPS_PER_CAPTURE - 1)
            saved = player_session_save_state(test->session, test->state_file, error, error_size);
    }
    return saved;
}

/* A state is either saved whole and loads again, or refused with nothing
 * left behind. A damaged or missing file is reported, never deleted. */
static void check_states(smoke_test *test)
{
    char error[512];
    const player_session_counters *count = player_session_count(test->session);
    player_os_remove(test->state_file);
    bool saved = capture_state(test, error, sizeof(error));
    if (test->wait_seconds) {
        check(test, saved, "the content became playable and captured a state");
        check(test, count->audio_frames > 0 && !test->error_messages,
              "a playable content produces audio and no error");
    }
    if (saved) {
        long size = file_size(test->state_file);
        printf("state file: %ld bytes\n", size);
        check(test, size > STATE_HEADER_SIZE, "the state file holds a header and the capture");
        check(test, player_session_load_state(test->session, test->state_file, error, sizeof(error)),
              "the state loads again");
        check(test, player_session_run(test->session) == PLAYER_RUN_CONTINUE, "the content runs after the load");

        /* Cut the file down to its magic: a header that promises more than
         * the file holds. */
        FILE *stream = player_os_fopen(test->state_file, "wb");
        if (stream) {
            fputs(STATE_MAGIC, stream);
            fclose(stream);
        }
        bool refused = !player_session_load_state(test->session, test->state_file, error, sizeof(error));
        bool kept = file_size(test->state_file) == (long)strlen(STATE_MAGIC);
        check(test, refused && kept, "a damaged state file is refused and kept");
        check(test, player_session_run(test->session) == PLAYER_RUN_CONTINUE,
              "the content runs after the refusal");
    } else {
        printf("state not captured: %s\n", error);
        check(test, file_size(test->state_file) < 0, "a refused capture leaves no file");
    }
    player_os_remove(test->state_file);
    check(test, !player_session_load_state(test->session, test->state_file, error, sizeof(error)),
          "a missing state is reported");
}

/* New content and shutdown asked while the core is running take effect after
 * that run, and the core stays loaded through both. */
static void check_requests_from_callbacks(smoke_test *test)
{
    const player_session_counters *count = player_session_count(test->session);
    uint64_t loads_before = count->loads;
    test->load_content_at_poll = test->polls + POLLS_UNTIL_REQUEST;
    bool kept_running = run_session(test, RUNS_AFTER_CONTENT_CHANGE) == RUNS_AFTER_CONTENT_CHANGE;
    check(test, kept_running && count->loads == loads_before + 1, "content changed from inside a callback");

    test->shut_down_at_poll = test->polls + POLLS_UNTIL_REQUEST;
    player_run last_run = PLAYER_RUN_CONTINUE;
    long runs = 0;
    while (runs < RUNS_ALLOWED_FOR_SHUTDOWN && last_run == PLAYER_RUN_CONTINUE) {
        last_run = player_session_run(test->session);
        ++runs;
    }
    /* The request is made during the third run, which must be the last. */
    check(test, last_run == PLAYER_RUN_SHUTDOWN && runs == POLLS_UNTIL_REQUEST &&
                !player_session_loaded(test->session),
          "shutdown asked from inside a callback ends after that run");
    check(test, player_session_load(test->session, test->content) &&
                player_session_run(test->session) == PLAYER_RUN_CONTINUE,
          "the loaded core accepts content again");
}

int main(int argc, char **argv)
{
    if (argc < 4) {
        fprintf(stderr, "usage: %s CORE CONTENT WORKDIR [FRAMES [WAIT_SECONDS]]\n", argv[0]);
        return EXIT_USAGE;
    }
    const char *core_file = argv[1], *work_dir = argv[3];
    char system_dir[2048], save_dir[2048], error[512];
    smoke_test test;
    memset(&test, 0, sizeof(test));
    test.content = argv[2];
    test.frames = argc > 4 ? atol(argv[4]) : DEFAULT_FRAMES;
    test.wait_seconds = argc > 5 ? atol(argv[5]) : 0;
    snprintf(system_dir, sizeof(system_dir), "%s%csystem", work_dir, PLAYER_PATH_SEPARATOR);
    snprintf(save_dir, sizeof(save_dir), "%s%csaves", work_dir, PLAYER_PATH_SEPARATOR);
    snprintf(test.state_file, sizeof(test.state_file), "%s%csmoke.state", work_dir, PLAYER_PATH_SEPARATOR);
    snprintf(test.options_file, sizeof(test.options_file), "%s%coptions.cfg", work_dir, PLAYER_PATH_SEPARATOR);
    check(&test, player_os_mkdirs(system_dir) && player_os_mkdirs(save_dir), "work directories");

    player_host host = {&test, on_video, on_audio, on_poll, on_button, on_av, on_rotation,
                        on_message, on_rumble, on_log};
    player_session_config config = {core_file, system_dir, save_dir};
    test.session = player_session_open(&config, &host, error, sizeof(error));
    if (!test.session) {
        fprintf(stderr, "%s\n", error);
        return EXIT_FAILURE;
    }
    check_options(&test);
    check_running(&test);
    check_states(&test);
    check_requests_from_callbacks(&test);
    player_session_close(test.session);

    printf("%s (%d failed)\n", test.failed_checks ? "FAILED" : "PASSED", test.failed_checks);
    return test.failed_checks ? EXIT_FAILURE : EXIT_SUCCESS;
}
