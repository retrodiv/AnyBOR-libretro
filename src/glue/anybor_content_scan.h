/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 retrodiv <retrodiv@proton.me> */
#ifndef OBOR_CONTENT_SCAN_H
#define OBOR_CONTENT_SCAN_H
#include "anybor_pak_source.h"
#include "anybor_file_io.h"
#include "anybor_detection_clock.h"
#include "anybor_file64.h"
#include <ctype.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "anybor_markers.h"

/* Exact, syntax-scoped history facts take precedence over the older sparse
 * marker estimates. No resource names or content identities select a rule. */
struct obor_content_rule { const char *name; int lower, upper; };
static const obor_content_rule kContentCommands[] = {
    { "attack.coordinates", 7830, INT_MAX },
    { "bbox.coordinates", 7830, INT_MAX },
    { "cameraoffset", 2048, INT_MAX },
    { "child_follow_direction_adjust_config", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_x_max", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_x_min", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_y_max", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_y_min", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_z_max", 7530, INT_MAX },
    { "child_follow_direction_adjust_range_z_min", 7530, INT_MAX },
    { "child_follow_offset_x", 7530, INT_MAX },
    { "child_follow_offset_y", 7530, INT_MAX },
    { "child_follow_offset_z", 7530, INT_MAX },
    { "child_follow_range_recall_base_max", 7530, INT_MAX },
    { "child_follow_range_recall_base_min", 7530, INT_MAX },
    { "child_follow_range_recall_x_max", 7530, INT_MAX },
    { "child_follow_range_recall_x_min", 7530, INT_MAX },
    { "child_follow_range_recall_y_max", 7530, INT_MAX },
    { "child_follow_range_recall_y_min", 7530, INT_MAX },
    { "child_follow_range_recall_z_max", 7530, INT_MAX },
    { "child_follow_range_recall_z_min", 7530, INT_MAX },
    { "child_follow_range_run_x_max", 7530, INT_MAX },
    { "child_follow_range_run_x_min", 7530, INT_MAX },
    { "child_follow_range_run_y_max", 7530, INT_MAX },
    { "child_follow_range_run_y_min", 7530, INT_MAX },
    { "child_follow_range_run_z_max", 7530, INT_MAX },
    { "child_follow_range_run_z_min", 7530, INT_MAX },
    { "child_follow_range_x_max", 7530, INT_MAX },
    { "child_follow_range_x_min", 7530, INT_MAX },
    { "child_follow_range_y_max", 7530, INT_MAX },
    { "child_follow_range_y_min", 7530, INT_MAX },
    { "child_follow_range_z_max", 7530, INT_MAX },
    { "child_follow_range_z_min", 7530, INT_MAX },
    { "child_follow_recall_animation", 7530, INT_MAX },
    { "child_follow_recall_offset_x", 7530, INT_MAX },
    { "child_follow_recall_offset_y", 7530, INT_MAX },
    { "child_follow_recall_offset_z", 7530, INT_MAX },
    { "colourdepth", 1612, INT_MAX },
    { "counterframe", 1, 4258 },
    { "counterrange", 2718, INT_MAX },
    { "dropframe", 868, INT_MAX },
    { "forcemap", 1140, INT_MAX },
    { "fshadow", 1121, INT_MAX },
    { "global_config_game_speed", 7832, INT_MAX },
    { "hmap", 952, INT_MAX },
    { "keyscript", 1401, INT_MAX },
    { "landframe", 868, INT_MAX },
    { "maxattacks", 834, INT_MAX },
    { "maxattacktypes", 834, INT_MAX },
    { "maxfollows", 834, INT_MAX },
    { "maxfreespecials", 834, INT_MAX },
    { "offscreen_noatk_factor", 4404, INT_MAX },
    { "offscreenkill", 2414, INT_MAX },
    { "shadowcoords", 1121, INT_MAX },
    { "sound.group", 7902, INT_MAX },
    { "spdirection", 62, INT_MAX },
    { "stun", 1196, INT_MAX },
    { "sync", 3841, INT_MAX },
    { "vbgspeed", 4201, INT_MAX },
};
static const obor_content_rule kContentAnimations[] = {
    { "backbdie", 6303, INT_MAX },
    { "backburn", 6283, INT_MAX },
    { "ducking", 6295, INT_MAX },
    { "duckrise", 6295, INT_MAX },
    { "victory", 6301, INT_MAX },
    { "walkoff", 3398, INT_MAX },
};
static const obor_content_rule kContentConstants[] = {
    { "ani_freespecial", 3826, INT_MAX },
    { "ani_walkoff", 3466, INT_MAX },
    { "global_config_property_ajspecial", 7556, INT_MAX },
    { "global_config_property_block_ratio", 7556, INT_MAX },
    { "global_config_property_block_type", 7556, INT_MAX },
    { "global_config_property_cheats", 7556, INT_MAX },
    { "global_config_property_flash_layer_adjust", 7556, INT_MAX },
    { "global_config_property_flash_layer_source", 7556, INT_MAX },
    { "global_config_property_flash_z_source", 7556, INT_MAX },
    { "global_config_property_show_go", 7556, INT_MAX },
    { "max_int", 3552, INT_MAX },
    { "min_int", 3552, INT_MAX },
    { "player_max_z", 1, 7468 },
    { "player_min_z", 1, 7468 },
    { "type_reserved", 3597, INT_MAX },
    { "vt_ptr", 3922, INT_MAX },
};
static const obor_content_rule kContentFunctions[] = {
    { "allocate_drawmethod", 6982, INT_MAX },
    { "array", 3428, INT_MAX },
    { "changedrawmethod", 3551, INT_MAX },
    { "checkrange", 1723, INT_MAX },
    { "copy_drawmethod", 6982, INT_MAX },
    { "copy_palette", 7582, INT_MAX },
    { "free_drawmethod", 6982, 7581 },
    { "get_bind_property", 6965, INT_MAX },
    { "get_drawmethod_property", 6982, INT_MAX },
    { "get_flash_property", 7557, INT_MAX },
    { "get_global_config_property", 7368, INT_MAX },
    { "get_music_channel_property", 7590, 7887 },
    { "get_palette_property", 7582, INT_MAX },
    { "getentityvar", 1205, INT_MAX },
    { "getgfxproperty", 3627, INT_MAX },
    { "getindexedvar", 1205, INT_MAX },
    { "getpixel", 3565, 3626 },
    { "getscriptvar", 1205, INT_MAX },
    { "jumptobranch", 1262, INT_MAX },
    { "load_palette", 7585, INT_MAX },
    { "set_bind_property", 6965, INT_MAX },
    { "set_drawmethod_property", 6982, INT_MAX },
    { "set_flash_property", 7557, INT_MAX },
    { "set_global_config_property", 7368, INT_MAX },
    { "set_music_channel_property", 7590, 7887 },
    { "set_palette_property", 7582, INT_MAX },
    { "setentityvar", 1205, INT_MAX },
    { "setindexedvar", 1205, INT_MAX },
    { "setscriptvar", 1205, INT_MAX },
    { "sin", 3869, INT_MAX },
    { "zoom", 1, 3551 },
};

static const obor_content_rule kContentSystemQueries[] = {
    { "music_channel", 7590, 7887 },
    { "viewporth", 3552, INT_MAX },
    { "viewportw", 3552, INT_MAX },
    { "viewportx", 3552, INT_MAX },
    { "viewporty", 3552, INT_MAX },
};

static int g_content_lower, g_content_upper;
static bool g_content_range_seen, g_content_scan_complete;
static bool g_content_triage;
static bool g_content_infer;
struct obor_content_evidence { char name[64]; int lower, upper; bool script; };
static obor_content_evidence g_content_evidence[128];
static size_t g_content_evidence_count;

static void content_evidence(const char *name, int lower, int upper, bool script)
{
    if (!g_content_triage || !name || g_content_evidence_count == 128) return;
    obor_content_evidence *row = &g_content_evidence[g_content_evidence_count++];
    snprintf(row->name, sizeof(row->name), "%s", name);
    row->lower = lower; row->upper = upper; row->script = script;
}

struct obor_content_scan {
    int lower, upper, script_lower, script_upper, hint_lower, hint_upper;
    bool seen, script_seen, ambiguous_scripts, complete;
    size_t work;
    uint64_t started;
};

/* Checks occur during lexical work as well as between reads. No regex, include
 * graph, expression evaluation, decompression, or history lookup runs here.
 * The deadline bounds processing, not a host filesystem's blocking read. */
static bool content_budget(obor_content_scan *s, size_t work)
{
    s->work += work;
    if (s->work >= 4096) {
        s->work = 0;
        if (obor_detection_expired(s->started))
            s->complete = false;
    }
    return s->complete;
}

template<size_t N>
static const obor_content_rule *content_rule(const obor_content_rule (&rules)[N], const char *name)
{
    size_t lo = 0, hi = N;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int cmp = strcmp(name, rules[mid].name);
        if (!cmp) return &rules[mid];
        if (cmp < 0) hi = mid; else lo = mid + 1;
    }
    return NULL;
}

