/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
/*
 * Minimal headless libretro host for AnyBOR (Linux, macOS and Windows).
 *
 * Usage: libretro_host <core.so> <game.pak> <system_dir> <nframes> [ppm_prefix]
 *
 * Env:
 *   OBOR_INPUT="F-T:BTN[:pulse|hold],..."  scripted input timeline
 *   OBOR_INPUT_P1 .. OBOR_INPUT_P4   independent player timelines
 *       BTN: up down left right attack attack2 attack3 attack4 jump special
 *            start esc (L2) credit (Select) l2 r2 l3 r3
 *            (RetroPad ids resolved per the glue's mapping)
 *            analog_left analog_right analog_up analog_down (full stick)
 *   OBOR_ENGINE=<build>   force a manual profile through the core options
 *   OBOR_DUMP_EVERY=N     dump a PPM every N frames (needs ppm_prefix)
 *   OBOR_SAVE_AT=N / OBOR_SAVE_STATE=file   serialize at frame N
 *   OBOR_LOAD_AT=N / OBOR_LOAD_STATE=file   unserialize at frame N
 *   OBOR_FAILED_CAPTURE_AT=N   reject stale failed buffer,200-frame continuation/recovery
 *   OBOR_LOAD_SOURCE_FRAME=N   align host pad inputs after a successful load
 *   OBOR_REPLAY_TRACE=FIRST,LAST   video/audio digests indexed by input frame
 *   OBOR_REPLAY_AUDIO=file   bounded PCM callback evidence for that trace range
 *   OBOR_GAMELOG=On|Off   set the Forward game log core option
 *   OBOR_FILE_LOGGING=On|Off  set File Logging (always answered; default On)
 *   OBOR_ALLOW_CREDITS / OBOR_UNLOCK_ALL_MODES (Off|On), OBOR_LIVES / OBOR_CREDITS
 *       (Game-Defined|1..9|Infinite), OBOR_HEALTH / OBOR_ENERGY (Game-Defined|Infinite)
 *       set the DIP Switches options; unset leaves the core default
 *   OBOR_SYSTEM_TYPE=Default|Arcade Machine|Arcade Machine N   System Type option
 *   OBOR_OPTIONS_TRACE=1   print the DIP Switches declarations, the System Type
 *       values and every option display hint (hints are then accepted)
 *   OBOR_OPTIONS_REPLAY_AT=N[,N...]   before frame N (-1: right after the load)
 *       call retro_set_environment as RetroArch does when it reads the running
 *       core's system info: with a callback that answers only system info
 *       requests, then with the host callback while every request is ignored
 *   OBOR_CRT_TV=On|Off / OBOR_CRT_TOGGLE_AT=N[,N...]   CRT option and live toggles
 *   OBOR_CRT_ORIENTATION=Horizontal|Vertical / OBOR_CRT_ORIENTATION_TOGGLE_AT=N[,N...]
 *   OBOR_CRT_CANVAS_WIDTH / OBOR_CRT_CANVAS_HEIGHT / OBOR_IMAGE_ROTATION          Same values as the core options
 *   OBOR_HOST_ACCEPT_ROTATION=1                      Accept frontend rotation requests
 *   OBOR_VIDEO_TRACE=1 / OBOR_OPTIONS_VERSION=0|2   video/option diagnostics
 *   OBOR_HOST_STATE_CONTENT=Smart|Full / OBOR_HOST_STATE_COMPRESSION=On|Off
 *   OBOR_SET_STATE_OPTIONS_AT=frame:Smart|Full:On|Off  frontend-only change
 *   OBOR_STOP_WIDTH=N / OBOR_RESET_WIDTH=N / OBOR_LOAD_WIDTH=N
 *       act on the first frame of width N (synthetic WebM regression)
 *   OBOR_LOAD_WIDTH_REPEAT=1..8   repeat that movie interruption
 *   OBOR_STOP_AFTER_LOAD_FRAMES=1..2000   finish a bounded restored continuation
 *   OBOR_CHECK_THREADS=1   Linux: require all native tasks joined on restore/unload
 *   OBOR_POST_UNLOAD_MS=N   keep the frontend alive after content unload
 *   OBOR_HOST_PAUSE_AT=N / OBOR_HOST_PAUSE_MS=1..5000
 *       pause frontend calls once while decoder workers continue (diagnostic)
 *   OBOR_RESET_EVERY=N / OBOR_LOAD_EVERY=N   repeat lifecycle operations
 *   OBOR_CHECK_UNLOAD_EXCEPTIONS=1  Windows: dispatch a handled exception after FreeLibrary
 *   OBOR_CHECK_FDS=1   require the POSIX descriptor count to return to baseline
 *   OBOR_FD_PADDING=N  keep N host files open to shift core descriptor numbers
 *   ANYBOR_TEST_RESERVE_MODULE_BASE=address  occupy a preferred image page safely
 *
 * Prints: frames=N last=WxH nonblack_max=N audio_energy=N
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#ifndef _DARWIN_C_SOURCE
#define _DARWIN_C_SOURCE 1
#endif
#ifdef _WIN32
#include "anybor_file_io.h"
#include "dlfcn_win.h"
#define host_getcwd obor_getcwd
#else
#include <dlfcn.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <unistd.h>
#define host_getcwd getcwd
#endif
#include <time.h>
#ifndef _WIN32
#include <execinfo.h>
#include <signal.h>
#include <sys/mman.h>
#include "anybor_abi.h"
#ifdef __APPLE__
#include <mach/mach.h>
#include <mach/mach_vm.h>
#endif
#endif
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <sys/stat.h>
#include <stdlib.h>
#include <string.h>

#include "libretro.h"
#include "host_arena_probe.h"

#ifdef _WIN32
#define HOST_UNLOAD_EXCEPTION ((DWORD)0xe1422340)
static LONG CALLBACK host_unload_exception(EXCEPTION_POINTERS *exception)
{
    return exception->ExceptionRecord->ExceptionCode == HOST_UNLOAD_EXCEPTION ?
        EXCEPTION_CONTINUE_EXECUTION : EXCEPTION_CONTINUE_SEARCH;
}
#endif

static int count_host_threads(void)
{
#if defined(__linux__)
    DIR *dir = opendir("/proc/self/task");
    if (!dir) return -1;
    int count = 0;
    struct dirent *entry;
    while ((entry = readdir(dir))) if (entry->d_name[0] != '.') ++count;
    closedir(dir);
    return count;
#else
    return -1;
#endif
}

static int check_host_threads(int expected, const char *phase, int before)
{
    if (expected < 0) return 1;
    int count = count_host_threads();
#if defined(__linux__)
    /* pthread_join can precede the kernel removing its exiting task entry. */
    for (int attempt = 0; count > expected && attempt < 50; ++attempt) {
        usleep(1000);
        count = count_host_threads();
    }
#endif
    printf("native_threads phase=%s before=%d after=%d baseline=%d\n",
           phase, before, count, expected);
    return count == expected;
}

#ifdef OBOR_HOST_FILESYSTEM_PROBE
/* Linked only by the standalone filesystem regression, never by a core or
 * ordinary frontend. It measures calls strictly inside retro_run. */
void obor_fs_probe_begin(unsigned frame);
void obor_fs_probe_end(unsigned frame);
#endif

#ifndef _WIN32
static int count_open_fds(void)
{
#if defined(__APPLE__)
    /* Darwin has no procfs. F_GETFD also sees descriptors above the small
     * set of device nodes that may be listed under /dev/fd. */
    long limit = sysconf(_SC_OPEN_MAX);
    if (limit < 0 || limit > INT_MAX)
        return -1;
    int count = 0;
    for (int fd = 0; fd < limit; ++fd) {
        int result;
        do {
            result = fcntl(fd, F_GETFD);
        } while (result < 0 && errno == EINTR);
        if (result >= 0)
            ++count;
        else if (errno != EBADF)
            return -1;
    }
    return count;
#else
    DIR *dir = opendir("/proc/self/fd");
    if (!dir)
        return -1;
    int count = -1; /* exclude the descriptor opened for this measurement */
    struct dirent *entry;
    while ((entry = readdir(dir)))
        if (entry->d_name[0] != '.')
            count++;
    closedir(dir);
    return count;
#endif
}

static void *reserve_host_range(void *address, size_t bytes, int protection)
{
#ifdef __APPLE__
    /* An mmap hint can be ignored even when this high range is free.
     * FIXED without OVERWRITE claims the exact range atomically and refuses
     * any overlap, so the unload probe cannot hide a leaked reservation. */
    mach_vm_address_t where = (mach_vm_address_t)(uintptr_t)address;
    if (mach_vm_allocate(mach_task_self(), &where, bytes, VM_FLAGS_FIXED) != KERN_SUCCESS)
        return MAP_FAILED;
    if (where != (mach_vm_address_t)(uintptr_t)address ||
        mach_vm_protect(mach_task_self(), where, bytes, FALSE,
                        (vm_prot_t)protection) != KERN_SUCCESS) {
        mach_vm_deallocate(mach_task_self(), where, bytes);
        return MAP_FAILED;
    }
    return address;
#else
    int flags = MAP_PRIVATE | MAP_ANONYMOUS;
#if defined(MAP_FIXED_NOREPLACE) && !defined(__APPLE__)
    flags |= MAP_FIXED_NOREPLACE;
#endif
    /* On systems without NOREPLACE, use a hint and reject a different
     * address. Never replace an existing frontend mapping with MAP_FIXED. */
    void *mapped = mmap(address, bytes, protection, flags, -1, 0);
    if (mapped != address) {
        if (mapped != MAP_FAILED)
            munmap(mapped, bytes);
        return MAP_FAILED;
    }
    return mapped;
#endif
}

static void crash_handler(int sig, siginfo_t *si, void *uc)
{
    (void)uc;
    void *frames[24];
    int n = backtrace(frames, 24);
    fprintf(stderr, "\n*** signal %d at addr %p ***\n", sig, si->si_addr);
    backtrace_symbols_fd(frames, n, 2);
    signal(sig, SIG_DFL);
    raise(sig);
}

static void install_crash_handler(void)
{
    static char altstack[64 * 1024];
    stack_t ss = { altstack, 0, sizeof(altstack) };
    sigaltstack(&ss, NULL);
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_sigaction = crash_handler;
    sa.sa_flags = SA_SIGINFO | SA_ONSTACK;
    sigaction(SIGSEGV, &sa, NULL);
    sigaction(SIGFPE, &sa, NULL);
    sigaction(SIGBUS, &sa, NULL);
    sigaction(SIGILL, &sa, NULL);
}
#else
static void install_crash_handler(void) {}
#endif


static retro_environment_t unused_env;
static char g_sysdir[1024];
static char g_savedir[1024];
static char g_engine_opt[32] = "auto";
static int g_var_dirty = 1;
static const char *g_crt_opt;
static const char *g_crt_orientation;

static const uint32_t *g_fb;
static unsigned g_fw, g_fh;
static struct retro_game_geometry g_geometry;
static unsigned g_geometry_updates, g_av_updates;
static size_t g_fpitch;
static long g_nonblack_max;
static unsigned long long g_audio_energy;
static int g_shutdown;
static unsigned long g_video_calls;
static int g_trace_restore_video;
static int g_variable_states;
static int g_startup_complete;
static int g_reverse_presentation;
static uint32_t g_frame_audio_hash;
static int g_preload_fatal_message;

