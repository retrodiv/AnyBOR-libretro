/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#ifndef PLAYER_OPTIONS_H
#define PLAYER_OPTIONS_H

/* The core's version 2 options: definitions as the core declares them, the
 * selected values, and the visibility the core reports. The store never
 * interprets a value; it only checks it against the declared choices. */

#include <stdbool.h>
#include <stddef.h>

struct retro_core_options_v2;

typedef struct player_option {
    char *key;
    char *label;
    char *info;
    char *category;
    char **values;
    char **value_labels;
    size_t value_count;
    char *default_value;
    char *value;
    bool visible;
} player_option;

typedef struct player_options {
    player_option *items;
    size_t count;
    /* Values read from the options file or the command line. They are applied
     * when the core declares the key, also when it declares it again later. */
    char **stored_keys;
    char **stored_values;
    size_t stored_count;
    bool dirty;
} player_options;

void player_options_free(player_options *options);
/* Replace the definitions. A value selected before stays when the new
 * definition still lists it. */
bool player_options_declare(player_options *options, const struct retro_core_options_v2 *declared);
const player_option *player_options_find(const player_options *options, const char *key);
const char *player_options_value(const player_options *options, const char *key);
/* False when the key is declared and does not list the value. An undeclared
 * key is kept for a later declaration. */
bool player_options_select(player_options *options, const char *key, const char *value);
bool player_options_show(player_options *options, const char *key, bool visible);
/* Lines of the form: key = "value". A missing file is not an error. */
bool player_options_read(player_options *options, const char *path);
/* Writes the values that differ from the core's defaults. */
bool player_options_write(const player_options *options, const char *path);

#endif
