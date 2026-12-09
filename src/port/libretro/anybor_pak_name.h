/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef OBOR_PAK_NAME_H
#define OBOR_PAK_NAME_H

#include <stddef.h>
#include <string.h>

/* Readonly script label: the historical producer removes four bytes from
 * the full path before scanning separators. A separator at offset zero is
 * retained. This text is independent of the output-file namespace below. */
static inline int obor_pak_label(char *out, size_t capacity, const char *path)
{
    size_t end, start = 0, length, i;
    if (!out || !capacity || !path) return 0;
    end = strlen(path);
    if (end < 4) {
        out[0] = '\0';
        return 0;
    }
    end -= 4;
    for (i = 0; i < end; ++i)
        if (path[i] == '/' || path[i] == '\\') start = i ? i + 1 : 0;
    length = end - start;
    if (length >= capacity) {
        out[0] = '\0';
        return 0;
    }
    memmove(out, path + start, length);
    out[length] = '\0';
    return 1;
}

/* Engine output names, exactly as every original getPakName produced them: the
 * path loses its last four characters, takes the suffix of the file kind, and
 * keeps what follows its last separator. A separator at offset zero (or none)
 * keeps the whole name, an empty stem leaves the bare suffix. The originals
 * overflowed their 256-byte scratch buffer on long paths and wrapped the copy
 * length on paths shorter than four characters; only those inputs, and a
 * destination that is too small, are refused, without changing the name
 * (and therefore possibly opening another save file). */
static inline int obor_pak_name(char *out, size_t capacity,
                                const char *path, int type)
{
    const char *suffix = "";
    size_t stem, start = 0, length, extra, i;
    if (!out || !capacity || !path) return 0;
    stem = strlen(path);
    if (stem < 4) {
        out[0] = '\0';
        return 0;
    }
    stem -= 4;
    for (i = 0; i < stem; ++i)
        if (path[i] == '/' || path[i] == '\\') start = i ? i + 1 : 0;
    length = stem - start;
    switch (type) {
    case 0: suffix = ".sav"; break;
    case 1: suffix = ".hi"; break;
    case 2: suffix = ".scr"; break;
    case 3: suffix = ".inp"; break;
    case 4: suffix = ".cfg"; break;
    case 5: suffix = ".controls"; break;
    default: break;
    }
    extra = strlen(suffix);
    if (length >= capacity || extra >= capacity - length) {
        out[0] = '\0';
        return 0;
    }
    memmove(out, path + start, length);
    memcpy(out + length, suffix, extra + 1);
    return 1;
}

/* Callers also compose an output directory and possibly a script filename.
 * The destination stays intact on failure; no truncated alias is produced. */
static inline int obor_pak_path_append(char *out, size_t capacity,
                                     const char *tail)
{
    size_t used = 0, extra;
    if (!out || !capacity || !tail) return 0;
    while (used < capacity && out[used]) ++used;
    if (used == capacity) return 0;
    extra = strlen(tail);
    if (extra >= capacity - used) return 0;
    memmove(out + used, tail, extra + 1);
    return 1;
}
#endif