static void host_log(enum retro_log_level level, const char *format, ...)
{
    (void)level;
    if (!strcmp(format, "[OpenBOR] resource initialization complete\n"))
        g_startup_complete = 1;
    va_list args;
    va_start(args, format);
    if (getenv("OBOR_PRELOAD_PROBE_FATAL_RECOVER") && level == RETRO_LOG_ERROR) {
        char message[2048];
        va_list copy;
        va_copy(copy, args);
        vsnprintf(message, sizeof(message), format, copy);
        va_end(copy);
        if (strstr(message, "Fatal Error in load_cached_model"))
            g_preload_fatal_message = 1;
    }
    vfprintf(stderr, format, args);
    va_end(args);
}

/* input timeline */
struct seg { int from, to, pad_id, port, device, value; int pulse; };
static struct seg g_segs[320];
static int g_nsegs;
static int g_frame;
static int g_input_frame_offset;

static int selected_frame(const char *list, int frame)
{
    while (list && *list) {
        char *end;
        long value = strtol(list, &end, 10);
        if (end == list || (*end && *end != ',')) return 0;
        if (value == frame) return 1;
        list = *end ? end + 1 : end;
    }
    return 0;
}

static int zero_bytes(const unsigned char *data, size_t begin, size_t end)
{
    for (size_t i = begin; i < end; ++i) if (data[i]) return 0;
    return 1;
}

struct host_block_span { uint32_t offset, stored, capacity; };
static int compare_block_spans(const void *left, const void *right)
{
    uint32_t a = ((const struct host_block_span *)left)->offset;
    uint32_t b = ((const struct host_block_span *)right)->offset;
    return (a > b) - (a < b);
}

/* Independent transport checks. The core's decoder/round-trip tests validate
 * payload codecs and checksums; here check all slots, unused table/pool bytes,
 * overlap, capacity padding and guards without calling that decoder. */
static int check_block_blob(const unsigned char *data, size_t size, int report)
{
    uint32_t head[8];
    const uint32_t block = 16384, alignment = 256;
    const size_t table_end = (32 + ((2u << 30) / 16384) * 24 + 255) / 256 * 256;
    if (size < table_end) return 0;
    memcpy(head, data, sizeof(head));
    if (head[0] != 0x3143424f || head[1] != 1 || head[2] != block ||
        !head[4] || head[4] > (2u << 30) ||
        head[3] != (head[4] + block - 1) / block || head[6] || head[7] ||
        head[5] < table_end || head[5] > size || head[5] % alignment)
        return 0;
    struct host_block_span *spans = calloc(head[3], sizeof(*spans));
    if (!spans) return 0;
    int ok = 0;
    for (uint32_t i = 0; i < head[3]; ++i) {
        uint32_t entry[6], raw = head[4] - i * block;
        if (raw > block) raw = block;
        memcpy(entry, data + 32 + i * 24, sizeof(entry));
        if (entry[3] != raw || !entry[1] || entry[1] > block ||
            entry[4] > 2 || entry[0] < table_end || entry[0] % alignment ||
            !entry[2] || entry[2] > block || entry[2] % alignment ||
            entry[1] > entry[2] || entry[0] > head[5] ||
            entry[2] > head[5] - entry[0] ||
            (!entry[4] && entry[1] != raw)) goto done;
        spans[i] = (struct host_block_span){entry[0], entry[1], entry[2]};
    }
    if (!zero_bytes(data, 32 + head[3] * 24, table_end)) goto done;
    qsort(spans, head[3], sizeof(*spans), compare_block_spans);
    size_t cursor = table_end;
    for (uint32_t i = 0; i < head[3]; ++i) {
        struct host_block_span span = spans[i];
        if (span.offset < cursor || !zero_bytes(data, cursor, span.offset) ||
            !zero_bytes(data, span.offset + span.stored, span.offset + span.capacity))
            goto done;
        cursor = span.offset + span.capacity;
    }
    if (!zero_bytes(data, cursor, size)) goto done;
    if (report)
        printf("state_contract version=1 capacity=%zu logical=%u raw=%u blocks=%u tail_zero=1 format=OBC1\n",
               size, head[5], head[4], head[3]);
    ok = 1;
done:
    free(spans);
    return ok;
}

/* OBS v7 contract, independent of the core's range collector. Test-only:
 * call with a deliberately dirty destination and verify the whole transport
 * buffer, including guard bytes and deterministic capacity padding. */
static int check_state_blob(const unsigned char *data, size_t size, int report)
{
    uint32_t head[5];
    uint64_t fields[7];
    if (size < 112) return 0;
    memcpy(head, data, sizeof(head));
    if (head[0] == 0x3143424f) return check_block_blob(data, size, report);
    memcpy(fields, data + 24, sizeof(fields));
    if (head[0] != 0x3153424f || head[1] != 7 || !head[4] || head[4] > 16 ||
        zero_bytes(data, 80, 112))
        return 0;
    size_t table = 112 + head[4] * 16, segments = 0;
    if (table > size) return 0;
    for (unsigned i = 0; i < head[4]; ++i) {
        uint64_t bytes;
        memcpy(&bytes, data + 112 + i * 16 + 8, 8);
        if (bytes > size - segments) return 0;
        segments += (size_t)bytes;
    }
#if defined(__aarch64__) || defined(__arm__)
    size_t context = 16384;
#else
    size_t context = 4096;
#endif
    if (table > size - segments || context > size - table - segments ||
        fields[6] < 32 || fields[6] > size - table - segments - context)
        return 0;

    const unsigned char *heap = data + table + segments + context;
    uint32_t sparse_head[4];
    uint64_t sparse_fields[2];
    memcpy(sparse_head, heap, sizeof(sparse_head));
    memcpy(sparse_fields, heap + 16, sizeof(sparse_fields));
    if (sparse_head[0] != 0x3153484f || sparse_head[1] != 2 ||
        sparse_head[3] != 0 || sparse_fields[0] != fields[3] ||
        sparse_fields[0] < (16u << 20))
        return 0;

    uint64_t extent = sparse_fields[0] - (16u << 20), payload = 0;
    size_t cursor = 32;
    for (uint32_t i = 0; i < sparse_head[2]; ++i) {
        uint64_t span[2];
        if (cursor > fields[6] || sizeof(span) > fields[6] - cursor)
            return 0;
        memcpy(span, heap + cursor, sizeof(span));
        cursor += sizeof(span);
        if (!span[1] || span[0] > extent || span[1] > extent - span[0] ||
            span[1] > sparse_fields[1] || payload > sparse_fields[1] - span[1] ||
            cursor > fields[6] || span[1] > fields[6] - cursor)
            return 0;
        cursor += (size_t)span[1];
        payload += span[1];
    }
    if (cursor != fields[6] || payload != sparse_fields[1])
        return 0;

    uint64_t used = table + segments + context + fields[6] + fields[5];
    if (used > size || segments >= (4u << 20)) return 0;
    for (size_t i = (size_t)used; i < size; ++i)
        if (data[i]) return 0;
    if (report)
        printf("state_contract version=%u capacity=%zu logical=%llu segments=%zu heap=%llu stack=%llu tail_zero=1 profile=%u physical=%u\n",
               head[1], size, (unsigned long long)used, segments,
               (unsigned long long)fields[6], (unsigned long long)fields[5], head[2], head[3]);
    return 1;
}

static bool host_rumble(unsigned port, enum retro_rumble_effect effect,
                        uint16_t strength)
{
    if (getenv("OBOR_DEBUG") && effect == RETRO_RUMBLE_STRONG)
        printf("rumble: port=%u strength=%u\n", port, strength);
    return true;
}

static int btn_to_id(const char *name)
{
    static const struct { const char *n; int id; } map[] = {
        { "up", RETRO_DEVICE_ID_JOYPAD_UP },
        { "down", RETRO_DEVICE_ID_JOYPAD_DOWN },
        { "left", RETRO_DEVICE_ID_JOYPAD_LEFT },
        { "right", RETRO_DEVICE_ID_JOYPAD_RIGHT },
        { "attack", RETRO_DEVICE_ID_JOYPAD_Y },
        { "attack2", RETRO_DEVICE_ID_JOYPAD_X },
        { "attack3", RETRO_DEVICE_ID_JOYPAD_L },
        { "attack4", RETRO_DEVICE_ID_JOYPAD_R },
        { "jump", RETRO_DEVICE_ID_JOYPAD_B },
        { "special", RETRO_DEVICE_ID_JOYPAD_A },
        { "start", RETRO_DEVICE_ID_JOYPAD_START },
        { "esc", RETRO_DEVICE_ID_JOYPAD_L2 },
        { "credit", RETRO_DEVICE_ID_JOYPAD_SELECT },
        { "l2", RETRO_DEVICE_ID_JOYPAD_L2 },
        { "r2", RETRO_DEVICE_ID_JOYPAD_R2 },
        { "l3", RETRO_DEVICE_ID_JOYPAD_L3 },
        { "r3", RETRO_DEVICE_ID_JOYPAD_R3 },
    };
    for (size_t i = 0; i < sizeof(map) / sizeof(map[0]); i++)
        if (!strcmp(map[i].n, name))
            return map[i].id;
    return -1;
}

static void parse_input_timeline(const char *s, int port)
{
    if (!s)
        return;
    char *dup = strdup(s);
    for (char *tok = strtok(dup, ","); tok && g_nsegs < 320;
         tok = strtok(NULL, ",")) {
        int from, to;
        char btn[24], mode[16];
        mode[0] = 0;
        if (sscanf(tok, "%d-%d:%23[^:]:%15s", &from, &to, btn, mode) >= 3) {
            int id = btn_to_id(btn);
            int device = RETRO_DEVICE_JOYPAD, value = 1;
            if (!strncmp(btn, "analog_", 7)) {
                device = RETRO_DEVICE_ANALOG;
                if (!strcmp(btn, "analog_left") || !strcmp(btn, "analog_right"))
                    id = RETRO_DEVICE_ID_ANALOG_X;
                else if (!strcmp(btn, "analog_up") || !strcmp(btn, "analog_down"))
                    id = RETRO_DEVICE_ID_ANALOG_Y;
                value = (!strcmp(btn, "analog_left") || !strcmp(btn, "analog_up")) ? -32767 : 32767;
            }
            if (id >= 0) {
                g_segs[g_nsegs].from = from;
                g_segs[g_nsegs].to = to;
                g_segs[g_nsegs].pad_id = id;
                g_segs[g_nsegs].port = port;
                g_segs[g_nsegs].device = device;
                g_segs[g_nsegs].value = value;
                g_segs[g_nsegs].pulse = strcmp(mode, "hold") != 0;
                g_nsegs++;
            }
        }
    }
    free(dup);
}

static void parse_input_env(void)
{
    parse_input_timeline(getenv("OBOR_INPUT"), 0);
    for (int port = 0; port < 4; ++port) {
        char key[32];
        snprintf(key, sizeof(key), "OBOR_INPUT_P%d", port + 1);
        parse_input_timeline(getenv(key), port);
    }
}

/* RetroArch ignores every environment request while it hands its own
 * callback back to a core it has just probed. */
static int g_env_ignored;

