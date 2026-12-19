/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef OBOR_PAK_SOURCE_H
#define OBOR_PAK_SOURCE_H

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "anybor_file64.h"
#include "anybor_file_io.h"

typedef struct obor_pak_source {
    char path[4096];
    char archive[4096];
    int64_t offset, size, archive_size;
} obor_pak_source;

/* A loose game (data/ at the archive root) whose members are all stored in a
 * ZIP. The glue owns the table. Names are normalized (lower-case ASCII, '/'
 * separators, no leading or trailing separator) and sorted by strcmp; a
 * directory exists exactly when some name begins with "<directory>/". */
typedef struct obor_zip_loose_entry {
    const char *name;
    int64_t offset, size;
} obor_zip_loose_entry;

typedef struct obor_zip_loose {
    char path[4096];    /* virtual mod root; glue-side callers name members below it */
    char archive[4096];
    int64_t archive_size;
    uint32_t count;
    const obor_zip_loose_entry *entries;
} obor_zip_loose;

#if defined(OBOR_ENGINE_BUILD) || defined(OBOR_PAK_SOURCE_ENGINE)
const obor_pak_source *obor_pak_source_current(void);
void obor_pak_source_set(const obor_pak_source *);
const obor_zip_loose *obor_zip_loose_current(void);
void obor_zip_loose_set(const obor_zip_loose *);
/* The engine names members relative to its working directory. */
#define OBOR_ZIP_LOOSE_RELATIVE 1
#define obor_pak_native_fopen fopen
#else
#ifndef OBOR_RUNTIME
#define OBOR_PAK_SOURCE_RUNTIME
#else
#define OBOR_PAK_SOURCE_RUNTIME OBOR_RUNTIME
#endif
static obor_pak_source obor_current_pak_source OBOR_PAK_SOURCE_RUNTIME;
static const obor_zip_loose *obor_current_zip_loose OBOR_PAK_SOURCE_RUNTIME;
#undef OBOR_PAK_SOURCE_RUNTIME
static inline const obor_pak_source *obor_pak_source_current(void)
{
    return &obor_current_pak_source;
}
static inline const obor_zip_loose *obor_zip_loose_current(void)
{
    return obor_current_zip_loose;
}
/* Release the loose-game index once the engine and every reader are stopped. */
static inline void obor_zip_loose_release(void)
{
    free((void *)obor_current_zip_loose);
    obor_current_zip_loose = NULL;
}
/* The glue names members by absolute path below the virtual root. */
#define OBOR_ZIP_LOOSE_RELATIVE 0
#define obor_pak_native_fopen obor_fopen
#endif

static inline int obor_zip_loose_is_separator(char c)
{
    return c == '/' || c == '\\';
}

/* Normalize a member name below the virtual root into `key`. Returns 0 when the
 * name is outside the root, climbs out of it, or does not fit. Root-relative
 * names are accepted only where the caller works in the mod's own directory. */
static inline int obor_zip_loose_key(const obor_zip_loose *loose, const char *path,
                                     char *key, size_t capacity, int relative)
{
    if (!loose || !path || !capacity) return 0;
    int absolute = obor_zip_loose_is_separator(path[0]) ||
                   (((path[0] | 32) >= 'a' && (path[0] | 32) <= 'z') && path[1] == ':');
    if (absolute) {
        if (relative) return 0;
        size_t root = strlen(loose->path);
        for (size_t i = 0; i < root; ++i)
            if (!path[i] || (path[i] != loose->path[i] &&
                             !(obor_zip_loose_is_separator(path[i]) &&
                               obor_zip_loose_is_separator(loose->path[i])))) return 0;
        path += root;
        if (*path && !obor_zip_loose_is_separator(*path)) return 0;
    } else if (!relative) {
        return 0;
    }
    size_t used = 0;
    while (*path) {
        while (obor_zip_loose_is_separator(*path)) ++path;
        const char *end = path;
        while (*end && !obor_zip_loose_is_separator(*end)) ++end;
        size_t length = (size_t)(end - path);
        if (length == 2 && path[0] == '.' && path[1] == '.') return 0;
        if (length && !(length == 1 && path[0] == '.')) {
            if (used + length + (used ? 1 : 0) >= capacity) return 0;
            if (used) key[used++] = '/';
            for (size_t i = 0; i < length; ++i) {
                char c = path[i];
                key[used++] = c >= 'A' && c <= 'Z' ? (char)(c + 32) : c;
            }
        }
        path = end;
    }
    key[used] = 0;
    return 1;
}

static inline size_t obor_zip_loose_lower_bound(const obor_zip_loose *loose, const char *name)
{
    size_t first = 0, end = loose->count;
    while (first < end) {
        size_t middle = first + (end - first) / 2;
        if (strcmp(loose->entries[middle].name, name) < 0) first = middle + 1;
        else end = middle;
    }
    return first;
}

static inline const obor_zip_loose_entry *obor_zip_loose_find(const obor_zip_loose *loose,
                                                              const char *key)
{
    size_t index = obor_zip_loose_lower_bound(loose, key);
    return index < loose->count && !strcmp(loose->entries[index].name, key) ?
           loose->entries + index : NULL;
}

static inline int obor_zip_loose_is_directory(const obor_zip_loose *loose, const char *key)
{
    if (!key[0]) return loose->count != 0;
    char prefix[4100];
    size_t length = strlen(key);
    if (length + 2 > sizeof(prefix)) return 0;
    memcpy(prefix, key, length);
    prefix[length] = '/';
    prefix[length + 1] = 0;
    size_t index = obor_zip_loose_lower_bound(loose, prefix);
    return index < loose->count && !strncmp(loose->entries[index].name, prefix, length + 1);
}