static void content_bounds(obor_content_scan *s, int lower, int upper, bool script, const char *name = NULL)
{
    int *lb = script ? &s->script_lower : &s->lower;
    int *ub = script ? &s->script_upper : &s->upper;
    if (lower > *lb || upper < *ub || !(script ? s->script_seen : s->seen))
        content_evidence(name, lower, upper, script);
    if (lower > *lb) *lb = lower;
    if (upper < *ub) *ub = upper;
    if (script) s->script_seen = true; else s->seen = true;
}

static void content_hint(obor_content_scan *s, const char *name)
{
    /* Sparse estimates are used only when no exact syntax-scoped rule fired. */
    size_t lo = 0, hi = sizeof(kMarkers) / sizeof(kMarkers[0]);
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int cmp = strcmp(name, kMarkers[mid].tok);
        if (!cmp) { if (kMarkers[mid].build > s->hint_lower) s->hint_lower = kMarkers[mid].build; break; }
        if (cmp < 0) hi = mid; else lo = mid + 1;
    }
    lo = 0; hi = sizeof(kRemovedMarkers) / sizeof(kRemovedMarkers[0]);
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int cmp = strcmp(name, kRemovedMarkers[mid].tok);
        if (!cmp) {
            if (!s->hint_upper || kRemovedMarkers[mid].build < s->hint_upper)
                s->hint_upper = kRemovedMarkers[mid].build;
            break;
        }
        if (cmp < 0) hi = mid; else lo = mid + 1;
    }
}