/* RetroArch's system info callback: it answers only system info requests. */
static bool probe_env_cb(unsigned cmd, void *data)
{
    (void)data;
    return cmd == RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME || cmd == RETRO_ENVIRONMENT_SET_SUBSYSTEM_INFO ||
           cmd == RETRO_ENVIRONMENT_SET_CONTENT_INFO_OVERRIDE;
}

static bool env_cb(unsigned cmd, void *data)
{
    if (g_env_ignored) return false;
    switch (cmd) {
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
        *(unsigned *)data = getenv("OBOR_OPTIONS_VERSION") ?
            (unsigned)atoi(getenv("OBOR_OPTIONS_VERSION")) : 0;
        return true;
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2: {
        const struct retro_core_options_v2 *opts = data;
        if (getenv("OBOR_OPTIONS_TRACE")) {
            /* The DIP Switches options in declaration order, and the System
             * Type values with their labels. */
            printf("options_v2 frame=%d dip=", g_frame);
            const struct retro_core_option_v2_definition *def = opts->definitions;
            int first = 1;
            for (; def->key; ++def)
                if (def->category_key && !strcmp(def->category_key, "dip_switches")) {
                    printf("%s%s", first ? "" : "|", def->key);
                    first = 0;
                }
            printf("\n");
            for (const struct retro_core_option_v2_category *cat = opts->categories; cat->key; ++cat)
                if (!strcmp(cat->key, "dip_switches"))
                    printf("dip_category=%s\n", cat->info);
            for (def = opts->definitions; def->key; ++def) {
                if (strcmp(def->key, "anybor_system_type") && strcmp(def->key, "anybor_coins_per_credit")) continue;
                printf("%s default=%s values=", def->key + 7, def->default_value);
                for (int i = 0; def->values[i].value; ++i)
                    printf("%s%s=%s", i ? "|" : "", def->values[i].value,
                           def->values[i].label ? def->values[i].label : "");
                printf("\n");
            }
        }
        if (getenv("OBOR_VIDEO_TRACE")) {
            const struct retro_core_option_v2_category *cat = opts->categories;
            const struct retro_core_option_v2_definition *def = opts->definitions;
            printf("category_order=");
            for (; cat->key; ++cat)
                printf("%s%s", cat == opts->categories ? "" : "|", cat->desc);
            printf("\noption_order=");
            for (; def->key; ++def)
                printf("%s%s", def == opts->definitions ? "" : "|", def->key);
            printf("\n");
            cat = opts->categories;
            def = opts->definitions;
            for (; cat->key; ++cat)
                if (!strcmp(cat->key, "video"))
                    printf("video_category=%s\n", cat->desc);
            for (; def->key; ++def)
                if (!strcmp(def->key, "anybor_crt_tv"))
                    printf("crt_option=%s category=%s default=%s\n",
                           def->desc, def->category_key, def->default_value);
            for (def = opts->definitions; def->key; ++def)
                if (!strcmp(def->key, "anybor_state_content") ||
                    !strcmp(def->key, "anybor_state_compression"))
                    printf("state_option=%s label=%s category=%s default=%s values=%s|%s\n",
                           def->key, def->desc, def->category_key, def->default_value,
                           def->values[0].value, def->values[1].value);
        }
        return true;
    }
    case RETRO_ENVIRONMENT_GET_THROTTLE_STATE:
        if (!getenv("OBOR_HOST_THROTTLE")) return false;
        ((struct retro_throttle_state *)data)->mode = g_reverse_presentation ?
            RETRO_THROTTLE_REWINDING : RETRO_THROTTLE_UNBLOCKED;
        ((struct retro_throttle_state *)data)->rate = 60.0f;
        return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        return *(enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_XRGB8888;
    case RETRO_ENVIRONMENT_SET_ROTATION: {
        bool accepted = getenv("OBOR_HOST_ACCEPT_ROTATION") != NULL;
        if (getenv("OBOR_VIDEO_TRACE"))
            printf("rotation=%u frame=%d accepted=%d\n", *(const unsigned *)data, g_frame, accepted);
        return accepted;
    }
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
        *(const char **)data = g_sysdir;
        return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
        if (getenv("OBOR_NO_SAVE_DIR")) {
            *(const char **)data = NULL;
            return false;
        }
        *(const char **)data = g_savedir;
        return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *storage_var = (struct retro_variable *)data;
        const char *storage_env = NULL;
        if (!strcmp(storage_var->key, "anybor_clear_local_data")) storage_env = "OBOR_CLEAR_LOCAL_DATA";
        if (!strcmp(storage_var->key, "anybor_clear_game_cache")) storage_env = "OBOR_CLEAR_GAME_CACHE";
        if (!strcmp(storage_var->key, "anybor_clear_all_caches")) storage_env = "OBOR_CLEAR_ALL_CACHES";
        if (!strcmp(storage_var->key, "anybor_state_content")) storage_env = "OBOR_HOST_STATE_CONTENT";
        if (!strcmp(storage_var->key, "anybor_state_compression")) storage_env = "OBOR_HOST_STATE_COMPRESSION";
        if (!strcmp(storage_var->key, "anybor_content_overrides")) storage_env = "OBOR_CONTENT_OVERRIDES";
        if (!strcmp(storage_var->key, "anybor_zip_content_loading_mode")) storage_env = "OBOR_ZIP_CONTENT_LOADING_MODE";
        if (!strcmp(storage_var->key, "anybor_crt_oversize_canvas_width")) storage_env = "OBOR_CRT_CANVAS_WIDTH";
        if (!strcmp(storage_var->key, "anybor_crt_oversize_canvas_height")) storage_env = "OBOR_CRT_CANVAS_HEIGHT";
        if (!strcmp(storage_var->key, "anybor_image_rotation")) storage_env = "OBOR_IMAGE_ROTATION";
        if (!strcmp(storage_var->key, "anybor_allow_inserting_coins")) storage_env = "OBOR_ALLOW_CREDITS";
        if (!strcmp(storage_var->key, "anybor_unlock_all_secrets")) storage_env = "OBOR_UNLOCK_ALL_MODES";
        if (!strcmp(storage_var->key, "anybor_lives")) storage_env = "OBOR_LIVES";
        if (!strcmp(storage_var->key, "anybor_credits")) storage_env = "OBOR_CREDITS";
        if (!strcmp(storage_var->key, "anybor_health")) storage_env = "OBOR_HEALTH";
        if (!strcmp(storage_var->key, "anybor_energy")) storage_env = "OBOR_ENERGY";
        if (!strcmp(storage_var->key, "anybor_system_type")) storage_env = "OBOR_SYSTEM_TYPE";
        if (!strcmp(storage_var->key, "anybor_coins_per_credit")) storage_env = "OBOR_COINS_PER_CREDIT";
        if (!strcmp(storage_var->key, "anybor_coin_slots")) storage_env = "OBOR_COIN_SLOTS";
        if (storage_env && getenv(storage_env)) {
            storage_var->value = getenv(storage_env);
            return true;
        }

        struct retro_variable *var = (struct retro_variable *)data;
        if (!strcmp(var->key, "anybor_crt_tv") && g_crt_opt) {
            var->value = g_crt_opt;
            return true;
        }
        if (!strcmp(var->key, "anybor_os_screen_orientation") && g_crt_orientation) {
            var->value = g_crt_orientation;
            return true;
        }
        /* Every harness that reads OpenBorLog.txt/ScriptLog.txt gets the files
         * explicitly; OBOR_FILE_LOGGING=Off exercises the memory-only mode. */
        if (!strcmp(var->key, "anybor_file_logging")) {
            var->value = getenv("OBOR_FILE_LOGGING") ? getenv("OBOR_FILE_LOGGING") : "On";
            return true;
        }
        if (!strcmp(var->key, "anybor_gamelog") && getenv("OBOR_GAMELOG")) {
            var->value = getenv("OBOR_GAMELOG");
            return true;
        }
        if (!strcmp(var->key, "anybor_engine")) {
            var->value = (!strcmp(g_engine_opt, "Auto") || !strcmp(g_engine_opt, "auto")) ? "On" : "Off";
            return true;
        }
        if (!strncmp(var->key, "anybor_engine_", 14)) {
            const char *number = strrchr(g_engine_opt, ' ');
            int build = atoi(number ? number + 1 : g_engine_opt);
            int first = 0, last = 0;
            bool match = !strcmp(var->key, "anybor_engine_5000_plus") ? build > 5000 :
                sscanf(var->key, "anybor_engine_%d_%d", &first, &last) == 2 && build >= first && build <= last;
            var->value = match ? g_engine_opt : "None";
            return true;
        }
        return false;
    }
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
        *(bool *)data = g_var_dirty != 0;
        g_var_dirty = 0;
        return true;
    case RETRO_ENVIRONMENT_SET_MEMORY_MAPS:
        if (getenv("OBOR_DEBUG")) {
            const struct retro_memory_map *mm = data;
            for (unsigned i = 0; i < mm->num_descriptors; i++)
                printf("memmap: ptr=%p len=%zu KB\n",
                       mm->descriptors[i].ptr,
                       mm->descriptors[i].len / 1024);
        }
        return true;
    case RETRO_ENVIRONMENT_SET_SERIALIZATION_QUIRKS: {
        uint64_t *quirks = data;
        if (!getenv("OBOR_FIXED_STATE_FRONTEND")) {
            *quirks |= RETRO_SERIALIZATION_QUIRK_FRONT_VARIABLE_SIZE;
            g_variable_states = 1;
        }
        return true;
    }
    case RETRO_ENVIRONMENT_GET_RUMBLE_INTERFACE: {
        struct retro_rumble_interface *ri = data;
        ri->set_rumble_state = host_rumble;
        return true;
    }
    case RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION:
        *(unsigned *)data = 1;
        return true;
    case RETRO_ENVIRONMENT_SET_MESSAGE_EXT:
        if (((const struct retro_message_ext *)data)->level == RETRO_LOG_ERROR)
            printf("load_error_osd: %s\n", ((const struct retro_message_ext *)data)->msg);
        if (getenv("OBOR_DEBUG"))
            printf("osd: %s\n",
                   ((const struct retro_message_ext *)data)->msg);
        return true;
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
        if (getenv("OBOR_DEBUG")) {
            const struct retro_input_descriptor *d = data;
            for (; d->description; d++)
                if (d->port == 0)
                    printf("descriptor: id=%u '%s'\n", d->id, d->description);
        }
        return true;
    case RETRO_ENVIRONMENT_SET_VARIABLES:
        if (getenv("OBOR_OPTIONS_TRACE"))
            for (const struct retro_variable *var = data; var->key; ++var)
                if (!strcmp(var->key, "anybor_system_type") || !strcmp(var->key, "anybor_coins_per_credit"))
                    printf("variables frame=%d %s=%s\n", g_frame, var->key + 7, var->value);
        if (getenv("OBOR_VIDEO_TRACE")) {
            const struct retro_variable *var = data;
            printf("option_order=");
            for (; var->key; ++var)
                printf("%s%s", var == (const struct retro_variable *)data ? "" : "|", var->key);
            printf("\n");
            var = data;
            for (; var->key; ++var)
                if (!strcmp(var->key, "anybor_crt_tv"))
                    printf("crt_legacy=%s\n", var->value);
            for (var = data; var->key; ++var)
                if (!strcmp(var->key, "anybor_state_content") ||
                    !strcmp(var->key, "anybor_state_compression"))
                    printf("state_legacy=%s %s\n", var->key, var->value);
        }
        return true;
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY: {
        const struct retro_core_option_display *display = data;
        if (!getenv("OBOR_OPTIONS_TRACE")) return false;
        printf("display frame=%d %s=%d\n", g_frame, display->key, display->visible ? 1 : 0);
        return true;
    }
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: {
        struct retro_log_callback *cb = (struct retro_log_callback *)data;
        cb->log = host_log;
        return true;
    }
    case RETRO_ENVIRONMENT_SHUTDOWN:
        g_shutdown = 1;
        return true;
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
        g_geometry = *(const struct retro_game_geometry *)data;
        ++g_geometry_updates;
        if (getenv("OBOR_VIDEO_TRACE")) {
            const struct retro_game_geometry *geo = data;
            printf("geometry=%ux%u aspect=%.6f frame=%d\n",
                   geo->base_width, geo->base_height, geo->aspect_ratio, g_frame);
        }
        return true;
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: {
        const struct retro_system_av_info *av = data;
        if (getenv("OBOR_VIDEO_TRACE"))
            printf("av_info=%ux%u max=%ux%u aspect=%.6f frame=%d accepted=%d fps=%.6f\n",
                   av->geometry.base_width, av->geometry.base_height,
                   av->geometry.max_width, av->geometry.max_height,
                   av->geometry.aspect_ratio, g_frame,
                   !getenv("OBOR_HOST_REJECT_AV_INFO"), av->timing.fps);
        ++g_av_updates;
        if (getenv("OBOR_HOST_REJECT_AV_INFO")) return false;
        g_geometry = av->geometry;
        return true;
    }
    default:
        return false;
    }
}

