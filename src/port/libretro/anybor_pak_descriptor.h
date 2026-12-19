/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef OBOR_PAK_DESCRIPTOR_H
#define OBOR_PAK_DESCRIPTOR_H
#include <stddef.h>
#include <stdint.h>
#include <sys/stat.h>
#include <fcntl.h>
#ifdef _WIN32
#include <io.h>
#else
#include <unistd.h>
#endif

int obor_pak_descriptor_open(const char *, int, ...);
int64_t obor_pak_descriptor_seek(int, int64_t, int);
int64_t obor_pak_descriptor_read(int, void *, size_t);
int obor_pak_descriptor_stat(const char *, struct stat *);

/* Scope the translation to the readers of PACK bytes. Other filesystem
 * callers keep their native descriptor and stdio behavior. */
#define open(...) obor_pak_descriptor_open(__VA_ARGS__)
#define lseek(fd, offset, origin) obor_pak_descriptor_seek(fd, offset, origin)
#define read(fd, buffer, size) obor_pak_descriptor_read(fd, buffer, size)
#define stat(path, status) obor_pak_descriptor_stat(path, status)
#ifdef _WIN32
#define _lseeki64(fd, offset, origin) obor_pak_descriptor_seek(fd, offset, origin)
#endif
#endif
