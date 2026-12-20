/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me>
 * Earlier incorporated material retains its original authorship notices. */
/* Hardened single-game ZIP extraction into the frontend save directory. */
#ifndef OBOR_ZIP_H
#define OBOR_ZIP_H

#include "anybor_file_io.h"
#include "miniz.h"
#include "anybor_imohash.h"
#include "anybor_prepare_progress.h"
#include "anybor_storage.h"

#if !defined(_WIN32)
#include <sys/statvfs.h>
#include <unistd.h>
#endif

/* Entries shared by every level of a package that contains nested archives. */
#define OBOR_ZIP_MAX_ENTRIES 8192U
/* Entries in the central directory of one ZIP. Large games are many small
 * files; the byte quotas below bound the work and the disk they can use. */
#define OBOR_ZIP_MAX_ARCHIVE_ENTRIES 131072U
#define OBOR_ZIP_MAX_FILE (2ULL << 30)
#define OBOR_ZIP_MAX_TOTAL (4ULL << 30)
#define OBOR_ZIP_MAX_RATIO 1000ULL

#include "anybor_zip_path.h"
#include <stdarg.h>

/* The reason the last obor_zip_prepare refused an archive, for the frontend's
 * error screen. Empty when the failure has no more specific explanation. */
static char obor_zip_reason_text[200];

__attribute__((unused)) static const char *obor_zip_failure_reason(void)
{
    return obor_zip_reason_text;
}

/* An archive entry name can hold any byte: show only what is printable. */
static void obor_zip_printable(const char *in, char *out, size_t cap)
{
    size_t i = 0;
    for (; in && in[i] && i + 1 < cap; i++) {
        unsigned char c = (unsigned char)in[i];
        out[i] = (c < 32 || c > 126) ? '?' : (char)c;
    }
    if (cap) out[i] = '\0';
}

/* Windows and macOS open files by UTF-8 names and refuse any other bytes, so
 * a member whose name is not UTF-8 could not be extracted there. */
#if defined(_WIN32) || defined(__APPLE__)
#define OBOR_ZIP_UTF8_HOST 1
#endif

static bool obor_zip_valid_utf8(const char *text)
{
    const unsigned char *p = (const unsigned char *)text;
    while (*p) {
        unsigned char c = *p;
        unsigned extra = c < 0x80 ? 0 : c >= 0xc2 && c <= 0xdf ? 1 : c >= 0xe0 && c <= 0xef ? 2 :
                         c >= 0xf0 && c <= 0xf4 ? 3 : 4;
        if (extra == 4) return false;
        for (unsigned i = 1; i <= extra; ++i)
            if ((p[i] & 0xc0) != 0x80) return false;
        if ((c == 0xe0 && p[1] < 0xa0) || (c == 0xed && p[1] > 0x9f) ||
            (c == 0xf0 && p[1] < 0x90) || (c == 0xf4 && p[1] > 0x8f)) return false;
        p += extra + 1;
    }
    return true;
}

/* The name of a member as the host will store it. A ZIP name that is not UTF-8
 * is in the legacy code page the format defines, CP437; where the host needs
 * UTF-8 it is transcoded, and the extraction and in-place routes then agree.
 * Elsewhere every byte is kept. */
static bool obor_zip_host_name(const char *in, char *out, size_t cap)
{
#if defined(OBOR_ZIP_UTF8_HOST)
    static const uint16_t cp437[128] = {
        0x00c7, 0x00fc, 0x00e9, 0x00e2, 0x00e4, 0x00e0, 0x00e5, 0x00e7, 0x00ea, 0x00eb, 0x00e8, 0x00ef, 0x00ee, 0x00ec, 0x00c4, 0x00c5,
        0x00c9, 0x00e6, 0x00c6, 0x00f4, 0x00f6, 0x00f2, 0x00fb, 0x00f9, 0x00ff, 0x00d6, 0x00dc, 0x00a2, 0x00a3, 0x00a5, 0x20a7, 0x0192,
        0x00e1, 0x00ed, 0x00f3, 0x00fa, 0x00f1, 0x00d1, 0x00aa, 0x00ba, 0x00bf, 0x2310, 0x00ac, 0x00bd, 0x00bc, 0x00a1, 0x00ab, 0x00bb,
        0x2591, 0x2592, 0x2593, 0x2502, 0x2524, 0x2561, 0x2562, 0x2556, 0x2555, 0x2563, 0x2551, 0x2557, 0x255d, 0x255c, 0x255b, 0x2510,
        0x2514, 0x2534, 0x252c, 0x251c, 0x2500, 0x253c, 0x255e, 0x255f, 0x255a, 0x2554, 0x2569, 0x2566, 0x2560, 0x2550, 0x256c, 0x2567,
        0x2568, 0x2564, 0x2565, 0x2559, 0x2558, 0x2552, 0x2553, 0x256b, 0x256a, 0x2518, 0x250c, 0x2588, 0x2584, 0x258c, 0x2590, 0x2580,
        0x03b1, 0x00df, 0x0393, 0x03c0, 0x03a3, 0x03c3, 0x00b5, 0x03c4, 0x03a6, 0x0398, 0x03a9, 0x03b4, 0x221e, 0x03c6, 0x03b5, 0x2229,
        0x2261, 0x00b1, 0x2265, 0x2264, 0x2320, 0x2321, 0x00f7, 0x2248, 0x00b0, 0x2219, 0x00b7, 0x221a, 0x207f, 0x00b2, 0x25a0, 0x00a0};
    if (!obor_zip_valid_utf8(in)) {
        size_t k = 0;
        for (const unsigned char *p = (const unsigned char *)in; *p; ++p) {
            unsigned code = *p < 0x80 ? *p : cp437[*p - 0x80];
            size_t bytes = code < 0x80 ? 1 : code < 0x800 ? 2 : 3;
            if (k + bytes >= cap) return false;
            if (bytes == 1) out[k++] = (char)code;
            else if (bytes == 2) {
                out[k++] = (char)(0xc0 | (code >> 6));
                out[k++] = (char)(0x80 | (code & 0x3f));
            } else {
                out[k++] = (char)(0xe0 | (code >> 12));
                out[k++] = (char)(0x80 | ((code >> 6) & 0x3f));
                out[k++] = (char)(0x80 | (code & 0x3f));
            }
        }
        out[k] = 0;
        return true;
    }
#endif
    size_t length = strlen(in);
    if (length >= cap) return false;
    memcpy(out, in, length + 1);
    return true;
}

