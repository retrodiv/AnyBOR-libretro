# AnyBOR player

A small frontend that runs AnyBOR without a libretro frontend installed. It
loads the same core file that RetroArch loads (`anybor_libretro.so`, `.dll` or
`.dylib`) and gives it a window, sound and controllers through SDL 3.

This is the first phase: play a game, save and load states, use up to four
controllers. There is no options menu, input remapping or rewind yet.

## Build and run

The player needs SDL 3 development files (`pkg-config sdl3`) and a C11
compiler. From the repository root:

```sh
make                # the core
make player         # .build/player/anybor_player
make player-check   # scripted smoke test, no display or sound card needed
```

Put the core file in the same folder as the player, or pass `--core FILE`.
The core is loaded once from a file and stays loaded while games change; it is
never linked into the player.

```sh
.build/player/anybor_player --core ./anybor_libretro.so /path/to/game.pak
```

A game file can also be dropped on the window. `--help` lists every option.

| Key | Action |
| --- | --- |
| Arrows | Move |
| A / S / D | Attack / Jump / Special |
| Q / W / E | Attack 2 / 3 / 4 |
| Enter | Start / Pause |
| Right Shift | Insert Coin |
| Escape | Menu / Quit (the game's own menu) |
| F12 | Screenshot |
| F2 / F4 | Save / load state |
| F6 / F7 | Previous / next state slot (0-9) |
| F5 | Reset |
| F11, Alt+Enter | Fullscreen |

Controllers take ports 1 to 4 in the order they are connected; the keyboard
always plays on port 1. Buttons follow the libretro pad that the core
describes in [docs/ANYBOR.md](../docs/ANYBOR.md).

## Data

`--data-dir DIR` selects where the player keeps its files; by default it is
the per-user application folder SDL reports.

| Path | Content |
| --- | --- |
| `options.cfg` | Core options, one `key = "value"` per line |
| `system/` | The libretro system directory |
| `saves/` | The libretro save directory (the core's saves, logs, screenshots) |
| `states/` | Save states, `<game file>.state<slot>` |

Core options are read from `options.cfg`, then from each `--option KEY=VALUE`,
before a game loads. `--list-options` prints the keys and values the core
declares. A value the core does not list is refused.

A state file holds the captured bytes and their length. It is written to a
temporary file, flushed and moved into place, so an earlier state survives a
failed save. A state belongs to the exact core build that wrote it: when the
core rejects one, the player says so and keeps the file.

## Layout

| File | Role |
| --- | --- |
| `player_session.c` | The libretro session: loads the core, answers its environment calls, owns every call into it. No SDL. |
| `player_options.c` | The version 2 core options: definitions, values, visibility, the options file. |
| `player_os.c` | Files, directories, dynamic loading and the application path, per operating system. |
| `player_platform.h` | Window, audio, input and timing as the player sees them. |
| `player_platform_sdl3.c` | That layer on SDL 3; the only file that includes SDL. |
| `player_main.c` | The interactive player: command line, hotkeys, pacing. |
| `tests/session_smoke.c` | A scripted host for the session code alone. |
| `tests/window_keys.sh` | The real window driven by key presses on a virtual X11 display. |

The session has no window, sound or input of its own, so a test and another
presentation layer can drive it. It runs on one thread: the thread that opens
it makes every call into the core, and the host callbacks run on it. Audio is
pushed to an SDL stream from that thread; there is no audio callback. A
shutdown, reset or new game asked from inside a callback is carried out after
the current call into the core returns.

The loop is paced by one clock, the core's frame rate against a monotonic
counter, with the display's own wait switched off. The audio queue holds at
most 120 ms; it is cleared when a game or a state loads, when the timing
changes and after a stall.

## Smoke test

`make player-check` runs the session code and the player against a core file:

1. With a file that is not a game: the core must accept it, show its error
   screen, keep running, refuse a state without leaving a file, change game and
   shut down on request.
2. With `PLAYER_CONTENT=/path/to/game`: the game must become playable, produce
   audio, save a state and load it again; a damaged state file must be refused
   and kept.

The player itself runs with SDL's dummy video and audio drivers and saves the
last picture it presented. `CORE=FILE` selects the core to test.

`tests/window_keys.sh PLAYER CORE CONTENT OUTPUT_DIR` goes one step further on
a machine without a screen: it opens the real window on an Xvfb display, sends
key presses with xdotool (Start, save and load state, slot change, fullscreen)
and saves a screenshot after each step for a person to look at. It needs a
game and an SDL 3 built with X11, so it is not part of `make player-check`.