/* A tiny lexer distinguishes identifiers, literal strings and punctuation.
 * Long/escaped strings cannot become constant evidence; their full span is
 * still consumed. Comments inside quotes remain ordinary string data. */
static char content_lex(obor_content_scan *s, const char *data, size_t n, size_t *pos, char out[64])
{
    size_t p = *pos;
    for (;;) {
        while (p < n && isspace((unsigned char)data[p])) { ++p; if (!content_budget(s, 1)) break; }
        if (!s->complete || p >= n) { *pos = p; out[0] = 0; return 0; }
        if (p + 1 < n && data[p] == '/' && data[p + 1] == '/') {
            while (p < n && data[p] != '\n') { ++p; if (!content_budget(s, 1)) break; }
        } else if (p + 1 < n && data[p] == '/' && data[p + 1] == '*') {
            p += 2;
            while (p + 1 < n && !(data[p] == '*' && data[p + 1] == '/')) {
                ++p; if (!content_budget(s, 1)) break;
            }
            p = p + 1 < n ? p + 2 : n;
        } else break;
    }
    char kind = data[p];
    size_t k = 0;
    bool valid = true;
    if (kind == '"' || kind == '\'') {
        char quote = data[p++];
        bool closed = false;
        while (p < n && s->complete) {
            char c = data[p++];
            if (c == quote) { closed = true; break; }
            if (c == '\\') { valid = false; if (p < n) ++p; }
            if (k < 63) out[k++] = (char)tolower((unsigned char)c); else valid = false;
            content_budget(s, 1);
        }
        valid = valid && closed && quote == '"';
        kind = 's';
    } else if (isalpha((unsigned char)kind) || kind == '_') {
        while (p < n && (isalnum((unsigned char)data[p]) || data[p] == '_')) {
            if (k < 63) out[k++] = data[p]; else valid = false;
            ++p; if (!content_budget(s, 1)) break;
        }
        kind = 'i';
    } else { out[k++] = data[p++]; content_budget(s, 1); }
    out[valid ? k : 0] = 0;
    *pos = p;
    return kind;
}