static int obor_zip_fail(const char *format, ...) __attribute__((format(printf, 1, 2)));
static int obor_zip_fail(const char *format, ...)
{
    va_list args;
    va_start(args, format);
    vsnprintf(obor_zip_reason_text, sizeof(obor_zip_reason_text), format, args);
    va_end(args);
    log_cb(RETRO_LOG_ERROR, "[OpenBOR] zip: %s\n", obor_zip_reason_text);
    return 0;
}

static size_t obor_zip_write(void *context, mz_uint64 offset, const void *data, size_t size)
{
    (void)offset;
    FILE *file = (FILE *)context;
    size_t written = fwrite(data, 1, size, file);
    obor_prepare_advance(written);
    return obor_prepare_checkpoint() ? written : 0;
}

static void obor_zip_lower(const char *in, char *out, size_t cap)
{
    size_t i = 0;
    for (; in[i] && i + 1 < cap; i++) {
        unsigned char c = (unsigned char)in[i];
        out[i] = (char)((c >= 'A' && c <= 'Z') ? c + 32 : c);
    }
    out[i] = '\0';
}

static void obor_zip_mkparents(const char *path)
{
    char dir[2200];
    snprintf(dir, sizeof(dir), "%s", path);
    char *s = strrchr(dir, '/');
    if (s) { *s = '\0'; mkdir_p(dir); }
}

static int obor_zip_space_ok(const char *path, uint64_t need)
{
#if defined(_WIN32)
    ULARGE_INTEGER avail;
    wchar_t name[OBOR_WIN_PATH_CAP];
    return obor_win_wide(path, name, OBOR_WIN_PATH_CAP) &&
           GetDiskFreeSpaceExW(name, &avail, NULL, NULL) &&
           avail.QuadPart >= need;
#else
    struct statvfs st;
    return statvfs(path, &st) == 0 &&
           (uint64_t)st.f_bavail * (uint64_t)st.f_frsize >= need;
#endif
}

static int obor_zip_marker_ok(const char *marker, const char *hash)
{
    char line[96], expected[96];
    FILE *f = obor_fopen(marker, "rb");
    if (!f) return 0;
    int ok = fgets(line, sizeof(line), f) != NULL;
    fclose(f);
    snprintf(expected, sizeof(expected), "oborzip-imohash-v2 %s\n", hash);
    return ok && strcmp(line, expected) == 0;
}

/* Name of the cache slot for an attempt. It is a pure function of the archive
 * name and identity: a loose game read in place takes the slot's path as its
 * virtual root without creating anything. */
static int obor_zip_cache_name(const char *parent, const char *zip_path,
                               const unsigned char digest[16], uint64_t size,
                               unsigned attempt, char *cache, size_t cap)
{
    const char *name = zip_path;
    for (const char *p = zip_path; *p; ++p)
        if (*p == '/' || *p == '\\') name = p + 1;
    size_t length = strlen(name);
    if (length >= 4 && !strcasecmp(name + length - 4, ".zip")) length -= 4;
    char stem[81];
    size_t count = 0;
    for (size_t i = 0; i < length && count + 1 < sizeof(stem); ++i) {
        unsigned char c = (unsigned char)name[i];
        stem[count++] = ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                         (c >= '0' && c <= '9') || c == '-' || c == '_') ? (char)c : '_';
    }
    stem[count] = 0;
    if (!count) strcpy(stem, "content");
    unsigned char identity[28], locator[16];
    memcpy(identity, digest, 16);
    for (unsigned i = 0; i < 8; ++i) identity[16 + i] = (unsigned char)(size >> (8 * i));
    for (unsigned i = 0; i < 4; ++i) identity[24 + i] = (unsigned char)(attempt >> (8 * i));
    if (!obor_imohash(identity, sizeof(identity), locator)) return 0;
    char hex[9];
    /* imohash's beginning encodes size; use the tail of the rehashed identity. */
    for (unsigned i = 0; i < 4; ++i) snprintf(hex + 2 * i, 3, "%02x", locator[12 + i]);
    int written = snprintf(cache, cap, "%s/%s-%s", parent, stem, hex);
    return written >= 0 && (size_t)written < cap;
}

/* The eight-digit name locates a slot; only the full marker owns it. */
static int obor_zip_cache_directory(const char *parent, const char *zip_path,
                                   const unsigned char digest[16], uint64_t size,
                                   const char *hash, char *cache, size_t cap)
{
    for (unsigned attempt = 0; attempt < 64; ++attempt) {
        if (!obor_zip_cache_name(parent, zip_path, digest, size, attempt, cache, cap)) return 0;
#if defined(_WIN32)
        DWORD attrs = obor_win_attributes(cache);
        if (attrs == INVALID_FILE_ATTRIBUTES) {
            DWORD error = GetLastError();
            if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND) return 1;
            return 0;
        }
#else
        struct stat st;
        if (lstat(cache, &st)) return errno == ENOENT;
#endif
        if (!obor_storage_directory(cache)) continue;
        char marker[1500];
        if (!obor_storage_join(marker, sizeof(marker), cache, ".complete")) return 0;
        if (obor_zip_marker_ok(marker, hash)) return 1;
    }
    log_cb(RETRO_LOG_ERROR, "[OpenBOR] zip: no available short-name cache slot\n");
    return 0;
}

#include <stdlib.h>
#include "anybor_engine_identity.h"
#include "anybor_game_content.h"
#include "anybor_packed_prepare.h"

struct obor_zip_reader_scope {
    mz_zip_archive archive;
    FILE *file;
    bool opened;
    explicit obor_zip_reader_scope(const char *path)
        : archive(), file(obor_fopen(path, "rb")),
          opened(file && mz_zip_reader_init_cfile(&archive, file, 0, 0)) {}
    ~obor_zip_reader_scope()
    {
        if (opened) mz_zip_reader_end(&archive);
        if (file) fclose(file);
    }
};
struct obor_zip_partial_scope {
    char path[1600];
    obor_zip_partial_scope() : path() {}
    ~obor_zip_partial_scope() { if (path[0]) obor_storage_remove(path); }
};
struct obor_zip_content_entry {
    char name[512], lower[512];
    unsigned index;
    bool directory, container;
    uint64_t size;
    uint32_t crc;
    unsigned depth;
};
struct obor_zip_content_entries {
    obor_zip_content_entry *data;
    unsigned overhead;
    uint64_t metadata;
    explicit obor_zip_content_entries(unsigned count) :
        data((obor_zip_content_entry *)calloc(count, sizeof(obor_zip_content_entry))), overhead(0), metadata(0) {}
    ~obor_zip_content_entries() { free(data); }
};
static int obor_zip_compare_entries(const void *left, const void *right)
{
    return strcmp(((const obor_zip_content_entry *)left)->lower,
                  ((const obor_zip_content_entry *)right)->lower);
}
static const obor_zip_content_entry *obor_zip_find_entry(
    const obor_zip_content_entry *entries, unsigned count, const char *name)
{
    unsigned first = 0, end = count;
    while (first < end) {
        unsigned middle = first + (end - first) / 2;
        int order = strcmp(name, entries[middle].lower);
        if (!order) return entries + middle;
        if (order < 0) end = middle; else first = middle + 1;
    }
    return NULL;
}

