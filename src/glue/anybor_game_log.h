/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me>
 *
 * In-memory game log.
 *
 * The engine's logger hands every OpenBorLog text to the host through the
 * boot descriptor's log_write callback, whatever the File Logging
 * option is. The text lives in a bounded circular buffer that keeps the most
 * recent bytes. It is host memory (heap, outside engine regions and
 * savestates) and starts empty at each content load. The load-failure reason
 * and Forward Game Log both read it, so they behave identically whether the
 * log files are written or not.
 *
 * Header-only so a harness can compile it on its own.
 */
#ifndef OBOR_GAME_LOG_H
#define OBOR_GAME_LOG_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define OBOR_GAME_LOG_BYTES (512u * 1024u)
#define OBOR_GAME_LOG_LINE 512u           /* longest forwarded piece + NUL */
#define OBOR_GAME_LOG_ERROR_SPAN 65536u   /* tail inspected for a failure reason */

typedef struct obor_game_log {
    volatile int lock;
    uint64_t total;                 /* bytes appended since the last reset */
    uint32_t generation;            /* counts resets: a reader of an older one restarts */
    char data[OBOR_GAME_LOG_BYTES];
} obor_game_log;

/* Forward Game Log position inside the buffer. */
typedef struct {
    uint64_t cursor;
    int skip_partial;               /* resume after the next newline */
    uint32_t generation;
} obor_game_log_reader;

static inline obor_game_log *obor_game_log_new(void)
{
    return (obor_game_log *)calloc(1, sizeof(obor_game_log));
}

/* A writer inside a contained engine fault must not leave the buffer locked
 * forever: both sides give up after a bounded wait instead of blocking. */
static inline int obor_game_log_lock(obor_game_log *log)
{
    for (unsigned spin = 0; spin < 200000u; ++spin)
        if (!__sync_lock_test_and_set(&log->lock, 1))
            return 1;
    return 0;
}

static inline void obor_game_log_unlock(obor_game_log *log)
{
    __sync_lock_release(&log->lock);
}

static inline void obor_game_log_reset(obor_game_log *log)
{
    if (!log) return;
    log->lock = 0;
    log->total = 0;
    ++log->generation;
}

static inline void obor_game_log_append(obor_game_log *log, const char *text, uint32_t length)
{
    if (!log || !text || !length || !obor_game_log_lock(log)) return;
    if (length > OBOR_GAME_LOG_BYTES) {          /* only the newest bytes fit */
        log->total += length - OBOR_GAME_LOG_BYTES;
        text += length - OBOR_GAME_LOG_BYTES;
        length = OBOR_GAME_LOG_BYTES;
    }
    size_t at = (size_t)(log->total % OBOR_GAME_LOG_BYTES);
    size_t first = OBOR_GAME_LOG_BYTES - at;
    if (first > length) first = length;
    memcpy(log->data + at, text, first);
    if (first < length) memcpy(log->data, text + first, length - first);
    log->total += length;
    obor_game_log_unlock(log);
}

/* Copy up to capacity bytes from *cursor. A cursor older than the retained
 * text moves to the oldest byte and *lost is set. Returns the bytes copied
 * (the cursor is not advanced). */
static inline size_t obor_game_log_peek(obor_game_log *log, uint64_t *cursor, char *out,
                                        size_t capacity, int *lost)
{
    if (lost) *lost = 0;
    if (!log || !out || !capacity || !obor_game_log_lock(log)) return 0;
    uint64_t oldest = log->total > OBOR_GAME_LOG_BYTES ? log->total - OBOR_GAME_LOG_BYTES : 0;
    if (*cursor < oldest) {
        *cursor = oldest;
        if (lost) *lost = 1;
    }
    if (*cursor > log->total) *cursor = log->total;
    uint64_t available = log->total - *cursor;
    size_t count = available < capacity ? (size_t)available : capacity;
    size_t at = (size_t)(*cursor % OBOR_GAME_LOG_BYTES);
    size_t first = OBOR_GAME_LOG_BYTES - at;
    if (first > count) first = count;
    memcpy(out, log->data + at, first);
    if (first < count) memcpy(out + first, log->data, count - first);
    obor_game_log_unlock(log);
    return count;
}

/* Deliver up to max_lines complete lines (pieces of at most
 * OBOR_GAME_LOG_LINE - 1 bytes for longer ones) that were appended after the
 * reader's position, each exactly once. An unfinished line waits for its
 * newline. Returns the number delivered. */