static inline const obor_pak_source *obor_pak_source_for(const char *path)
{
    const obor_pak_source *source = obor_pak_source_current();
    return path && source && source->path[0] && !strcmp(path, source->path) ? source : NULL;
}

/* A PAK member selected for in-place reading, or one stored member of a loose
 * ZIP game: both are one bounded range of the archive. */
static inline int obor_pak_source_resolve(const char *path, obor_pak_source *out)
{
    const obor_pak_source *source = obor_pak_source_for(path);
    if (source) { *out = *source; return 1; }
    const obor_zip_loose *loose = obor_zip_loose_current();
    char key[4096];
    if (!loose || !obor_zip_loose_key(loose, path, key, sizeof(key), OBOR_ZIP_LOOSE_RELATIVE)) return 0;
    const obor_zip_loose_entry *entry = obor_zip_loose_find(loose, key);
    if (!entry) return 0;
    memset(out, 0, sizeof(*out));
    size_t length = strlen(path);
    if (length >= sizeof(out->path)) return 0;
    memcpy(out->path, path, length + 1);
    memcpy(out->archive, loose->archive, sizeof(out->archive));
    out->offset = entry->offset;
    out->size = entry->size;
    out->archive_size = loose->archive_size;
    return 1;
}

static inline int64_t obor_pak_relative_seek(int64_t position, int64_t size,
                                             int64_t offset, int origin)
{
    int64_t base;
    switch (origin) {
        case SEEK_SET: base = 0; break;
        case SEEK_CUR: base = position; break;
        case SEEK_END: base = size; break;
        default: errno = EINVAL; return -1;
    }
    if (base < 0 || offset < -base || offset > INT64_MAX - base) {
        errno = EINVAL;
        return -1;
    }
    return base + offset;
}

typedef struct {
    FILE *file;
    int64_t start, size, position;
} obor_pak_stream;

/* A negative size denotes a regular file. In a bounded stream, seeks beyond
 * its logical EOF change only the cursor. They never access the next member. */
static inline int obor_pak_stream_attach(obor_pak_stream *stream, FILE *file,
                                        const obor_pak_source *source)
{
    stream->file = file;
    stream->start = stream->position = 0;
    stream->size = -1;
    if (!file) return 0;
    if (!source) return 1;
    if (source->offset < 0 || source->offset > source->archive_size ||
        source->size < 0 || source->size > source->archive_size - source->offset ||
        obor_file_seek64(file, 0, SEEK_END) ||
        obor_file_tell64(file) != source->archive_size ||
        obor_file_seek64(file, source->offset, SEEK_SET)) return 0;
    stream->start = source->offset;
    stream->size = source->size;
    return 1;
}

static inline int obor_pak_stream_seek(obor_pak_stream *stream, int64_t off, int whence)
{
    if (stream->size < 0) return obor_file_seek64(stream->file, off, whence);
    int64_t next = obor_pak_relative_seek(stream->position, stream->size, off, whence);
    if (next < 0 || (next <= stream->size &&
                     obor_file_seek64(stream->file, stream->start + next, SEEK_SET))) return -1;
    stream->position = next;
    return 0;
}

static inline int64_t obor_pak_stream_tell(const obor_pak_stream *stream)
{
    return stream->size < 0 ? obor_file_tell64(stream->file) : stream->position;
}

#ifndef OBOR_PAK_STREAM_FREAD
#define OBOR_PAK_STREAM_FREAD fread
#define OBOR_PAK_STREAM_DEFAULT_FREAD
#endif
static inline size_t obor_pak_stream_read(void *dst, size_t width, size_t count,
                                          obor_pak_stream *stream)
{
    if (stream->size < 0) return OBOR_PAK_STREAM_FREAD(dst, width, count, stream->file);
    if (!width || !count || stream->position >= stream->size) return 0;
    uint64_t remaining = (uint64_t)(stream->size - stream->position);
    size_t bytes = remaining / width < count ? (size_t)remaining : width * count;
    size_t got = OBOR_PAK_STREAM_FREAD(dst, 1, bytes, stream->file);
    stream->position += got;
    return got / width;
}

#ifdef OBOR_PAK_STREAM_DEFAULT_FREAD
#undef OBOR_PAK_STREAM_DEFAULT_FREAD
#undef OBOR_PAK_STREAM_FREAD
#endif

static inline int obor_pak_stream_getc(obor_pak_stream *stream)
{
    if (stream->size < 0) return fgetc(stream->file);
    if (stream->position >= stream->size) return EOF;
    int byte = fgetc(stream->file);
    if (byte != EOF) ++stream->position;
    return byte;
}

static inline obor_pak_stream *obor_pak_stream_open(const char *path)
{
    obor_pak_source resolved;
    const obor_pak_source *source = obor_pak_source_resolve(path, &resolved) ? &resolved : NULL;
    obor_pak_stream *stream = (obor_pak_stream *)malloc(sizeof(*stream));
    if (!stream) return NULL;
    FILE *file = obor_pak_native_fopen(source ? source->archive : path, "rb");
    if (obor_pak_stream_attach(stream, file, source)) return stream;
    if (file) fclose(file);
    free(stream);
    return NULL;
}

static inline int obor_pak_stream_close(obor_pak_stream *stream)
{
    int result = fclose(stream->file);
    free(stream);
    return result;
}

#undef obor_pak_native_fopen
#endif