/* Directories that differ only in case are one directory on the original
 * case-insensitive file system. Give each the first spelling, so a
 * case-sensitive host does not split them. Entries are sorted by lower. */
static void obor_zip_unify_case(obor_zip_content_entry *entries, unsigned count)
{
    for (unsigned i = 0; i < count; ++i) {
        obor_zip_content_entry *entry = entries + i;
        const size_t length = strlen(entry->lower);
        for (size_t end = 0; end <= length; ++end) {
            if (entry->lower[end] != '/' && !(end == length && entry->directory)) continue;
            char prefix[512];
            memcpy(prefix, entry->lower, end);
            prefix[end] = 0;
            const obor_zip_content_entry *first = obor_zip_find_entry(entries, count, prefix);
            if (!first && i && !strncmp(entries[i - 1].lower, entry->lower, end + 1))
                first = entries + i - 1;
            while (first && first > entries && !strcmp(first[-1].lower, first->lower)) --first;
            if (first && first != entry) memcpy(entry->name, first->name, end);
        }
    }
}

/* Use miniz's 64-bit archive reader on every supported target. */
static int obor_zip_hash_read(void *context, uint64_t offset, void *data, size_t size)
{
    size_t got = mz_zip_read_archive_data((mz_zip_archive *)context, offset, data, size);
    obor_prepare_advance(got);
    return got == size && obor_prepare_checkpoint();
}

#include "anybor_nested_archive.h"
#include "anybor_loose_prepare.h"

struct obor_zip_entry_check {
    unsigned char prefix[8];
    size_t count;
    obor_sha256_ctx *hash;
};

static size_t obor_zip_check_entry(void *opaque, mz_uint64 offset,
                                   const void *data, size_t size)
{
    auto &check = *(obor_zip_entry_check *)opaque;
    if (offset < sizeof(check.prefix)) {
        size_t count = sizeof(check.prefix) - (size_t)offset;
        if (count > size) count = size;
        memcpy(check.prefix + offset, data, count);
        check.count = (size_t)offset + count;
    }
    if (check.hash) obor_sha256_update(check.hash, (const unsigned char *)data, size);
    obor_prepare_advance(size);
    return obor_prepare_checkpoint() ? size : 0;
}

/* Where a member's own bytes lie in the archive, when it is stored as is: no
 * method, encryption or size disagreement, and a range inside the file data. */
static bool obor_zip_stored_range(mz_zip_archive *archive, const obor_zip_content_entry &entry,
                                  uint64_t *start, uint64_t *size)
{
    mz_zip_archive_file_stat stat;
    unsigned char header[30];
    if (!mz_zip_reader_file_stat(archive, entry.index, &stat) || stat.m_method ||
        !stat.m_is_supported || stat.m_comp_size != stat.m_uncomp_size ||
        !mz_zip_validate_file(archive, entry.index, MZ_ZIP_FLAG_VALIDATE_HEADERS_ONLY) ||
        mz_zip_read_archive_data(archive, stat.m_local_header_ofs, header, sizeof(header)) != sizeof(header) ||
        header[8] || header[9] || (header[6] & 1)) return false;
    uint64_t first = stat.m_local_header_ofs + sizeof(header) +
                     (header[26] | (header[27] << 8)) + (header[28] | (header[29] << 8));
    if (first > archive->m_central_directory_file_ofs ||
        stat.m_uncomp_size > archive->m_central_directory_file_ofs - first ||
        first > INT64_MAX || stat.m_uncomp_size > (uint64_t)INT64_MAX - first) return false;
    *start = first;
    *size = stat.m_uncomp_size;
    return true;
}

#if defined(OBOR_WITH_RAR5)
struct obor_zip_member_reader {
    mz_zip_archive *archive;
    uint64_t start, size;
};
static bool obor_zip_member_read(void *context, uint64_t offset, void *data, size_t bytes)
{
    auto &member = *(obor_zip_member_reader *)context;
    return offset <= member.size && bytes <= member.size - offset &&
           mz_zip_read_archive_data(member.archive, member.start + offset, data, bytes) == bytes;
}
#endif

/* Verify a member's CRC without writing it. A program among the members is
 * hashed along the way, as the extracted file would be, so the build is
 * identified identically on both routes. Returns false for a damaged member. */
static bool obor_zip_check_member(mz_zip_archive *archive, const obor_zip_content_entry &entry,
                                  obor_engine_identity *identity, const char *evidence_root,
                                  obor_zip_entry_check &check)
{
    const char *name = strrchr(entry.lower, '/');
    name = name ? name + 1 : entry.lower;
    obor_sha256_ctx hash;
    bool hashing = identity && obor_engine_binary_name(name) &&
                   identity->status != OBOR_ENGINE_SCAN_INCOMPLETE &&
                   obor_engine_reserve(identity, entry.size);
    if (hashing) {
        obor_sha256_init(&hash);
        check.hash = &hash;
    }
    bool ok = mz_zip_reader_extract_to_callback(archive, entry.index, obor_zip_check_entry, &check, 0);
    check.hash = NULL;
    if (!hashing) return ok;
    if (!ok) {
        if (identity->status != OBOR_ENGINE_AMBIGUOUS) identity->status = OBOR_ENGINE_SCAN_INCOMPLETE;
        return false;
    }
    unsigned char digest[32];
    obor_sha256_final(&hash, digest);
    char hex[65], evidence[4096];
    static const char digits[] = "0123456789abcdef";
    for (unsigned i = 0; i < 32; ++i) {
        hex[2 * i] = digits[digest[i] >> 4];
        hex[2 * i + 1] = digits[digest[i] & 15];
    }
    hex[64] = 0;
    if (snprintf(evidence, sizeof(evidence), "%s/%s", evidence_root, entry.name) >= (int)sizeof(evidence)) {
        if (identity->status != OBOR_ENGINE_AMBIGUOUS) identity->status = OBOR_ENGINE_SCAN_INCOMPLETE;
        return true;
    }
    obor_engine_observe(identity, hex, entry.size, evidence);
    return true;
}

