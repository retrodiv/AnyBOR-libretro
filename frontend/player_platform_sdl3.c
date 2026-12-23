/* SPDX-License-Identifier: BSD-3-Clause
 * Copyright (c) 2026 Vanni Brutto */

/* The platform layer on SDL 3. Nothing outside this file includes SDL. */

#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>

#include <stdio.h>
#include <string.h>

#include "libretro.h"
#include "player_main.h"
#include "player_platform.h"

#define PORTS 4
/* libretro numbers the joypad buttons 0 (B) to 15 (R3). */
#define BUTTONS (RETRO_DEVICE_ID_JOYPAD_R3 + 1)

#define WINDOW_WIDTH 960
#define WINDOW_HEIGHT 720
#define DEFAULT_ASPECT (4.0f / 3.0f)

/* The most audio that may wait in the queue. More would be heard as delay;
 * less risks gaps when a frame takes longer than usual. */
#define AUDIO_QUEUE_MS 120
#define AUDIO_CHANNELS 2
#define AUDIO_BYTES_PER_FRAME (AUDIO_CHANNELS * (int)sizeof(int16_t))
#define AUDIO_MIN_RATE 8000
#define AUDIO_MAX_RATE 192000

/* Analog controls count as held past these values (the axis range is 32767).
 * The core reads digital buttons only. */
#define TRIGGER_HELD 12000
#define STICK_HELD 16000
/* libretro keeps a rumble level until it is changed; SDL wants a duration. */
#define RUMBLE_UNTIL_CHANGED_MS 0xFFFFFFFFu

/* On-screen messages use SDL's built-in 8x8 font, enlarged on big windows. */
#define MESSAGE_COLUMNS 76
#define MESSAGE_MIN_COLUMNS 8
#define MESSAGE_LINE_SPACING 2.0f
#define MESSAGE_MARGIN 4.0f
#define MESSAGE_SCALE_STEP 360
#define MESSAGE_BACKGROUND_ALPHA 200

#define PENDING_COMMANDS 8

/* Everything the layer owns. There is one window and one audio device, so
 * one instance. */
static struct {
    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Texture *texture;
    int texture_width, texture_height;
    float aspect;
    unsigned quarter_turns;
    bool have_picture;

    SDL_AudioStream *audio;
    int audio_rate;

    SDL_Gamepad *pad[PORTS];
    SDL_JoystickID pad_id[PORTS];
    uint16_t rumble[PORTS][2];     /* strong motor, weak motor */
    uint32_t held[PORTS];          /* one bit per joypad id, sampled by poll */

    char message[512];
    uint64_t message_until;        /* SDL ticks; 0: until replaced */
    bool message_error;

    char dropped_file[4096];       /* path of the pending PLAYER_COMMAND_OPEN */
    char snapshot_file[4096];      /* empty: no snapshot requested */
    player_command pending[PENDING_COMMANDS];
    unsigned pending_count;
} platform;

/* Keyboard keys of port 0, in joypad id order. */
static const SDL_Scancode keyboard[BUTTONS] = {
    [RETRO_DEVICE_ID_JOYPAD_B] = SDL_SCANCODE_S,
    [RETRO_DEVICE_ID_JOYPAD_Y] = SDL_SCANCODE_A,
    [RETRO_DEVICE_ID_JOYPAD_SELECT] = SDL_SCANCODE_RSHIFT,
    [RETRO_DEVICE_ID_JOYPAD_START] = SDL_SCANCODE_RETURN,
    [RETRO_DEVICE_ID_JOYPAD_UP] = SDL_SCANCODE_UP,
    [RETRO_DEVICE_ID_JOYPAD_DOWN] = SDL_SCANCODE_DOWN,
    [RETRO_DEVICE_ID_JOYPAD_LEFT] = SDL_SCANCODE_LEFT,
    [RETRO_DEVICE_ID_JOYPAD_RIGHT] = SDL_SCANCODE_RIGHT,
    [RETRO_DEVICE_ID_JOYPAD_A] = SDL_SCANCODE_D,
    [RETRO_DEVICE_ID_JOYPAD_X] = SDL_SCANCODE_Q,
    [RETRO_DEVICE_ID_JOYPAD_L] = SDL_SCANCODE_W,
    [RETRO_DEVICE_ID_JOYPAD_R] = SDL_SCANCODE_E,
    [RETRO_DEVICE_ID_JOYPAD_L2] = SDL_SCANCODE_ESCAPE,
    [RETRO_DEVICE_ID_JOYPAD_R2] = SDL_SCANCODE_F12,
};

