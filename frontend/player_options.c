/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#include "player_options.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "libretro.h"
#include "player_os.h"

/* A heap copy of `text`; NULL is copied as the empty string. The core's
 * option tables are not kept by pointer because the core may free or rebuild
 * them after the call that declares them. */
static char *copy_text(const char *text)
{
    if (!text) text = "";
    size_t length = strlen(text) + 1;
    char *copy = malloc(length);
    if (copy) memcpy(copy, text, length);
    return copy;
}

/* Release everything one option owns and leave it zeroed. */
static void free_option(player_option *option)
{
    for (size_t i = 0; i < option->value_count; ++i) {
        free(option->values[i]);
        free(option->value_labels[i]);
    }
    free(option->values);
    free(option->value_labels);
    free(option->key);
    free(option->label);
    free(option->info);
    free(option->category);
    free(option->default_value);
    free(option->value);
    memset(option, 0, sizeof(*option));
}

/* Release a list of `count` options and the list itself. */
static void free_options(player_option *items, size_t count)
{
    for (size_t i = 0; i < count; ++i) free_option(&items[i]);
    free(items);
}

void player_options_free(player_options *options)
{
    free_options(options->items, options->count);
    for (size_t i = 0; i < options->stored_count; ++i) {
        free(options->stored_keys[i]);
        free(options->stored_values[i]);
    }
    free(options->stored_keys);
    free(options->stored_values);
    memset(options, 0, sizeof(*options));
}

/* True when `value` is one of the choices the core declared for `option`. */
static bool option_lists(const player_option *option, const char *value)
{
    for (size_t i = 0; i < option->value_count; ++i)
        if (!strcmp(option->values[i], value)) return true;
    return false;
}

/* The value the user asked for `key` in the options file or on the command
 * line, or NULL. */
static const char *requested_value(const player_options *options, const char *key)
{
    for (size_t i = 0; i < options->stored_count; ++i)
        if (!strcmp(options->stored_keys[i], key)) return options->stored_values[i];
    return NULL;
}

/* Remember the user's request for `key`, replacing an earlier one. */
static bool remember_request(player_options *options, const char *key, const char *value)
{
    for (size_t i = 0; i < options->stored_count; ++i) {
        if (strcmp(options->stored_keys[i], key)) continue;
        char *copy = copy_text(value);
        if (!copy) return false;
        free(options->stored_values[i]);
        options->stored_values[i] = copy;
        return true;
    }
    /* Grow both arrays by one. A failed second realloc leaves the first one
     * larger than needed, which is harmless: stored_count is unchanged. */
    size_t count = options->stored_count + 1;
    char **keys = realloc(options->stored_keys, count * sizeof(*keys));
    if (keys) options->stored_keys = keys;
    char **values = realloc(options->stored_values, count * sizeof(*values));
    if (values) options->stored_values = values;
    if (!keys || !values) return false;
    keys[count - 1] = copy_text(key);
    values[count - 1] = copy_text(value);
    if (!keys[count - 1] || !values[count - 1]) {
        free(keys[count - 1]);
        free(values[count - 1]);
        return false;
    }
    options->stored_count = count;
    return true;
}

/* Make `value` the option's current value. The caller has checked it. */
static bool set_value(player_option *option, const char *value)
{
    char *copy = copy_text(value);
    if (!copy) return false;
    free(option->value);
    option->value = copy;
    return true;
}

bool player_options_declare(player_options *options, const struct retro_core_options_v2 *declared)
{
    if (!declared || !declared->definitions) return false;
    /* The table ends at the first definition without a key. */
    size_t count = 0;
    while (declared->definitions[count].key) ++count;
    /* Build the new list aside; the old one is replaced only on success. */
    player_option *items = calloc(count ? count : 1, sizeof(*items));
    if (!items) return false;
    for (size_t i = 0; i < count; ++i) {
        const struct retro_core_option_v2_definition *from = &declared->definitions[i];
        player_option *to = &items[i];
        /* The value list ends at a NULL value, or is full. */
        size_t values = 0;
        while (values < RETRO_NUM_CORE_OPTION_VALUES_MAX && from->values[values].value) ++values;
        to->key = copy_text(from->key);
        to->label = copy_text(from->desc);
        to->info = copy_text(from->info);
        to->category = copy_text(from->category_key);
        to->values = calloc(values ? values : 1, sizeof(*to->values));
        to->value_labels = calloc(values ? values : 1, sizeof(*to->value_labels));
        bool ok = to->key && to->label && to->info && to->category && to->values && to->value_labels;
        for (size_t v = 0; ok && v < values; ++v) {
            to->values[v] = copy_text(from->values[v].value);
            to->value_labels[v] = copy_text(from->values[v].label ? from->values[v].label
                                                                  : from->values[v].value);
            ok = to->values[v] && to->value_labels[v];
            if (ok) to->value_count = v + 1;
            else {
                free(to->values[v]);
                free(to->value_labels[v]);
            }
        }
        /* libretro: without a default, the first value is the default. */
        const char *fallback = from->default_value && option_lists(to, from->default_value) ?
            from->default_value : (values ? from->values[0].value : "");
        to->default_value = ok ? copy_text(fallback) : NULL;
        /* Which value to select, in order: what the user asked for, what
         * was selected before this declaration, the core's default. Each
         * candidate counts only if the new definition still lists it. */
        const player_option *before = ok ? player_options_find(options, from->key) : NULL;
        const char *wanted = requested_value(options, from->key);
        const char *value = wanted && ok && option_lists(to, wanted) ? wanted :
            (before && ok && option_lists(to, before->value) ? before->value : fallback);
        to->visible = before ? before->visible : true;
        if (!ok || !to->default_value || !set_value(to, value)) {
            free_options(items, i + 1);
            return false;
        }
    }
    free_options(options->items, options->count);
    options->items = items;
    options->count = count;
    /* The core reads its values again at the next run. */
    options->dirty = true;
    return true;
}