#include "anybor_content_contracts.h"
#include "anybor_native_registry.h"

static unsigned char g_bound_native[sizeof(kNativeRequirements) / sizeof(*kNativeRequirements)];

static size_t content_native_index(obor_registry_kind kind, const char *name)
{
    size_t lo = 0, hi = sizeof(g_bound_native);
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int cmp = (int)kind - (int)kNativeRequirements[mid].kind;
        if (!cmp) cmp = strcmp(name, kNativeRequirements[mid].name);
        if (!cmp) return mid;
        if (cmp < 0) hi = mid; else lo = mid + 1;
    }
    return sizeof(g_bound_native);
}

static bool content_native_allows(size_t index, int build)
{
    const auto &rule = kNativeRequirements[index];
    for (unsigned i = rule.first; i < rule.first + rule.count; ++i)
        if (build >= kNativeSpans[i].first && build <= kNativeSpans[i].last) return true;
    return false;
}

static void content_script_bounds(obor_content_scan *s, const char *token,
                                  char previous_kind, const char *previous,
                                  const char *data, size_t n, size_t pos, bool record)
{
    bool declaration = previous_kind == 'i' && strcmp(previous, "return");
    const obor_content_rule *function = content_rule(kContentFunctions, token);
    if (function) {
        if (declaration) s->ambiguous_scripts = true;
        else {
            size_t q = pos;
            char next[64];
            if (content_lex(s, data, n, &q, next) == '(')
                content_bounds(s, function->lower, function->upper, true, record ? function->name : NULL);
        }
    }
    if (!strcmp(token, "openborconstant")) {
        if (declaration) s->ambiguous_scripts = true;
        size_t q = pos;
        char arg[64];
        if (content_lex(s, data, n, &q, arg) == '(' &&
            content_lex(s, data, n, &q, arg) == 's') {
            const obor_content_rule *rule = content_rule(kContentConstants, arg);
            int lower = rule ? rule->lower : 0, upper = rule ? rule->upper : INT_MAX;
            if (!strncmp(arg, "atk_normal", 10)) {
                const char *suffix = arg + 10;
                int number = 0;
                while (isdigit((unsigned char)*suffix) && number <= 60)
                    number = number * 10 + (*suffix++ - '0');
                if (!*suffix && number >= 1 && number <= 60) lower = 3851;
            }
            char closing[64];
            if (lower && content_lex(s, data, n, &q, closing) == ')')
                content_bounds(s, lower, upper, true, record ? arg : NULL);
        }
    }
    if (!strcmp(token, "openborvariant") || !strcmp(token, "changeopenborvariant")) {
        if (declaration) s->ambiguous_scripts = true;
        char arg[64];
        if (content_contract_argument(s, data, n, pos, 0, arg)) {
            const obor_content_rule *rule = content_rule(kContentSystemQueries, arg);
            if (rule) content_bounds(s, rule->lower, rule->upper, true, record ? arg : NULL);
        }
    }
}

static void content_script(obor_content_scan *s, const char *data, size_t n)
{
    size_t pos = 0;
    char token[64], previous[64] = "", previous_kind = 0, kind;
    while (s->complete && (kind = content_lex(s, data, n, &pos, token)) != 0) {
        /* Any preprocessor use makes native name binding uncertain. A local
         * declaration of this builtin anywhere in the sampled PAK also makes
         * all native constant evidence uncertain, irrespective of file order. */
        if (kind == '#') s->ambiguous_scripts = true;
        if (kind == 'i') {
            content_contract_script(s, token, previous_kind, previous, data, n, pos);
            content_script_bounds(s, token, previous_kind, previous, data, n, pos, true);
        }
        /* Keep old function-name estimates, but do not read quoted prose or
         * declarations as calls. Imported/local names suppress these below. */
        if (kind == 'i' && token[0] && previous_kind != 'i') {
            size_t q = pos;
            char next[64];
            if (content_lex(s, data, n, &q, next) == '(')
                content_hint(s, token);
        }
        snprintf(previous, sizeof(previous), "%s", token);
        previous_kind = kind;
    }
}