/* libretro names the face buttons by their place on a SNES pad. */
static const SDL_GamepadButton pad_button[BUTTONS] = {
    [RETRO_DEVICE_ID_JOYPAD_B] = SDL_GAMEPAD_BUTTON_SOUTH,
    [RETRO_DEVICE_ID_JOYPAD_Y] = SDL_GAMEPAD_BUTTON_WEST,
    [RETRO_DEVICE_ID_JOYPAD_SELECT] = SDL_GAMEPAD_BUTTON_BACK,
    [RETRO_DEVICE_ID_JOYPAD_START] = SDL_GAMEPAD_BUTTON_START,
    [RETRO_DEVICE_ID_JOYPAD_UP] = SDL_GAMEPAD_BUTTON_DPAD_UP,
    [RETRO_DEVICE_ID_JOYPAD_DOWN] = SDL_GAMEPAD_BUTTON_DPAD_DOWN,
    [RETRO_DEVICE_ID_JOYPAD_LEFT] = SDL_GAMEPAD_BUTTON_DPAD_LEFT,
    [RETRO_DEVICE_ID_JOYPAD_RIGHT] = SDL_GAMEPAD_BUTTON_DPAD_RIGHT,
    [RETRO_DEVICE_ID_JOYPAD_A] = SDL_GAMEPAD_BUTTON_EAST,
    [RETRO_DEVICE_ID_JOYPAD_X] = SDL_GAMEPAD_BUTTON_NORTH,
    [RETRO_DEVICE_ID_JOYPAD_L] = SDL_GAMEPAD_BUTTON_LEFT_SHOULDER,
    [RETRO_DEVICE_ID_JOYPAD_R] = SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER,
    [RETRO_DEVICE_ID_JOYPAD_L2] = SDL_GAMEPAD_BUTTON_INVALID,
    [RETRO_DEVICE_ID_JOYPAD_R2] = SDL_GAMEPAD_BUTTON_INVALID,
    [RETRO_DEVICE_ID_JOYPAD_L3] = SDL_GAMEPAD_BUTTON_LEFT_STICK,
    [RETRO_DEVICE_ID_JOYPAD_R3] = SDL_GAMEPAD_BUTTON_RIGHT_STICK,
};

/* SDL_main.h turns this into the entry point of each system and, on Windows,
 * hands over the command line as UTF-8. */
int main(int argc, char **argv) { return player_main(argc, argv); }

bool player_platform_open(const char *title, bool fullscreen, char *error, size_t error_size)
{
    memset(&platform, 0, sizeof(platform));
    platform.aspect = DEFAULT_ASPECT;
    SDL_SetAppMetadata("AnyBOR player", NULL, NULL);
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMEPAD)) {
        snprintf(error, error_size, "SDL: %s", SDL_GetError());
        return false;
    }
    SDL_WindowFlags flags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_HIGH_PIXEL_DENSITY |
                            (fullscreen ? SDL_WINDOW_FULLSCREEN : 0);
    if (!SDL_CreateWindowAndRenderer(title, WINDOW_WIDTH, WINDOW_HEIGHT, flags,
                                     &platform.window, &platform.renderer)) {
        snprintf(error, error_size, "SDL: %s", SDL_GetError());
        SDL_Quit();
        return false;
    }
    /* The loop is paced by its own clock; a second wait on the display's
     * refresh would make the two drift against each other. */
    SDL_SetRenderVSync(platform.renderer, 0);
    return true;
}