/* Whether a member is itself an archive: the extraction route unpacks those
 * (a ZIP, a RAR5 stream, or a PE with a RAR5 stream after its sections), so
 * the in-place route leaves them to it. A plain program is not. `start` is the
 * member's own offset when it is stored as is, otherwise UINT64_MAX. */
static bool obor_zip_member_is_container(mz_zip_archive *archive, const obor_zip_content_entry &entry,
                                         const obor_zip_entry_check &check, uint64_t start)
{
    if (check.count >= 4 && (!memcmp(check.prefix, "PK\3\4", 4) || !memcmp(check.prefix, "PK\5\6", 4)))
        return true;
    const bool pe = check.count >= 2 && !memcmp(check.prefix, "MZ", 2);
    const bool rar = check.count == 8 && !memcmp(check.prefix, "Rar!\x1a\x07\x01\0", 8);
    if (!pe && !rar) return false;
#if defined(OBOR_WITH_RAR5)
    if (start == UINT64_MAX) return true; /* cannot be inspected without extracting */
    obor_zip_member_reader member = {archive, start, entry.size};
    uint64_t offset = 0, length = 0;
    return obor_archive_rar_locate(obor_zip_member_read, &member, (int64_t)entry.size, &offset, &length);
#else
    (void)archive; (void)entry; (void)start;
    return true;
#endif
}

/* A PAK or SPK with no bytes carries no game. The original engine falls back
 * to the loose data folder beside it, so such a file is not a candidate. */
static bool obor_zip_empty_pak(const obor_zip_content_entry &entry, const char *extension)
{
    return !entry.directory && !entry.size && extension &&
           (!strcmp(extension, ".pak") || !strcmp(extension, ".spk"));
}

/* Return to the ordinary preparation path whenever resolving the game
 * depends on extraction, a transform, or archive composition. */
static bool obor_zip_stored_pak(mz_zip_archive *archive, const char *path,
                               const obor_zip_content_entries &entries, unsigned count,
                               const char *system_dir, obor_content_choice &choice,
                               obor_engine_identity *engine_identity,
                               char *out, size_t out_cap, obor_prepare_range progress)
{
    const obor_zip_content_entry *pak = NULL, *descriptor_entry = NULL;
    if (choice.transform[0] || choice.function.program_size) return false;
    for (unsigned i = 0; i < count; ++i) {
        const auto &entry = entries.data[i];
        if (entry.directory) continue;
        size_t bytes = strlen(entry.lower);
        const char *name = strrchr(entry.lower, '/');
        name = name ? name + 1 : entry.lower;
        const char *extension = strrchr(name, '.');
        if (obor_zip_empty_pak(entry, extension)) continue;
        if (extension && (!strcmp(extension, ".pak") || !strcmp(extension, ".spk"))) {
            if (pak || strcmp(extension, ".pak")) return false;
            pak = &entry;
        } else if (extension && !strcmp(extension, ".anybor")) {
            if (descriptor_entry || entry.size > OBOR_DESCRIPTOR_MAX_BYTES) return false;
            descriptor_entry = &entry;
        } else if (bytes >= 15 && !strcmp(entry.lower + bytes - 15, "data/models.txt") &&
                   (bytes == 15 || entry.lower[bytes - 16] == '/')) {
            return false;
        }
    }
    if (!pak) return false;
    mz_zip_archive_file_stat stat;
    if (!mz_zip_reader_file_stat(archive, pak->index, &stat) || stat.m_method ||
        !stat.m_is_supported || stat.m_comp_size != stat.m_uncomp_size ||
        archive->m_archive_size > INT64_MAX || stat.m_uncomp_size < 12 ||
        !mz_zip_validate_file(archive, pak->index, MZ_ZIP_FLAG_VALIDATE_HEADERS_ONLY)) return false;
    unsigned char header[30];
    if (mz_zip_read_archive_data(archive, stat.m_local_header_ofs, header, sizeof(header)) != sizeof(header) ||
        header[8] || header[9] || (header[6] & 1)) return false;
    uint64_t start = stat.m_local_header_ofs + sizeof(header) +
                     (header[26] | (header[27] << 8)) + (header[28] | (header[29] << 8));
    if (start > archive->m_central_directory_file_ofs ||
        stat.m_uncomp_size > archive->m_central_directory_file_ofs - start) return false;

    obor_descriptor descriptor = {};
    if (descriptor_entry) {
        size_t bytes = 0;
        char *data = (char *)mz_zip_reader_extract_to_heap(archive, descriptor_entry->index, &bytes, 0);
        bool parsed = data && bytes == descriptor_entry->size &&
                      obor_descriptor_parse(data, bytes, descriptor, false);
        mz_free(data);
        if (!parsed || descriptor.transform[0] || descriptor.function.program_size) return false;
        const char *base = strrchr(descriptor_entry->name, '/');
        size_t prefix = base ? (size_t)(base - descriptor_entry->name + 1) : 0;
        char target[1024];
        int written = snprintf(target, sizeof(target), "%.*s%s", (int)prefix,
                               descriptor_entry->name, descriptor.payload);
        if (written < 0 || (size_t)written >= sizeof(target) || strcasecmp(target, pak->name))
            return false;
    }

    obor_input_transform transform;
    if (!obor_transform_load(system_dir, transform) || transform.program) return false;

    obor_pak_source source = {};
    int written = snprintf(source.path, sizeof(source.path), "%s/%s", path, pak->name);
    if (written < 0 || (size_t)written >= sizeof(source.path) || (size_t)written >= out_cap ||
        strlen(path) >= sizeof(source.archive) || strlen(source.path) >= sizeof(choice.source))
        return false;
    snprintf(source.archive, sizeof(source.archive), "%s", path);
    source.offset = (int64_t)start;
    source.size = (int64_t)stat.m_uncomp_size;
    source.archive_size = (int64_t)archive->m_archive_size;
    /* Check for multipart or repaired PACK before admitting the direct path. */
    unsigned char pack[8];
    if (mz_zip_read_archive_data(archive, start, pack, sizeof(pack)) != sizeof(pack) ||
        memcmp(pack, "PACK\0\0\0\0", sizeof(pack))) return false;
    obor_current_pak_source = source;
    bool valid = obor_game_recognizable(source.path, true);
    obor_current_pak_source = {};
    if (!valid) return false;

    /* Keep the same CRC check as extraction, but never write the payload.
     * Probe other entries too so nested ZIP/RAR games take the existing path. */
    uint64_t total = 0;
    for (unsigned i = 0; i < count; ++i)
        if (!entries.data[i].directory) total += entries.data[i].size;
    obor_prepare_stage(progress, OBOR_PREPARE_SCAN_END, OBOR_PREPARE_BULK_END, total);
    obor_engine_identity identity = {};
    for (unsigned i = 0; i < count; ++i) {
        const auto &entry = entries.data[i];
        if (entry.directory || &entry == pak) continue;
        obor_zip_entry_check check = {};
        if (!obor_zip_check_member(archive, entry, engine_identity ? &identity : NULL, path, check))
            return false;
        uint64_t first = UINT64_MAX, size = 0;
        if (!obor_zip_stored_range(archive, entry, &first, &size)) first = UINT64_MAX;
        if (obor_zip_member_is_container(archive, entry, check, first)) return false;
    }
    obor_zip_entry_check check = {};
    if (!mz_zip_reader_extract_to_callback(archive, pak->index, obor_zip_check_entry, &check, 0) ||
        !obor_prepare_checkpoint()) return false;
    obor_content_choice resolved = choice;
    if (!obor_descriptor_settings(resolved, descriptor)) return false;
    snprintf(resolved.archive, sizeof(resolved.archive), "%s", path);
    snprintf(resolved.source, sizeof(resolved.source), "%s", source.path);
    if (descriptor_entry) {
        OBOR_LOG_IGNORED_DESCRIPTOR(descriptor, descriptor_entry->name);
        snprintf(resolved.zip_descriptor, sizeof(resolved.zip_descriptor), "%s", descriptor_entry->name);
        if (g_content_override_directives)
            snprintf(resolved.zip_engine, sizeof(resolved.zip_engine), "%s", descriptor.engine);
    }
    choice = resolved;
    if (engine_identity) *engine_identity = identity;
    obor_current_pak_source = source;
    memcpy(out, source.path, (size_t)written + 1);
    log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: reading stored PAK in place\n");
    return true;
}