static void content_text(obor_content_scan *s, const char *data, size_t n)
{
    size_t inline_start = n;
    for (size_t p = 0; p < n && s->complete;) {
        size_t end = p;
        while (end < n && data[end] != '\n') { ++end; if (!content_budget(s, 1)) break; }
        if (!s->complete) break; /* A partial line is not a syntax fact. */
        size_t q = p;
        char command[64] = "", arg[64] = "";
        /* Model comments use #; script literals inside @script are lexed by
         * the script path and can never become line-start model commands. */
        for (int word = 0; word < 2; ++word) {
            while (q < end && isspace((unsigned char)data[q])) ++q;
            size_t k = 0;
            char *out = word ? arg : command;
            while (q < end && !isspace((unsigned char)data[q]) && data[q] != '#') {
                if (k < 63) out[k++] = (char)tolower((unsigned char)data[q]);
                ++q;
                if (!content_budget(s, 1)) break;
            }
            out[k] = 0;
        }
        if (!s->complete) break;
        if (!strcmp(command, "@end") && inline_start < n) {
            if (!g_content_infer) content_script(s, data + inline_start, p - inline_start);
            inline_start = n;
        } else if (!strcmp(command, "@script")) inline_start = end < n ? end + 1 : n;
        else if (inline_start == n && command[0] && arg[0] && strncmp(command, "//", 2)) {
            content_contract_model(command, arg);
            const obor_content_rule *rule = content_rule(kContentCommands, command);
            if (!strcmp(command, "anim")) rule = content_rule(kContentAnimations, arg);
            /* The bound models.txt parser observes defaults in context. */
            if (!g_content_infer || !content_contract_lookup(OBOR_CT_MODEL_DEFAULT, command)) {
                if (rule) content_bounds(s, rule->lower, rule->upper, false, rule->name);
                else content_hint(s, command);
            }
            if ((!strcmp(command, "script") || !strcmp(command, "animationscript")) &&
                !strcmp(arg, "@script")) content_bounds(s, 3880, INT_MAX, false, "inline-script");
        }
        p = end < n ? end + 1 : n;
    }
    if (inline_start < n) s->ambiguous_scripts = true;
}

static unsigned content_u32(const unsigned char *p)
{
    return (unsigned)p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16) | ((unsigned)p[3] << 24);
}

#include "anybor_modern_api.h"
#include "anybor_native_metadata.h"