const player_option *player_options_find(const player_options *options, const char *key)
{
    for (size_t i = 0; i < options->count; ++i)
        if (!strcmp(options->items[i].key, key)) return &options->items[i];
    return NULL;
}

const char *player_options_value(const player_options *options, const char *key)
{
    const player_option *option = player_options_find(options, key);
    return option ? option->value : NULL;
}

bool player_options_select(player_options *options, const char *key, const char *value)
{
    player_option *option = (player_option *)player_options_find(options, key);
    if (option && !option_lists(option, value)) return false;
    /* Remembered also for a key the core has not declared yet. */
    if (!remember_request(options, key, value)) return false;
    if (option && strcmp(option->value, value)) {
        if (!set_value(option, value)) return false;
        options->dirty = true;
    }
    return true;
}

bool player_options_show(player_options *options, const char *key, bool visible)
{
    player_option *option = (player_option *)player_options_find(options, key);
    if (!option) return false;
    option->visible = visible;
    return true;
}

bool player_options_read(player_options *options, const char *path)
{
    FILE *stream = player_os_fopen(path, "rb");
    if (!stream) return true;
    char line[1024];
    bool understood = true;
    while (fgets(line, sizeof(line), stream)) {
        /* Skip indentation, then blank lines and # comments. */
        char *key = line + strspn(line, " \t");
        if (*key == '#' || *key == '\r' || *key == '\n' || !*key) continue;
        /* key = "value": the value runs from the first quote after the
         * equals sign to the last quote on the line. */
        char *equals = strchr(key, '=');
        char *opening_quote = equals ? strchr(equals, '"') : NULL;
        char *closing_quote = opening_quote ? strrchr(opening_quote + 1, '"') : NULL;
        if (!closing_quote) {
            understood = false;
            continue;
        }
        char *key_end = equals;
        while (key_end > key && (key_end[-1] == ' ' || key_end[-1] == '\t')) --key_end;
        *key_end = 0;
        *closing_quote = 0;
        const char *value = opening_quote + 1;
        /* A value the core no longer lists stays remembered and unused. */
        if (!player_options_select(options, key, value)) remember_request(options, key, value);
    }
    fclose(stream);
    return understood;
}

bool player_options_write(const player_options *options, const char *path)
{
    /* Written beside the real file and moved over it when complete, so a
     * failed write never truncates the user's options. */
    static const char suffix[] = ".tmp";
    size_t length = strlen(path);
    char *temporary = malloc(length + sizeof(suffix));
    if (!temporary) return false;
    memcpy(temporary, path, length);
    memcpy(temporary + length, suffix, sizeof(suffix));
    FILE *stream = player_os_fopen(temporary, "wb");
    bool ok = stream != NULL;
    /* Defaults are left out: a later core can change them and the user gets
     * the new default instead of a value frozen by an old file. */
    for (size_t i = 0; ok && i < options->count; ++i) {
        const player_option *option = &options->items[i];
        if (strcmp(option->value, option->default_value))
            ok = fprintf(stream, "%s = \"%s\"\n", option->key, option->value) > 0;
    }
    /* Keep what belongs to keys this content did not declare. */
    for (size_t i = 0; ok && i < options->stored_count; ++i)
        if (!player_options_find(options, options->stored_keys[i]))
            ok = fprintf(stream, "%s = \"%s\"\n", options->stored_keys[i], options->stored_values[i]) > 0;
    if (stream && !ok) {
        fclose(stream);
        player_os_remove(temporary);
    } else if (stream) {
        ok = player_os_commit(stream, temporary, path);
    }
    free(temporary);
    return ok;
}
