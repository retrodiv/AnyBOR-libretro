#!/bin/sh
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Vanni Brutto
#
# Drive the player through a real window with keys sent from outside.
#
#   window_keys.sh PLAYER CORE CONTENT OUTPUT_DIR
#
# The session smoke test never opens a window and never presses a key. This
# script does both on a machine without a screen: Xvfb provides an X11 display,
# xdotool sends key presses through the XTEST extension (the same path as a
# physical keyboard) and ffmpeg grabs the screen after each step.
#
# What it checks by itself: the player is still running at the end, F2 wrote a
# state file, and loading an empty slot did not remove it. Whether the
# pictures show what they should is for a person to judge: look at the PNG
# files in OUTPUT_DIR, which are numbered in the order of the steps below.
#
# CONTENT must be a game that reaches its title within TITLE_SECONDS and
# reacts to Start. Needs Xvfb, xdotool, ffmpeg and an SDL 3 built with X11.

set -u

if [ $# -ne 4 ]; then
    echo "usage: $0 PLAYER CORE CONTENT OUTPUT_DIR" >&2
    exit 2
fi
PLAYER=$1
CORE=$2
CONTENT=$3
OUTPUT=$4

DISPLAY_NUMBER=${DISPLAY_NUMBER:-99}
SCREEN=1280x800
# Time the game needs to load and show its title.
TITLE_SECONDS=${TITLE_SECONDS:-30}
# A key is held long enough to be seen by several frames of the game.
KEY_HOLD_SECONDS=0.15

for tool in Xvfb xdotool ffmpeg; do
    command -v "$tool" >/dev/null || { echo "$tool is required" >&2; exit 2; }
done

mkdir -p "$OUTPUT"
export DISPLAY=":$DISPLAY_NUMBER"
Xvfb "$DISPLAY" -screen 0 "${SCREEN}x24" >/dev/null 2>&1 &
XVFB_PID=$!
sleep 2

SDL_VIDEODRIVER=x11 SDL_AUDIODRIVER=dummy "$PLAYER" --core "$CORE" \
    --data-dir "$OUTPUT/data" "$CONTENT" 2>"$OUTPUT/player.log" &
PLAYER_PID=$!

# Save the whole screen as OUTPUT/<name>.png.
screenshot() {
    ffmpeg -v error -y -f x11grab -video_size "$SCREEN" -i "$DISPLAY" -frames:v 1 "$OUTPUT/$1.png"
}

# Press and release one key, then give the player time to react.
press() {
    xdotool keydown "$1"
    sleep "$KEY_HOLD_SECONDS"
    xdotool keyup "$1"
    sleep 0.3
}

failures=0
expect() {
    if eval "$1"; then echo "ok: $2"; else echo "FAILED: $2"; failures=$((failures + 1)); fi
}

# Without a window manager the keyboard follows the pointer.
sleep 4
xdotool mousemove 400 300
sleep "$TITLE_SECONDS"
screenshot 1_title

press Return                    # Start: leave the title
sleep 3
screenshot 2_after_start
press Return                    # Start again: confirm whatever came next
sleep 4
screenshot 3_after_second_start

press F2                        # save state, slot 0
sleep 3
expect 'ls "$OUTPUT"/data/states/*.state0 >/dev/null 2>&1' "F2 wrote a state file for slot 0"
xdotool keydown Right           # change what is on screen after the save
sleep 3
xdotool keyup Right
press Return
sleep 2
screenshot 4_after_the_save
press F4                        # load state: the picture goes back
sleep 2
screenshot 5_state_loaded

press F7                        # slot 1, which holds nothing
press F4
sleep 1
screenshot 6_empty_slot_message
expect 'ls "$OUTPUT"/data/states/*.state0 >/dev/null 2>&1' "the saved state is still there"

press F11                       # fullscreen
sleep 2
screenshot 7_fullscreen

expect 'kill -0 "$PLAYER_PID" 2>/dev/null' "the player is still running"
kill "$PLAYER_PID" 2>/dev/null
kill "$XVFB_PID" 2>/dev/null
echo "Screenshots are in $OUTPUT; $failures check(s) failed"
[ "$failures" -eq 0 ]
