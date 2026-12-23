/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#include "player_os.h"

#include <errno.h>
#include <stdlib.h>
#include <string.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <io.h>

/* Windows file functions take UTF-16; the player keeps every path in UTF-8.
 * Returns a copy the caller frees, or NULL. */
static wchar_t *utf16_from_utf8(const char *text)
{
    int units = MultiByteToWideChar(CP_UTF8, 0, text, -1, NULL, 0);
    wchar_t *converted = units > 0 ? malloc((size_t)units * sizeof(*converted)) : NULL;
    if (converted && !MultiByteToWideChar(CP_UTF8, 0, text, -1, converted, units)) {
        free(converted);
        converted = NULL;
    }
    return converted;
}

FILE *player_os_fopen(const char *path, const char *mode)
{
    wchar_t *wpath = utf16_from_utf8(path), *wmode = utf16_from_utf8(mode);
    FILE *stream = wpath && wmode ? _wfopen(wpath, wmode) : NULL;
    free(wpath);
    free(wmode);
    return stream;
}

/* One directory level; an existing directory is a success. */
static bool make_directory(const char *path)
{
    wchar_t *wpath = utf16_from_utf8(path);
    bool ok = wpath && (CreateDirectoryW(wpath, NULL) || GetLastError() == ERROR_ALREADY_EXISTS);
    free(wpath);
    return ok;
}

bool player_os_commit(FILE *stream, const char *temporary, const char *path)
{
    /* Data reaches storage before the rename makes it the visible file. */
    bool ok = !fflush(stream) && !_commit(_fileno(stream));
    ok = !fclose(stream) && ok;
    wchar_t *from = utf16_from_utf8(temporary), *to = utf16_from_utf8(path);
    ok = ok && from && to &&
         MoveFileExW(from, to, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    if (!ok && from) DeleteFileW(from);
    free(from);
    free(to);
    return ok;
}

void player_os_remove(const char *path)
{
    wchar_t *wpath = utf16_from_utf8(path);
    if (wpath) DeleteFileW(wpath);
    free(wpath);
}

bool player_os_app_dir(char *out, size_t size)
{
    wchar_t buffer[32768];
    DWORD length = GetModuleFileNameW(NULL, buffer, (DWORD)(sizeof(buffer) / sizeof(*buffer)));
    if (!length || length >= sizeof(buffer) / sizeof(*buffer)) return false;
    /* Cut the executable's name and the separator before it. */
    while (length && buffer[length - 1] != L'\\' && buffer[length - 1] != L'/') --length;
    if (length) --length;
    buffer[length] = 0;
    return WideCharToMultiByte(CP_UTF8, 0, buffer, -1, out, (int)size, NULL, NULL) > 0;
}

bool player_os_is_separator(char c) { return c == '\\' || c == '/'; }

void *player_os_library_open(const char *path, char *error, size_t error_size)
{
    wchar_t *wpath = utf16_from_utf8(path);
    /* The altered search path looks for the core's own dependencies next to
     * the core, not next to the player. */
    HMODULE module = wpath ? LoadLibraryExW(wpath, NULL, LOAD_WITH_ALTERED_SEARCH_PATH) : NULL;
    if (!module && error_size)
        snprintf(error, error_size, "LoadLibrary failed with error %lu", (unsigned long)GetLastError());
    free(wpath);
    return module;
}

void *player_os_library_symbol(void *library, const char *name)
{
    return (void *)(uintptr_t)GetProcAddress((HMODULE)library, name);
}

void player_os_library_close(void *library) { FreeLibrary((HMODULE)library); }

uint64_t player_os_thread(void) { return GetCurrentThreadId(); }

void player_os_sleep(unsigned milliseconds) { Sleep(milliseconds); }

#else
#include <dlfcn.h>
#include <pthread.h>
#include <sys/stat.h>
#include <unistd.h>
#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

FILE *player_os_fopen(const char *path, const char *mode) { return fopen(path, mode); }

/* One directory level; an existing directory is a success. */
static bool make_directory(const char *path)
{
    return !mkdir(path, 0777) || errno == EEXIST;
}

bool player_os_commit(FILE *stream, const char *temporary, const char *path)
{
    /* Data reaches storage before the rename makes it the visible file;
     * rename() replaces the old file in one step. */
    bool ok = !fflush(stream) && !fsync(fileno(stream));
    ok = !fclose(stream) && ok;
    ok = ok && !rename(temporary, path);
    if (!ok) remove(temporary);
    return ok;
}

void player_os_remove(const char *path) { remove(path); }

bool player_os_app_dir(char *out, size_t size)
{
    char buffer[4096];
#if defined(__APPLE__)
    uint32_t capacity = sizeof(buffer);
    char raw[4096];
    if (_NSGetExecutablePath(raw, &capacity) || !realpath(raw, buffer)) return false;
    size_t length = strlen(buffer);
#else
    ssize_t count = readlink("/proc/self/exe", buffer, sizeof(buffer) - 1);
    if (count <= 0) return false;
    size_t length = (size_t)count;
    buffer[length] = 0;
#endif
    /* Cut the executable's name and the separator before it. */
    while (length && buffer[length - 1] != '/') --length;
    if (length > 1) --length;
    if (length + 1 > size) return false;
    memcpy(out, buffer, length);
    out[length] = 0;
    return true;
}

bool player_os_is_separator(char c) { return c == '/'; }

void *player_os_library_open(const char *path, char *error, size_t error_size)
{
    /* RTLD_LOCAL keeps the core's symbols out of the player's namespace. */
    void *library = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!library && error_size) snprintf(error, error_size, "%s", dlerror());
    return library;
}

void *player_os_library_symbol(void *library, const char *name) { return dlsym(library, name); }

void player_os_library_close(void *library) { dlclose(library); }

uint64_t player_os_thread(void) { return (uint64_t)(uintptr_t)pthread_self(); }

void player_os_sleep(unsigned milliseconds) { usleep(milliseconds * 1000u); }
#endif

bool player_os_mkdirs(const char *path)
{
    size_t length = strlen(path);
    char *parent = malloc(length + 1);
    if (!parent) return false;
    memcpy(parent, path, length + 1);
    /* Create each parent in turn by ending the string at every separator.
     * Only the last level decides the result: a parent can exist and still
     * refuse creation (a drive root, a read-only mount point). */
    for (size_t end = 1; end < length; ++end) {
        bool drive_root = parent[end - 1] == ':';
        if (!player_os_is_separator(parent[end]) || drive_root) continue;
        char separator = parent[end];
        parent[end] = 0;
        make_directory(parent);
        parent[end] = separator;
    }
    bool created = make_directory(parent);
    free(parent);
    return created;
}
