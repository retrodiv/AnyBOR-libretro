# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026 Vanni Brutto
#
# The player: a small frontend that loads the AnyBOR core from a file.
# Run from the repository root as `make player` or `make player-check`.
# SDL 3 is found with pkg-config; everything is written under .build/player.

CC ?= cc
PKG_CONFIG ?= pkg-config
OUT ?= ../.build/player
UNAME := $(shell uname -s 2>/dev/null)

WARNINGS = -Wall -Wextra -Wpedantic -Wshadow -Wstrict-prototypes -Wmissing-prototypes
PLAYER_CFLAGS = -std=c11 -O2 -g $(WARNINGS) -I. -I../src/third_party $(CPPFLAGS) $(CFLAGS)
SESSION = player_session.c player_options.c player_os.c
HEADERS = $(wildcard *.h)

ifneq (,$(findstring MINGW,$(UNAME))$(findstring MSYS,$(UNAME))$(filter Windows_NT,$(OS)))
EXE = .exe
CORE_FILE = anybor_libretro.dll
SYSTEM_LIBS =
else ifeq ($(UNAME),Darwin)
EXE =
CORE_FILE = anybor_libretro.dylib
SYSTEM_LIBS = -lpthread
else
EXE =
CORE_FILE = anybor_libretro.so
PLAYER_CFLAGS += -D_DEFAULT_SOURCE
SYSTEM_LIBS = -ldl -lpthread
endif

SDL_CFLAGS = $(shell $(PKG_CONFIG) --cflags sdl3)
SDL_LIBS = $(shell $(PKG_CONFIG) --libs sdl3)

player: $(OUT)/anybor_player$(EXE)

$(OUT)/anybor_player$(EXE): player_main.c player_platform_sdl3.c $(SESSION) $(HEADERS)
	@$(PKG_CONFIG) --exists sdl3 || { echo "SDL 3 development files are required (pkg-config sdl3)"; exit 1; }
	@mkdir -p $(OUT)
	$(CC) $(PLAYER_CFLAGS) $(SDL_CFLAGS) player_main.c player_platform_sdl3.c $(SESSION) \
		-o $@ $(LDFLAGS) $(SDL_LIBS) $(SYSTEM_LIBS)

# The session code alone, without SDL: what a scripted test links.
$(OUT)/session_smoke$(EXE): tests/session_smoke.c $(SESSION) $(HEADERS)
	@mkdir -p $(OUT)
	$(CC) $(PLAYER_CFLAGS) tests/session_smoke.c $(SESSION) -o $@ $(LDFLAGS) $(SYSTEM_LIBS)

session-smoke: $(OUT)/session_smoke$(EXE)

# Scripted smoke test against a core file, without a display or a sound card.
# CORE defaults to the core built in the repository root. An unreadable file
# always runs: it must end on the core's error screen and still obey every
# request. PLAYER_CONTENT=/path/to/game adds a playable run with audio and a
# state round trip.
CORE ?= ../$(CORE_FILE)
CHECK = $(OUT)/check
PLAYER_CONTENT ?=

check: player session-smoke
	@test -f "$(CORE)" || { echo "No core at $(CORE): build it first or pass CORE=..."; exit 1; }
	rm -rf $(CHECK)
	mkdir -p $(CHECK)
	printf 'not a game' > $(CHECK)/unreadable.pak
	$(OUT)/session_smoke$(EXE) "$(CORE)" $(CHECK)/unreadable.pak $(CHECK)/session 300
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy $(OUT)/anybor_player$(EXE) --core "$(CORE)" \
		--data-dir $(CHECK)/player --frames 300 --snapshot $(CHECK)/unreadable.bmp $(CHECK)/unreadable.pak
	test -s $(CHECK)/unreadable.bmp
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy $(OUT)/anybor_player$(EXE) --core "$(CORE)" \
		--data-dir $(CHECK)/player --frames 60
ifneq ($(PLAYER_CONTENT),)
	$(OUT)/session_smoke$(EXE) "$(CORE)" "$(PLAYER_CONTENT)" $(CHECK)/session-content 600 180
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy $(OUT)/anybor_player$(EXE) --core "$(CORE)" \
		--data-dir $(CHECK)/player --frames 1800 --snapshot $(CHECK)/content.bmp "$(PLAYER_CONTENT)"
	test -s $(CHECK)/content.bmp
endif
	@echo "Player smoke test: OK"

clean:
	rm -rf $(OUT)

.PHONY: player session-smoke check clean