static void video_cb(const void *data, unsigned width, unsigned height,
                     size_t pitch)
{
    ++g_video_calls;
    const char *check_geometry = getenv("OBOR_CHECK_GEOMETRY");
    if (check_geometry &&
        (width != g_geometry.base_width || height != g_geometry.base_height ||
         width > g_geometry.max_width || height > g_geometry.max_height ||
         g_geometry.aspect_ratio <= 0.0f ||
         (strcmp(check_geometry, "extent") && g_geometry.aspect_ratio != (float)width / height))) {
        fprintf(stderr, "video geometry was not announced before frame %d: %ux%u\n",
                g_frame, width, height);
        exit(1);
    }
    if (getenv("OBOR_VIDEO_TRACE") && (width != g_fw || height != g_fh))
        printf("video=%ux%u frame=%d\n", width, height, g_frame);
    g_fw = width;
    g_fh = height;
    g_fpitch = pitch;
    g_fb = (const uint32_t *)data;
    if (!data)
        return;
    if (g_trace_restore_video) {
        unsigned track = width * 3 / 4, filled = 0;
        const uint32_t *row = (const uint32_t *)((const uint8_t *)data + height * 220 / 240 * pitch);
        for (unsigned x = (width - track) / 2; x < (width - track) / 2 + track; ++x)
            filled += row[x] == 0x00407ac0u;
        printf("restore loading bar: %u/%u\n", filled, track);
    }
    long nb = 0;
    const uint8_t *rows = (const uint8_t *)data;
    for (unsigned y = 0; y < height; y++) {
        const uint32_t *px = (const uint32_t *)(rows + y * pitch);
        for (unsigned x = 0; x < width; x++)
            if (px[x] & 0xFFFFFF)
                nb++;
    }
    if (nb > g_nonblack_max)
        g_nonblack_max = nb;
}

static FILE *replay_audio_file;
static size_t replay_audio_bytes;

static int replay_source_frame(void)
{
    static int initialized, first = -1, last = -1;
    if (!initialized) {
        const char *range = getenv("OBOR_REPLAY_TRACE");
        if (range && sscanf(range, "%d,%d", &first, &last) != 2)
            first = last = -1;
        initialized = 1;
    }
    int source = g_frame + g_input_frame_offset;
    return first >= 0 && source >= first && source <= last ? source : -1;
}

/* Native-endian test records: source frame, stereo-frame count, PCM16.
 * Evidence is bounded independently of the host's process-tree guard. */
static void trace_replay_audio(const int16_t *data, size_t frames)
{
    static int initialized;
    static const char *path;
    if (!initialized) { path = getenv("OBOR_REPLAY_AUDIO"); initialized = 1; }
    if (!path) return;
    int source = replay_source_frame();
    if (source < 0 || !frames) return;
    if (frames > 32768 || replay_audio_bytes > (32u << 20) - 8 - frames * 4) {
        fprintf(stderr, "replay audio evidence exceeds its32MiB bound\n");
        exit(1);
    }
    if (!replay_audio_file) replay_audio_file = fopen(path, "wb");
    uint32_t header[2] = {(uint32_t)source, (uint32_t)frames};
    if (!replay_audio_file || fwrite(header, sizeof(header), 1, replay_audio_file) != 1 ||
        fwrite(data, sizeof(*data) * 2, frames, replay_audio_file) != frames) {
        fprintf(stderr, "cannot write replay audio evidence\n");
        exit(1);
    }
    replay_audio_bytes += sizeof(header) + frames * 4;
}

static void audio_sample_cb(int16_t l, int16_t r)
{
    const int16_t pair[2] = {l, r};
    trace_replay_audio(pair, 1);
    g_frame_audio_hash = (g_frame_audio_hash ^ (uint16_t)l) * 16777619u;
    g_frame_audio_hash = (g_frame_audio_hash ^ (uint16_t)r) * 16777619u;
    g_audio_energy += (l > 0 ? l : -l) + (r > 0 ? r : -r);
}

static size_t audio_batch_cb(const int16_t *data, size_t frames)
{
    if (getenv("OBOR_AUDIO_FRAME_TRACE"))
        printf("audio_frames=%zu frame=%d\n", frames, g_frame);
    trace_replay_audio(data, frames);
    for (size_t i = 0; i < frames * 2; i++) {
        g_frame_audio_hash = (g_frame_audio_hash ^ (uint16_t)data[i]) * 16777619u;
        g_audio_energy += (unsigned)(data[i] > 0 ? data[i] : -data[i]);
    }
    return frames;
}

static void input_poll_cb(void) {}

/* Opt-in output evidence for matching-input, new-process state replay. The
 * source frame follows the host input offset after a successful manual load.
 * This observes callbacks only and never alters the core's serialized state. */
static void trace_replay_frame(void)
{
    int source = replay_source_frame();
    if (source < 0) return;
    uint32_t hash = 2166136261u;
    for (unsigned y = 0; g_fb && y < g_fh; ++y) {
        const uint32_t *row = (const uint32_t *)((const uint8_t *)g_fb + y * g_fpitch);
        for (unsigned x = 0; x < g_fw; ++x)
            hash = (hash ^ row[x]) * 16777619u;
    }
    printf("replay_frame source=%d width=%u height=%u video=%08x audio=%08x\n",
           source, g_fw, g_fh, hash, g_frame_audio_hash);
}

static int16_t input_state_cb(unsigned port, unsigned device, unsigned index,
                              unsigned id)
{
    if (port >= 4 || index != 0)
        return 0;
    int frame = g_frame + g_input_frame_offset;
    for (int i = 0; i < g_nsegs; i++) {
        if (frame >= g_segs[i].from && frame <= g_segs[i].to &&
            port == (unsigned)g_segs[i].port && device == (unsigned)g_segs[i].device &&
            (unsigned)g_segs[i].pad_id == id) {
            if (!g_segs[i].pulse)
                return (int16_t)g_segs[i].value;
            return ((frame - g_segs[i].from) % 30) < 4 ? (int16_t)g_segs[i].value : 0;
        }
    }
    return 0;
}

static void dump_ppm(const char *prefix, int frame)
{
    if (!g_fb)
        return;
    char path[1200];
    snprintf(path, sizeof(path), "%s%06d.ppm", prefix, frame);
    FILE *f = fopen(path, "wb");
    if (!f)
        return;
    fprintf(f, "P6\n%u %u\n255\n", g_fw, g_fh);
    size_t row_bytes = (size_t)g_fw * 3;
    if (g_fw && row_bytes / 3 != g_fw) {
        fclose(f);
        return;
    }
    uint8_t *rgb_row = (uint8_t *)malloc(row_bytes ? row_bytes : 1);
    if (!rgb_row) {
        fclose(f);
        return;
    }
    const uint8_t *rows = (const uint8_t *)g_fb;
    for (unsigned y = 0; y < g_fh; y++) {
        const uint32_t *px = (const uint32_t *)(rows + y * g_fpitch);
        for (unsigned x = 0; x < g_fw; x++) {
            rgb_row[(size_t)x * 3] = (uint8_t)(px[x] >> 16);
            rgb_row[(size_t)x * 3 + 1] = (uint8_t)(px[x] >> 8);
            rgb_row[(size_t)x * 3 + 2] = (uint8_t)px[x];
        }
        fwrite(rgb_row, 1, row_bytes, f);
    }
    free(rgb_row);
    fclose(f);
}

#include "preload_probe.h"
#include "capture_failure_probe.h"

static int complete_loading(void (*run)(void))
{
    int frame = g_frame;
    g_frame = -1;
    int loading_frames = 0;
    while (!g_startup_complete && loading_frames < 5000 && !g_shutdown) {
        run();
        ++loading_frames;
    }
    g_frame = frame;
    if (!g_startup_complete || g_shutdown) {
        fprintf(stderr, "cooperative initialization did not complete\n");
        return -1;
    }
    return loading_frames;
}