void player_platform_close(void)
{
    for (unsigned port = 0; port < PORTS; ++port)
        if (platform.pad[port]) SDL_CloseGamepad(platform.pad[port]);
    if (platform.audio) SDL_DestroyAudioStream(platform.audio);
    if (platform.texture) SDL_DestroyTexture(platform.texture);
    if (platform.renderer) SDL_DestroyRenderer(platform.renderer);
    if (platform.window) SDL_DestroyWindow(platform.window);
    memset(&platform, 0, sizeof(platform));
    SDL_Quit();
}

bool player_platform_data_dir(char *out, size_t size)
{
    char *path = SDL_GetPrefPath("AnyBOR", "player");
    bool ok = path && strlen(path) < size;
    if (ok) memcpy(out, path, strlen(path) + 1);
    SDL_free(path);
    return ok;
}

/* Keep a command for player_platform_command() to hand out. A full list
 * drops the newest: eight commands in one turn of the loop is a stuck key. */
static void add_command(player_command command)
{
    if (platform.pending_count < PENDING_COMMANDS) platform.pending[platform.pending_count++] = command;
}

/* A controller takes the first free port and keeps it until unplugged, so
 * the other players do not move when one disconnects. */
static void pad_added(SDL_JoystickID id)
{
    for (unsigned port = 0; port < PORTS; ++port)
        if (platform.pad[port] && platform.pad_id[port] == id) return;
    for (unsigned port = 0; port < PORTS; ++port) {
        if (platform.pad[port]) continue;
        platform.pad[port] = SDL_OpenGamepad(id);
        platform.pad_id[port] = id;
        return;
    }
}

/* Free the port of an unplugged controller. */
static void pad_removed(SDL_JoystickID id)
{
    for (unsigned port = 0; port < PORTS; ++port) {
        if (!platform.pad[port] || platform.pad_id[port] != id) continue;
        SDL_CloseGamepad(platform.pad[port]);
        platform.pad[port] = NULL;
        platform.rumble[port][0] = platform.rumble[port][1] = 0;
    }
}

player_command player_platform_command(char *path, size_t path_size)
{
    SDL_Event event;
    /* Translate events until one of them produces a command. */
    while (!platform.pending_count && SDL_PollEvent(&event)) {
        switch (event.type) {
        case SDL_EVENT_QUIT:
        case SDL_EVENT_WINDOW_CLOSE_REQUESTED:
            add_command(PLAYER_COMMAND_QUIT);
            break;
        case SDL_EVENT_GAMEPAD_ADDED:
            pad_added(event.gdevice.which);
            break;
        case SDL_EVENT_GAMEPAD_REMOVED:
            pad_removed(event.gdevice.which);
            break;
        case SDL_EVENT_DROP_FILE:
            if (event.drop.data && strlen(event.drop.data) < sizeof(platform.dropped_file)) {
                memcpy(platform.dropped_file, event.drop.data, strlen(event.drop.data) + 1);
                add_command(PLAYER_COMMAND_OPEN);
            }
            break;
        case SDL_EVENT_KEY_DOWN:
            /* A held key repeats; a command runs once per press. */
            if (event.key.repeat) break;
            switch (event.key.scancode) {
            case SDL_SCANCODE_F2: add_command(PLAYER_COMMAND_SAVE_STATE); break;
            case SDL_SCANCODE_F4: add_command(PLAYER_COMMAND_LOAD_STATE); break;
            case SDL_SCANCODE_F5: add_command(PLAYER_COMMAND_RESET); break;
            case SDL_SCANCODE_F6: add_command(PLAYER_COMMAND_PREVIOUS_SLOT); break;
            case SDL_SCANCODE_F7: add_command(PLAYER_COMMAND_NEXT_SLOT); break;
            case SDL_SCANCODE_F11: add_command(PLAYER_COMMAND_FULLSCREEN); break;
            case SDL_SCANCODE_RETURN:
                if (event.key.mod & SDL_KMOD_ALT) add_command(PLAYER_COMMAND_FULLSCREEN);
                break;
            default: break;
            }
            break;
        default: break;
        }
    }
    if (!platform.pending_count) return PLAYER_COMMAND_NONE;
    /* Hand out the oldest command and close the gap. */
    player_command command = platform.pending[0];
    memmove(platform.pending, platform.pending + 1, --platform.pending_count * sizeof(*platform.pending));
    if (command == PLAYER_COMMAND_OPEN) snprintf(path, path_size, "%s", platform.dropped_file);
    return command;
}

