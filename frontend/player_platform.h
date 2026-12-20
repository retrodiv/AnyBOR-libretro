/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */
#ifndef PLAYER_PLATFORM_H
#define PLAYER_PLATFORM_H

/* Window, audio, input and timing. The player above this header does not
 * know which library implements it; player_platform_sdl3.c is the only
 * implementation today. Every function is called from the session thread. */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum player_command {
    PLAYER_COMMAND_NONE,
    PLAYER_COMMAND_QUIT,
    PLAYER_COMMAND_SAVE_STATE,
    PLAYER_COMMAND_LOAD_STATE,
    PLAYER_COMMAND_NEXT_SLOT,
    PLAYER_COMMAND_PREVIOUS_SLOT,
    PLAYER_COMMAND_RESET,
    PLAYER_COMMAND_FULLSCREEN,
    PLAYER_COMMAND_OPEN            /* a file was dropped on the window */
} player_command;

bool player_platform_open(const char *title, bool fullscreen, char *error, size_t error_size);
void player_platform_close(void);

/* A directory the user can write to, for options, saves and states. */
bool player_platform_data_dir(char *out, size_t size);

/* Handle window and device events. Returns one command at a time; call until
 * PLAYER_COMMAND_NONE. `path` receives the file of PLAYER_COMMAND_OPEN. */
player_command player_platform_command(char *path, size_t path_size);

/* Sample the devices once; player_platform_button() answers from that sample. */
void player_platform_poll(void);
bool player_platform_button(unsigned port, unsigned joypad_id);
bool player_platform_rumble(unsigned port, bool strong, uint16_t strength);

/* Picture: the shape it is shown in, then its pixels, then one present per
 * loop turn. A frame with pixels == NULL keeps the previous one. */
void player_platform_shape(float aspect, unsigned quarter_turns);
void player_platform_frame(const void *pixels, unsigned width, unsigned height, size_t pitch);
void player_platform_present(void);
void player_platform_message(const char *text, unsigned milliseconds, bool error);
void player_platform_fullscreen_toggle(void);
/* Save what the next present shows as a BMP file; for scripted runs. */
void player_platform_snapshot(const char *path);

/* Audio: interleaved stereo S16. The queue never holds more than a fixed
 * duration; frames that would exceed it are dropped. */
bool player_platform_audio_rate(double sample_rate);
void player_platform_audio_queue(const int16_t *frames, size_t count);
void player_platform_audio_clear(void);

/* The pacing clock: nanoseconds from a monotonic source. */
uint64_t player_platform_now(void);
void player_platform_sleep_until(uint64_t deadline);

#endif