/* Present a loose game whose every member is stored in the ZIP as a read-only
 * tree, so nothing is extracted. Anything that needs the cache (compressed
 * members, a packed payload, descriptors, nested archives or a transform)
 * returns false before changing any state. Engine programs among the members
 * identify the build just as they do after extraction. */
static bool obor_zip_loose_direct(mz_zip_archive *archive, const char *path,
                                  const obor_zip_content_entries &entries, unsigned count,
                                  const unsigned char digest[16], const char *save_dir,
                                  const char *system_dir, obor_content_choice &choice,
                                  obor_engine_identity *engine_identity,
                                  char *out, size_t out_cap, obor_prepare_range progress)
{
    if (choice.transform[0] || choice.function.program_size || archive->m_archive_size > INT64_MAX)
        return false;
    bool models = false;
    unsigned files = 0;
    uint64_t total = 0;
    for (unsigned i = 0; i < count; ++i) {
        const auto &entry = entries.data[i];
        if (entry.directory) continue;
        size_t bytes = strlen(entry.lower);
        const char *name = strrchr(entry.lower, '/');
        name = name ? name + 1 : entry.lower;
        const char *extension = strrchr(name, '.');
        if (!obor_zip_empty_pak(entry, extension) && extension &&
            (!strcmp(extension, ".pak") || !strcmp(extension, ".spk") ||
             !strcmp(extension, ".anybor")))
            return false;
        if (bytes >= 15 && !strcmp(entry.lower + bytes - 15, "data/models.txt") &&
            (bytes == 15 || entry.lower[bytes - 16] == '/')) {
            if (bytes != 15 || models) return false;
            models = true;
        }
        ++files;
        total += entry.size;
    }
    if (!models || !files) return false;

    obor_input_transform transform;
    if (!obor_transform_load(system_dir, transform) || transform.program) return false;

    const size_t block_size = sizeof(obor_zip_loose) + (size_t)files * sizeof(obor_zip_loose_entry);
    size_t names = 0;
    for (unsigned i = 0; i < count; ++i)
        if (!entries.data[i].directory) names += strlen(entries.data[i].lower) + 1;
    obor_zip_loose *loose = (obor_zip_loose *)calloc(1, block_size + names);
    if (!loose) return false;
    obor_zip_loose_entry *table = (obor_zip_loose_entry *)(loose + 1);
    char *pool = (char *)table + (size_t)files * sizeof(*table);
    unsigned used = 0;
    bool ok = true;
    for (unsigned i = 0; i < count && ok; ++i) {
        const auto &entry = entries.data[i];
        if (entry.directory) continue;
        if (!obor_prepare_checkpoint()) { ok = false; break; }
        /* The member's own bytes, exactly as stored. */
        uint64_t start = 0, size = 0;
        ok = obor_zip_stored_range(archive, entry, &start, &size);
        if (!ok) break;
        size_t length = strlen(entry.lower) + 1;
        memcpy(pool, entry.lower, length);
        table[used].name = pool;
        table[used].offset = (int64_t)start;
        table[used].size = (int64_t)size;
        pool += length;
        ++used;
    }
    char root[1200], parent[1300], models_path[sizeof(loose->path) + 32];
    size_t models_length = 0;
    if (ok && (used != files || !obor_storage_root(save_dir, root, sizeof(root)) ||
               !obor_storage_join(parent, sizeof(parent), root, "zipcache") ||
               !obor_zip_cache_name(parent, path, digest, archive->m_archive_size, 0,
                                    loose->path, sizeof(loose->path)) ||
               strlen(path) >= sizeof(loose->archive)))
        ok = false;
    if (ok) {
        int written = snprintf(models_path, sizeof(models_path), "%s/data/models.txt", loose->path);
        models_length = written > 0 ? (size_t)written : 0;
        ok = models_length && models_length < out_cap;
    }
    if (!ok) { free(loose); return false; }
    snprintf(loose->archive, sizeof(loose->archive), "%s", path);
    loose->archive_size = (int64_t)archive->m_archive_size;
    loose->count = used;
    loose->entries = table;

    /* Recognition reads through the same index the engine will use. */
    const obor_zip_loose *previous = obor_current_zip_loose;
    obor_current_zip_loose = loose;
    ok = obor_game_recognizable(loose->path, false);
    obor_current_zip_loose = previous;
    if (!ok) { free(loose); return false; }

    /* Keep extraction's integrity check, without writing the payload. Look at
     * every member too, so nested archives and programs take the usual path. */
    obor_prepare_stage(progress, OBOR_PREPARE_SCAN_END, OBOR_PREPARE_BULK_END, total);
    obor_engine_identity identity = {};
    unsigned member = 0; /* index into the table, which lists files only */
    for (unsigned i = 0; i < count && ok; ++i) {
        const auto &entry = entries.data[i];
        if (entry.directory) continue;
        obor_zip_entry_check check = {};
        ok = obor_zip_check_member(archive, entry, engine_identity ? &identity : NULL, loose->path, check) &&
             !obor_zip_member_is_container(archive, entry, check, (uint64_t)table[member].offset);
        ++member;
    }
    if (!ok || !obor_prepare_checkpoint()) { free(loose); return false; }

    obor_content_choice resolved = choice;
    obor_descriptor descriptor = {};
    if (!obor_descriptor_settings(resolved, descriptor)) { free(loose); return false; }
    snprintf(resolved.archive, sizeof(resolved.archive), "%s", path);
    choice = resolved;
    obor_zip_loose_release();
    obor_current_zip_loose = loose;
    if (engine_identity) *engine_identity = identity;
    memcpy(out, models_path, models_length + 1);
    log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: reading %u stored loose files in place\n", used);
    return true;
}