static int build_from_content(const char *pak_path)
{
    content_contract_reset();
    memset(g_bound_native, 0, sizeof(g_bound_native));
    g_content_evidence_count = 0;
    g_content_lower = 1; g_content_upper = INT_MAX;
    g_content_range_seen = false; g_content_scan_complete = false;
    obor_content_rule bound_script = {};
    int modern = obor_modern_api_build(pak_path, &bound_script);
    obor_content_scan s = {1, INT_MAX, 1, INT_MAX, 0, 0, false, false, false, true, 0,
                          obor_detection_now()};
    if (bound_script.name) content_bounds(&s, bound_script.lower, bound_script.upper, false, bound_script.name);
    obor_pak_stream *fp = obor_pak_stream_open(pak_path);
    if (!fp) return 0;
    unsigned char h[12];
    if (obor_pak_stream_seek(fp, -4, SEEK_END) || obor_pak_stream_read(h, 1, 4, fp) != 4) { obor_pak_stream_close(fp); return 0; }
    int64_t end = obor_pak_stream_tell(fp) - 4;
    unsigned dir = content_u32(h);
    if (end < 8 || end > (int64_t)UINT32_MAX - 4 || dir < 8 ||
        (int64_t)dir > end || obor_pak_stream_seek(fp, dir, SEEK_SET)) { obor_pak_stream_close(fp); return 0; }
    enum { MAX_FILES = 800, MAX_DIRECTORY = 65536, MAX_FILE_BYTES = 2 << 20, MAX_BYTES = 16 << 20 };
    struct entry { unsigned start, size; bool script; } entries[MAX_FILES];
    unsigned count = 0, bytes = 0, directory_count = 0;
    while (obor_pak_stream_tell(fp) < end && s.complete) {
        if (++directory_count > MAX_DIRECTORY || !content_budget(&s, 4096)) { s.complete = false; break; }
        if (obor_pak_stream_read(h, 1, 12, fp) != 12) { s.complete = false; break; }
        unsigned length = content_u32(h), start = content_u32(h + 4), size = content_u32(h + 8);
        char name[1024];
        if (length < 13 || length > 1035 || (int64_t)(length - 12) > end - obor_pak_stream_tell(fp) ||
            start < 8 || start > dir || size > dir - start ||
            obor_pak_stream_read(name, 1, length - 12, fp) != length - 12) { s.complete = false; break; }
        size_t len = length - 12;
        if (name[len - 1] || memchr(name, 0, len - 1)) { s.complete = false; break; }
        --len;
        for (size_t i = 0; i < len; ++i) {
            name[i] = (char)tolower((unsigned char)name[i]);
            if (name[i] == '\\') name[i] = '/';
        }
        bool script = len > 2 && (!strcmp(name + len - 2, ".c") || !strcmp(name + len - 2, ".h"));
        bool text = len > 4 && !strncmp(name, "data/", 5) && !strcmp(name + len - 4, ".txt");
        if ((!script || g_content_infer) && !text) continue;
        if (count == MAX_FILES || size > MAX_FILE_BYTES || size > MAX_BYTES - bytes) { s.complete = false; break; }
        entries[count++] = {start, size, script};
        bytes += size;
    }
    bool directory_complete = s.complete;
    /* A bounded directory prefix can still prove the presence of model
     * commands. Do not renew the deadline or exceed the collected file/byte
     * limits. A completed dependency scan supplies any script constraints. */
    if (!directory_complete && g_content_triage && !obor_detection_expired(s.started))
        s.complete = true;
    char *buffer = s.complete ? (char *)malloc(MAX_FILE_BYTES) : NULL;
    if (!buffer) s.complete = false;
    for (unsigned i = 0; i < count && s.complete; ++i) {
        if (!content_budget(&s, 4096) || obor_pak_stream_seek(fp, entries[i].start, SEEK_SET) ||
            obor_pak_stream_read(buffer, 1, entries[i].size, fp) != entries[i].size) { s.complete = false; break; }
        if (entries[i].script) content_script(&s, buffer, entries[i].size);
        else content_text(&s, buffer, entries[i].size);
    }
    free(buffer);
    obor_pak_stream_close(fp);
    bool complete = directory_complete && s.complete;
    g_content_scan_complete = complete;
    g_contract_valid = complete || g_content_triage;
    /* An unread script may declare a sampled native name or preprocess it.
     * Model commands have no such binding ambiguity and survive truncation. */
    g_contract_scripts_ambiguous = s.ambiguous_scripts || !complete;
    if (!complete) {
        if (g_content_triage) {
            if (modern) content_bounds(&s, modern, INT_MAX, false, "dependency-api");
            if (s.seen) {
                g_content_lower = s.lower; g_content_upper = s.upper;
                g_content_range_seen = true;
            }
            return s.seen ? s.lower : 0;
        }
        g_content_evidence_count = 0;
        if (!modern) return 0;
        /* A completed dependency probe supplies a minimum even when the
         * broad historical scan cannot establish a full interval. */
        g_content_lower = modern;
        g_content_range_seen = g_content_scan_complete = true;
        content_evidence("dependency-api", modern, INT_MAX, false);
        return modern;
    }
    if (modern) content_bounds(&s, modern, INT_MAX, false, "dependency-api");
    if (s.script_seen && !s.ambiguous_scripts) content_bounds(&s, s.script_lower, s.script_upper, false);
    if (s.seen) {
        g_content_lower = s.lower; g_content_upper = s.upper; g_content_range_seen = true;
        return s.lower;
    }
    if (s.ambiguous_scripts) return 0;
    if (s.hint_upper && s.hint_upper < 8020 && s.hint_lower <= s.hint_upper) return s.hint_upper;
    return s.hint_lower >= 6412 ? s.hint_lower : 0;
}
/* Player properties that exist only in the controller branch build 8023. A
 * script that reads one of them requires that profile; the names are engine
 * vocabulary, not a game identity. */