#ifdef _WIN32
static int run_host(int argc, char **argv)
#else
int main(int argc, char **argv)
#endif
{
    if (argc < 5) {
        fprintf(stderr,
                "usage: %s <core.so> <game.pak> <sysdir> <nframes> [ppm]\n",
                argv[0]);
        return 2;
    }
    const char *core_path = argv[1], *pak = argv[2];
    char initial_cwd[4096], final_cwd[4096];
    if (!host_getcwd(initial_cwd, sizeof(initial_cwd)))
        return 2;
    snprintf(g_sysdir, sizeof(g_sysdir), "%s", argv[3]);
    #ifdef _WIN32
    snprintf(g_savedir, sizeof(g_savedir), "%s\\saves", argv[3]);
#else
    snprintf(g_savedir, sizeof(g_savedir), "%s/saves", argv[3]);
#endif
    int nframes = atoi(argv[4]);
    const char *ppm = argc > 5 ? argv[5] : NULL;

    install_crash_handler();
#ifndef _WIN32
    const int check_signals[] = {SIGSEGV, SIGBUS, SIGILL, SIGFPE, SIGABRT};
    struct sigaction saved_signals[5];
    for (int i = 0; i < 5; ++i) sigaction(check_signals[i], NULL, &saved_signals[i]);
    unsigned char *occupied = NULL;
    unsigned char *occupied_module = NULL;
    const char *module_reservation = getenv("ANYBOR_TEST_RESERVE_MODULE_BASE");
    if (module_reservation) {
        char *end = NULL;
        errno = 0;
        unsigned long long address = strtoull(module_reservation, &end, 0);
        if (errno || !end || *end || !address || address > UINTPTR_MAX ||
            (address & 4095)) return 2;
        occupied_module = reserve_host_range((void *)(uintptr_t)address, 4096,
                                            PROT_READ | PROT_WRITE);
        if (occupied_module != (void *)(uintptr_t)address) return 2;
        memset(occupied_module, 0xa5, 4096);
        printf("host_reserved_module_base=0x%llx\n", address);
    }
    if (getenv("OBOR_OCCUPIED_ARENA")) {
        occupied = reserve_host_range((void *)OBOR_ARENA_BASE_VA, 4096,
                                      PROT_READ | PROT_WRITE);
        if (occupied != (void *)OBOR_ARENA_BASE_VA) return 2;
        memset(occupied, 0xa5, 4096);
    }
#endif
    const char *eng = getenv("OBOR_ENGINE");
    if (eng)
        snprintf(g_engine_opt, sizeof(g_engine_opt), "%s", eng);
    parse_input_env();
    g_crt_opt = getenv("OBOR_CRT_TV");
    g_crt_orientation = getenv("OBOR_CRT_ORIENTATION");

#ifdef _WIN32
    obor_mkdir(g_sysdir, 0700);
    obor_mkdir(g_savedir, 0700);
#else
    mkdir(g_sysdir, 0700);
    mkdir(g_savedir, 0700);
#endif

    FILE *host_files[16] = {0};
    int padding = getenv("OBOR_FD_PADDING") ? atoi(getenv("OBOR_FD_PADDING")) : 0;
    if (padding < 0 || padding > 16)
        return 2;
    for (int i = 0; i < padding; ++i) {
        host_files[i] = tmpfile();
        if (!host_files[i] || fputs("host resource guard\n", host_files[i]) < 0 ||
            fflush(host_files[i]) != 0)
            return 2;
    }
#ifndef _WIN32
    int fds_before = getenv("OBOR_CHECK_FDS") ? count_open_fds() : -1;
    if (getenv("OBOR_CHECK_FDS") && fds_before < 0) {
        fprintf(stderr, "cannot count open file descriptors\n");
        return 2;
    }
#endif
    int threads_before = getenv("OBOR_CHECK_THREADS") ? count_host_threads() : -1;
    if (getenv("OBOR_CHECK_THREADS") && threads_before < 1) return 2;
#ifdef _WIN32
    void *unload_handler = NULL;
    void *runtime_heap[8] = {0}, *runtime_handlers[8] = {0};
    DWORD runtime_tls[8];
    int runtime_padding = getenv("OBOR_PROCESS_RUNTIME_PADDING") ?
        atoi(getenv("OBOR_PROCESS_RUNTIME_PADDING")) : 0;
    if (runtime_padding < 0 || runtime_padding > 8) return 2;
    for (int i = 0; i < runtime_padding; ++i) {
        runtime_heap[i] = malloc(4096 + (size_t)i * 128);
        runtime_handlers[i] = AddVectoredExceptionHandler(0, host_unload_exception);
        runtime_tls[i] = TlsAlloc();
        if (!runtime_heap[i] || !runtime_handlers[i] || runtime_tls[i] == TLS_OUT_OF_INDEXES ||
            !TlsSetValue(runtime_tls[i], &runtime_tls[i])) return 2;
    }
    if (getenv("OBOR_CHECK_UNLOAD_EXCEPTIONS")) {
        /* Install last, before loading the core. Any dangling core/runtime VEH
         * executes first and makes the process fail after FreeLibrary. */
        unload_handler = AddVectoredExceptionHandler(0, host_unload_exception);
        if (!unload_handler) return 2;
    }
#endif
    void *h = dlopen(core_path, RTLD_NOW | RTLD_LOCAL);
    if (!h) {
        fprintf(stderr, "dlopen: %s\n", dlerror());
        return 1;
    }
#define SYM(name) __typeof__(name) *p_##name = (__typeof__(name) *)dlsym(h, #name)
    SYM(retro_set_environment);
    SYM(retro_set_video_refresh);
    SYM(retro_set_audio_sample);
    SYM(retro_set_audio_sample_batch);
    SYM(retro_set_input_poll);
    SYM(retro_set_input_state);
    SYM(retro_init);
    SYM(retro_get_system_info);
    SYM(retro_get_system_av_info);
    SYM(retro_load_game);
    SYM(retro_run);
    SYM(retro_unload_game);
    SYM(retro_reset);
    SYM(retro_deinit);
    SYM(retro_serialize_size);
    SYM(retro_serialize);
    SYM(retro_unserialize);
#undef SYM
    if (!p_retro_set_environment || !p_retro_get_system_info || !p_retro_load_game || !p_retro_run) {
        fprintf(stderr, "core lacks retro_* symbols\n");
        return 1;
    }
#ifdef _WIN32
    HMODULE module_base = NULL;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                           GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           (LPCSTR)p_retro_run, &module_base) || !module_base) return 1;
    fprintf(stderr, "host_core_module_base=0x%llx\n",
            (unsigned long long)(uintptr_t)module_base);
#else
    Dl_info module_info;
    if (!dladdr((const void *)p_retro_run, &module_info) || !module_info.dli_fbase) return 1;
    fprintf(stderr, "host_core_module_base=0x%llx\n",
            (unsigned long long)(uintptr_t)module_info.dli_fbase);
#endif
    if (getenv("OBOR_DEBUG"))
        fprintf(stderr, "core retro_run=%p\n", (void *)p_retro_run);

    struct retro_system_info identity = {0};
    p_retro_get_system_info(&identity);
    printf("library_name=%s\n", identity.library_name ? identity.library_name : "");

    p_retro_set_environment(env_cb);
    p_retro_set_video_refresh(video_cb);
    p_retro_set_audio_sample(audio_sample_cb);
    p_retro_set_audio_sample_batch(audio_batch_cb);
    p_retro_set_input_poll(input_poll_cb);
    p_retro_set_input_state(input_state_cb);
    p_retro_init();

    struct retro_game_info info = { pak, NULL, 0, NULL };
    int loaded = p_retro_load_game(&info);
#ifndef _WIN32
    if (occupied) {
        if (!loaded || p_retro_serialize_size() != 0) {
            fprintf(stderr, "occupied arena did not enter the error screen\n");
            return 1;
        }
        p_retro_run();
        if (!g_fb || g_fw != 320 || g_fh != 240 || g_shutdown) return 1;
        for (int i = 0; i < 4096; ++i) if (occupied[i] != 0xa5) return 1;
        p_retro_deinit();
        dlclose(h);
        for (int i = 0; i < 4096; ++i) if (occupied[i] != 0xa5) return 1;
        munmap(occupied, 4096);
        puts("occupied_arena_error_screen=1 foreign_mapping_preserved=1");
        return 0;
    }
#endif
    if (!loaded) {
        fprintf(stderr, "retro_load_game failed\n");
        p_retro_deinit();
        return 1;
    }