static inline unsigned obor_game_log_forward(obor_game_log *log, obor_game_log_reader *reader,
                                             unsigned max_lines,
                                             void (*emit)(const char *line, void *context),
                                             void *context)
{
    char buffer[4096];
    char line[OBOR_GAME_LOG_LINE];
    unsigned delivered = 0;
    if (!log) return 0;
    if (reader->generation != log->generation) {   /* a new session began */
        reader->cursor = 0;
        reader->skip_partial = 0;
        reader->generation = log->generation;
    }
    while (delivered < max_lines) {
        int lost;
        size_t count = obor_game_log_peek(log, &reader->cursor, buffer, sizeof(buffer), &lost);
        if (lost) reader->skip_partial = 1;      /* the first line may be cut */
        if (!count) break;
        size_t pos = 0;
        while (pos < count && delivered < max_lines) {
            const char *newline = (const char *)memchr(buffer + pos, '\n', count - pos);
            size_t length, step;
            int terminated = newline != NULL;
            if (terminated) {
                length = (size_t)(newline - (buffer + pos));
                step = length + 1;
            } else {
                length = step = count - pos;
                if (length < OBOR_GAME_LOG_LINE - 1 && !reader->skip_partial)
                    break;                       /* wait for the rest of the line */
            }
            if (length > OBOR_GAME_LOG_LINE - 1) {
                length = step = OBOR_GAME_LOG_LINE - 1; /* bounded piece of a long line */
                terminated = 0;
            }
            pos += step;
            if (reader->skip_partial) {          /* text cut by the buffer's start */
                if (terminated) reader->skip_partial = 0;
                continue;
            }
            memcpy(line, buffer + pos - step, length);
            while (length && line[length - 1] == '\r') --length;
            line[length] = '\0';
            if (length) { emit(line, context); ++delivered; }
        }
        size_t consumed = pos;
        reader->cursor += consumed;
        if (!consumed) break;
    }
    return delivered;
}

/* Reason of a load failure: the first text after the engine's last "An Error
 * Occurred" marker, skipping banner and shutdown accounting lines that some
 * engines append after it. Looks at the newest OBOR_GAME_LOG_ERROR_SPAN bytes.
 * Returns 1 and fills out, or 0. */
static inline int obor_game_log_error(obor_game_log *log, char *out, size_t cap)
{
    if (!log || !out || !cap) return 0;
    char *text = (char *)malloc(OBOR_GAME_LOG_ERROR_SPAN + 1);
    if (!text) return 0;
    uint64_t start = 0;
    if (obor_game_log_lock(log)) {
        start = log->total > OBOR_GAME_LOG_ERROR_SPAN ? log->total - OBOR_GAME_LOG_ERROR_SPAN : 0;
        obor_game_log_unlock(log);
    }
    int lost;
    size_t count = obor_game_log_peek(log, &start, text, OBOR_GAME_LOG_ERROR_SPAN, &lost);
    text[count] = '\0';
    int found = 0, marker = 0, shutdown_summary = 0;
    int discard = start != 0;      /* do not interpret a leading partial line */
    size_t pos = 0;
    char line[OBOR_GAME_LOG_LINE];
    while (pos < count) {
        const char *newline = (const char *)memchr(text + pos, '\n', count - pos);
        size_t length = newline ? (size_t)(newline - (text + pos)) : count - pos;
        size_t next = pos + length + (newline ? 1 : 0);
        if (discard) {
            if (newline) discard = 0;
            pos = next;
            continue;
        }
        size_t copy = length < OBOR_GAME_LOG_LINE - 1 ? length : OBOR_GAME_LOG_LINE - 1;
        memcpy(line, text + pos, copy);
        line[copy] = '\0';
        pos = next;
        if (strstr(line, "An Error Occurred")) {
            marker = 1;
            found = 0;
            shutdown_summary = 0;
            continue;
        }
        if (!marker) continue;
        size_t len = strlen(line);
        while (len && (line[len - 1] == '\n' || line[len - 1] == '\r'))
            line[--len] = '\0';
        if (line[0] == '*' && strstr(line, "Shutting Down")) {
            shutdown_summary = 1;
            continue;
        }
        if (shutdown_summary) {
            if (line[0] == '*' && strstr(line, " Done "))
                shutdown_summary = 0;
            continue;
        }
        if (!len || line[0] == '*') continue;
        const char *body = line;
        while (*body == ' ' || *body == '\t') ++body;
        if (!*body) continue;
        const char *amount = NULL;
        if (!strncmp(body, "Total Ram:", 10)) amount = body + 10;
        else if (!strncmp(body, "Free Ram:", 9)) amount = body + 9;
        else if (!strncmp(body, "Used Ram:", 9)) amount = body + 9;
        if (amount) {
            while (*amount == ' ' || *amount == '\t') ++amount;
            const char *digits = amount;
            while (*amount >= '0' && *amount <= '9') ++amount;
            if (amount != digits && !strcmp(amount, " Bytes")) {
                shutdown_summary = 1;
                continue;
            }
        }
        snprintf(out, cap, "%s", line);
        found = 1;
        break;
    }
    free(text);
    return found;
}

#endif /* OBOR_GAME_LOG_H */
