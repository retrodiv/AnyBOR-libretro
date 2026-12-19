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

#if defined(OBOR_ENGINE_BUILD) || defined(OBOR_PAK_SOURCE_ENGINE)
const obor_pak_source *obor_pak_source_current(void);
void obor_pak_source_set(const obor_pak_source *);
#define obor_pak_native_fopen fopen
#else
#ifndef OBOR_RUNTIME
#define OBOR_PAK_SOURCE_RUNTIME
#else
#define OBOR_PAK_SOURCE_RUNTIME OBOR_RUNTIME
#endif
static obor_pak_source obor_current_pak_source OBOR_PAK_SOURCE_RUNTIME;
#undef OBOR_PAK_SOURCE_RUNTIME
static inline const obor_pak_source *obor_pak_source_current(void)
{
    return &obor_current_pak_source;
}
#define obor_pak_native_fopen obor_fopen
#endif

static inline const obor_pak_source *obor_pak_source_for(const char *path)
{
    const obor_pak_source *source = obor_pak_source_current();
    return path && source && source->path[0] && !strcmp(path, source->path) ? source : NULL;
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
    const obor_pak_source *source = obor_pak_source_for(path);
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