#define REPLAY_SET_ENVIRONMENT(frame) do { \
        printf("replay_set_environment frame=%d\n", (frame)); \
        p_retro_set_environment(probe_env_cb); \
        g_env_ignored = 1; \
        p_retro_set_environment(env_cb); \
        g_env_ignored = 0; \
    } while (0)
    if (selected_frame(getenv("OBOR_OPTIONS_REPLAY_AT"), -1)) REPLAY_SET_ENVIRONMENT(-1);
    if (getenv("OBOR_VIDEO_TRACE") || getenv("OBOR_CHECK_GEOMETRY")) {
        struct retro_system_av_info av;
        p_retro_get_system_av_info(&av);
        g_geometry = av.geometry;
        printf("initial_geometry=%ux%u aspect=%.6f\n",
               av.geometry.base_width, av.geometry.base_height, av.geometry.aspect_ratio);
        printf("initial_maximum=%ux%u\n", av.geometry.max_width, av.geometry.max_height);
    }

    /* Gameplay timelines start after cooperative initialization. Freeze the
     * frontend's capacity BEFORE those loading frames, then require the
     * completed resource snapshot to fit that same allocation below. */
    size_t initial_capacity = 0;
    if (getenv("OBOR_SKIP_LOADING")) {
        initial_capacity = p_retro_serialize_size();
        if (!initial_capacity) return 1;
        int loading_frames = complete_loading(p_retro_run);
        if (loading_frames < 0) return 1;
        printf("loading_frames=%d initial_capacity=%zu\n", loading_frames, initial_capacity);
    }

    /* Require the fully initialized heap using the capacity fixed at boot. */
    if (getenv("OBOR_INITIAL_HEAP_MIN")) {
        uint64_t minimum = strtoull(getenv("OBOR_INITIAL_HEAP_MIN"), NULL, 10);
        size_t size = initial_capacity ? initial_capacity : p_retro_serialize_size();
        unsigned char *initial = size >= 80 ? malloc(size) : NULL;
        uint64_t heap = 0;
        if (!minimum || !initial || !p_retro_serialize(initial, size)) {
            free(initial);
            fprintf(stderr, "initial resource snapshot failed\n");
            return 1;
        }
        memcpy(&heap, initial + 72, sizeof(heap));
        free(initial);
        printf("initial_resource_heap=%llu minimum=%llu\n",
               (unsigned long long)heap, (unsigned long long)minimum);
        if (heap < minimum) {
            fprintf(stderr, "initial snapshot captured incomplete resource loading\n");
            return 1;
        }
    }

    size_t contract_sz = 0;
    unsigned char *contract_buf = NULL;
    int contract_every = getenv("OBOR_STATE_CHECK_EVERY") ?
                         atoi(getenv("OBOR_STATE_CHECK_EVERY")) : 1;
    int contract_start = getenv("OBOR_STATE_CHECK_START") ?
                         atoi(getenv("OBOR_STATE_CHECK_START")) : 0;
    int contract_printed = 0;
    if (contract_every < 1 || contract_start < 0 || contract_start >= nframes) return 1;
    if (getenv("OBOR_STATE_CHECK")) {
        contract_sz = initial_capacity ? initial_capacity : p_retro_serialize_size();
        if (!contract_sz || contract_sz > UINT32_MAX) return 1;
        contract_buf = malloc(contract_sz + 16);
        if (!contract_buf) return 1;
        memset(contract_buf, 0xa5, contract_sz + 16);
        /* Capacity is still frozen at boot. Real-game routes may defer
         * snapshots past an explicitly unsupported threaded movie intro. */
        if (!contract_start) {
            if (!p_retro_serialize(contract_buf + 8, contract_sz) ||
                !check_state_blob(contract_buf + 8, contract_sz, 1)) {
                fprintf(stderr, "initial state contract failed\n");
                return 1;
            }
            uint32_t invalid_version = 0, current_version;
            memcpy(&current_version, contract_buf + 12, 4);
            memcpy(contract_buf + 12, &invalid_version, 4);
            if (p_retro_unserialize(contract_buf + 8, contract_sz)) return 1;
            memcpy(contract_buf + 12, &current_version, 4);
            if (p_retro_unserialize(contract_buf + 8, 72)) return 1;
            puts("invalid_version_and_truncation_rejected=1");
            contract_printed = 1;
        }
    }

    int dump_every = 0;
    if (getenv("OBOR_DUMP_EVERY"))
        dump_every = atoi(getenv("OBOR_DUMP_EVERY"));

    /* OBOR_REWIND_AT=N: by default capture every frame from N-60, then
     * restore the first snapshot at N. WINDOW and EVERY allow a sustained
     * benchmark at the frontend's capture cadence without changing defaults. */
    int rewind_at = getenv("OBOR_REWIND_AT") ? atoi(getenv("OBOR_REWIND_AT")) : -1;
    int rewind_window = getenv("OBOR_REWIND_WINDOW") ? atoi(getenv("OBOR_REWIND_WINDOW")) : 60;
    int rewind_every = getenv("OBOR_REWIND_EVERY") ? atoi(getenv("OBOR_REWIND_EVERY")) : 1;
    int capture_refusal_begin = -1, capture_refusal_end = -1;
    const char *capture_refusal = getenv("OBOR_CAPTURE_REFUSAL_RANGE");
    /* A declared movie interval may refuse scratch captures while workers
     * are live. The retained reference, final save and all restores remain
     * strict. Every refusal is printed; this never simulates a saved state. */
    if (capture_refusal &&
        (sscanf(capture_refusal, "%d,%d", &capture_refusal_begin, &capture_refusal_end) != 2 ||
         capture_refusal_begin < 0 || capture_refusal_end < capture_refusal_begin)) return 1;
    if (rewind_window < 60 || rewind_window > 1800 || rewind_every < 1 || rewind_every > 60 ||
        (rewind_at > 0 && rewind_at < rewind_window)) return 1;
    unsigned char *rw_keep = NULL, *rw_scratch = NULL;
    size_t ring_sz = 0;
    double ser_ms_acc = 0;
    int ser_n = 0;
    int save_at = getenv("OBOR_SAVE_AT") ? atoi(getenv("OBOR_SAVE_AT")) : -1;
    int reset_at = getenv("OBOR_RESET_AT") ? atoi(getenv("OBOR_RESET_AT")) : -1;
    int preload_interrupts = 0;
    int preload_fatal_recovered = 0;
    int reset_every = getenv("OBOR_RESET_EVERY") ? atoi(getenv("OBOR_RESET_EVERY")) : 0;
    /* OBOR_SET_ENGINE_AT=frame:build — change the core option mid-run (the
     * glue re-reads it on retro_reset) */
    int setopt_at = -1; char setopt_val[32] = "";
    if (getenv("OBOR_SET_ENGINE_AT"))
        sscanf(getenv("OBOR_SET_ENGINE_AT"), "%d:%31s", &setopt_at, setopt_val);
    int stateopt_at = -1;
    char state_content[16] = "", state_compression[16] = "";
    if (getenv("OBOR_SET_STATE_OPTIONS_AT") &&
        (sscanf(getenv("OBOR_SET_STATE_OPTIONS_AT"), "%d:%15[^:]:%15s",
                &stateopt_at, state_content, state_compression) != 3 ||
         stateopt_at < 0 ||
         (strcmp(state_content, "Smart") && strcmp(state_content, "Full")) ||
         (strcmp(state_compression, "On") && strcmp(state_compression, "Off"))))
        return 2;

    /* OBOR_RAREWIND=START,COUNT: exercise RetroArch's capture/restore contract.
     * Push every OBOR_RAREWIND_EVERY frames (default 1); from START each iteration
     * pops the previous captured state,
     * unserializes it and lets the normal retro_run of this iteration render
     * it. Prints per-step frame-hash comparison vs the forward run. */
    int rw_start = -1, rw_count = 0;
    if (getenv("OBOR_RAREWIND"))
        sscanf(getenv("OBOR_RAREWIND"), "%d,%d", &rw_start, &rw_count);
    int rw_capture_start = getenv("OBOR_RAREWIND_START") ?
                           atoi(getenv("OBOR_RAREWIND_START")) : 0;
    int rw_every = getenv("OBOR_RAREWIND_EVERY") ?
                   atoi(getenv("OBOR_RAREWIND_EVERY")) : 1;
    unsigned char **rw_ring = NULL;
    int *rw_frames = NULL;
    uint32_t *fwd_hash = NULL;
    uint32_t *fwd_audio_hash = NULL;
    size_t rw_sz = 0;
    int rw_step = 0;
    int rw_pushes = 0;
    int rw_slots = rw_count + 4;
    if (rw_start > 0) {
        if (rw_count < 2 || rw_count > 128 || rw_start <= rw_count ||
            rw_every < 1 || rw_every > 60 || rw_capture_start < 0 ||
            rw_capture_start >= rw_start ||
            1 + (rw_start - rw_capture_start - 1) / rw_every < rw_count) return 1;
        if (getenv("OBOR_RAREWIND_BUFFERS"))
            rw_slots = atoi(getenv("OBOR_RAREWIND_BUFFERS"));
        if (rw_slots < rw_count || rw_slots > rw_count + 4) return 1;
        rw_ring = calloc(rw_slots, sizeof(*rw_ring));
        rw_frames = calloc(rw_slots, sizeof(*rw_frames));
        fwd_hash = calloc(rw_start + 2, sizeof(uint32_t));
        fwd_audio_hash = calloc(rw_start + 2, sizeof(uint32_t));
        rw_sz = initial_capacity ? initial_capacity : p_retro_serialize_size();
        if (!rw_ring || !rw_frames || !fwd_hash || !fwd_audio_hash || !rw_sz) return 1;
        printf("rewind_capacity=%zu\n", rw_sz);
        printf("rewind_buffers=%d\n", rw_slots);
        printf("rewind_granularity=%d\n", rw_every);
    }
    int load_at = getenv("OBOR_LOAD_AT") ? atoi(getenv("OBOR_LOAD_AT")) : -1;
    int load_every = getenv("OBOR_LOAD_EVERY") ? atoi(getenv("OBOR_LOAD_EVERY")) : 0;
    int stop_width = getenv("OBOR_STOP_WIDTH") ? atoi(getenv("OBOR_STOP_WIDTH")) : 0;
    int reset_width = getenv("OBOR_RESET_WIDTH") ? atoi(getenv("OBOR_RESET_WIDTH")) : 0;
    int load_width = getenv("OBOR_LOAD_WIDTH") ? atoi(getenv("OBOR_LOAD_WIDTH")) : 0;
    int load_width_repeat = getenv("OBOR_LOAD_WIDTH_REPEAT") ? atoi(getenv("OBOR_LOAD_WIDTH_REPEAT")) : 1;
    if (load_width_repeat < 1 || load_width_repeat > 8) return 2;
    int stop_after_load = getenv("OBOR_STOP_AFTER_LOAD_FRAMES") ? atoi(getenv("OBOR_STOP_AFTER_LOAD_FRAMES")) : 0;
    int last_successful_load = -1;
    if (stop_after_load < 0 || stop_after_load > 2000) return 2;
    int expect_error_at = getenv("OBOR_EXPECT_ERROR_AT") ? atoi(getenv("OBOR_EXPECT_ERROR_AT")) : -1;
    int expect_recover_at = getenv("OBOR_EXPECT_RECOVER_AT") ? atoi(getenv("OBOR_EXPECT_RECOVER_AT")) : -1;

    for (g_frame = 0; g_frame < nframes && !g_shutdown; g_frame++) {
        if (getenv("OBOR_HOST_PAUSE_AT") &&
            g_frame == atoi(getenv("OBOR_HOST_PAUSE_AT"))) {
            const char *delay = getenv("OBOR_HOST_PAUSE_MS");
            int ms = delay ? atoi(delay) : 0;
            if (ms < 1 || ms > 5000) {
                fprintf(stderr, "host pause must be bounded to 1..5000ms\n");
                return 1;
            }
            printf("host_pause frame=%d milliseconds=%d\n", g_frame, ms);
            fflush(stdout);
#ifdef _WIN32
            Sleep((unsigned)ms);
#else
            usleep((unsigned)ms * 1000u);
#endif
        }
        size_t current_state_size = p_retro_serialize_size();
        if (contract_sz && current_state_size != contract_sz) {
            if (!g_variable_states || !current_state_size ||
                current_state_size > UINT32_MAX)
                return 1;
            unsigned char *grown = realloc(contract_buf, current_state_size + 16);
            if (!grown)
                return 1;
            contract_buf = grown;
            contract_sz = current_state_size;
        }
        if (rw_sz && current_state_size < rw_sz) {
            fprintf(stderr, "frontend rejected changed state capacity at frame %d\n", g_frame);
            return 1;
        }
        if (g_frame >= 0 && selected_frame(getenv("OBOR_OPTIONS_REPLAY_AT"), g_frame))
            REPLAY_SET_ENVIRONMENT(g_frame);
        if (selected_frame(getenv("OBOR_CRT_TOGGLE_AT"), g_frame)) {
            g_crt_opt = g_crt_opt && !strcmp(g_crt_opt, "On") ? "Off" : "On";
            g_var_dirty = 1;
        }
        if (selected_frame(getenv("OBOR_CRT_ORIENTATION_TOGGLE_AT"), g_frame)) {
            g_crt_orientation = g_crt_orientation && !strcmp(g_crt_orientation, "Vertical") ?
                                "Horizontal" : "Vertical";
            g_var_dirty = 1;
        }
        int rw_popped = 0;
        int rw_restored_frame = -1;
        if (rw_start > 0 && g_frame >= rw_start && rw_step < rw_count) {
            if (rw_pushes <= rw_step) return 1;
            int slot = (rw_pushes - 1 - rw_step) % rw_slots;
            if (!rw_ring[slot] || !p_retro_unserialize(rw_ring[slot], rw_sz)) {
                fprintf(stderr, "rewind restore rejected at frame %d\n", g_frame);
                return 1;
            }
            rw_restored_frame = rw_frames[slot];
            rw_step++;
            rw_popped = 1;
        }
        unsigned long video_calls_before = g_video_calls;
        g_reverse_presentation = rw_popped && getenv("OBOR_HOST_THROTTLE") &&
            strcmp(getenv("OBOR_HOST_THROTTLE"), "forward");
        /* Press reverse while loading, before any successful restore. Its
         * safety guard must be allowed to finish the active preparation. */
        if (getenv("OBOR_PRELOAD_REWIND_PROBE") && preload_reverse_refused &&
            !preload_level_finished) {
            g_reverse_presentation = 1;
            ++preload_reverse_wait_frames;
        }
        g_frame_audio_hash = 2166136261u;
#ifdef OBOR_HOST_FILESYSTEM_PROBE
        obor_fs_probe_begin((unsigned)g_frame);
#endif
        p_retro_run();
#ifdef OBOR_HOST_FILESYSTEM_PROBE
        obor_fs_probe_end((unsigned)g_frame);
#endif
        if (g_preload_fatal_message && !preload_fatal_recovered) {
            p_retro_unload_game();
            preload_probe_restart();
            g_shutdown = g_startup_complete = 0;
            info.path = getenv("OBOR_PRELOAD_PROBE_FATAL_RECOVER");
            if (!p_retro_load_game(&info)) return 1;
            preload_fatal_recovered = 1;
            printf("preload_fatal_recovery=1 frame=%d\n", g_frame);
            continue;
        }
        if (!preload_probe_after_run(p_retro_serialize_size, p_retro_serialize,
                                     p_retro_unserialize, p_retro_run, g_startup_complete)) return 1;
        if (getenv("OBOR_PRELOAD_PROBE_INTERRUPT") && preload_interrupts < 2 &&
            preload_boot_checks >= 2u * ((unsigned)preload_interrupts + 1)) {
            preload_probe_restart();
            g_startup_complete = 0;
            if (!preload_interrupts) p_retro_reset();
            else {
                p_retro_unload_game();
                /* Only this authored fixture's closed log: packed reload can
                 * return during preparation before the new engine opens it. */
                const char *old_log = getenv("OBOR_PRELOAD_PROBE_LOG");
                if (!old_log || remove(old_log)) return 1;
                if (!p_retro_load_game(&info)) return 1;
            }
            printf("preload_interruption=%s frame=%d\n",
                   preload_interrupts++ ? "unload_reload" : "reset", g_frame);
            continue;
        }
        trace_replay_frame();
        if (getenv("OBOR_REQUIRE_VIDEO_EVERY_RUN") && !g_shutdown &&
            g_video_calls == video_calls_before) {
            fprintf(stderr, "video callback missing at frame %d\n", g_frame);
            return 1;
        }
        if (g_frame == expect_error_at) {
            if (!g_fb || g_fw != 320 || g_fh != 240 ||
                p_retro_serialize_size() != 0 || g_shutdown) {
                fprintf(stderr, "error screen missing at frame %d\n", g_frame);
                return 1;
            }
            long white = 0;
            for (unsigned y = 0; y < g_fh; ++y) {
                const uint32_t *row = (const uint32_t *)((const uint8_t *)g_fb + y * g_fpitch);
                for (unsigned x = 0; x < g_fw; ++x) {
                    if (row[x] == 0x00ffffffu) ++white;
                    else if (row[x] != 0) return 1;
                }
            }
            if (white < 100) return 1;
            unsigned char rejected[64];
            memset(rejected, 0xa5, sizeof(rejected));
            if (p_retro_serialize(rejected, sizeof(rejected)) ||
                p_retro_unserialize(rejected, sizeof(rejected))) return 1;
            for (size_t i = 0; i < sizeof(rejected); ++i)
                if (rejected[i] != 0) return 1;
            printf("error_screen=320x240 black_white=1 state_rejected=1 frame=%d\n", g_frame);
        }
        if (g_frame == expect_recover_at) {
            if (!p_retro_serialize_size() || g_shutdown) {
                fprintf(stderr, "engine did not recover at frame %d\n", g_frame);
                return 1;
            }
            printf("error_screen_recovered=1 frame=%d\n", g_frame);
        }
        if (contract_buf && g_frame >= contract_start &&
            (!contract_printed || g_frame % contract_every == 0 || g_frame == nframes - 1)) {
            memset(contract_buf, 0xa5, contract_sz + 16);
            if (!p_retro_serialize(contract_buf + 8, contract_sz) ||
                !check_state_blob(contract_buf + 8, contract_sz,
                                  !contract_printed || g_frame == nframes - 1)) {
                fprintf(stderr, "state contract failed at frame %d\n", g_frame);
                return 1;
            }
            contract_printed = 1;
            for (unsigned i = 0; i < 8; ++i)
                if (contract_buf[i] != 0xa5 || contract_buf[8 + contract_sz + i] != 0xa5)
                    return 1;
        }
        if (stop_width && g_fw == (unsigned)stop_width) {
            printf("stop_width=%u at frame %d\n", g_fw, g_frame);
            break;
        }
        if (reset_width && g_fw == (unsigned)reset_width) {
            printf("reset_width=%u at frame %d\n", g_fw, g_frame);
            reset_at = g_frame;
            reset_width = 0;
        }
        if (load_width && g_fw == (unsigned)load_width) {
            printf("load_width=%u at frame %d\n", g_fw, g_frame);
            load_at = g_frame;
            if (!--load_width_repeat) load_width = 0;
        }
        if (rw_start > 0) {
            uint32_t hh = 2166136261u;
            const uint8_t *rows = (const uint8_t *)g_fb;
            for (unsigned y = 0; y < g_fh && g_fb; ++y) {
                const uint32_t *px = (const uint32_t *)(rows + y * g_fpitch);
                for (unsigned x = 0; x < g_fw; ++x)
                    hh = (hh ^ px[x]) * 16777619u;
            }
            if (g_frame < rw_start) {
                fwd_hash[g_frame] = hh;
                fwd_audio_hash[g_frame] = g_frame_audio_hash;
            } else if (rw_popped) {
                int shown = rw_restored_frame +
                            (getenv("OBOR_EXPECT_REVERSE_PRESENTATION") ? 0 : 1);
                /* An ordinary run after restoring the last captured frame
                 * may request rw_start itself, which rewind replaced. */
                printf("rewind step %d: shows fwd frame %d %s\n", rw_step,
                       shown,
                       shown >= rw_start ? "NOREF"
                       : (shown >= 0 && fwd_hash[shown] == hh) ? "MATCH"
                                                               : "MISMATCH");
                if (shown < rw_start && (shown < 0 || fwd_hash[shown] != hh)) return 1;
                if (getenv("OBOR_EXPECT_AUDIO_REPLAY") && shown >= 0 && shown < rw_start) {
                    printf("rewind audio step %d: %s\n", rw_step,
                        fwd_audio_hash[shown] == g_frame_audio_hash ? "MATCH" : "MISMATCH");
                    if (fwd_audio_hash[shown] != g_frame_audio_hash) return 1;
                }
                if (rw_step == rw_count) {
                    int changes = 0;
                    int previous = -1;
                    for (int step = 0; step < rw_count; ++step) {
                        int slot = (rw_pushes - 1 - step) % rw_slots;
                        int frame = rw_frames[slot] +
                                    (getenv("OBOR_EXPECT_REVERSE_PRESENTATION") ? 0 : 1);
                        if (frame >= rw_start) continue;
                        if (previous >= 0) changes += fwd_hash[frame] != fwd_hash[previous];
                        previous = frame;
                    }
                    printf("rewind_reference_changes=%d\n", changes);
                    if (getenv("OBOR_EXPECT_REVERSE_CHANGES") && !changes) {
                        fprintf(stderr, "rewind references contain no distinct images\n");
                        return 1;
                    }
                }
                if (ppm) {
                    char pfx[1100];
                    snprintf(pfx, sizeof(pfx), "%srwstep", ppm);
                    dump_ppm(pfx, rw_step);
                }
            }
            if (g_frame >= rw_capture_start && g_frame < rw_start &&
                (g_frame - rw_capture_start) % rw_every == 0) {
                int slot = rw_pushes % rw_slots;
                if (!rw_ring[slot])
                    rw_ring[slot] = malloc(rw_sz);
                if (!rw_ring[slot] || !p_retro_serialize(rw_ring[slot], rw_sz)) {
                    fprintf(stderr, "rewind push rejected at frame %d\n", g_frame);
                    return 1;
                }
                rw_frames[slot] = g_frame;
                ++rw_pushes;
            }
        }
        if (ppm && dump_every && g_frame % dump_every == 0)
            dump_ppm(ppm, g_frame);

        if (rewind_at > 0 && g_frame >= rewind_at - rewind_window && g_frame <= rewind_at) {
            struct timespec t0, t1;
            if (!ring_sz) {
                ring_sz = p_retro_serialize_size();
                rw_keep = malloc(ring_sz);
                rw_scratch = malloc(ring_sz);
            }
            clock_gettime(CLOCK_MONOTONIC, &t0);
            if (g_frame == rewind_at - rewind_window) {
                if (!rw_keep || !rw_scratch || !p_retro_serialize(rw_keep, ring_sz)) return 1;
            } else if (g_frame < rewind_at &&
                       (g_frame - (rewind_at - rewind_window)) % rewind_every == 0) {
                int captured = p_retro_serialize(rw_scratch, ring_sz);
                if (!captured) {
                    fprintf(stderr, "scratch_capture_refused frame=%d\n", g_frame);
                    if (g_frame < capture_refusal_begin || g_frame > capture_refusal_end) return 1;
                }
                clock_gettime(CLOCK_MONOTONIC, &t1);
                if (captured) {
                    ser_ms_acc += (t1.tv_sec - t0.tv_sec) * 1e3 +
                                  (t1.tv_nsec - t0.tv_nsec) / 1e6;
                    ser_n++;
                }
            } else if (g_frame == rewind_at) {
                int ok = p_retro_unserialize(rw_keep, ring_sz);
                if (!ok) return 1;
                clock_gettime(CLOCK_MONOTONIC, &t1);
                printf("rewind: serialize %.2f ms/frame avg (%d), "
                       "unserialize ok=%d %.2f ms, size=%zu\n",
                       ser_ms_acc / (ser_n ? ser_n : 1), ser_n, ok,
                       (t1.tv_sec - t0.tv_sec) * 1e3 +
                           (t1.tv_nsec - t0.tv_nsec) / 1e6,
                       ring_sz);
                printf("rewind_window=%d capture_every=%d snapshots=%d\n",
                       rewind_window, rewind_every, ser_n + 1);
            }
        }
        /* OBOR_FASTCHECK=START,COUNT: serialize into the SAME buffer every
         * frame (exercising the core's incremental fast path), then compare
         * the accumulated result against a fresh full serialize. */
        static int fc_start = -2, fc_count = 0;
        static unsigned char *fc_a = NULL;
        if (fc_start == -2) {
            fc_start = -1;
            if (getenv("OBOR_FASTCHECK"))
                sscanf(getenv("OBOR_FASTCHECK"), "%d,%d", &fc_start,
                       &fc_count);
        }
        if (fc_start > 0 && g_frame >= fc_start) {
            size_t sz = p_retro_serialize_size();
            if (!fc_a)
                fc_a = calloc(1, sz); /* zero tails -> comparable */
            p_retro_serialize(fc_a, sz);
            if (g_frame == fc_start + fc_count) {
                unsigned char *fc_b = calloc(1, sz);
                p_retro_serialize(fc_b, sz);
                /* OBS v3 serializes module bookkeeping as well as game data.
                 * The second call changes serializer counters/pointers and old
                 * buffers retain unused tail bytes. Compare the actual heap and
                 * parked stack payload, whose incremental path is under test. */
                uint32_t magic, version, nseg;
                uint64_t heap_len, stack_len;
                memcpy(&magic, fc_a, 4); memcpy(&version, fc_a + 4, 4);
                memcpy(&nseg, fc_a + 12, 4);
                memcpy(&stack_len, fc_a + 56, 8); memcpy(&heap_len, fc_a + 64, 8);
                if (sz < 72 || magic != 0x3153424f || version != 2 || nseg > 16 ||
                    memcmp(fc_a, fc_b, 72)) {
                    fprintf(stderr, "fastcheck: unexpected or inconsistent state header\n");
                    return 1;
                }
                size_t begin = 72 + (size_t)nseg * 16;
                for (uint32_t i = 0; i < nseg; ++i) {
                    uint64_t bytes;
                    memcpy(&bytes, fc_a + 72 + (size_t)i * 16 + 8, 8);
                    if (bytes > sz - begin) return 1;
                    begin += (size_t)bytes;
                }
#if defined(__aarch64__)
                size_t head = 16384;
#else
                size_t head = 4096;
#endif
                if (begin > sz || head > sz - begin || heap_len > sz - begin - head ||
                    stack_len > sz - begin - head - heap_len) return 1;
                size_t length = head + (size_t)heap_len + (size_t)stack_len;
                if (memcmp(fc_a + begin, fc_b + begin, length)) {
                    fprintf(stderr, "fastcheck: heap/stack differs from full snapshot\n");
                    return 1;
                }
                printf("fastcheck after %d incremental frames: HEAP_AND_STACK_IDENTICAL\n", fc_count);
                free(fc_b);
                fc_start = -1;
            }
        }

        if (g_frame == setopt_at && setopt_val[0]) {
            snprintf(g_engine_opt, sizeof(g_engine_opt), "%s", setopt_val);
            g_var_dirty = 1;
            printf("core option anybor_engine := %s at frame %d\n", setopt_val,
                   g_frame);
        }
        if (g_frame == stateopt_at) {
#ifdef _WIN32
            if (_putenv_s("OBOR_HOST_STATE_CONTENT", state_content) ||
                _putenv_s("OBOR_HOST_STATE_COMPRESSION", state_compression)) return 1;
#else
            if (setenv("OBOR_HOST_STATE_CONTENT", state_content, 1) ||
                setenv("OBOR_HOST_STATE_COMPRESSION", state_compression, 1)) return 1;
#endif
            g_var_dirty = 1;
            printf("frontend_state_options=%s+%s frame=%d\n",
                   state_content, state_compression, g_frame);
        }
        if (getenv("OBOR_CLEAR_TEST_FAULT_AT") &&
            g_frame == atoi(getenv("OBOR_CLEAR_TEST_FAULT_AT"))) {
#ifdef _WIN32
            _putenv("OBOR_TEST_FAULT=");
            _putenv("OBOR_TEST_CALL_FAULT=");
#else
            unsetenv("OBOR_TEST_FAULT");
            unsetenv("OBOR_TEST_CALL_FAULT");
#endif
        }
        if (g_frame == reset_at ||
            (reset_every > 0 && g_frame > 0 && g_frame % reset_every == 0)) {
            printf("reset at frame %d\n", g_frame);
            g_startup_complete = 0;
            preload_probe_restart();
            p_retro_reset();
            if (getenv("OBOR_SKIP_LOADING") && complete_loading(p_retro_run) < 0)
                return 1;
        }
        if (g_frame == save_at && getenv("OBOR_SAVE_STATE")) {
            size_t sz = p_retro_serialize_size();
            void *buf = malloc(sz);
            if (buf && p_retro_serialize(buf, sz)) {
                FILE *f = fopen(getenv("OBOR_SAVE_STATE"), "wb");
                if (f) {
                    fwrite(&sz, sizeof(sz), 1, f);
                    fwrite(buf, 1, sz, f);
                    fclose(f);
                    printf("saved state (%zu bytes) at frame %d\n", sz, g_frame);
                }
            }
            free(buf);
        }
        if ((g_frame == load_at ||
             (load_every > 0 && g_frame >= load_at && g_frame % load_every == 0)) &&
            getenv("OBOR_LOAD_STATE")) {
            FILE *f = fopen(getenv("OBOR_LOAD_STATE"), "rb");
            if (f) {
                size_t sz = 0;
                if (fread(&sz, sizeof(sz), 1, f) == 1) {
                    void *buf = malloc(sz);
                    if (buf && fread(buf, 1, sz, f) == sz) {
                        int live_threads = threads_before >= 0 ? count_host_threads() : -1;
                        unsigned long video_before_restore = g_video_calls;
                        g_trace_restore_video = getenv("OBOR_VIDEO_TRACE") != NULL;
                        int ok = p_retro_unserialize(buf, sz);
                        if (g_trace_restore_video)
                            printf("video callbacks during load at frame %d: %lu\n",
                                   g_frame, g_video_calls - video_before_restore);
                        g_trace_restore_video = 0;
                        if (ok) last_successful_load = g_frame;
                        printf("load state at frame %d: %s\n", g_frame, ok ? "ok" : "FAILED");
                        if (ok && !check_host_threads(threads_before, "restore", live_threads)) return 1;
                        if (ok && getenv("OBOR_LOAD_SOURCE_FRAME")) {
                            g_input_frame_offset = atoi(getenv("OBOR_LOAD_SOURCE_FRAME")) - g_frame;
                            printf("restored_input_source_frame=%d\n", g_frame + g_input_frame_offset);
                        }
                    }
                    free(buf);
                }
                fclose(f);
            }
        }
        if (!capture_failure_after_frame(p_retro_serialize_size, p_retro_serialize,
                                         p_retro_unserialize)) return 1;
        if (stop_after_load && !load_width && last_successful_load >= 0 &&
            g_frame - last_successful_load >= stop_after_load)
            break;
    }
    if (replay_audio_file) {
        if (fclose(replay_audio_file)) return 1;
        replay_audio_file = NULL;
    }
    if (getenv("OBOR_PRELOAD_PROBE_FATAL_RECOVER") && !preload_fatal_recovered) {
        fprintf(stderr, "malformed model bypassed its fatal error path\n");
        return 1;
    }
    if (!preload_probe_finish() || !capture_failure_finish()) return 1;
    if (ppm)
        dump_ppm(ppm, g_frame);

    printf("frames=%d last=%ux%u nonblack_max=%ld audio_energy=%llu%s\n",
           g_frame, g_fw, g_fh, g_nonblack_max, g_audio_energy,
           g_shutdown ? " (shutdown)" : "");
    free(contract_buf);
    free(rw_keep);
    free(rw_scratch);
    if (rw_ring) {
        for (int i = 0; i < rw_slots; ++i) free(rw_ring[i]);
        free(rw_ring);
    }
    free(fwd_hash);
    free(fwd_audio_hash);
    free(rw_frames);
    if (getenv("OBOR_CAPTURE_BEFORE_UNLOAD")) {
        /* Teardown must release protection even when no engine frame has
         * dirtied/unprotected any page since the last ordinary snapshot. */
        size_t size = p_retro_serialize_size();
        void *last = size ? malloc(size) : NULL;
        if (!last || !p_retro_serialize(last, size)) {
            free(last);
            fprintf(stderr, "capture immediately before unload failed\n");
            return 1;
        }
        free(last);
        printf("capture_before_unload=1 bytes=%zu\n", size);
        fflush(stdout);
    }
    p_retro_unload_game();
    if (!check_host_threads(threads_before, "unload", -1)) return 1;
    if (getenv("OBOR_CAPTURE_BEFORE_UNLOAD"))
        printf("unload_after_capture=1\n");
    if (getenv("OBOR_POST_UNLOAD_MS")) {
        unsigned ms = (unsigned)atoi(getenv("OBOR_POST_UNLOAD_MS"));
#ifdef _WIN32
        Sleep(ms);
#else
        usleep(ms * 1000u);
#endif
    }
    p_retro_deinit();
    if (!host_getcwd(final_cwd, sizeof(final_cwd)) ||
        strcmp(initial_cwd, final_cwd) != 0) {
        fprintf(stderr, "cwd was not restored: '%s' -> '%s'\n", initial_cwd,
                final_cwd);
        return 1;
    }
    printf("cwd_restored=1\n");
    dlclose(h);