static int obor_zip_prepare(const char *zip_path, const char *save_dir,
                            char *out, size_t out_cap, const char *system_dir = NULL,
                            obor_engine_identity *engine_identity = NULL,
                            obor_content_choice *content_choice = NULL,
                            bool direct_stored = false)
{
    obor_zip_reason_text[0] = '\0';
    obor_prepare_range progress = obor_prepare_phase;
    obor_prepare_stage(progress, 0, OBOR_PREPARE_SCAN_END, 0);
    obor_zip_reader_scope reader(zip_path);
    mz_zip_archive *za = &reader.archive;
    if (!reader.opened)
        return obor_zip_fail("The ZIP could not be opened or its directory is damaged.");
    char hash[33];
    unsigned char digest[16];
    obor_prepare_stage(progress, 0, OBOR_PREPARE_SCAN_END, za->m_archive_size < 131072 ?
                       za->m_archive_size : 3 * 16384);
    if (!obor_imohash_read(obor_zip_hash_read, za, za->m_archive_size, digest))
        return obor_zip_fail("The ZIP could not be read.");
    for (unsigned i = 0; i < sizeof(digest); ++i)
        snprintf(hash + i * 2, 3, "%02x", digest[i]);
    unsigned n = (unsigned)mz_zip_reader_get_num_files(za);
    if (!n) return obor_zip_fail("The ZIP is empty.");
    if (n > OBOR_ZIP_MAX_ARCHIVE_ENTRIES)
        return obor_zip_fail("The ZIP has %u entries; the limit is %u.", n,
                             OBOR_ZIP_MAX_ARCHIVE_ENTRIES);

    /* Nested archives add their members after these, within the shared
     * OBOR_ZIP_MAX_ENTRIES quota; a larger ZIP leaves them no room. */
    obor_zip_content_entries entries(n > OBOR_ZIP_MAX_ENTRIES ? n : OBOR_ZIP_MAX_ENTRIES);
    if (!entries.data) return obor_zip_fail("Not enough memory to list the ZIP.");
    unsigned count = 0;
    uint64_t total_sz = 0;
    for (unsigned i = 0; i < n; ++i) {
        if (!obor_prepare_checkpoint()) return 0;
        mz_zip_archive_file_stat st;
        char name[512], low[512], shown[96], host[1536];
        if (!mz_zip_reader_file_stat(za, i, &st))
            return obor_zip_fail("The ZIP entry %u is damaged.", i);
        obor_zip_printable(st.m_filename, shown, sizeof(shown));
        if (!obor_zip_host_name(st.m_filename, host, sizeof(host)) ||
            !obor_zip_safe_name(host, name, sizeof(name)))
            return obor_zip_fail("The ZIP entry '%s' has an unsafe or unsupported path.", shown);
        if (((st.m_external_attr >> 16) & 0170000) == 0120000)
            return obor_zip_fail("The ZIP entry '%s' is a link.", shown);
        if (st.m_uncomp_size > OBOR_ZIP_MAX_FILE)
            return obor_zip_fail("The ZIP entry '%s' is larger than 2 GiB.", shown);
        if (total_sz > OBOR_ZIP_MAX_TOTAL - st.m_uncomp_size)
            return obor_zip_fail("The ZIP expands to more than 4 GiB.");
        if (st.m_uncomp_size > (1U << 20) && (!st.m_comp_size ||
             st.m_uncomp_size / st.m_comp_size > OBOR_ZIP_MAX_RATIO))
            return obor_zip_fail("The ZIP entry '%s' is compressed beyond the 1000:1 limit.", shown);
        total_sz += st.m_uncomp_size;
        obor_zip_lower(name, low, sizeof(low));
        if (!strcmp(low,".complete"))
            return obor_zip_fail("The ZIP contains a reserved '.complete' entry.");
        if (strstr(low, "__macosx/")) continue;
        size_t length = strlen(low);
        if (length && low[length - 1] == '/') low[length - 1] = 0;
        obor_zip_content_entry *entry = entries.data + count++;
        snprintf(entry->name, sizeof(entry->name), "%s", name);
        snprintf(entry->lower, sizeof(entry->lower), "%s", low);
        entry->index = i;
        entry->directory = st.m_is_directory;
        entry->size = st.m_uncomp_size;
        entry->crc = st.m_crc32;
    }
    entries.overhead = n-count;
    qsort(entries.data, count, sizeof(*entries.data), obor_zip_compare_entries);
    for (unsigned i = 0; i < count; ++i) {
        if (!obor_prepare_checkpoint()) return 0;
        const obor_zip_content_entry *entry = entries.data + i;
        if (i && !strcmp(entry->lower, entries.data[i - 1].lower) &&
            (!entry->directory || !entries.data[i - 1].directory)) {
            char shown[96];
            obor_zip_printable(entry->name, shown, sizeof(shown));
            return obor_zip_fail("The ZIP has two entries named '%s' apart from case.", shown);
        }
        /* A file cannot also be the parent of another archive member. */
        char ancestor[512];
        snprintf(ancestor, sizeof(ancestor), "%s", entry->lower);
        char *slash;
        while ((slash = strrchr(ancestor, '/'))) {
            *slash = 0;
            const obor_zip_content_entry *parent = obor_zip_find_entry(entries.data, count, ancestor);
            if (parent && !parent->directory) {
                char shown[96];
                obor_zip_printable(parent->name, shown, sizeof(shown));
                return obor_zip_fail("The ZIP entry '%s' is both a file and a folder.", shown);
            }
        }
    }
    obor_zip_unify_case(entries.data, count);
    if (direct_stored && content_choice &&
        (obor_zip_stored_pak(za, zip_path, entries, count, system_dir, *content_choice,
                             engine_identity, out, out_cap, progress) ||
         obor_zip_loose_direct(za, zip_path, entries, count, digest, save_dir, system_dir,
                               *content_choice, engine_identity, out, out_cap, progress)))
        return 1;
    if (!obor_prepare_checkpoint()) return 0;
    char parent[1200], cache[1400], marker[1500];
    if (!obor_storage_parent(save_dir, "zipcache", parent, sizeof(parent)))
        return obor_zip_fail("Could not prepare the ZIP cache directory.");
    if (!obor_zip_cache_directory(parent, zip_path, digest, za->m_archive_size,
                                  hash, cache, sizeof(cache)))
        return obor_zip_fail("Could not find a free ZIP cache directory.");
    snprintf(marker, sizeof(marker), "%s/.complete", cache);
    if (!obor_storage_track(cache))
        return obor_zip_fail("Could not prepare the ZIP cache directory.");
    /* Extraction (or the byte comparison that vouches for an existing cache)
     * is the bulk of the work. An external transform will rewrite the payload
     * afterwards, so it takes the second half of the range instead. */
    const bool transformed_later = content_choice &&
        (content_choice->transform[0] || content_choice->function.program_size);
    const unsigned bulk_end = transformed_later ?
        (OBOR_PREPARE_SCAN_END + OBOR_PREPARE_BULK_END) / 2 : OBOR_PREPARE_BULK_END;
    if (!obor_storage_directory(cache) || !obor_zip_marker_ok(marker, hash)) {
        if (!obor_zip_space_ok(parent, total_sz + (64ULL << 20)))
            return obor_zip_fail("Not enough free disk space to extract the ZIP.");
#if defined(_WIN32)
        unsigned long pid = (unsigned long)GetCurrentProcessId();
#else
        unsigned long pid = (unsigned long)getpid();
#endif
        obor_zip_partial_scope partial;
        snprintf(partial.path, sizeof(partial.path), "%s.partial-%lu", cache, pid);
        if (!obor_storage_track(partial.path) ||
            !obor_storage_remove(partial.path)) return 0;
        mkdir_p(partial.path);
        if (!obor_storage_directory(partial.path)) return 0;
        obor_prepare_stage(progress, OBOR_PREPARE_SCAN_END, bulk_end, total_sz);
        unsigned extracted = 0;
        for (unsigned i = 0; i < count; ++i) {
            if (!obor_prepare_checkpoint()) return 0;
            const obor_zip_content_entry *entry = entries.data + i;
            char dst[2200];
            if (entry->directory) {
                if (!obor_archive_disk_path(partial.path,entry->name,dst,sizeof(dst),true,true)) return 0;
                continue;
            }
            snprintf(dst, sizeof(dst), "%s/%s", partial.path, entry->name);
            obor_zip_mkparents(dst);
            FILE *file = obor_fopen(dst, "wb");
            bool ok = file && mz_zip_reader_extract_to_callback(za, entry->index, obor_zip_write, file, 0);
            if (file && fclose(file)) ok = false;
            if (!ok) {
                char shown[96];
                obor_zip_printable(entry->name, shown, sizeof(shown));
                return obor_zip_fail("Could not extract '%s' from the ZIP.", shown);
            }
            ++extracted;
        }
        if (!obor_archive_expand(partial.path, entries, count, total_sz, true))
            return obor_zip_fail("A nested archive in the ZIP exceeds its limits or is unsupported.");
        char temp_marker[1700];
        snprintf(temp_marker, sizeof(temp_marker), "%s/.complete", partial.path);
        FILE *file = obor_fopen(temp_marker, "wb");
        if (!file) return 0;
        bool written = fprintf(file, "oborzip-imohash-v2 %s\n", hash) > 0;
        if (fclose(file) || !written) return 0;
        if (obor_rename(partial.path, cache)) {
            if (!obor_storage_directory(cache) || !obor_zip_marker_ok(marker, hash)) return 0;
        } else partial.path[0] = 0;
        log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: extracted %u files\n", extracted);
    } else {
        obor_prepare_stage(progress, OBOR_PREPARE_SCAN_END, bulk_end, total_sz);
        for (unsigned i=0;i<count;++i)
            if (!obor_archive_check_zip(cache,entries.data[i],za,entries.data[i].index))
                return obor_zip_fail("The cached copy of the ZIP does not match it.");
        if (!obor_archive_expand(cache,entries,count,total_sz,false))
            return obor_zip_fail("A nested archive in the ZIP exceeds its limits or is unsupported.");
        log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: using imohash cache\n");
    }
    qsort(entries.data,count,sizeof(*entries.data),obor_zip_compare_entries);


    /* Extraction/stream verification binds routing bytes to current archives. */
    int descriptor_target = -1;
    obor_descriptor descriptor = {};
    char descriptor_name[512] = "";
    for (unsigned i = 0; i < count; ++i) {
        if (!obor_prepare_checkpoint()) return 0;
        const obor_zip_content_entry *entry = entries.data + i;
        size_t len = strlen(entry->lower);
        if (entry->directory || len < 7 || strcmp(entry->lower + len - 7, ".anybor")) continue;
        if (descriptor_name[0] || entry->size > OBOR_DESCRIPTOR_MAX_BYTES) {
            return obor_zip_fail("The ZIP has more than one .anybor descriptor or one that is too large.");
        }
        char *text = (char *)malloc((size_t)entry->size + 1);
        char path[2200];
        FILE *input=obor_archive_disk_path(cache,entry->name,path,sizeof(path),false)?obor_fopen(path,"rb"):NULL;
        bool ok = text && input && fread(text,1,(size_t)entry->size,input)==entry->size &&
                  obor_descriptor_parse(text,(size_t)entry->size,descriptor,false);
        if(input) fclose(input);
        free(text);
        if (!ok) return obor_zip_fail("The .anybor descriptor in the ZIP is not valid.");
        snprintf(descriptor_name, sizeof(descriptor_name), "%s", entry->name);
        char target[1024], lower[1024];
        const char *base = strrchr(entry->name, '/');
        size_t prefix = base ? (size_t)(base + 1 - entry->name) : 0;
        int length = snprintf(target, sizeof(target), "%.*s%s", (int)prefix, entry->name, descriptor.payload);
        if (length < 0 || (size_t)length >= sizeof(target)) return 0;
        obor_zip_lower(target, lower, sizeof(lower));
        const obor_zip_content_entry *found = obor_zip_find_entry(entries.data, count, lower);
        if (!found || found->directory) {
            return obor_zip_fail("The .anybor descriptor names a payload that is not in the ZIP.");
        }
        descriptor_target = (int)(found - entries.data);
    }

    char raw_root[2200]="";
    unsigned raw_roots=0;
    for(unsigned i=0;i<count;++i) {
        if (!obor_prepare_checkpoint()) return 0;
        const obor_zip_content_entry &entry=entries.data[i];
        size_t n=strlen(entry.lower);
        static const char suffix[]="data/models.txt";
        size_t k=sizeof(suffix)-1;
        if(entry.directory || n<k || strcmp(entry.lower+n-k,suffix) || (n>k && entry.lower[n-k-1]!='/')) continue;
        char root[2200];
        snprintf(root,sizeof(root),"%s/%s",cache,entry.name);
        root[strlen(cache)+1+n-k]=0;
        if(obor_game_recognizable(root,false)) {++raw_roots;snprintf(raw_root,sizeof(raw_root),"%s",root);}
    }
    unsigned games = 0, unknown = 0;
    bool chosen_raw=false;
    char chosen[4096] = "";
    obor_engine_identity identity = {};
    obor_prepare_stage(progress, bulk_end, 1000, 0);
    for (unsigned i = 0; i < count; ++i) {
        if (!obor_prepare_checkpoint()) return 0;
        const obor_zip_content_entry *entry = entries.data + i;
        if (entry->directory || entry->container) continue;
        char path[2200];
        const char *low = entry->lower;
        snprintf(path, sizeof(path), "%s/%s", cache, entry->name);
        const char *binary_name = strrchr(low, '/');
        binary_name = binary_name ? binary_name + 1 : low;
        if (engine_identity && obor_engine_binary_name(binary_name) && identity.status != OBOR_ENGINE_SCAN_INCOMPLETE)
            obor_engine_inspect_file(&identity, path);
        size_t length = strlen(low);
        bool packed = length > 4 && (!strcmp(low + length - 4, ".pak") || !strcmp(low + length - 4, ".spk"));
        if (packed && !entry->size) {
            log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: ignoring empty %s\n", entry->name);
            continue;
        }
        const size_t models_length = strlen("data/models.txt");
        const char *models = length >= models_length && !strcmp(low + length - models_length, "data/models.txt") ?
            low + length - models_length : NULL;
        bool raw = models && (models == low || models[-1] == '/');
        if (!packed && !raw) continue;
        if (descriptor_target >= 0 && (int)i != descriptor_target) continue;
        char candidate[4096];
        if (packed) {
            if (obor_game_wave_asset(path) || obor_game_png_asset(path)) {
                log_cb(RETRO_LOG_INFO, "[OpenBOR] zip: auxiliary RIFF/WAVE or PNG %s\n", entry->name);
                continue;
            }
            if(raw_roots==1 && obor_game_model_asset(path,raw_root)) continue;
            if (!obor_packed_prepare(path, save_dir, system_dir, candidate, sizeof(candidate),
                    content_choice && (content_choice->transform[0] || content_choice->function.program_size) ? content_choice->transform : descriptor.transform,
                    content_choice && (content_choice->transform[0] || content_choice->function.program_size) ? &content_choice->function : &descriptor.function) ||
                !obor_game_recognizable(candidate, true)) { ++unknown; continue; }
            snprintf(chosen, sizeof(chosen), "%s", candidate);
            if (content_choice) snprintf(content_choice->source, sizeof(content_choice->source), "%s", path);
        } else {
            size_t root_length = strlen(cache) + 1 + (size_t)(models - low);
            snprintf(candidate, sizeof(candidate), "%s", path);
            candidate[root_length] = 0;
            if (!obor_game_recognizable(candidate, false)) { ++unknown; continue; }
            snprintf(chosen, sizeof(chosen), "%s", path);
            chosen_raw=true;
        }
        ++games;
    }
    if (games != 1 || unknown) {
        log_cb(RETRO_LOG_ERROR, "[OpenBOR] zip: %u recognizable games, %u inconclusive candidates; one game and no inconclusive candidates required\n", games, unknown);
        if (games > 1)
            return obor_zip_fail("The ZIP holds %u OpenBOR games; it must hold exactly one.", games);
        if (games)
            return obor_zip_fail("The ZIP holds an OpenBOR game and %u unrecognizable PAK or data/models.txt candidates.", unknown);
        if (unknown)
            return obor_zip_fail("The ZIP holds %u PAK or data/models.txt candidates, none a recognizable game.", unknown);
        return obor_zip_fail("The ZIP holds no data/models.txt or PAK game.");
    }
    if (chosen_raw) {
        char prepared[4096];
        bool outer=content_choice && (content_choice->transform[0] || content_choice->function.program_size);
        obor_prepared_sample source = {za->m_archive_size, {}};
        memcpy(source.hash, digest, sizeof(source.hash));
        if (!obor_loose_prepare(cache,chosen,source,entries,count,save_dir,system_dir,
                outer?content_choice->transform:descriptor.transform,
                outer?&content_choice->function:&descriptor.function,prepared,sizeof(prepared))) {
            return obor_zip_fail("Could not prepare the descriptor-selected loose files.");
        }
        snprintf(chosen,sizeof(chosen),"%s",prepared);
    }
    if (content_choice) {
        snprintf(content_choice->archive, sizeof(content_choice->archive), "%s", zip_path);
        OBOR_LOG_IGNORED_DESCRIPTOR(descriptor, descriptor_name);
        if (g_content_override_directives)
            snprintf(content_choice->zip_engine, sizeof(content_choice->zip_engine), "%s", descriptor.engine);
        snprintf(content_choice->zip_descriptor, sizeof(content_choice->zip_descriptor), "%s", descriptor_name);
        if (!obor_descriptor_settings(*content_choice, descriptor)) return 0;
    }
    if (engine_identity) *engine_identity = identity;
    int written = snprintf(out, out_cap, "%s", chosen);
    return written >= 0 && (size_t)written < out_cap;
}

#endif
