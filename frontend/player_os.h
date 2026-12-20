/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#ifndef PLAYER_OS_H
#define PLAYER_OS_H

/* The few operating system services the player needs outside its
 * presentation layer. Every path is UTF-8. */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#if defined(_WIN32)
#define PLAYER_CORE_FILE "anybor_libretro.dll"
#define PLAYER_PATH_SEPARATOR '\\'
#elif defined(__APPLE__)
#define PLAYER_CORE_FILE "anybor_libretro.dylib"
#define PLAYER_PATH_SEPARATOR '/'
#else
#define PLAYER_CORE_FILE "anybor_libretro.so"
#define PLAYER_PATH_SEPARATOR '/'
#endif

FILE *player_os_fopen(const char *path, const char *mode);
bool player_os_mkdirs(const char *path);
/* Flush the stream to storage, close it and move it over `path`. The file at
 * `path` is either the old one or the complete new one. */
bool player_os_commit(FILE *stream, const char *temporary, const char *path);
void player_os_remove(const char *path);
/* Directory of the running executable, without a trailing separator. */
bool player_os_app_dir(char *out, size_t size);
bool player_os_is_separator(char c);

void *player_os_library_open(const char *path, char *error, size_t error_size);
void *player_os_library_symbol(void *library, const char *name);
void player_os_library_close(void *library);

uint64_t player_os_thread(void);
void player_os_sleep(unsigned milliseconds);

#endif