#ifdef _WIN32
    if (!check_host_arena_released()) return 1;
    if (unload_handler) {
        RaiseException(HOST_UNLOAD_EXCEPTION, 0, 0, NULL);
        if (!RemoveVectoredExceptionHandler(unload_handler)) return 1;
        puts("post_unload_exception_safe=1");
    }
    for (int i = 0; i < runtime_padding; ++i) {
        if (TlsGetValue(runtime_tls[i]) != &runtime_tls[i] || !TlsFree(runtime_tls[i]) ||
            !RemoveVectoredExceptionHandler(runtime_handlers[i])) return 1;
        free(runtime_heap[i]);
    }
    if (runtime_padding) puts("host_process_runtime_preserved=1");
#endif
    if (!check_host_threads(threads_before, "dlclose", -1)) return 1;
    for (int i = 0; i < padding; ++i) {
        char text[64];
        if (fseek(host_files[i], 0, SEEK_SET) != 0 ||
            !fgets(text, sizeof(text), host_files[i]) ||
            strcmp(text, "host resource guard\n") != 0) {
            fprintf(stderr, "core damaged host file %d\n", i);
            return 1;
        }
    }
    if (padding)
        puts("host_files_preserved=1");
#ifndef _WIN32
    if (fds_before >= 0) {
        int fds_after = count_open_fds();
        if (fds_after != fds_before) {
            fprintf(stderr, "file descriptor count changed: %d -> %d\n",
                    fds_before, fds_after);
            return 1;
        }
        puts("file_descriptors_restored=1");
    }