static bool content_ncc_property(const char *name)
{
    static const char *const names[] = {
        "button_attack1", "button_attack2", "button_attack3", "button_attack4", "button_jump",
        "button_movedown", "button_moveleft", "button_moveright", "button_moveup",
        "button_screenshot", "button_special", "button_start", "device_name",
    };
    for (const char *candidate : names)
        if (!strcmp(name, candidate)) return true;
    return false;
}

static bool content_script_ncc(obor_content_scan *s, const char *data, size_t n)
{
    size_t pos = 0;
    char token[64], previous[64] = "", previous_kind = 0, kind;
    while (s->complete && (kind = content_lex(s, data, n, &pos, token)) != 0) {
        bool declaration = previous_kind == 'i' && strcmp(previous, "return");
        char argument[64];
        if (kind == 'i' && !declaration && !strcmp(token, "getplayerproperty") &&
            content_contract_argument(s, data, n, pos, 1, argument) && content_ncc_property(argument))
            return true;
        snprintf(previous, sizeof(previous), "%s", token);
        previous_kind = kind;
    }
    return false;
}

/* Bounded scan of the PAK's script files for the controller-branch player
 * properties. Returns OBOR_PROFILE_NCC_8023 only on a complete literal match. */
static uint32_t obor_native_script_features(const char *pak_path)
{
    obor_content_scan s = {1, INT_MAX, 1, INT_MAX, 0, 0, false, false, false, true, 0, obor_detection_now()};
    obor_pak_stream *fp = obor_pak_stream_open(pak_path);
    if (!fp) return 0;
    unsigned char h[12];
    if (obor_pak_stream_seek(fp, -4, SEEK_END) || obor_pak_stream_read(h, 1, 4, fp) != 4) { obor_pak_stream_close(fp); return 0; }
    int64_t end = obor_pak_stream_tell(fp) - 4;
    unsigned dir = content_u32(h);
    if (end < 8 || end > (int64_t)UINT32_MAX - 4 || dir < 8 ||
        (int64_t)dir > end || obor_pak_stream_seek(fp, dir, SEEK_SET)) { obor_pak_stream_close(fp); return 0; }
    enum { MAX_FILES = 800, MAX_DIRECTORY = 65536, MAX_FILE_BYTES = 2 << 20, MAX_BYTES = 16 << 20 };
    struct entry { unsigned start, size; } entries[MAX_FILES];
    unsigned count = 0, bytes = 0, directory_count = 0;
    while (obor_pak_stream_tell(fp) < end && s.complete) {
        if (++directory_count > MAX_DIRECTORY || !content_budget(&s, 4096)) { s.complete = false; break; }
        if (obor_pak_stream_read(h, 1, 12, fp) != 12) { s.complete = false; break; }
        unsigned length = content_u32(h), start = content_u32(h + 4), size = content_u32(h + 8);
        char name[1024];
        if (length < 13 || length > 1035 || (int64_t)(length - 12) > end - obor_pak_stream_tell(fp) ||
            start < 8 || start > dir || size > dir - start ||
            obor_pak_stream_read(name, 1, length - 12, fp) != length - 12) { s.complete = false; break; }
        size_t len = length - 12;
        if (name[len - 1] || memchr(name, 0, len - 1)) { s.complete = false; break; }
        --len;
        for (size_t i = 0; i < len; ++i) name[i] = (char)tolower((unsigned char)name[i]);
        if (!(len > 2 && (!strcmp(name + len - 2, ".c") || !strcmp(name + len - 2, ".h")))) continue;
        if (count == MAX_FILES || size > MAX_FILE_BYTES || size > MAX_BYTES - bytes) { s.complete = false; break; }
        entries[count++] = {start, size};
        bytes += size;
    }
    char *buffer = s.complete ? (char *)malloc(MAX_FILE_BYTES) : NULL;
    uint32_t features = 0;
    for (unsigned i = 0; buffer && i < count && s.complete && !features; ++i) {
        if (!content_budget(&s, 4096) || obor_pak_stream_seek(fp, entries[i].start, SEEK_SET) ||
            obor_pak_stream_read(buffer, 1, entries[i].size, fp) != entries[i].size) { s.complete = false; break; }
        if (content_script_ncc(&s, buffer, entries[i].size)) features = OBOR_PROFILE_NCC_8023;
    }
    free(buffer);
    obor_pak_stream_close(fp);
    return features;
}
#endif