void player_platform_poll(void)
{
    /* A button is held when its key or its controller button is. Port 0 has
     * both; the other ports have a controller only. */
    const bool *keys = SDL_GetKeyboardState(NULL);
    bool alt = (SDL_GetModState() & SDL_KMOD_ALT) != 0;
    for (unsigned port = 0; port < PORTS; ++port) {
        uint32_t held = 0;
        SDL_Gamepad *pad = platform.pad[port];
        for (unsigned id = 0; id < BUTTONS; ++id) {
            bool down = false;
            /* Alt+Enter belongs to the window, not to Start. */
            if (!port && keyboard[id] != SDL_SCANCODE_UNKNOWN && keys[keyboard[id]] &&
                !(alt && keyboard[id] == SDL_SCANCODE_RETURN))
                down = true;
            bool on_pad = pad_button[id] != SDL_GAMEPAD_BUTTON_INVALID;
            if (pad && on_pad && SDL_GetGamepadButton(pad, pad_button[id])) down = true;
            if (down) held |= 1u << id;
        }
        if (pad) {
            /* The left stick doubles as the directional pad, and the
             * analog triggers as the L2 and R2 buttons. */
            int x = SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_LEFTX);
            int y = SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_LEFTY);
            if (x < -STICK_HELD) held |= 1u << RETRO_DEVICE_ID_JOYPAD_LEFT;
            if (x > STICK_HELD) held |= 1u << RETRO_DEVICE_ID_JOYPAD_RIGHT;
            if (y < -STICK_HELD) held |= 1u << RETRO_DEVICE_ID_JOYPAD_UP;
            if (y > STICK_HELD) held |= 1u << RETRO_DEVICE_ID_JOYPAD_DOWN;
            if (SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_LEFT_TRIGGER) > TRIGGER_HELD)
                held |= 1u << RETRO_DEVICE_ID_JOYPAD_L2;
            if (SDL_GetGamepadAxis(pad, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER) > TRIGGER_HELD)
                held |= 1u << RETRO_DEVICE_ID_JOYPAD_R2;
        }
        platform.held[port] = held;
    }
}

bool player_platform_button(unsigned port, unsigned joypad_id)
{
    return port < PORTS && joypad_id < BUTTONS && (platform.held[port] >> joypad_id & 1u);
}

bool player_platform_rumble(unsigned port, bool strong, uint16_t strength)
{
    if (port >= PORTS || !platform.pad[port]) return false;
    platform.rumble[port][strong ? 0 : 1] = strength;
    /* SDL sets both motors at once, so the other motor's level is repeated. */
    return SDL_RumbleGamepad(platform.pad[port], platform.rumble[port][0], platform.rumble[port][1],
                             RUMBLE_UNTIL_CHANGED_MS);
}

void player_platform_shape(float aspect, unsigned quarter_turns)
{
    if (aspect > 0.0f) platform.aspect = aspect;
    platform.quarter_turns = quarter_turns & 3u;
}