#endif
    for (int i = 0; i < padding; ++i)
        fclose(host_files[i]);
#ifndef _WIN32
    for (int i = 0; i < 5; ++i) {
        struct sigaction now;
        sigaction(check_signals[i], NULL, &now);
        if (now.sa_handler != saved_signals[i].sa_handler ||
            ((now.sa_flags ^ saved_signals[i].sa_flags) & SA_SIGINFO)) {
            fprintf(stderr, "signal handler not restored: %d\n", check_signals[i]);
            return 1;
        }
    }
    void *probe = reserve_host_range((void *)OBOR_ARENA_BASE_VA,
                                    OBOR_ARENA_MAX_SZ, PROT_NONE);
    if (probe != (void *)OBOR_ARENA_BASE_VA) {
        fprintf(stderr, "arena reservation leaked after dlclose\n");
        return 1;
    }
    munmap(probe, OBOR_ARENA_MAX_SZ);
    puts("handlers_restored=1 arena_released=1");
    if (occupied_module) {
        for (int i = 0; i < 4096; ++i) if (occupied_module[i] != 0xa5) return 1;
        if (munmap(occupied_module, 4096)) return 1;
        puts("host_module_reservation_preserved=1");
    }
    if (getenv("OBOR_LIFECYCLE")) {
        unsetenv("OBOR_LIFECYCLE");
        g_nonblack_max = 0; g_audio_energy = 0; g_shutdown = 0;
        g_nsegs = 0; g_var_dirty = 1;
        puts("reloading_module=1");
        return main(argc, argv);
    }
#endif
    if (getenv("OBOR_CHECK_GEOMETRY"))
        printf("geometry_updates=%u av_updates=%u final_maximum=%ux%u\n",
               g_geometry_updates, g_av_updates, g_geometry.max_width, g_geometry.max_height);
    return 0;
}

#ifdef _WIN32
int wmain(int argc, wchar_t **wide_argv)
{
    char **argv = (char **)calloc((size_t)argc + 1, sizeof(*argv));
    if (!argv) return 2;
    int result = 2;
    int i;
    for (i = 0; i < argc; ++i) {
        int size = obor_win_utf8(wide_argv[i], NULL, 0);
        if (!size) break;
        argv[i] = (char *)malloc((size_t)size);
        if (!argv[i] || !obor_win_utf8(wide_argv[i], argv[i], size)) break;
    }
    if (i == argc) result = run_host(argc, argv);
    for (i = 0; i < argc; ++i) free(argv[i]);
    free(argv);
    return result;
}
#endif