void player_platform_frame(const void *pixels, unsigned width, unsigned height, size_t pitch)
{
    if (!pixels || !width || !height) return;
    /* The core can change its picture size at any time (another level, the
     * error screen): the texture follows the size of each frame. */
    if (!platform.texture || platform.texture_width != (int)width || platform.texture_height != (int)height) {
        if (platform.texture) SDL_DestroyTexture(platform.texture);
        platform.texture = SDL_CreateTexture(platform.renderer, SDL_PIXELFORMAT_XRGB8888,
                                             SDL_TEXTUREACCESS_STREAMING,
                                      (int)width, (int)height);
        platform.texture_width = (int)width;
        platform.texture_height = (int)height;
        platform.have_picture = false;
        if (!platform.texture) return;
        /* Pixel art: no smoothing when enlarged. */
        SDL_SetTextureScaleMode(platform.texture, SDL_SCALEMODE_NEAREST);
        SDL_SetTextureBlendMode(platform.texture, SDL_BLENDMODE_NONE);
    }
    /* The pitch tells SDL where each row starts; padding is skipped. */
    platform.have_picture = SDL_UpdateTexture(platform.texture, NULL, pixels, (int)pitch);
}

/* Draw the current message in a dark box at the bottom left, wrapped to the
 * window's width, and forget it once its time has passed. */
static void draw_message(int output_width, int output_height)
{
    if (!platform.message[0]) return;
    if (platform.message_until && SDL_GetTicks() >= platform.message_until) {
        platform.message[0] = 0;
        return;
    }
    /* Whole-number enlargement keeps the 8x8 font sharp: x2 from 720 lines. */
    int enlargement = output_height / MESSAGE_SCALE_STEP;
    float scale = enlargement >= 2 ? (float)enlargement : 1.0f;
    float character = (float)SDL_DEBUG_TEXT_FONT_CHARACTER_SIZE;
    /* How many characters fit on a line, leaving one at each side. */
    int columns = (int)((float)output_width / (scale * character)) - 2;
    if (columns > MESSAGE_COLUMNS) columns = MESSAGE_COLUMNS;
    if (columns < MESSAGE_MIN_COLUMNS) return;
    size_t length = strlen(platform.message);
    int lines = (int)((length + (size_t)columns - 1) / (size_t)columns);
    float line_height = character + MESSAGE_LINE_SPACING;
    /* From here coordinates are in enlarged units. */
    SDL_SetRenderScale(platform.renderer, scale, scale);
    SDL_FRect box = {MESSAGE_MARGIN,
                     (float)output_height / scale - 2.0f * MESSAGE_MARGIN - line_height * (float)lines,
                     (float)(columns + 1) * character,
                     line_height * (float)lines + MESSAGE_MARGIN};
    SDL_SetRenderDrawBlendMode(platform.renderer, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(platform.renderer, 0, 0, 0, MESSAGE_BACKGROUND_ALPHA);
    SDL_RenderFillRect(platform.renderer, &box);
    if (platform.message_error) SDL_SetRenderDrawColor(platform.renderer, 255, 120, 110, 255);
    else SDL_SetRenderDrawColor(platform.renderer, 255, 255, 255, 255);
    for (int line = 0; line < lines; ++line) {
        char text[MESSAGE_COLUMNS + 1];
        snprintf(text, (size_t)columns + 1, "%s", platform.message + (size_t)line * (size_t)columns);
        SDL_RenderDebugText(platform.renderer, box.x + MESSAGE_MARGIN,
                            box.y + MESSAGE_MARGIN - 1.0f + line_height * (float)line, text);
    }
    SDL_SetRenderScale(platform.renderer, 1.0f, 1.0f);
}

void player_platform_present(void)
{
    int width = 0, height = 0;
    SDL_GetCurrentRenderOutputSize(platform.renderer, &width, &height);
    SDL_SetRenderDrawColor(platform.renderer, 0, 0, 0, 255);
    SDL_RenderClear(platform.renderer);
    if (platform.texture && platform.have_picture && width > 0 && height > 0) {
        /* Fit the picture as it is seen, after rotation, into the window. */
        bool sideways = platform.quarter_turns & 1u;
        float seen = sideways ? 1.0f / platform.aspect : platform.aspect;
        float box_width = (float)width, box_height = (float)width / seen;
        if (box_height > (float)height) {
            box_height = (float)height;
            box_width = box_height * seen;
        }
        /* The rectangle is given before rotation, around the same centre. */
        float draw_width = sideways ? box_height : box_width;
        float draw_height = sideways ? box_width : box_height;
        SDL_FRect target = {((float)width - draw_width) / 2.0f, ((float)height - draw_height) / 2.0f,
                            draw_width, draw_height};
        /* libretro turns counter-clockwise, SDL clockwise. */
        SDL_RenderTextureRotated(platform.renderer, platform.texture, NULL, &target,
                                 -90.0 * (double)platform.quarter_turns, NULL, SDL_FLIP_NONE);
    }
    draw_message(width, height);
    if (platform.snapshot_file[0]) {
        /* Read back before presenting: afterwards the buffer is undefined. */
        SDL_Surface *surface = SDL_RenderReadPixels(platform.renderer, NULL);
        if (!surface || !SDL_SaveBMP(surface, platform.snapshot_file))
            fprintf(stderr, "Cannot save %s: %s\n", platform.snapshot_file, SDL_GetError());
        SDL_DestroySurface(surface);
        platform.snapshot_file[0] = 0;
    }
    SDL_RenderPresent(platform.renderer);
}

void player_platform_message(const char *text, unsigned milliseconds, bool error)
{
    snprintf(platform.message, sizeof(platform.message), "%s", text);
    /* The built-in font draws printable ASCII only. */
    for (char *character = platform.message; *character; ++character)
        if ((unsigned char)*character < 32 || (unsigned char)*character > 126) *character = ' ';
    platform.message_until = milliseconds ? SDL_GetTicks() + milliseconds : 0;
    platform.message_error = error;
}

void player_platform_snapshot(const char *path)
{
    snprintf(platform.snapshot_file, sizeof(platform.snapshot_file), "%s", path);
}

void player_platform_fullscreen_toggle(void)
{
    bool fullscreen = (SDL_GetWindowFlags(platform.window) & SDL_WINDOW_FULLSCREEN) != 0;
    SDL_SetWindowFullscreen(platform.window, !fullscreen);
}

bool player_platform_audio_rate(double sample_rate)
{
    int rate = (int)(sample_rate + 0.5);
    if (rate < AUDIO_MIN_RATE || rate > AUDIO_MAX_RATE) return false;
    /* The stream converts from the core's format to whatever the device plays. */
    SDL_AudioSpec spec = {SDL_AUDIO_S16, AUDIO_CHANNELS, rate};
    if (platform.audio) {
        /* The device stays open; only the format of what is queued changes. */
        bool changed = rate != platform.audio_rate;
        if (changed && !SDL_SetAudioStreamFormat(platform.audio, &spec, NULL)) return false;
        platform.audio_rate = rate;
        return true;
    }
    platform.audio = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, NULL, NULL);
    if (!platform.audio) return false;
    platform.audio_rate = rate;
    return SDL_ResumeAudioStreamDevice(platform.audio);
}

void player_platform_audio_queue(const int16_t *frames, size_t count)
{
    if (!platform.audio || !count) return;
    int limit = platform.audio_rate * AUDIO_BYTES_PER_FRAME / 1000 * AUDIO_QUEUE_MS;
    int room = limit - SDL_GetAudioStreamQueued(platform.audio);
    int bytes = (int)count * AUDIO_BYTES_PER_FRAME;
    /* Never past the limit: what does not fit is late audio and is dropped.
     * A partial fit is cut to whole frames so left and right stay aligned. */
    if (bytes > room) bytes = room > 0 ? room - room % AUDIO_BYTES_PER_FRAME : 0;
    if (bytes > 0) SDL_PutAudioStreamData(platform.audio, frames, bytes);
}

void player_platform_audio_clear(void)
{
    if (platform.audio) SDL_ClearAudioStream(platform.audio);
}

uint64_t player_platform_now(void) { return SDL_GetTicksNS(); }

void player_platform_sleep_until(uint64_t deadline)
{
    uint64_t now = SDL_GetTicksNS();
    if (deadline > now) SDL_DelayPrecise(deadline - now);
}
