# AnyBOR port modification record

Record updated: **2026-11-06**. Port maintainer: **retrodiv**
(<retrodiv@proton.me>).

AnyBOR offers selectable engine profiles through its libretro port.
The original engine work is credited to Senile Team, OpenBOR Team and the
contributors named in the retained sources. The port's own notices identify
its maintained code. Component terms remain as recorded in
[LICENSES.md](LICENSES.md), [PROVENANCE.md](PROVENANCE.md) and the engine licenses.

This catalogue describes the current differences from the **pinned OpenBOR
builds**, rather than comparing every engine to the latest upstream release.
It distinguishes integration features, compatibility choices, corrections and
source packaging. Adding a libretro feature does not imply that standalone
OpenBOR had a defect. [CHANGELOG.md](CHANGELOG.md) records release history;
this document records the resulting source delta.

The repository includes core-info capability and runtime notes, checked
source-only ZIP packaging, and publication and user guides in
[PUBLISHING.md](docs/PUBLISHING.md) and [ANYBOR.md](docs/ANYBOR.md). Binary release ZIPs carry the modification record
and documentation alongside their existing notices and receipts.

## Unavailable sprite images

Unavailable sprite images consume a queue slot only in profiles that enqueue
them. Drawing skips those sprite records without skipping queued primitives.
Available images retain native loading requests, queue order and draw methods.

## Sprite ownership cleanup

Sprite cleanup releases each owned sprite and filename once, followed by its
owning node and the alias map. Cleanup follows the owning list independently
of the number of shared references. The native release order, reset count and
retained map capacity are preserved.

## Queued script image release

A script sprite or screen freed after it was queued for drawing stays
allocated until no queued entry refers to it, so the queue draws the image the
script queued from intact memory. A loaded sprite's mask is released with it.
Handles that are not queued are released at once. A freed handle is invalid
for the script in either case.

## Jump effect creation

Unavailable jump effects leave the jump active without an effect callback.
Available effects retain their native placement, lifetime and callback order.
An unavailable optional held item leaves its parent entity active, with the
parent's creation callbacks preserved.

## Sprite map growth

Sprite maps retain their native capacity policy and existing entries during
growth. An unavailable expansion retains the previous storage and capacity
and reports the native loading error. Unrepresentable allocation extents
stop loading before a new allocation is attempted.

## Sprite node loading

Sprite loading checks allocation and reload availability before using the data.
An incomplete node releases its new resources while retaining existing owners.
Shared images retain the native filename lookup, center coordinates and map
indices. Cache requests for absent nodes leave the cache unchanged.

## Rendering colourmaps

Rendering preserves each profile's selected colourmap entry, including empty
entries, and its palette fallback. Model and table availability are checked
before lookup.

## Script streams

File streams retain each profile's capacity, slot reuse and lifetime across
level changes. Type and argument-count errors preserve native return values,
result clearing and diagnostics. Argument checks, buffer extents and allocation checks give
unavailable storage a defined result while retaining existing owners.
Initialized byte extents are independent of the native size field. Cursor-based
reads stay within that extent; append and save use the buffer base independently
of the stored cursor.
Loaded buffers pass through aligned local outputs before their pointer and size
are stored in native stream records. Native field offsets and callback results
are preserved.
Input files close after their bytes have been loaded and when buffer allocation
fails; the stream retains its native data and return values.
Fixed-cache line and argument results keep the native prefix and a defined
terminator. Argument queries preserve each profile's comment recognition,
numeric conversions and retained parser bytes.
For these profiles, append retains the native formatting and mode behavior,
checks output allocation and preserves the existing buffer when storage is
unavailable.

## Script save records

Script saves retain the selected profile's 32-bit record fields and defined
read/write traversal. Variable names remain owned by the live script table.
Valid cached strings and live references retain their values; unavailable
references and out-of-range table accesses receive a defined refusal.

## Script integer conversion

Script integers retain their native signed 32-bit values. Decimal conversion
truncates toward zero when the result is representable. Unavailable arguments
and non-representable decimal results return a defined refusal and preserve
the destination value.

## Script shared storage

Copied scripts retain their shared interpreter and any diagnostic comment until
the last reference ends. Local variables remain independent. Script replacement
preserves the native callback order and retains an existing comment when the
replacement supplies none.

## Record dates and file notices

The port includes an independently authored RISC-V LP64D
coroutine backend, Linux RISC-V build selection and Sv39-compatible fixed
module/arena addresses. Video allocation follows the presented raster,
reserving native bounds when CRT adjustment is disabled and composed bounds
when it is enabled. Larger output modes and live option changes grow the
reservation as needed; state restoration preserves it. Focused tests cover
register preservation, fault recovery, geometry changes, and exact restored output.
RISC-V protected-page tracking uses readable, non-executable data mappings
and the saved instruction pointer to distinguish writes from execution
faults without an access-kind register. It retains hot-page learning and
registered-worker dispatch, with user-emulated regression coverage.
The glibc recovery translation unit uses the ordinary nonlocal-jump entry
point: its fortified counterpart assumes one stack and can reject valid jumps
from a separately allocated coroutine. Thread ownership and guard lifetime
checks remain in place, with allocator and memory-fault regression cases.
This is confined to the Linux recovery file; other translation units retain
their toolchain hardening. Android, Windows and macOS retain their existing
jump implementation. The regression forces both relative stack positions
with Fortify enabled in the caller.

The 2026-09-11 review catalogued existing changes and added file notices and
source references. It is not an implementation date for those earlier changes.
The 6391 and 6412 compatibility changes were recorded on 2026-09-29.
Existing dated comments keep their own dates. Each retained, modified upstream
C/header file has a short AnyBOR notice before its existing contents, with
its scope and a link to this record. Generated `version.h` files identify
their generator instead. Unchanged upstream files do not acquire modification
claims. The notices do not replace original copyright or license blocks.

The file notices state the BSD-3-Clause grant for original AnyBOR work and
retrodiv's original modifications, and distinguish it from the
unchanged upstream licenses. The notice dossier retains the earlier combined BSD
notice and all third-party notices, including OpenBOR 3400's sale conditions.
The notices are documentation; they do not change engine behavior.

## Baselines and complete file inventories

See the [technical source baselines](docs/HISTORICAL_PROFILES.md#baselines-and-complete-file-inventories) for pinned revisions and complete per-file inventories.

## Platform integration

All engine source trees include `libretroport.h` through `source/globals.h` and expose
the platform/PNG helper declarations in `source/utils.c`. Thread-capable source trees also declare libretro thread, mutex and condition types in
`source/gamelib/threads.h`. Each inventory identifies the affected files.

The newest source tree places the player array in aligned storage. The PE linker otherwise
allocates its tentative common symbol at a four-byte boundary even though
compiled menu code reads it with a 16-byte SIMD operand.

The names of a script list are indexed by one open-addressed table of (hash,
node) slots, 8 at the first name and doubled when more than half are in use.
Nodes of the same name are found in the order they were added, so scripts get the
same answers. The design was contributed by zanac in
[pull request 36](https://github.com/retrodiv/AnyBOR-libretro/pull/36).

The platform implementation is shared under
[`src/port/libretro/`](src/port/libretro). It replaces standalone host backends
with frontend video, audio, controls and timing; its files are catalogued below.
Generated version headers preserve upstream version identities; frontend labels follow their published revision names. Each source tree uses the common build overlay.

The screenshot key is delivered to the engine and scripts read it. The
Screenshot Key Saves Images option (Off by default) decides whether pressing it
saves an image; Off makes the engine's screenshot function write nothing.

The video options menu shows Back on the line where the desktop original of each profile draws it, after Brightness, Gamma and Window Offset in their own lines. Selecting it returns to the options menu. The desktop rows that have no effect in a core are not drawn and the selector skips them.

The game settings files (`<game>.cfg` and `default.cfg`) are read and written in
the format of the original Windows build of the selected profile, so a file can
be exchanged in both directions. Key words hold that build's keyboard codes
(SDL 1.2 or SDL 2) for the first player's default keys and its joystick codes for
players 2 to 4; the engine keeps the core's codes in memory. A key without a
RetroPad button keeps its value in the file until the action is redefined. An
action the file leaves unbound stays unbound; from build 7123, a player 2 to 4
with no action bound, as those originals leave them, plays the default buttons.
Settings of the original's video output are preserved. Files with the core's
former button codes are recognised by their length and converted.

Builds 7369, 7391 and 8023-ncc-dev bind input devices, and their
`<game>.controls` and `default.controls` files are also read and written in the
original format: one record per device name. The records of the original's pads
give the first RetroPad ports their bindings, in the order of the file; the port
after them takes the keyboard record; the remaining ports use records named
`RetroPad 2` to `RetroPad 4`. Key words are translated through the default
bindings of each kind of device in that build. A key without a RetroPad button
keeps its value in the file until the action is redefined, and the records of
other devices are written back as they were. A button without a key of the
original is stored as a code that the original never reads as pressed. Files
with the core's former format are recognised by their header and converted.

`drawbox32` blends a large box of one colour through a table of the 256
levels of each channel, with the same pixels as the per-pixel loop. zanac
contributed this in
[pull request 34](https://github.com/retrodiv/AnyBOR-libretro/pull/34).

The same series has the `credits` player property that a script reads include,
in an arcade machine with `noshare`, the coins that wait for a player who has
not joined (`obor_arcade_held_credits`), from the 3741 engine on: build 3400
reads no property of a player without a character. zanac proposed this in
[issue 33](https://github.com/retrodiv/AnyBOR-libretro/issues/33).

The System Type option is read when content loads. Game-Defined (Game Console)
uses the engine's menu and game startup. Arcade Machine replaces the title's PRESS
START text with INSERT COIN while there are no credits and, with credits,
draws PRESS START one menu line above that row and the credit count one line
below it, admits Start only with a credit, sends Start
to the engine's New Game path (the mode menu, or the chosen mode) and back to
the title, and keeps the inserted credits in the engine's shared credits pool,
or per player when the game keeps credits separate, in place of the per-mode
credits value. Each coin adds the credits its Coins Per Credit price buys, and
coins towards a credit that costs more than one coin are counted per pool.
During play the status text of a player slot without a credit shows the
insert text in place of GAME OVER, on an arcade machine and with Allow
Inserting Coins On. Coin Slots Shared or Individual sets the engine's
`noshare` after reading the game's settings when coins are accepted. While coins are accepted and every
player is out, a coin restores the countdown the engine set and a button
press skips the rest of its current unit. A later selection within the same game charges only players who
join there. The engine's pause trigger in its frame update does not open the
pause menu; Start stays available to joining players, continue prompts and
game scripts. After reading levels.txt each engine hands the mode names to
the core, which declares one option value per mode.

The coin button is a core action read inside each engine's own frame update.
The Allow Inserting Coins option (Off by default) lets each coin add one credit
to the shared pool, or to the pressing player's credits when the game keeps
them separate, while a level is played, and keeps the continue countdown at its
full ten seconds when no credits are left. Off leaves both unchanged.
In an arcade machine a coin waits until the engine reads it, up to 99 per
player, and is part of a savestate; loading screens do not lose it.

The DIP Switches options are read when content loads. Lives and Credits replace the
per-mode values the engine reads when a game starts, which the join paths also
use; Infinite, the Health and Energy options and the Implacable March, Multihit
Glitch and Touch of Death options set the engine's own cheat state on or off
each frame and clear that cheat's menu entry, so the game's cheat menu lists
only the cheats the options leave alone. In engines where a game can write the
cheat flags (the global config command of the models list and the global config
script property), the options apply again right after each write, and the flags
the game writes are kept apart and handed to the core for the Game-Defined
labels. Infinite Credits chosen with
the Credits option makes the player slots and the continue prompt draw Free Play
in place of the credits text, and Infinite Lives chosen with the Lives option
keeps every joined player at 9 lives and draws 9; the game's own cheat keeps
the original display. Unlock All Secrets makes the
engine's completion counter read as many completions without storing it, which
unlocks locked modes, secret characters and unlockable backgrounds.

Every engine's log writer also hands the engine log text to the core's bounded
in-memory buffer, which the load-failure message and Forward Game Log read. The
File Logging option (On by default) decides whether the engine writes
`OpenBorLog.txt` and `ScriptLog.txt`; Off makes both writers return before
opening a file.

The Rumble core option follows the game's per-player vibration setting and its key setup row, or forces vibration on or off. The video adapter applies the original OpenGL colour curve to supported true-colour frames. Indexed palettes retain their engine correction. On Windows, content and save paths use the Unicode filesystem APIs.

## Music buffer safety

`7071-music-buffer-null.patch` checks the music buffer before reading a sample.
It preserves the existing sample carryover, volume scaling and channel state.

## Loading screen presentation

`loading-progress.patch` lets `update_loading` repaint when the actual
model/level progress crosses an integer percentage. Resource loading can do
substantial work without advancing the emulated frame clock; progress breaks
that cycle while keeping scheduling deterministic. The original background,
font, loading script and bar renderer remain responsible for the image.

For packed content, `cooperative-model-preload.patch` returns control to the frontend after
each newly completed model within explicit model-list or level preparation,
including nested loads. It re-presents the last frame without repainting or
calling loading scripts again. A single model still finishes synchronously.
Ordinary scripted model loads outside those preparation phases retain their
existing scheduling. Save, load and prepared-state capture callbacks refuse the
intermediate preparation context before touching state buffers or engine
memory; state capacity stays available and normal states resume after cleanup.
Reset and unload discard the context. No content identity selects this path.
This is a save-state and rewind limitation: some games briefly preload models
with the player already on screen. Manual state operations can be refused and
rewind history can contain gaps until the enclosing preparation finishes.
Loose content still completes initial startup synchronously inside
`retro_load_game`; its boot waits do not return to the frontend between models.

A frontend that queues a rewind block despite a failed save callback may retain
a previous or uninitialized block during preparation. Core refusal preserves
the live engine; it does not guarantee the frontend discards that history entry.
Stock validation must keep rewind enabled through startup and level loading,
then check reverse playback and usable continuation after any rejected loads.

The shared coroutine returns its initial yield to the frontend and presents
that pending frame through `retro_run`. Later loading frames also run through
the ordinary video/audio callbacks. `anybor_loading.h` supplies the progress
comparison, and the internal engine ABI exposes resource initialization
completion. State capacity reserves use packed resource sizes and learned
peaks before frontend rewind allocation. Gameplay diagnostic timelines start
after initialization.

Packed-content preparation runs on a separate disposable libco stack, yielding
between I/O and integrity-check blocks. The startup artwork has a determinate
bar: existing reads, writes and integrity checks report processed bytes within
weighted preparation phases. This estimates total preparation work, not time
remaining; optional extraction, repairs and external programs prevent an exact
time percentage. Unmeasurable operations hold their position until they finish.
The meter never advances just because another frame is drawn, never goes
backwards between passes and reaches 100% only after successful preparation
and engine boot. It adds no content scan, payload read, buffer allocation or
extra coroutine yield; the existing 32 ms checkpoint interval is retained.
The engine then supplies its
native loading screen. Preparation has no game snapshot: the negotiated
`MUST_INITIALIZE` quirk covers this interval, while a nonzero capacity estimate
lets frontends reserve rewind. Cancellation resumes normal cleanup before
destroying the preparation stack. No game identity or decoding recipe is added.

An entry-state load uses the same startup artwork during the synchronous
restore. The bar tracks measured preparation work and the active engine's
startup model progress at existing yields. The last portion fills when the
state has been restored successfully.

## Darwin platform support

Darwin compilations enable `_DARWIN_C_SOURCE` before any system header is read.
This keeps `Dl_info` and `dladdr` visible even in port files that request a
POSIX namespace. The setting applies to every engine and the shared glue.

The macOS targets reuse OpenBOR's own `DARWIN` branches, which upstream kept
in `source/ramlib/ram.c` (mach memory queries instead of `sysinfo`) and in the
script-visible platform constant, but which the Linux-only conditionals around
them had disabled. `1300-darwin-platform.patch` extends those conditionals per
engine so the POSIX paths macOS also implements are compiled: case-insensitive
loose-file search and `isRawData()` in `source/gamelib/packfile.c`,
`O_BINARY`/`unistd.h` in `source/gamelib/packfile.h`, `dirent.h`,
`sys/stat.h` and the two-argument `mkdir` in `source/utils.c`, `stricmp` in
`source/gamelib/soundmix.c`, the PC video configuration in `openbor.c`, the
standard allocation declarations in `source/utils.c`,
`source/preprocessorlib/pp_parser.c` and `source/pnglib/savepng.c` where the
macOS SDK does not provide the glibc-only `<malloc.h>`, and the mach-based
memory queries in `source/ramlib/ram.c` plus 6391's out-of-memory diagnostic in
`source/utils.c`. Each engine's inventory links the affected files and
this topic.

Mach-O has no `objcopy`, no linker scripts and no `--wrap`, so the maintained
port supplies what those provided: [`macho_rewrite.py`](tools/macho_rewrite.py)
localizes one engine's symbols, renames its ABI entry points with the build
suffix and collects its zero-initialized statics into a single per-engine
section; the allocation and `fopen` entry points are defined by
[`anybor_alloc.c`](src/port/libretro/anybor_alloc.c) and
[`anybor_files.c`](src/port/libretro/anybor_files.c) so the glue keeps the system
allocator; segment discovery, the snapshot arena claim and the crash reporter's
module range use dyld through
[`anybor_macho.h`](src/port/libretro/anybor_macho.h) instead of `dl_iterate_phdr`.
The exported entry points are listed explicitly for `ld64` in
[`exports.macho`](src/glue/exports.macho). Because dyld can slide the image,
cross-process states may be refused when its address changes; the unsafe
pointer-guessing rebase path has been removed.

## Repeated weapon lists

The 8028 anchor already includes upstream's dynamically sized, ownership-aware weapon-list replacement; it requires no corresponding modification.

Builds 3842, 4086, 4432 and 6391 resize the model's weapon list
to fit each replacement `weapons` declaration. Borrowed lists are copied
into owned storage before replacement. Build 3400 uses a fixed-size array
and does not need this change. The PAK itself is unchanged.

## Animation script safety

Build 3842 checks that an entity-local animation interpreter exists before
reading its reset flag. Scripted map entities can have an initialized model
animation script while that optional local interpreter is absent; the guard
permits this state without dereferencing a null pointer.
The correction is structural and applies to every build-3842 game.

## Script memory layout

After compilation, the common executable-stream compactor removes instruction
records used only by the compiler. Each engine supplies its instruction and
export metadata before pointer resolution. Entry points, branch targets,
exported functions, sentinel records and every owned mutable value remain
valid. A separate value count governs exactly-once cleanup, including values
whose compiler records have been removed. Legacy opcode behavior is retained;
an unsupported representation or allocation failure keeps the original stream.
This reduces the state that actually needs copying and compression, without
omitting mutable script data or selecting behavior by game identity.

Build 3842 retains one `ScriptVariant` for each compiled constant instead
of allocating a second identical value. The interpreter pushes that canonical
value directly, matching the representation used by later OpenBOR engines.
The instruction opcode and its Boolean target-kind flag use their bounded
integer widths so each instruction occupies a smaller allocator class on
64-bit targets. These changes reduce the live heap of script-heavy games
without changing script values, execution order or the state restoration
contract.

Build 8028 stores parser-only token and label pointers in the same slot as
the compiled call or jump target, and stores the mutually exclusive second
operand and call-parameter list in one slot. Its opcode and target kind also
use their bounded widths. This reduces each compiled instruction from 76 to 40
bytes on 64-bit targets while retaining explicit tags for cleanup, diagnostics
and runtime dispatch.

After compilation, all engine builds copy the final instructions into one exact
contiguous allocation per interpreter and release the individual parser
allocations. The existing solid instruction pointer list is then retargeted to
the compact storage before entry points and jump targets are resolved. If the
allocation fails, the engines retain their original representation. This
reduces allocator overhead and the number of live chunks the state serializer
must traverse without changing script execution or state completeness.

All engine builds resolve execution and jump entry points directly into that
contiguous allocation, and builds with indexed imports do the same for imported
entry points. They then release the redundant pointer table; instruction
stepping uses pointer arithmetic over the same ordered block.

All engine builds also copy the independently allocated constant values owned by
those instructions into one exact contiguous allocation per interpreter. Every
instruction operand, call argument and compiled reference is retargeted before
the old value allocations are released. If ownership is ambiguous or either
allocation fails, the interpreter keeps the original values. Cleanup still
clears each value exactly once, so strings and other owned data retain their
normal lifetime while allocator overhead and serialized heap metadata shrink.

The parser workspace is allocated only while an interpreter is compiling.
After labels, imports and entry points have been resolved, all engine builds
release that workspace and keep only the compiled instruction representation.
Import-cache diagnostics check that parser state is still present before
reading parser-only metadata. Runtime scripts and complete save states therefore
retain their compiled program without carrying unused lexer/parser structures.

## Animation draw-method storage

Build 3842 interns byte-identical draw methods used by animation frames. These
methods are immutable after model loading and are copied to a temporary value
before entity-specific rendering adjustments. A reference-counted hash table
therefore lets frames share the same method while preserving model unloading
and save-state ownership. The table and its entries are part of the ordinary
fixed-address state, so restoration does not require rebuilding pointers or
consulting game identity.

## Collision memory layout

Collision pointer tables reserve and initialize every configured slot before
frame data is stored. Allocation refusal follows the controlled engine stop.
Frame cleanup releases owned tables after their records. Partially constructed
frames keep absent tables explicit, so cleanup skips unavailable entries.

Build 8028 keeps the 64 author-facing collision indexes and their active
bitmask, but allocates each collection's pointer table only through its highest
used index. Lookup, cloning, mutation and cleanup retain the same indexed
behavior, including sparse indexes. This avoids reserving 64 native pointers
for every animation frame whose collision collection uses only a few slots.

## Animation memory layout

All selectable profiles initially allocate each model's animation pointer table for
the built-in animation range and grow it in bounded blocks only when authored
content assigns a higher animation index. Lookup, sprite-cache, model-copy,
normalization and cleanup paths use the model's recorded capacity. The global
author-facing animation limit and sparse numeric indexes remain unchanged, so
scripts and model data keep their existing semantics without reserving the
largest table for every loaded model.
Model changes check the destination table before retaining an existing
animation. Each profile preserves its reset, synchronization and timing
behavior within that allocated capacity.
A model's table is shared by every entity that copies the model and by models
that inherit it through `subclass`. Growing it allocates a new table, copies the
existing entries, repoints every cached model and entity that holds the old
table, including its capacity, and only then releases the old table. Entities
therefore never read a released table, and each holder sees the same entries
the shared table of the original build would hold. The repointing of entities
was contributed by zanac in
[pull request 18](https://github.com/retrodiv/AnyBOR-libretro/pull/18).

## Playable model validation

Player selection validates a missing model before accessing its name. The
historical missing-model diagnostic is retained, and failure returns control
to the frontend through controlled engine shutdown.

Stored selection model commands are parsed before their arguments are read.
The command count is bounded by its saved-record capacity; zero and negative
counts retain their empty-loop behavior.

## Model constructor storage

Subclass loading releases owned backing tables that it replaces with inherited
tables. The child's script storage and the parent's resources retain their
existing lifetimes. Constructor defaults and profile-specific copy behavior
are preserved.

## Zoom scaling safety

Zoom composes with positive scales and, up to build 3551, also with a window
that misses the screen, which the original builds leave without drawing over the
previous frame. Allocated pixel storage is validated before sampling.
Cropping preserves aligned frame widths, native fixed-point sampling and
clipping. Previously unassigned crop pixels have a defined zero value.

## Sprite array input bounds

Script sprite-array queries and updates validate argument slots, animation and
frame extents, and loaded sprite-table entries before use. Valid coordinates,
sprite selection and profile-specific return values are preserved. Stored names are
read and copied within their allocated spans. Shared filename buffers and
nodes retain their alias behavior. Queueing a sprite by a negative or
out-of-table index draws nothing.

## Empty player slot safety

All selectable profiles require both remaining lives and a selected model name
before automatically spawning a player at the start of a level. Script-assigned
lives in an empty multiplayer slot do not load a model until the player joins.
The empty slot remains available through the engines' existing join path. Each engine inventory identifies the affected source.

## Active content PAK aliases

All selectable profiles treat a missing basename-only `Paks/*.pak` file read
as a probe of the active, already validated content archive. Some mods check
the archive name they were originally distributed with from a loading script;
a frontend may legitimately rename that file when organizing a library. The
fallback happens only after an ordinary external-file lookup fails, rejects
subdirectories and traversal, and does not select behavior by title or digest.
Only the first successful missing basename is bound to the active archive;
later opens of the same alias remain valid while alternative platform-specific
names fail, preventing one loading script from retaining multiple full archive
buffers. It reads the current prepared archive without creating a second PAK
file. Each engine inventory identifies the affected source.

The glue also checks a packed game's directory and asset bounds before boot.
A malformed PAK returns a diagnostic instead of feeding index bytes to
an engine parser. A uniform stale directory base can be recovered structurally:
all entries must describe contiguous data exactly filling the archive, and two
image signatures must corroborate the corrected positions. Gaps, overlaps,
invalid names, truncation and other damage are rejected. No game-name or digest
catalog selects this repair. It changes only directory offsets in a local cache.

Optional input preparation is supplied by `[transforms]` in the frontend system
directory's `AnyBOR.ini`. A bounded buffer compiler and interpreter support
custom headers, embedded archive ranges and byte-order conversion. The normal
PACK validator checks every prepared result. See [content transforms](docs/CONTENT_TRANSFORMS.md).

The interpreter materializes its private work copy on the first valid write,
preserving the immutable input for subsequent reads. A result that still refers
to unchanged input borrows its selected range through validation and cache
publication. Work and scratch results reuse their own allocations; the existing
owned-output API continues to return independent storage. Rejection and
cancellation release all owned buffers. Read-only programs therefore avoid a
second full archive allocation without bypassing the configured program or
changing its instructions, resource limits or cache identity.

Manual choices and available exact filename profiles retain their existing
priority. Imprecise declarations and unavailable exact profiles are checked
against proved content requirements. A literal call to
`getentityproperty(..., "attack", ...)` requires the native API through build
4166; build 4167 and later reject it. The bounded scan ignores comments and
quoted prose and handles nested first arguments. Triage intersects that
requirement with the declaration; without a higher-priority declaration, the
legacy preflight selects 4086. Exact-only development snapshots are excluded
from triage alternatives and ordinary inference. No game or script digest
selects a compatibility correction.

Filename build tags accept a numeric prefix followed by trailing `X` digits.
The selector picks the highest automatic profile inside that interval
and preserves that profile directly. Exact filename tags and manual choices retain direct selection. Imprecise
tags additionally use syntax-scoped content evidence, preferring stable or
automatic profiles. Ordinary sidecar and unlabelled inference use automatic
profiles only. If
there is no match, the interval's upper endpoint goes through ordinary
automatic routing. Existing exact-build, manual and legacy-API priorities
remain in effect.
Explicit inclusive intervals (`Build 3800-4200`, with `XXXX` allowed at either
endpoint) select the highest eligible profile inside the interval, or the
first automatic revision above it when none fits. Auto reports an unavailable
profile if no later revision is available. Manual selection can override them.
The bounds describe content evidence independently of the profiles available
in a particular release.

## Image loader safety

Image readers accept the files each profile's original build accepts and
return the dimensions, pixels and palette it returns, including a file that
legacy extension probing reads as a PCX whatever it holds. Only the accesses
that ran beyond a buffer or read uninitialised memory are bounded: PCX run
decoding stores inside the output, and the staging buffers a short file leaves
unfilled hold zeros.

Palette-only requests preserve each profile's native filename routing and
acceptance rules. The PCX palette path reads the final 256 RGB colours,
retains its native three-plane refusal and short-table failure, and converts
the table to the active palette format. Direct raw-palette readers retain
their native in-range layout and cannot write beyond the declared palette
allocation.

Screenshot writers release their PNG metadata and close the output stream on
allocation refusal. The native RGB row conversion is preserved.

Image loading and screen release copy pointer values through aligned local
storage, preserving packed reference slots and each profile's native ownership
and failure paths. Missing output slots return a defined refusal.

## Rise action inputs

Rise actions validate selectors and table availability before consulting
animation entries. Valid actions retain each profile's native animation and
state changes. The random timing check preserves its native unsigned interval
and consumes one sample when reached; an empty interval returns false.

## Command table ownership

Inherited command tables retain shared writes within their historical fixed
capacity. Resizing acquires independent owned storage without invalidating the
parent. Valid row contents and initialization order are retained; invalid sizes
and unavailable storage are rejected before use.

## Entity storage ownership

Entity construction validates its root and direct field reservations before
initialization. Refused construction releases initialized owned fields through
the native entity cleanup; valid allocation order and field values are retained.

## Entity pool growth

Entity pointer tables retain existing allocations when growth is refused. New
slots are initialized before constructing entities so partial cleanup visits
only initialized entries. Valid construction order and entity numbering are
retained. When clearing a level releases the whole entity table, the player
slots stop pointing at the released entities.

## Legacy texture bounds

Legacy texture drawing validates dimensions, numeric inputs and known storage
extents. Valid clipping and pixel results are retained. Palette transfers use
alignment-independent byte copies, and plane reads remain within their backing
storage.

## Collision selector inputs

Script collision setters validate type indices and list entries before using
them. Supported raw masks and valid field writes retain each profile's native
results. Invalid selectors and missing entries follow the existing type-error
path.

## Four player controls

Every profile gives each RetroPad its own default bindings for its own port. The
upstream 7533 and master engines leave players 2-4 without default bindings; the
port initializes those rows. Saved settings keep each player's key row as
stored, including a row with no binding, as the original engines do. The
8023-ncc-dev controller branch uses four
independent RetroPad devices and persists per-device button mappings in
`.controls` files. Its in-game control menu can
reassign devices and buttons. The frontend can remap each RetroPad as usual.
The 8020-dev, 8023-dev, 8025-dev and 8028-dev profiles keep the per-player binding editor,
settings record and gamepad toggle of upstream master. The ports after the first
play while the gamepad toggle is on. See [`openbor.c`](src/engines/8028/openbor.c).
The default bindings of players 2-4 in these profiles were contributed by zanac in
[pull request 17](https://github.com/retrodiv/AnyBOR-libretro/pull/17).

The engine's key setup menu binds a RetroPad button to a player's key row. Its
key scan reads the pad state of the engine's last input update, the same press
the menu sees, as the original port read both from one event poll. The frontend
refreshes the pads before the engine resumes from its frame yield, which comes
after that update in the menu loop; the engine's own guard then clears that
press, so it does not also act on the menu, and escape while a row waits
cancels only that row. See `scan_virtual_key` in
[`control.c`](src/port/libretro/control.c).

The multiplayer regression uses four independent frontend input timelines
and an original diagnostic game that reports each player's held, newly pressed
and released keys. It checks the game-visible inputs, not just frontend polling.
The key setup regression drives the title, Options, Control Options and key
setup menus of every physical engine. It opens each row with a held button,
which must not be bound to it, cancels a waiting row with escape,
binds a button to two rows, saves with OK and reads the bound buttons through
scripts after a new boot; the per-device menus are controls.

## Packfile state and resource lifecycle

| Change | Previous condition and current behaviour | Implementation |
|---|---|---|
| Bound emergency cache selection | The cached reader uses the selected virtual descriptor to obtain its prefetch length, keeping the access inside the descriptor allocation. | `source/gamelib/filecache.c`, `which_pakblock_to_read`. |
| Restore PAK descriptors | A memory snapshot cannot restore an operating-system file descriptor. Legacy restored handles are checked with `fstat`; the modern dynamic handle table closes live direct readers before restore and reopens saved sources at their logical offsets. | `source/gamelib/packfile.c`, `obor_packfile_fixup`. |
| Close resources on reset/unload | Rebooting the coroutine must also close the PAK descriptors belonging to the discarded engine instance. The port closes the handle table and the cache PAK descriptor. | `packfile.c`, `obor_packfile_closeall`. |
| Preserve process resources across snapshots | Cache descriptors originally private to `packfile.c` and `filecache.c` are exposed to the port, initialized to `-1`, and invalidated after failed PAK opens. The state layer can preserve current-process descriptors while restoring engine memory. | `pakfd`, `real_pakfd`; [`anybor_state.c`](src/port/libretro/anybor_state.c). |

These adaptations support AnyBOR snapshots and repeated content loading in a
frontend process. They do not describe a standalone OpenBOR save-file format.

## Legacy content fallbacks

Build **3400 only** handles legacy template files that name absent custom
model or level lists by falling back to `data/models.txt` / `data/levels.txt`.
Its video-settings loader also drops missing level, model, scene and background
overrides. This is a deliberate compatibility fallback for older content, not
a claim that every missing override should be ignored by upstream OpenBOR.
See [`openbor.c`](src/engines/3400/openbor.c), `load_models`, `load_levelorder`
and the video-settings loader.

## WebM playback lifecycle

Builds **4432, 6391, 7142 and 7533** change `source/webmlib/vidplay.c`:

- Worker-thread sleeps use the host OS sleep function; they must not advance
  the engine coroutine's emulated clock.
- Worker quit flags use atomic loads/stores. An active playback context is
  retained so `obor_webm_stop` can shut down and join workers when a parked
  engine coroutine is discarded on unload/reset.
- `webm_get_next_frame` waits briefly and then yields without holding the queue
  mutex. This lets the frontend consume audio while demux/video workers make
  progress, avoiding a blocking video wait with a full audio queue.

Build **8028** uses upstream's asynchronous movie layer. Its worker sleeps and timeout clocks use wall time, SDL atomics and CPU queries use the native port, and reset joins the entire movie pool. Persistent native synchronization is rebuilt after a state restore.

The explicitly enabled reproducible-media diagnostic uses a shared bounded
readiness policy and engine adapters for the classic mixer and newer movie
channels. Audio is ready before mixing and requested video is ready before
consumption. Silent movies service background music on the owner thread.
Normal scheduling remains the default. Diagnostic blocks are limited before
allocation, compressed queues have byte and item bounds, and decoded image
reserves are bounded. Readiness failures invalidate the diagnostic; no hidden
guest frames, frozen clocks, additional rewind history or unbounded queues
make a comparison appear reproducible. See [Local diagnostics](docs/DEBUGGING.md).

The platform's [`threads.c`](src/port/libretro/threads.c) publishes each live
worker before its entry point can run, and rolls the count back if native
thread creation fails;
[`anybor_state.c`](src/port/libretro/anybor_state.c) rejects snapshot operations
during threaded playback. This remains a limitation of save/load/rewind.

## Replacement implementations and attribution

| Scope | Current difference | Source and evidence |
|---|---|---|
| Circle drawing, all engines | Replace the inherited circle routine with the port's integer geometry rasterizer, keeping each engine's pixel-writing interface, clipping and alpha handling. | `source/gamelib/draw.c`, `circle` / `obor_circle_emit`; [`anybor_circle.h`](src/port/libretro/anybor_circle.h). |
| Endian helpers, all engines | Replace the historical SDL-derived endian implementation with fixed-width types; 64-bit conversions use explicit widths independently of the Windows `long` type. | `source/gamelib/borendian.h`; [`anybor_endian.h`](src/port/libretro/anybor_endian.h). |
| ADPCM, shared replacement | Compile the port's IMA ADPCM encoder/decoder for the existing OpenBOR audio API. The inherited `adpcm.c` implementation is omitted from the export; the required upstream interface header is retained. | [`anybor_adpcm.c`](src/port/libretro/anybor_adpcm.c); [`Makefile.libretro`](src/engines/6391/Makefile.libretro); [provenance](PROVENANCE.md). |
| halloc terms, WebM engines | Add a local `source/webmlib/halloc/LICENSE` containing the terms referenced by the original headers. This is a notice addition. | The 4432, 6391, 7533 and 8028 inventories; [provenance](PROVENANCE.md). |

## Source selection and pruning

The export retains compiled engine units and their actual header dependency
closure, plus original license notices. Standalone SDL/console frontends,
their menus, IDE projects, tools and unused data are omitted. Engine source
omissions are inventoried separately from retained files that were edited.

The source selection removes six packfile APIs used only by omitted
standalone browsers and music-preview frontends: `readpackfile_noblock`,
`packfileeof`, `packfile_supported`, `packfile_get_titlename`,
`packfile_music_read` and `packfile_music_play`, plus their public declarations
where present. The remaining engine logic is retained; ordinary linker dead
code removal is not represented as a source edit. See each engine's
`source/gamelib/packfile.c` and `packfile.h`.

## Compiler warning cleanup

The control menu uses the compile-time button count for its name array.
Renamed controls use the label length of their profile and end with a terminator.

Palette and model-cache declarations use the parameter types of their native
definitions, preserving calls and data layout.
Grab finishers return the animation sentinel when neither finishing
animation is available.

The engine is built with `-Wall` on Clang. Its type and alignment declarations
preserve the intended behavior and structure layouts; record-layout dumps
verify that the pack-state declarations leave every type byte-identical:

- Headers that set a `#pragma pack` alignment for their own declarations
  bracket it with `push`/`pop` (`openbor.h`, `source/gamelib/anigif.h`,
  `source/gamelib/depends.h`), preserving the caller's alignment. The packed declarations themselves are unchanged.
- Entry points with parameters use matching prototypes (`standard_palette`,
  `inputrefresh`, `cache_model_sprites`, `free_model`, `StrCache_Pop`).
- Command-list lookups and stored indices convert through `intptr_t`/`uintptr_t`
  instead of plain pointer casts; the values themselves are unchanged.
- Genuine defects found by the same pass: the level loader's file buffer and
  the imported script text are initialized before their error paths can free
  them, an optional text-object timeout and an optional stall argument start at
  zero, bounce velocities use the float absolute value, and dead tests or
  statements (always-true array checks, a self-comparison, a self-assignment,
  an unused local typedef) were removed.
- Headers that only declared `inline` helpers whose definitions live in the
  matching source file declare ordinary functions (`ScriptVariant.h`,
  `source/gamelib/transform.h`).

## Script variable names

The two oldest engines store complete script variable names in owned allocations,
matching the later upstream name-storage semantics. Distinct names remain
distinct even when their first 24 bytes match. Reused slots release their former
name, and shutdown releases every active or retired name. Allocation failure
leaves the live table unchanged; null and empty names also fail cleanly. The
later engines retain their existing allocated-name tables. This safety fix is
enabled for every profile.

## Logical profile compatibility

Combo labels, saved progress and high scores retain the selected profile's
original text widths and file layout.
Controller defaults and saved settings follow the profile's original
behavior. Vibration requests follow the selected profile's support and, with
Rumble at Game-Defined, the game's per-player setting.
Input recordings retain the profile's original row layout.
Live player controls retain the profile's original input width.
Entity collision boxes are created in the profiles that define them.
Combat, animation and freeze timers use the selected profile's clock.
Script movement flags, jump controls, binding axes and action names follow the selected profile.
Script constant names and entity-removal reason numbers follow the selected profile.
Projectile constants and scripted projectile flags retain the profile's original values.
Custom model and level filenames follow the selected profile's original
path capacity.
Screenshot names retain the profile's original formatting and length.
Packed resource names match by their complete normalized name.

Main-menu introductions retain each profile's condition and request-reset order.
Failed-level game-over and score displays follow the profile's request flags.
Screen scripts and entity updates use the profile's active-screen conditions.
Return-to-menu requests preserve the profile's pause routing and final-frame order.
Request bits use defined 32-bit integer operations.
The main-menu request script name and reverse lookup follow profile availability.
Seed, video and rounding script names follow each profile's availability.
The profiles in the 4453 to 4750 range use fixed 32-bit video. Startup log
messages follow the original format at the 4701 boundary.
From build 4682 through build 4750, loose paths and cached PAK lookups
use the original 512-byte path capacity.
From build 4682 through build 4750, `isempty` returns the native integer
result and `getcomputeddamage` reports the calculated force without
applying damage.
Legacy hole, wall and basemap queries follow the original mapped
subproperty rules from build 4682 through build 4750.
Builds 4642 through 4750 expose the native game-over script request and
preserve the associated numeric level-property order.
Character selection follows each profile's life and credit rules.
Builds 4682 through 4750 restore saved scores and route shared or private
credits according to the selected set.
The final-player continue timer uses the joining and credit checks of
the selected profile.
Unknown level-order and video commands use the line breaks of the
selected profile.
Direct PAK lookup accepts member names up to 255 bytes from build 4701
through build 4750.
Landing damage uses profile-specific opponent selection, health rounding and
fall continuation. Build 4642 applies landing damage after motion has stopped.
Builds 5134 and 6119 preserve the attack type sent to summoned entities when
their summoner is removed. Fall animation selection uses an available slot.
Entity creation and knife launches apply the selected profile's level rule
when deciding whether player targets are eligible.
5134 and 6119 use the original four-unit height tolerance when looking for a
platform below an entity.
Character selection in 5134 and 6119 starts from the player's current
palette and uses the original occupied-palette threshold.
With separate credits and an empty balance, 5134 and 6119 show the original
join prompt before the player's first entry.
The performance panel in 5134, 6119 and 6330 uses the original drawing
depths and divides memory totals by 1,000 bytes per displayed KB.
Entity display names and aliases in 5134 and 6119 retain up to 50 characters
through spawning and item drops. Alpha mask paths retain the
original length and apply to the next layer that loads a sprite.
Custom startup scenes, scene media, and backgrounds for game menus and level
loading use the original path capacities.
The saved-game filename display and the disk paths used by script file streams
follow the selected profile's original widths.
Input recording uses the original name and path capacities for storage and
lookup.
Script drawing and log calls preserve the selected profile's native formatted
text width.
Script AI flags and animation delay queries preserve native selector order and
result types.
Unknown numeric player selectors return the selected profile's native result.
Background image lookup tries extensions in the original order.
Model animation names for backward shock, burn, rise and block reactions
are accepted in profiles that define them.
Dynamic reaction animations follow the original allocation order, and block
reactions use each profile's original selection and state changes.
Default reaction animations follow the selected profile on each content load.
Player duck attacks, movement and release follow the original controls.
AI ducking, uppercut timing and attack recovery use the original rules
for each profile.
Pain, jumps, turns, pickups and platform departures reset posture where
the original profile defines that transition.
Named and indexed script values retain their original save text.
Model defense and offense accept the attack labels and group selectors
defined by the selected profile.
Renamed controls in 5134 and 6119 retain up to 16 characters in the
control menu.
Opening a key row of the control menu discards the pending key in every
profile, as the desktop builds did, so the button that opened the row is
not bound to it.
Boss completion in 5134 and 6119 follows the original zero-count
condition and victory-pose policy.
Scripted boss spawns update the original profile counters, and clearing enemies after a boss defeat reports the original attack type.
Windows memory queries use the API selected by the profile.
The 6385 profile stores its original default for the stretch setting.
Script animation, attack and idle actions in 5134 and 6119 preserve the
original recovery flags and use the original animation numbering.
Landing damage records retain separate force and type values for the profiles
from build 4642 through build 4750.
Profiles from 4665 through 4750 preserve landing attack confirmation, the
timing of death processing and the read-only `die_on_landing` property.
Player spawn counts and default heights follow each profile. Model palette
commands retain profile-specific palette ownership and log messages.
Scores continue to update when extra-life rewards are disabled.
Periodic damage uses the profile's health eligibility, finishing-hit modes
and target. Build 4596 is the boundary for those rules.
Sample controls retain profile-specific names, return conventions and channel effects.
Basemap script names retain profile-specific availability, registered aliases and native helper results.
Basemap cell edits follow each profile's coordinate conversion and initial grid size, with writes checked against the owned storage.
Basemap generation follows each profile's position, slope, grid and script argument rules.
The 4574-era terrain checks detect holes independently of an entity's basemap
setting and use the native absent-level results for hole and basemap-index queries.
The 4742-era wall and hole callbacks expose the selected terrain's depth and
type. Their script locals retain the original types and cleanup order.
From the 4626 profile, forced enemy falls on player rejoin respect the weapon
loss mode that retains weapons until a level or character change.
Platform query aliases and animation and array script names follow each profile's original registry. The platform range query checks for its fourth argument, and moving backward on an empty array returns false.
Entity actions retain the names and numeric identifiers used by each profile.
Entity property lookup preserves each profile's names and numeric identifiers, including ordinals cached by scripts.
Entity property access retains each profile's field selection, argument rules and updates.
Script wall-height queries retain each profile's original altitude handling.
Script reads and writes of collision coordinates follow the original profile rules for attack and body records.
Hit selection retains the original profile rules for counter boxes, attack and body pairs, target eligibility and juggle points.
Frame construction preserves profile-specific collision counts, record indices and recursive damage defaults.
Collision queries return the frame records or instance collections exposed by each profile.
Boomerangs follow the original ownership, movement, landing, return, catch and wall rules for each profile.
Projectile damage and AI target selection follow the original rules for each profile.
Projectile model commands, spawn defaults and script-visible subtype values follow the original rules for each profile.
Start-to-selection controls and the status display follow each profile's original debug flags, labels and draw order.
Visual debug overlays preserve profile-specific coordinate text, collision boxes and drawing depths.
Entity shadows, dying palettes and sprite order follow each profile's original rendering rules.
Character selection follows each profile's rules for saving and restoring the roster, music, background and preset characters.
Model animation scripts retain the profile-specific directive order, main recognition and composition rules.
Generated animation and frame guards use each profile's native local variable lookup.
Animation energy checks preserve each profile's rules for costs declared on the animation and for omitted costs.
Animation property scripts preserve profile-specific writes to undeclared costs and reads of undeclared drop frames.
Animation names, script constants and dynamic animation identifiers follow their original profile definitions.
Compiled string constants share storage where the original profile does.
String addition reserves space for both formatted values.
Double-tap direction and charge release use the action rules of the selected profile.
Grab attacks, specials and follower warp preserve the profile's animation requirements.
Counter windows, lethal-hit counters, repeated hits and follow-up attacks use the original profile rules.
Text object scripts and drawing preserve each profile's property names, numeric selectors and displayed percent pairs.
Script stream output follows each profile's save arguments and byte append rules.
Model movement keywords and offscreen attack chance follow each profile's original rules.
Script platform, movement and animation constants resolve according to the selected profile.
Animation property numbers and frame-count updates follow the selected profile's script API.
Player property numbers, weapon-count queries and combo diagnostics follow the selected profile's script API.
Native progress text, GIF result conversion and named script additions follow the selected profile.
AI movement and item search use the selected profile's random draws and wall participation rules.
Settings files use the selected profile's native control and debug fields.
Names and high-score files use the selected profile's native limits and record layouts.
Script destination coordinates retain the selected profile's precision and result type.
Entity binding uses the selected profile's relative sort rules and script arguments.
Entity spawning uses the selected profile's level requirements and remap arguments. Key scripts use its screen and input rules.
Blocker selection and attack sample caching use the selected profile's collision slots.

Screen centering and indexed palette transparency follow each profile's native drawing rules.
Indexed transformations follow each profile's remap, fill and blend order.
Transformed screen pixels retain the profile's scale and rotation precision,
writer selection and water output.
Transparency tests the source index before fill replacement; fill indices use their low eight bits.
Centered sprites retain each profile's native drawing route and palette blending.
Scaled sprite lines preserve each profile's fractional positioning, clipping
and pixel order. Historical positions are checked against the image capacity
before forming a pixel pointer; clipped rows do not form pointers outside it.
Water rows preserve the profile's palette fallback, clipped-row lookup,
phase normalization and clipping. Indexed water applies its profile's key,
remap and blend order through the normal screen entry point. Plane effects retain the profile's
source wrapping, center, vertical progression and perspective ratio. Queued
drawing methods retain the profile's enablement behavior.

Inverse sprite sampling and shared triangle pixels preserve the profile's
scale, rotation, centers, palette and blend rules. Disabled advanced drawing
uses the plain sprite path. Bitmap assertions stop the engine through the
controlled core shutdown; builds without assertions retain bitmap drawing.

Profile contracts and their implementation are documented in the [technical profile reference](docs/HISTORICAL_PROFILES.md#profile-implementation-details).

## Shared port and frontend

These maintained sources are additions or platform replacements, rather than
unchanged OpenBOR engine files. Existing incorporated-material notices remain
in their respective files.

| Capability or change | Behaviour and current implementation |
|---|---|
| Selectable engine profiles | Core Options offers v3.0 3020-dev, v3.0 3057, v3.0 3062, v3.0 3073, v3.0 3081, v3.0 3109, v3.0 3117, v3.0 3143, v3.0 3160, v3.0 3173, v3.0 3185-dev, v3.0 3192, v3.0 3208, v3.0 3273, v3.0 3288, v3.0 3303, v3.0 3307, v3.0 3310, v3.0 3311, v3.0 3316, v3.0 3317, v3.0 3318, v3.0 3327, v3.0 3328, v3.0 3330, v3.0 3332, v3.0 3335, v3.0 3337, v3.0 3340, v3.0 3341, v3.0 3342, v3.0 3350, v3.0 3351, v3.0 3352, v3.0 3353, v3.0 3354, v3.0 3355, v3.0 3356, v3.0 3357, v3.0 3360, v3.0 3361, v3.0 3362, v3.0 3365, v3.0 3366, v3.0 3367, v3.0 3371, v3.0 3372, v3.0 3373, v3.0 3375, v3.0 3379, v3.0 3380, v3.0 3381, v3.0 3383, v3.0 3385, v3.0 3388, v3.0 3391, v3.0 3394, v3.0 3397, v3.0 3400, v3.0 3406, v3.0 3411, v3.0 3415, v3.0 3416, v3.0 3420, v3.0 3422, v3.0 3427, v3.0 3428, v3.0 3431, v3.0 3434, v3.0 3436, v3.0 3441, v3.0 3445, v3.0 3446, v3.0 3449, v3.0 3454, v3.0 3458, v3.0 3461, v3.0 3463, v3.0 3465, v3.0 3467, v3.0 3469, v3.0 3472, v3.0 3477, v3.0 3482, v3.0 3500, v3.0 3509, v3.0 3511, v3.0 3515, v3.0 3517, v3.0 3520, v3.0 3526, v3.0 3549, v3.0 3550, v3.0 3551, v3.0 3552, v3.0 3553, v3.0 3554, v3.0 3557, v3.0 3559, v3.0 3562, v3.0 3565, v3.0 3567, v3.0 3568, v3.0 3581, v3.0 3583, v3.0 3585, v3.0 3586, v3.0 3587, v3.0 3591, v3.0 3594, v3.0 3596, v3.0 3597, v3.0 3602, v3.0 3604, v3.0 3605, v3.0 3608, v3.0 3609, v3.0 3611, v3.0 3614, v3.0 3618, v3.0 3619, v3.0 3623, v3.0 3624, v3.0 3626, v3.0 3629, v3.0 3631, v3.0 3633, v3.0 3635, v3.0 3638, v3.0 3639, v3.0 3640, v3.0 3644, v3.0 3646, v3.0 3647, v3.0 3649, v3.0 3650, v3.0 3651, v3.0 3655, v3.0 3656, v3.0 3657, v3.0 3660, v3.0 3661, v3.0 3663, v3.0 3664, v3.0 3665, v3.0 3666, v3.0 3667, v3.0 3669, v3.0 3670, v3.0 3671, v3.0 3672, v3.0 3673, v3.0 3674, v3.0 3675, v3.0 3677, v3.0 3678, v3.0 3679, v3.0 3680, v3.0 3682, v3.0 3685, v3.0 3686, v3.0 3689, v3.0 3690, v3.0 3691, v3.0 3692, v3.0 3693, v3.0 3694, v3.0 3697, v3.0 3699, v3.0 3701, v3.0 3703, v3.0 3704, v3.0 3707, v3.0 3708, v3.0 3709, v3.0 3710, v3.0 3711, v3.0 3713, v3.0 3714, v3.0 3715, v3.0 3716, v3.0 3722, v3.0 3725, v3.0 3726, v3.0 3727, v3.0 3728, v3.0 3729, v3.0 3730, v3.0 3732, v3.0 3738, v3.0 3740, v3.0 3741, v3.0 3742-dev, v3.0 3761-dev, v3.0 3769, v3.0 3773, v3.0 3780, v3.0 3783, v3.0 3787-dev, v3.0 3789, v3.0 3792-dev, v3.0 3793, v3.0 3797, v3.0 3805, v3.0 3814, v3.0 3818, v3.0 3822, v3.0 3824, v3.0 3826-dev, v3.0 3829, v3.0 3831, v3.0 3837, v3.0 3839, v3.0 3842, v3.0 3846, v3.0 3847-dev, v3.0 3849, v3.0 3854, v3.0 3880-dev, v3.0 3896-dev, v3.0 3968-dev, v3.0 3970-dev, v3.0 3978, v3.0 3984, v3.0 3993, v3.0 3994, v3.0 4011, v3.0 4046, v3.0 4051, v3.0 4054, v3.0 4055, v3.0 4077-dev, v3.0 4079, v3.0 4080, v3.0 4082, v3.0 4085, v3.0 4086, v3.0 4088-dev, v3.0 4097-dev, v3.0 4107, v3.0 4111, v3.0 4129, v3.0 4153, v3.0 4161-dev, v3.0 4183-dev, v3.0 4213, v3.0 4283-dev, v3.0 4287, v3.0 4316, v3.0 4317, v3.0 4320, v3.0 4321, v3.0 4328, v3.0 4330, v3.0 4332, v3.0 4334, v3.0 4336, v3.0 4342, v3.0 4343, v3.0 4344, v3.0 4346, v3.0 4349, v3.0 4352, v3.0 4366, v3.0 4367-dev, v3.0 4377, v3.0 4379, v3.0 4383, v3.0 4385, v3.0 4387, v3.0 4389, v3.0 4390, v3.0 4393, v3.0 4394, v3.0 4396, v3.0 4400, v3.0 4401, v3.0 4403, v3.0 4404-dev, v3.0 4406, v3.0 4411, v3.0 4412, v3.0 4413, v3.0 4414, v3.0 4417, v3.0 4419, v3.0 4420, v3.0 4421-dev, v3.0 4423, v3.0 4424, v3.0 4426, v3.0 4429, v3.0 4430, v3.0 4431, v3.0 4432, v3.0 4453, v3.0 4454-dev, v3.0 4456, v3.0 4510-dev, v3.0 4574, v3.0 4580, v3.0 4583, v3.0 4596,
v3.0 4624, v3.0 4626, v3.0 4642, v3.0 4665, v3.0 4682, v3.0 4701, v3.0 4742, v3.0 4750,
v3.0 4905, v3.0 5134, v3.0 6119, v3.0 6175, v3.0 6196, v3.0 6203, v3.0 6212, v3.0 6223, v3.0 6240, v3.0 6245, v3.0 6258, v3.0 6271, v3.0 6276, v3.0 6291, v3.0 6297, v3.0 6301-dev, v3.0 6315, v3.0 6325, v3.0 6330, v3.0 6330-lns-010g, v3.0 6385, v3.0 6390, v3.0 6391, v3.0 6391-mod, v3.0 6392-dev, v3.0 6412-dev, v3.0 6453-dev, v3.0 6510-dev, v3.0 6997-dev, v3.0 7039-dev, v3.0 7086-dev, v3.0 7091-dev, v3.0 7123-dev, v4.0 7142-alpha, v3.0 7369-dev, v3.0 7391-dev, v3.0 7420-dev, v4.0 7530, v4.0 7533, v4.0 7555, v4.0 7556, v4.0 7612-dev, v4.0 7735, v4.0 8020-dev, v4.0 8023-dev, v4.0 8023-ncc-dev, v4.0 8025-dev, v4.0 8028-dev and v4.0 8028-fab. Auto uses build tags and content clues. Each profile retains its compatibility behavior and save directory. [`anybor_abi.h`](src/glue/anybor_abi.h), [`anybor_engines.h`](src/glue/anybor_engines.h), [`tools/build.py`](tools/build.py). |
| Automatic engine selection | An explicit core option takes precedence; otherwise inspect legacy script API requirements, filename tags, nearby executables as data, and PAK content tokens, then use the pinned fallback. Selection is rerun on Reset. [`libretro.cpp`](src/glue/libretro.cpp), `decide_engine`, `pick_anchor`, `build_from_content`; [`anybor_markers.h`](src/glue/anybor_markers.h). |
| Frontend-owned frame delivery | Run the engine main loop on a libco coroutine, yield at video submission, and advance an emulated microsecond clock. Sleep/input-wait paths also yield so frontend input remains live. [`libretroport.c`](src/port/libretro/libretroport.c), [`libretroport.h`](src/port/libretro/libretroport.h), [`timer.c`](src/port/libretro/timer.c). |
| Video and audio backends | Convert engine video to XRGB8888, publish geometry, and pull engine audio through the frontend. [`video.c`](src/port/libretro/video.c), [`video.h`](src/port/libretro/video.h), [`vga.h`](src/port/libretro/vga.h), [`sblaster.c`](src/port/libretro/sblaster.c), [`sblaster.h`](src/port/libretro/sblaster.h). |
| Four-player controls and move macros | RetroPad/optional analog input, rumble, content-derived control labels and facing-aware special-move macros. [`control.c`](src/port/libretro/control.c), [`control.h`](src/port/libretro/control.h), [`playerinfo.c`](src/port/libretro/playerinfo.c), [`anybor_padmap.h`](src/glue/anybor_padmap.h), `macro_frame` / `rumble_frame` in [`libretro.cpp`](src/glue/libretro.cpp). |
| CRT framing and image rotation | Fit the completed image to the selected CRT canvas using the display orientation and image rotation. Keep small images at native sample density, with centred padding as needed. Oversize modes use sharp bilinear or weighted area filtering. Image rotation also works with CRT framing off. [`anybor_crt.h`](src/glue/anybor_crt.h), `retro_run` in [`libretro.cpp`](src/glue/libretro.cpp). [Option contract](docs/ANYBOR.md#crt-presentation-and-image-rotation). |
| Scoped content presentation | Sample authored level rates in the native update clock and expose scoped numeric globals to frame drawing callbacks. A draw hold is restored before each frontend yield. The glue applies descriptor raster, crop and shift to the delivered frame. [Descriptor syntax](docs/CONTENT_CONFIGURATION.md#scoped-presentation-directives). |
| Memory snapshots and rewind | Allocate engine state and coroutine stack in a fixed-address arena; preserve writable module data, repair process resources, and retain historical input when the frontend explicitly reports rewind. Ordinary state loads sample live input on the first forward frame, including frontends without throttle reporting. [`anybor_alloc.c`](src/port/libretro/anybor_alloc.c), [`anybor_state.c`](src/port/libretro/anybor_state.c), `glue_save` / `glue_load` in [`libretro.cpp`](src/glue/libretro.cpp). |
| Snapshot size and reset correctness | Exclude inactive engines' BSS using linker boundaries; permit growth only when the frontend supports variable serialization sizes, otherwise keep the advertised size fixed until unload; clear unused transport bytes; restore the pristine writable module image for a new engine boot. [`state_layout.py`](tools/state_layout.py), [`anybor_state_padding.h`](src/glue/anybor_state_padding.h), `pristine_restore` / `retro_reset` in [`libretro.cpp`](src/glue/libretro.cpp). |
| Mach-O targets | Apple's linker performs the relocatable engine link (`ld -r`); the common-definition switch is probed by linking a trivial object and only passed when the toolchain accepts it, since the linker in Xcode 15 and later defines commons itself. [`macho_rewrite.py`](tools/macho_rewrite.py) then localizes each engine's symbols, applies the ABI build suffix, gives any tentative definition the linker left unresolved storage in the engine's region, and merges its zero-initialized statics into one `__obss<build>` section whose boundaries the engine region table uses; references that address the moved section by ordinal are repointed at the region and refused when their form cannot be followed safely. Allocation and `fopen` interposers in the port layer replace `--wrap`, dyld supplies segment and image ranges through [`anybor_macho.h`](src/port/libretro/anybor_macho.h), and the exported entry points come from [`exports.macho`](src/glue/exports.macho). [`macho_inspect.py`](tools/macho_inspect.py) reads the same fields back for build receipts and checks. |
| PAK, unpacked content and ZIP loading | Accept a PAK, `data/models.txt`, one game in a ZIP, or a PAK or ZIP selected by an external `.anybor` descriptor. Internal ZIP descriptors select a PAK. External INI ZIP rules precede PAK rules, then external and internal descriptor engine settings, below manual options. The Content Override Directives option, when Off, ignores those rules and the descriptors' engine, presentation, controls and labels while payload selection and input preparation continue. Validate archive paths and limits before extraction and key the extraction cache by standard imohash. [`anybor_zip.h`](src/glue/anybor_zip.h), [`anybor_zip_path.h`](src/glue/anybor_zip_path.h), [`anybor_imohash.h`](src/glue/anybor_imohash.h). |
| Frontend save directories | Place per-engine saves/settings under the frontend directory's `AnyBOR/<game>/<build>/`, create missing parents, and use `AnyBOR-cache/zipcache/` for extraction. This isolates incompatible settings layouts. `retro_load_game` / `mkdir_p` in [`libretro.cpp`](src/glue/libretro.cpp), `obor_boot` in [`libretroport.c`](src/port/libretro/libretroport.c). |
| Threading and host portability | Supply pthread/Windows workers and synchronization, publish workers before execution so snapshots cannot race startup, preserve Windows coroutine stack bounds, isolate MinGW reference sections, and generate ELF/PE BSS layouts. [`threads.c`](src/port/libretro/threads.c), [`libretroport.c`](src/port/libretro/libretroport.c), [`tools/build.py`](tools/build.py), [`glibc_compat_math.c`](src/compat/glibc_compat_math.c). GNU/Linux targets support an optional glibc requirement ceiling. Input descriptors, content-derived labels and routine notifications are enabled on all targets. |
| Diagnostics and frontend interfaces | Expose core options, engine-selection notifications, input descriptors and memory maps; provide optional game-log forwarding and crash/frame/rewind diagnostics. [`libretro.cpp`](src/glue/libretro.cpp), [`anybor_debug.h`](src/glue/anybor_debug.h); [diagnostic controls](docs/DEBUGGING.md), [API contract](docs/LIBRETRO.md). |
| Source/build publication | Bundle build inputs and notices, limit exports with [`exports.map`](src/glue/exports.map), and provide source checks, build receipts and release packaging. The notice dossier is embedded via [`anybor_notices.h`](src/glue/anybor_notices.h) and can be written to a frontend directory. [Source inventory](SOURCES.json), [SBOM](SBOM.spdx.json), [`tools/release.py`](tools/release.py). |

## Imported dependencies and verification

The libretro API header, miniz, LZ4, dlmalloc, retained libco files and the selected
zlib/libpng/libogg/libvorbis/libvpx sources are pinned imports. They are not
claimed as port-authored engine modifications. Their original notices and
archive identities are retained. libco includes the AMD64 and AArch64 backends
needed by the published targets; dependency examples, media and unused platform
files are omitted as described in their manifests and [PROVENANCE.md](PROVENANCE.md).

Bundled build scripts run as published; where a released script would set a
linker switch the local toolchain rejects, the build removes that switch from
its own disposable copy instead of editing the pinned archive.

`make check` checks the source inventory, component hashes, file
notices and catalogue links, and runs the public primitive checks. The original
diagnostic fixture and smoke/regression/rewind/CRT tools are described in
[docs/TESTING.md](docs/TESTING.md). These tests are regression evidence for the
port; this record makes no claim of exhaustive equivalence with standalone
OpenBOR for every game or target.

This record and the per-engine inventories describe the maintained source
release. Git history records source changes, including modification notices.
Release checks ensure that
every retained change has an explanation, evidence and an applicable notice.

## Current v4 integration

The 7533 anchor is upstream release commit
[`5c8261444de6b61f8e2ce6e79e3d86a2949e55bd`](https://github.com/DCurrent/openbor/commit/5c8261444de6b61f8e2ce6e79e3d86a2949e55bd)
(2024-01-01). Settings and save directories remain separate between selected revisions. The port includes PAK-handle
repair for save states, resource cleanup on reset, bounded animation tables,
compact script storage and the common WebM lifecycle correction.

The official 7530, 7555, 7556 and 7735 profile adaptations preserve their own
script registration and property domains, typed drawing and palette access,
combat, audio, startup and save-record contracts. [Historical profile
contracts](docs/HISTORICAL_PROFILES.md#modern-source-contracts) identify their
source revisions and the authored regression coverage. Host allocator
statistics are queried only when the corresponding libc interface is available.

The 8028 anchor is upstream master commit
`541e59c5525b22f706c2d0260831fe07b7ab8b2e` (2026-11-11), verified on
2026-12-09. It provides the latest selectable engine;
6391 remains the default fallback. Content markers are updated for this set.

The shared audio backend converts upstream's signed 32-bit transport for
24-bit PCM at 48 kHz into libretro stereo PCM at 44.1 kHz. Recursive audio
ownership synchronizes decoder workers with frontend mixing. The modern
movie layer uses the native thread backend, real worker clocks and 32-bit
YUV conversion. Its persistent mutex is reinitialized after state restores;
active workers continue to prevent unsafe snapshots.

Direct PAK and loose-file readers retain their source path and logical
position. State restoration closes current direct descriptors before
replacing memory, then reopens the saved readers. Saved descriptor numbers
are never used to close frontend resources. The legacy ADPCM replacement is
compiled only for engines that retain that API.

The modern engine explicitly enumerates owned copies of the content path in
sample caches and direct handles. On a state load, the common layer rebinds
exact references to the saving session's content to the current frontend's
content path before reopening files. Unrelated packages and loose files retain
their paths. This also covers new sound streams started after restoration and
repeated saves across sessions whose prepared-content directories differ.
Allocation failure rejects restoration; no previous session directory is kept
alive to make a load work.

## Audio memory layout

Large decoded sound effects use the modern engine's existing streamed-sample
path so immutable PCM does not become part of every rewind checkpoint.

## Reconstructible resources

A preparation path observes successful capture intervals and updates
the codec's existing current image before the presentation callback on a
predicted capture frame. It finishes audio mixing first. Ordinary serialization
still checks current bytes and writes a complete independent state, including
changes made after preparation. The prediction schedules work only; it never
changes the frontend's capture frequency. Missed predictions expire, loads and
resets clear the schedule, and preparation retains no additional history.
This path defaults on for Windows x86-64 and Linux x86-64/ARM64, including supported Android targets.
`OBOR_STATE_PREPARE=0` disables preparation for diagnostic comparisons without
changing the requested captures or their contents.

Diagnostic input sequences can use the most recent successful load as their
frame origin. This permits matched checkpoint comparisons when a frontend's
load command arrives asynchronously. The option is disabled in ordinary use;
it does not change state contents or the frontend's rewind history.

The resource-state path receives explicit resolved image-member
names, bitmap dimensions, crop coordinates and initialized sprite-body ranges
from engines 3842, 4086, 4432, 6391, 7142, 7533 and 8028. Older engines
also report physical bitmap compaction; consecutive crops compose within the
original source rectangle and invalid provenance falls back to ordinary bytes.
Engine 3400's different sprite encoding remains represented as ordinary state.
Shared code independently reconstructs indexed PNG/GIF images
and RLE8 bodies, requiring exact byte equality before replacing body bytes with
logical zeros in the compressed state. Sprite headers, palettes, pointers,
padding and modified bodies retain their ordinary mutable representation.

All supported implementations also declare exact resident PCM member offsets and
byte counts after a successful sample read. The shared versioned recipe has an
explicit member-slice kind, validates the source and compares the entire body
before omitting bytes. Mixer positions, format parameters and allocation tails
remain ordinary state. Modified samples fall back to raw state; shared and
freed/reused samples obey the same catalog lifetime rules as images. A cold
restore reconstructs from the state recipe and content, without engine handles
or a later session's samples. Unsupported sources and oversized members retain
their complete bytes. The existing bounded source-derived cache is shared by
both kinds; no sample history is retained outside frontend states.

An OBS5 state carries a complete versioned resource manifest in a fixed window,
with a fixed stack window keeping heap and resource addresses independent of
growth; the reader still accepts OBS4. The source reader
uses the current ordinary PACK archive and never resolves a state-provided host
path. A bounded 128 MiB cache contains only losslessly compressed source-derived
resources and their recipe metadata; cache misses
rebuild from the manifest and content. Free, successful realloc, reset and state
restoration invalidate the appropriate current-object provenance. Restoration
preflights resource reconstruction, heap ownership and logical zero ranges
before replacing live bytes. Transient reconstruction staging is capped at
256 MiB; additional resources remain ordinary state bytes.

On Linux, including supported Android targets, updates to a valid coded image can use a bounded
compression pipeline. The owner reads and copies source blocks; one helper
encodes them and computes their checksums. Only the owner updates slots,
metadata and the current decoded cache, in serial block order. Two batches
use less than 2.1 MiB of scratch. The helper starts after a full batch of 32
dirty blocks and is joined before capture returns, repacking, cache invalidation
or further engine execution. Scratch counts are cleared and restoration never
consults them. OBC1 bytes, slot order and capture frequency are unchanged.

The automatic policy requires at least 64 changed 16 KiB blocks and 5 ms of
codec CPU work in the preceding call of the same phase. Preparation and final
serialization keep separate estimates, cleared on cache invalidation or restore.
Owner and helper thread CPU times are added after joining; waits and preemption
do not inflate this estimate, and a shorter parallel wall time does not by
itself disable the next capture's helper. Missing clocks select the serial path.
A changing workload can use the less efficient path once without changing the
state contents. This is a workload policy, never a game identity selector.

Single-CPU execution, allocation/thread failures and unsupported targets retain
the serial path. Detailed per-block timing also uses serial encoding.
`OBOR_STATE_COMPRESSION_WORKER=0` supplies a diagnostic serial control; leaving
it unset uses the compiled platform policy. An explicit `1` bypasses the
workload estimate, while retaining the bounded pipeline and serial fallbacks.
This is compression within one capture, not asynchronous engine execution or
an extra snapshot history.

New resource-state blocks use the compact initial DEFLATE encoding on supported
default targets; changed blocks use LZ4, within the same fixed image capacity.
An optional `OBOR_STATE_RAW_MUTABLE=1` experiment
keeps changed blocks in raw stable slots to measure frontend delta amplification.
Neither format depends on a prior snapshot. Movie workers can be stopped
after all target preflights pass, allowing an earlier non-threaded state to load
from current playback; interior movie snapshots remain unsupported. This also
applies to the asynchronous movie adapter: its shutdown joins active and retired
decoder lifecycles, nested demux/video/audio workers and codec workers before
target state is copied. The running-movie write-watch capture policy is separate
from permission to restore an earlier state. Runtime tests compare repeated
restored continuations and check native Linux tasks return to baseline, including
a movie resolution that activates libvpx's own workers.

Linux x86-64/ARM64 classic decoder workers explicitly register for write-watch
dispatch. The owner pins dispatch before publishing each worker and releases it
after join, so writes between frontend callbacks preserve exact page proofs.
Owner fault recovery remains scoped to its callback; registered workers only
handle protected-page writes, and real/foreign faults keep their prior handler.
Concurrent faults on one page use lock-free epoch stores and idempotent page
unprotection. Rearming, resizing or destroying the watcher requires joined
workers. No watcher means no persistent dispatch. The asynchronous movie layer
declares a different ownership model, including nested/third-party workers;
it retains conservative suspension. `OBOR_STATE_WORKER_WATCH=0` provides a
diagnostic control on the supported classic path, without changing history.

Diagnostic image-capacity choices are shared by the initial frontend query and
engine writer, fixed for the content session and bounded by the existing format
maximum. A smaller budget rejects complete images that cannot fit; it never
truncates them or changes the frontend's history allocation.

After the first successful restore, the frontend's explicit libretro rewind
throttle mode presents the already serialized framebuffer and audio output
without advancing the engine or mixer.
It also holds that complete output across rejected history entries until a
valid older state arrives or the frontend resumes forward playback. This avoids
entering model preparation or restarting movie workers between restored frames.
The audio output replaces the existing static mixing buffer and belongs to the
ordinary snapshot; no separate past-frame history is retained. Unsupported
frontends and ordinary loads retain the forward execution path.

This presentation rule is shared by all engines and state writers. A throttle
label remains authoritative through failed restore callbacks; an old successful
load is not used as a timeout that can restart the engine during held rewind.
Ordinary loads sample live input immediately. Playback direction applies without a diagnostic override. Smart content and compression On remain the defaults on every target.
If rewind starts while model preparation still defers all restores, that
preparation can finish before the first complete snapshot is restored. The
playback-direction flag belongs to the current frontend session, is cleared on
forward playback/reset/unload, and is never serialized into game history.

## Panel order bounds

Dynamic panel tables are indexed only for panels declared by the level.
An order slot without a loaded panel keeps its position and contributes no
render layer. Loaded panels, optional layers and repeated entries retain
their bindings and offsets. A front panel with further images declared before
any panel adds its layers and writes no panel row. Sanitizer fixtures exercise
the order boundaries in every engine with a dynamic panel table.

## Text buffer bounds

Level background and music names, the music name set by a script, included
file names and the names of sounds and music files are copied into fixed
buffers. A name that does not fit is cut at the buffer end and terminated, or,
for a sound sample name, refused as an unreadable sample. Names that fit are
handled as before.

## Model attack type bounds

Optional model `defense normalN` and `offense normalN` entries are checked
against their allocated table extent before accessing it. Each profile retains
its mapping and any extra slot reserved by its model allocation. An entry
outside the supported extent is ignored with a warning in the engine log,
including its file, command and configured limit. Valid entries retain the
engine's existing behavior. Attack numbers in animation names and in attack box
commands are checked against the same extent: an animation name outside it is
an invalid animation name and an attack box falls back to the default attack
type, with a warning in the engine log.

## Session relative filesystem

The native file interposers retain the ABI selected by the target's headers.
Darwin lookups use SDK-provided symbol suffixes rather than an undecorated
legacy entry point. Native lookups are checked against compiled SDK declarations
and the actual forwarder object for both supported Darwin architectures.
Windows function imports use ordinary function relocations so the engine's
partial-link wrappers see them; imported data keeps its normal ABI. Explicit
CRT spellings of directory, descriptor, permission and removal operations share
the same live path resolver as the POSIX spellings.

Builds inspect each engine caller and its static dependency archives against
the actual interposer definitions and recorded partial-link wrapper arguments.
Native forwarders and the glue still use the system library. Their legitimate
imports do not establish whether an engine caller bypassed its session root.
Linux regression controls exercise an existing save root with incompatible
legacy/current status layouts, relative file/directory I/O and a preserved
frontend working directory. The stock frontend smoke retains its fresh/existing
save-directory checks.

Windows stat wrappers accept the caller's native time/file-size buffer ABI
through both underscore and POSIX spellings. They forward to underscore CRT
exports, which are present even when MinGW's optional POSIX aliases are absent.

All engines resolve relative file operations against their own live session
root. Entering a frame does not query or change the frontend process directory.
Operating-system handles remain outside saved states and are rebound to the
current session on a cold load. Genuine resource loads and script file access
still use the filesystem.

Reserved output directories use the same destination for directory creation,
metadata queries, descriptor I/O and stream I/O. Unpacked content retains its
own input root while script saves, logs and screenshots use the frontend's
output location.

Output filenames are derived from the content basename before changing its
extension. Long parent directories never pass through the engines' old
256-byte filename temporary. Each caller supplies its destination capacity;
unrepresentable names and output path joins fail without truncating a save
filename or writing beyond the destination.
Host content paths use a separate bounded 4096-byte representation, including
the session values kept across restoration. They are not shortened to the
engines' logical filename capacity. Oversized host paths fail before boot.
Case-insensitive asset lookup assembles each directory prefix in separate
bounded storage. A path that exceeds the lookup buffer is rejected while
ordinary nested paths retain their complete directory prefix.
Missing inputs and components that exceed the filename buffer are rejected
before opening a directory.
The optional game-log mirror consumes long lines in bounded chunks, preserving
its per-frame work cap without hiding subsequent records behind a long path.

Packed readers consult a bounded index of names in that root before attempting
a loose override. Read-only stream and descriptor probes share that proof,
including script filestream helpers that check loose input before the PAK.
Each absence also needs a native lookup, so unlisted aliases
such as filesystem short names are not discarded. At most 256 root names and
64 exact-spelling absence proofs occupy 80 KiB of name storage per engine.
An absence is usable only on a locally observable filesystem while change
notifications remain valid; mutations invalidate the index. Existing entries retain the original
case-insensitive lookup and override precedence. Unavailable notifications,
unsupported names, enumeration errors or capacity overflow retain the original
lookup instead of inventing an absence. This index contains no game bytes or
rewind history.


### Process runtime storage and cold state loads

Writable data from compiler startup objects and statically linked host runtimes
is process-owned. The linker groups these inputs into the existing `obor_rt`
region, excluded by both pristine-reset and engine-state collectors. This covers
Winpthreads TLS keys/VEH registrations, MinGW CRT on-exit tables and locks,
libgcc/libstdc++ exception bookkeeping and allocator pools, and equivalent static
runtime inputs on ELF targets. Engine and codec data retain their ordinary state
ownership. ELF RELRO inputs keep their original read-only protection. Windows
loader/TLS template sections are also excluded; the previous positional guess
that the first32 bytes of `.bss` belonged to the CRT is removed.
Darwin excludes loader binding tables, constructor tables and TLS sections by
their Mach-O ABI section types, preserving ordinary initialized data and BSS.

Compiler-generated emulated-TLS controls also belong to the current process,
including those emitted alongside engine code rather than inside a runtime
archive. The linker classifies their ABI input-section family into `obor_rt`;
the final-image audit applies the same classification. Their slot indices must
remain associated with the current runtime's per-thread allocations. A bounded
two-process regression initializes TLS objects in opposite orders and verifies
that restoring engine data preserves those associations. It exercises real
GNU ld and LLD layouts while retaining ordinary game globals in the state.

Every final build audits allocated link-map inputs against the actual image
ranges, refusing captured process runtime storage. Darwin targets use external
libSystem and no static language runtime; the gate refuses an unexpected static
runtime input until its ownership is established. It also verifies that Darwin's
split ranges fit the existing fixed tables for every engine. The Windows headless host can
dispatch a private handled exception after `FreeLibrary`, detecting stale
exception callbacks even when the frontend would otherwise exit quietly. The
rewind regression requires this check in fresh and cross-process loads for all
all published profiles, in both compressed and raw modes. No game identity or runtime
symbol address selects the exclusion.
The bounded Windows test batch starts a dedicated Wine prefix with persistent
services, avoiding a server/service restart between hosts. Its server and prefix
are removed on completion or failure; no existing Wine prefix is managed.
CI places this prefix and the large temporary state files on disk, rather than
charging a host tmpfs against the runtime test's memory budget.

### Conditional reconstruction of the presented frame

The 32-bit video backend records the source of its last converted output copy.
At capture, the resource catalog may omit that copy only after proving exact
byte equality with the deterministic ABGR-to-XRGB conversion of the source.
The proof includes the unused output byte. An unchanged proof is reusable only
when both source and output bytes are proven unchanged. The source screen,
palette and logical engine state remain captured. Unsupported formats, stale
sources, previous frames retained across a yield, or any pixel mismatch retain
the ordinary output bytes unless equality is independently proven.

The frame descriptor contains bounded allocation offsets, dimensions and stride;
it never identifies content. Its source must be saved ordinary bytes, without
dependencies on omitted resources. Restore validates the incoming snapshot's
allocation ownership and sparse ranges, then stages conversion from that
snapshot before changing live state. It never reuses mutable frame pixels from
the current game merely because a descriptor matches. Output allocation tails
remain ordinary bytes. Existing fixed state, resource-cache and staging limits
are unchanged. Synthetic cases cover exact equality, modified pixels, source
lifetime, incoming mutable data and atomic rejection of invalid descriptors.

### Load-time state content and compression options

Two options in the System category independently select resource
reconstruction (Smart / Full) and compression (On / Off). The default is
Smart + On. Writer selection is independent of the platform policy for
preparation, encoder maintenance, compression helpers and write tracking.
Smart + Off uses the raw-mutable encoder with unchanged-block proofs and reuse.
Full + Off uses the complete base writer with common restoration and
runtime-storage checks.

The glue samples both options only at content load and passes the selection
through the engine boot ABI. The selection belongs to excluded session runtime
storage, so reset and state restoration cannot overwrite it. Diagnostic
environment variables retain their existing precedence. Incoming state size is
validated by the reader's format and bounds, independently of the current
writer's smaller capacity. Full sessions can open resource reconstruction
services on demand to read a Smart state without changing their writer policy.

All four combinations are available on every platform. A state whose module
address changed is refused before modifying live engine memory, regardless of
the writer. It is not automatically converted to another format. This
limits cross-process Smart and Full loads on macOS.
Authored runtime tests cover every profile and writer/reader combination,
complete 200-frame image/PCM continuations and option latching through reset.

### Refuse module relocation without exact pointer metadata

Both Full and Smart require the saved and current module bases to match on
every platform, before resource staging, worker shutdown or live-memory writes.
The reader does not infer pointer identity from aligned integer values.
Same-base loads retain their existing checks and behavior. Tests shift the
declared module and segment addresses in valid raw and compressed snapshots
for all published profiles and four writers; rejection must leave 200 frames of
image and complete PCM identical to uninterrupted playback. Cross-process
tests distinguish an observed address change from any unexpected load failure.
Every writer also restores within the same process after advancing 200 frames
and must reproduce the original video and complete PCM, even on ASLR hosts.

### Preserve non-UTF-8 bytes in linker maps

Apple ld64 maps can contain literal bytes outside UTF-8. Runtime-storage
auditing reads them with UTF-8 surrogate escapes, retaining every byte while
parsing the ASCII object-origin records as before. Synthetic Mach-O maps
include such bytes in symbols and paths, and still require rejection of
forbidden static-runtime origins. These cases run in the builder preflight;
SDK cross-links alone do not reproduce every native Apple linker behavior.


### Failed capture buffers and manifest storage

The common libretro capture boundary clears the complete supported output
buffer on failure, for every engine and writer. Alternating caller buffers
therefore contain the same invalid representation, avoiding repeated large
deltas from stale payloads in frontends that retain refused captures. Raw and
coded readers reject the invalid header before live engine mutation.
Successful images keep their existing format and bytes. Requests larger than
the engine's 32-bit size API retain four-byte header invalidation. Null and
zero-length output buffers provide no bytes to clear. A frontend that rejects
a size without calling the core remains outside this boundary.

The public state-options regression retains a valid buffer, requests an
undersized capture, tries to load that same full allocation, and requires
refusal. Two hundred subsequent video callbacks and complete PCM must match an
uninterrupted reference before a valid load verifies recovery. All published
profiles and four writers run this probe. Synthetic caller buffers cover early,
partial and oversized refusals, repeated alternation, bounds and unchanged
successful recovery. Nested model-preload regressions also
exercise full-capacity refusals and reject their buffers after preparation ends.

Resource manifests reserve storage with the catalogue's existing bounded
geometric slot capacity during preparation and state adoption. The published
manifest length remains exact, and only logical bytes are copied or stored.
Allocation failure preserves the previous allocation until the ordinary refusal
path handles it; restore preflights retain their atomic behavior. Synthetic
checks cover retirement/reuse, nonzero allocator fill, growth and load failures,
the slot limit and byte equality with the previous writer. No resource proof or
serialized field is omitted by this allocation change.

The complete manifest writer overwrites its 32-byte header and all 600 bytes of every active record. It clears only inactive records, avoiding a redundant full-manifest zero pass while retaining deterministic zero bytes for retired slots. Recipe validation, eligibility proofs, bounds and restore preflights are unchanged. The authored allocation-lifecycle fixture observes actual clear requests in the catalog translation unit, forwards every write to libc, checks A5-filled reserves and canonical streams, and covers retire/reuse/load and allocation failure. This does not infer immutability from an always-writable page.

### Android capture policies and reusable catalogue metadata

Supported Android targets enable the existing guarded write watcher, classic
registered-worker tracking, advance preparation, bounded pool maintenance,
compact initial encoding and the synchronous compression helper. The helper's
policy uses owner/helper thread CPU clocks, with the existing serial fallbacks.
The asynchronous movie adapter still invalidates its page proofs; capturing
with active engine workers remains unsupported.

A bounded hot-page policy is enabled by default on supported page-protection
tracking targets. Only real repeated
CPU writes train it; kernel-I/O marks and empty protection epochs do not. Hot
pages remain writable and return an unknown page epoch to every reuse proof,
including multiple snapshots within the same protection epoch. Learning state
lives outside captured engine memory. Windows retains its native write-watch
backend without protected-page learning. The diagnostic override is generic
and does not identify content.

The resource catalogue retains validated immutable recipe bytes and rewrites
changed owners, flags and inactive records completely. A complete allocation
index merges newly ordered ranges with a validated preceding index, including
raw allocations. Bounds and global nonoverlap are checked before filtering the
omission mask. Loads, changed backing storage, failed preparation and invalid
generations discard the corresponding reuse guarantee. The frontend capacity,
state format, independent-state contract and exact resource comparisons do not
change.

### Native snapshot policies across supported targets

Darwin enables advance preparation, bounded pool maintenance, compact initial
encoding and the synchronous compression helper. The page watcher accepts
only protected arena writes from the owner or registered classic decoder
workers, checking the architecture's saved exception context. It handles
XNU's protection-related SIGBUS, including the shared alignment code used by
its ARM signal adapter, without installing or replacing Mach exception ports.
The saved exception syndrome still rejects actual alignment faults. Pthread
keys retain worker identity across owner callbacks and are
released only after the corresponding workers are joined; compiler TLS does
not pin the dylib. Read and stdio-read interposers prepare kernel destinations
and use the SDK-selected native ABI. The binding audit checks callers,
forwarders and process-local function caches against actual compiled objects.

Windows retains kernel write-watch history while classic decoder workers
execute; captures still refuse active workers, and the asynchronous adapter
continues to invalidate proofs. Native critical sections, condition variables
and a joined Windows thread implement the existing single-helper pipeline.
Thread CPU measurements use GetThreadTimes, with zero reserved for unavailable
measurements and the complete serial fallback. Failure to join an engine
worker cannot release its memory or decrement the live-worker count.

Encoder-helper activation is applied by the actual state consumer on each
supported platform. State-fault recovery drains any interrupted helper outside
the signal or exception handler before reusing its workspace or destroying the
encoder. Partially encoded images are invalidated; successful captures retain
their existing bytes and complete-state contract.
Darwin x86-64 also uses the existing bounded POSIX heap-copy path. Other
AArch64 targets retain their serial large-copy policy to avoid shared-memory
bandwidth contention.

PPM environment pointers, range configuration and emission counters stay in
process runtime storage. Loads cannot restore an expired environment pointer
or suppress the current process's requested diagnostic captures. Trace
initialization and native function lookup caches are also process-local.
The runtime layout remains outside both pristine resets and saved images.
State format, fixed transport capacity, exact resource proofs and the clean
module-address rejection contract remain unchanged.

### Historical rejection boundaries and shared parser safety

Historical profiles retain the earlier user-macro namespace before
3802, nonfatal rejected level values before 3820, tolerant text setters before
3821, and empty-success unknown textual constants before 3826. Later profiles
retain their strict errors. Level selectors stay in their logical numeric
namespace when compiled string arguments are cached. The corrected level name
mapper and safe error/type checks remain enabled instead of restoring unsafe
historical union reads or malformed-input behavior.

## Script property names

Text-property lookups stay within their actual table bounds. Getter and setter
name tables remain separate where their contracts differ, preserving their
declared numeric selectors. Rejected names retain the selected profile's
defined diagnostic and result. Available-property lists stay within their
declared entries.

## Colourmap loading

Historical profiles retain fixed-table slot selection and limits or dynamic
append behavior, with their own counter updates when image loading fails.
Fixed-table queries retain occupied slots above a counter reduced by hole
reuse, while keeping accesses within the initialized allocation. Remap flags
retain their fixed-table or dynamic storage behavior and survive failed growth.
Alternate palettes respect the historical table limit; missing allocations
produce a defined load error.

Inherited palette slots retain their historical copying behavior. Models and
entities retain borrowed maps while they are in use; changing a child model's
maps preserves the data held by its other owners.

## Palette conversion safety

Palette conversion preserves selected colour bytes, untouched slots and native
allocation failures. Missing map or flag data produces a defined failure, and
unselected slots remain untouched. Model loading reports selected conversion
failures while retaining valid models without a palette.

## Colourtable selector bounds

Colourtable queries retain valid colourmap pointers and palette fallback.
Missing indices produce an empty result; invalid fixed-table indices and missing
dynamic storage produce null results. Selector arithmetic stays defined at the
integer limits, and missing models or tables do not cause an invalid read.

## Sprite and statistics queries

Sprite, icon and statistics getters preserve each profile's valid results,
including sprite centers, absent-icon sentinels and model/entity statistics
selection. Missing arguments, unavailable sprite data and indices outside
initialized entries produce an empty result. Sprite filename results must fit
the script string capacity.

Statistics writes preserve model/entity selection, decimal index conversion and
each profile's callback result. Missing arguments and indices outside the
statistics array leave its values unchanged.

## Script list bounds

String lookup keeps adjacent reads within the declared table while retaining
the search order and duplicate preference. Staydown property lookup uses its
own name-table length. Missing entries return a failed lookup.

## Script argument offsets

Drawing calls calculate integer argument offsets before forming array
pointers. Coordinate values, argument order and profile results are preserved.

## Script initialization validation

An absent script reports uninitialized without changing the current script.
Existing scripts retain each profile's return value and current-script selection.

## Script parser table safety

The grammar-table constructor bounds terminal writes to the declared
production count while retaining valid entries and token membership.
The historical parser refuses instructions with an unresolved control target
before recording them; valid label instructions retain their native behavior.
Constant-token prefixes validate room for the added operator and terminator.
Fitting literals retain their exact bytes; a token that cannot hold its prefix
uses the parser's normal error path.
The affected parser propagates a recursive operand's rejection before consuming
its instruction result.

## Script preprocessor safety

Error and warning formatting stays within its message buffer. Fitting text and
native return values are preserved; longer messages have a bounded terminator.

Legacy preprocessor string scanners reject end-of-input, unfinished escapes and
fixed token overflow before consuming an invalid byte. The dynamic-string engine
keeps its existing complete-source-view implementation and receives the same
malformed-input regression coverage. An identifier longer than the token
buffer is cut at the buffer end, with the engine's existing warning.

The script parser releases owned temporary parameter storage after rejecting a
macro definition or call. Diagnostics retain the selected profile's argument
counter and token results. Named global-variable queries skip unnamed slots.

Macro concatenation initializes temporary tokens before copying them, preserving
valid operand expansion and token order.

Historical profiles preserve their source-defined initializer and compile-time
name-conversion passes while retaining complete instruction storage and ordinary
call arguments.

Callback cleanup and copy order preserve each profile's local-variable visibility
while retaining reference-counted interpreter ownership.

Configuration files retain the selected profile's field layout through explicit
conversion, preserving settings values and partial-read behavior.

Level command diagnostics retain the profile's text and blank-line policy;
historical fatal errors request a controlled engine stop.

File-command feedback retains each loader's diagnostic, continuation and input
buffer release. Model-list lookup preserves the profile's zero-command alias
and resulting idle-animation limit updates.

Level-list commands retain their case, blank-line warnings and fatal-error
policy. Invalid level ordering reports the selected profile's diagnostic and
requests a controlled engine stop; input buffers are released safely.

Contained items retain each profile's player-count requirement through level
entry creation, spawning and item drops.

Attack commands retain each profile's accepted names and attack-type mapping,
including numeric suffixes and consecutive freeze/steal updates.

Model inheritance retains each profile's command availability and animation
script compilation. Callback storage remains independently owned, with shared
interpreters retained until their final reference ends.

Combo timing retains each profile's fixed or configurable delay. Unsupported
combo-delay directives follow the profile's original model-list lookup behavior.

CI partitions rewind and state-option matrices into explicit profile groups,
verified for complete and unique coverage in each platform path. The Windows
test host verifies arena release with an actual reserve/release probe; a separate
negative control proves an occupied arena is not reported as released.


### Historical runtime contracts

The selected historical revision controls coupled attack-type numbering,
environmental damage, defense defaults, script numeric selectors, weapon update
order, idle timing, shadow color conversion, native model-save loading,
animation-command grouping, nested interpreter behavior, camera framing and
sample-playback results. Callback names, automatic creation dispatch and
post-compilation reset state follow each profile's source contract. New function
names follow their introduction boundaries.
Model construction preserves each profile's fixed or configured jump, grab and
throw defaults, initial special-move allocation extent and its historical
load-stop response when that allocation fails.
Attack decisions preserve native distance and group probabilities, always-attack
availability, offscreen suppression and model throttling. Attack priority, think
intervals and cooldown responses to target actions follow the selected revision.
Normal attacks retain native wait checks, probability arguments, callback order
and clock arithmetic. AI attack commands retain native argument handling,
switch state and load diagnostics. Jump attacks retain native wait checks,
probability arguments, movement and spawn callback order.
Item searches retain each profile's distance and blink checks. Attack choices
preserve target vulnerability checks and random-call order. Retreat completion
and recovery delays follow the selected revision.
Target searches preserve native candidate order, facing and vulnerability rules,
and each revision's distance reuse.
Blocked-path steering retains the native depth-edge response, blocked count
threshold, wait time and animation callback/reset order.
Avoidance retains native axis selection, screen-edge response, distance bands
and added wait time.
Chasing preserves native facing checks, weighted or per-axis speeds, speed
normalization and close-range reversal with its wait adjustment.
Following retains native parent or supplied-target selection, distance and axis
results, facing and run checks.
Wandering without a target retains native random-draw and turn order, screen
limits, reflection waits and fixed-model behavior.
Platform and obstacle collision queries retain the native per-profile scene
counts, update sites and reset behavior, with bounded integer arithmetic.
Entity combat factors start at their native zero or copied model values.
A model change with no previous model uses an empty platform source.
Wandering retains native chase distances and destination arithmetic. Grab
placement and movement retain each profile's distance checks, eligible types,
lookup coordinates and action order.
An absent model retains the selected revision's diagnostic and leaves entity
state unchanged.
Line parsing preserves each profile's argument count, line capacity and
`MAX_ARG_LEN` script constant. Reader storage remains bounded.
The 4574-era content reader preserves quotes, spaces and comment markers
inside quoted arguments.
Argument lookup preserves the profile's comment recognition, signed-index
scanning and initialized bytes retained between queries.

Authored collision bounds retain each profile's accepted coordinates, frame
conversion order, default depth tolerance and reported impact position.
Coordinate queries validate arguments, animation/frame indices and native
coordinate extents. Unsupported indices return a defined empty value.

WAV reads retain each profile's byte/sample counts and 16-bit padding, with
checked allocation and read sizes. Resident-byte ranges cover the actual loaded
bytes; padding and mutable mixer state remain ordinary state data.
Memory-safety and lifecycle corrections remain active for every profile. The boundary table and limits are recorded in
[choosing a profile](docs/HISTORICAL_PROFILES.md).

Model loading retains source-defined type defaults, subtype spellings and
basemap command admission by profile.
Entity retirement preserves callback placement around the live-entity guard
by profile, with null pointers excluded from the callback.
Platform callbacks retain source-defined local variant tags and initialize
complete variant storage before copying the historical decimal-tagged pointer.
System variables retain source-defined identifiers, field availability, menu
context, platform result types and scalar or live last-hit values by profile.
Shadow-opacity commands, level-event selection and drawing channels follow
each profile's original availability.
Stage-completion display commands and their consumers retain native profile
availability and defaults.
Options and system menus retain native layouts, item availability, selection
order and menu context flags by profile.
Pause-menu fonts and logical offsets follow the selected profile.
Module debug and pause-offset commands retain profile-specific availability
and native argument behavior.

### Reconstructed variants

v3.0 6330-lns-010g reconstructs the published modified 6330 LNS v0.10g source
with LNS Enhancements by Hechelion and Gonzalo MVP. It retains deferred model
loading/unloading, selection, Hall of Fame, menus, script/model properties,
HUD colours and the native 100-entry incoming-attack history. The cached reader
uses unsigned coordinates and its native large-file ABI. Explicit variant tags
and manual choices select the profile; settings and state identity are separate.
The source baseline and reconstruction limits are documented in
[profile provenance](docs/HISTORICAL_PROFILES.md#reconstructed-variants).

v3.0 6391-mod retains four incoming attack IDs, the default multihit correction
and its native cheat toggle. `gotomainmenu(9)` exits character selection.
Explicit variant tags and manual choices
select it. Its settings directory and state identity are separate from 6391.
The variant reader uses the declared profile table for exact, partial and range
tags. Executable labels without a build number do not use compile-date inference.

v3.0 6392-dev reconstructs the author's published test behavior using the later
upstream multihit changes: four incoming attack IDs, the native cheat-menu toggle
(correction enabled by default), and selection-screen return-to-title requests.
`gotomainmenu(9)` is supported.
This is not a recovered copy of the original test sources. Standalone controller
and mod-menu changes do not apply to libretro. See
[profile provenance](docs/HISTORICAL_PROFILES.md#reconstructed-variants).


### Content evidence within declared intervals

Official v3.0 4453, v3.0 4456 and v3.0 6330 releases participate in automatic routing.
Imprecise filename declarations are intersected with bounded syntax evidence;
stable or automatic candidates take priority. Temporary feature removal and
divergent branches are represented explicitly. Conflicting content does not
override the declaration, and the log records the applicable rules. Exact
declarations and unlabelled inference retain their existing priority. See
[source-backed rules](docs/AUTO_SELECTION_RULES.md).

## Projectile terminal health

The 3400 projectile paths retain their native health discount when a projectile
bounces or lands. A discount below the integer range stops at the minimum
integer value. Other projectile fields and callback order remain unchanged.

## Saved script input

Saved-script byte loading validates seek results, nonempty length and complete
reads before parsing, and closes its input stream on success or refusal.
Valid files retain their native last-byte convention and script lifecycle.
Profiles using the earlier script-loading route retain that route.

## Script import initialization

Rejected import construction releases its owned source and interpreter state.
The earlier import diagnostic prints the supplied path. A refusal before the
source is read uses an empty local reference for cleanup. Successful imports
retain their native compilation, exported functions and reference behavior.

## Script text object ownership

String suffix queries validate the requested offset against the source text.

Replacing a text object's contents reuses its existing owned storage in the
older fixed-buffer implementations. Repeated updates retain that allocation. The earlier reuse path and later exact-size replacement path keep
their native behavior; tests check ownership across every retained profile.

Text of 64 or more characters given to a text object is cut at 63
characters and a warning with the received length is written to the engine log;
shorter text is stored unchanged.

In the 3400 and 3741 trees, fixed text storage includes the string terminator
and preserves native padding when contents change. Unavailable storage leaves
an existing owner intact. Queries for an object without text, and fixed-table
callbacks without an active level, return a defined error.

The 3741 and 3842 trees validate text-table indices and growth arithmetic.
Unavailable growth preserves the table and existing objects. Out-of-range
queries and integer or void results follow the selected profile.

The 6391, 7142, 7533 and 8028 trees check element alignment and capacity at
table use. Drawing and level cleanup bound their local loop counts without
changing the declared count. Interior table views cannot be resized or freed
as allocation bases. Independent collection/count updates and valid callback
ordering retain their native behavior.

The 3842 tree keeps text terminators inside owned storage and checks native
string extents before copying. Bounded conversion uses each variant type's
native format. A formatted value that does not fit returns a defined error
without replacing existing text. Earlier partial field updates retain their
profile's order.

Text callbacks validate argument and required result slots before use. Missing
entries have defined results. Valid numeric fields, optional result values, lazy
index results and partial updates retain their selected profile's behavior.

Text queries validate absent stored strings before invoking the string cache.
Present strings retain their contents and the native result type.

Fixed-buffer text conversion checks the formatted length before updating the
stored text. Values that do not fit return a defined error. Valid conversions
retain the native formats, padding and reuse of existing fixed storage.
The 6391, 7142 and 7533 fixed writers also check an existing destination's
remaining allocation capacity before copying or padding it. Insufficient
capacity leaves that destination unchanged.

Level text collection/count accessors preserve native returns and field-update
order. Missing arguments, required result slots and level handles produce
defined errors; valid setters retain optional result slots.

Text property-name lookups retain native selector values and use each table's
actual entry count with bounded string-cache queries. The 4086 and 4432
trees preserve rejected-name returns and the native getter/setter diagnostic
order. Earlier name mappers retain their own warning text. Modular diagnostics
list only the available table entries. The early fixed-buffer text writers
validate cached string IDs before copying. Valid
queries retain the native cache data and released-slot behavior.
Cached names must terminate within their allocated storage before lookup.

Font selection retains its native modulo wrapping. A negative remainder
returns zero or performs no operation before accessing the font table.
Valid font selection, measurement and glyph output retain their native paths.

## Script property error bounds

Unknown-property diagnostics stop at the mapping table's declared length.
A table does not need a trailing null sentinel; rejected names retain their
normal return and error behavior without reading unrelated storage.
Native sanitizer checks cover each affected script entry-point macro.

## Script callback value width

The pain callback stores its attack type and reset flag in a value that holds a
pointer. The modified source assigns the whole pointer-width field, sign-extending
the 32-bit argument, so the script sees the same number on 32-bit and 64-bit hosts
instead of the argument combined with the upper half of the previous pointer.
No other callback argument is affected.

## Encoded sprite safety

The modified sprite encoder measures storage with byte counters without forming
addresses from a null destination. Encoded bytes, allocation sizes and resource notifications
retain their native representation. Clip endpoints use bounded arithmetic;
empty intersections with the output viewport return before raster access.
Indexed font sheets must provide an owned palette with enough entries for the
active output format before their colors are copied. Valid font pixels remain
unchanged. Top clipping advances an optional sprite mask only when it exists;
unmasked indexed sprites retain the same pixels without null-pointer arithmetic.
Transform seeks and cursor steps keep absent mask pointers null.
Encoded sprite validation remains strict.

## Damage-over-time safety

Periodic damage-over-time scans iterate over the declared effect slots. The
final valid slot retains its tick and expiration behavior without an extra
iteration beyond the effect arrays.


## Script container alignment

Script containers retain their pointer values and native copy and cleanup order
when embedded records have narrower alignment than host pointers. Access uses
byte copies without changing the record layout. Missing containers are ignored.
Allocation and release accept byte storage for packed pointer fields, using
aligned local pointer values before accessing or releasing scripts.

Binding-script destruction callbacks follow their profile's source declaration
order while the shared record layout remains unchanged.

## Native hit-pause timing

Hit-pause accumulation and animation resets follow each profile's frame-based
or timer-based rules. The pause state shares storage without changing the
entity record extent.

Animation refusal diagnostics follow each profile's contract. Idle target
queries retain their native context, and a missing context leaves a defined
idle fallback.

Animation-frame spawn, summon and removal order, removal attack defaults and
script interruption follow the selected profile. Idle context restoration
preserves the profile's explicit scan or animation-series behavior.
In 5134 and 6119, both animation-driven unsummoning and parent removal send
the original attack selector to callbacks. Reaction lookups use the normal
slot for a selector outside the available attack types.

Fresh script records retain the selected profile's initial validity marker
and empty variables, with explicit initialization handled separately.

## Drawing record alignment

Drawing methods retain their field values, offsets and sizes when embedded in
packed engine records. Their declared alignment permits safe property changes
and drawing calls through those records.

## Background coordinate inputs

Layer drawing checks computed positions before integer conversion and local
translation. An out-of-range position skips that layer. Defined truncation,
layer order and repetition follow the selected profile.

## Primitive coordinate bounds

Point coordinates retain the selected profile's color and blending behavior.
Profiles with next-row drawing at the right edge preserve it when the next
row exists. Points that would address pixels beyond the image are discarded.

## Screen blend bounds

Screen drawing selects blend operations within each profile's supported range.
Missing indexed tables use transparent copy. Unavailable true-color operations
use the existing unblended path. Valid native blend and tint selections retain
their operation and side effects. Level loading requests a blending table only
for a selector inside the table list; other values are kept as written.

Optional true-color blend tables are filled when memory is available. If a
table allocation is refused, the pixel mixer uses its native blend arithmetic.


## Bitmap row bounds

Bitmap row reads stay within the requested output width. Palette-only reads
retain their native behavior. Bitmap loading applies the selected profile's
native image dimensions.

## Lowercase byte domain

Byte-count lowercase conversion passes unsigned byte values to the character
conversion function, preserving ASCII conversion and embedded zero bytes.

## Triangle numeric diagnostics

Numeric diagnostics for triangle script calls print the signed argument value.
Valid vertex coordinates and texture assignments retain their native results.

## Target detection arithmetic

Target detection adds perception adjustments with wide integer arithmetic.
Valid thresholds and native candidate order, range and faction rules are retained.

## Draw method input bounds

Bound animation drawing-method indices and reject a missing table before
accessing it. Preserve native assertion order and policy, valid pointer aliases
and the null-method assignment accepted when historical assertions are disabled.

Drawing diagnostics retain each source revision's assertion expression, function
and original file/line. Active assertions stop the engine through its controlled
exit; disabled historical assertions do not evaluate the predicate.
For reconstructed variants, locations refer to their documented source basis.

## Frame input bounds

Validate an entity, its animation and its frame index before changing animation
state or invoking frame services. Reject missing animations, nonpositive frame
counts and invalid signed or unsigned indices; preserve valid frame processing.

## Remap flag bounds

Keep remap flag writes inside the allocated table when map creation is refused.
Preserve valid flag updates, loader results and source-defined diagnostics.

## Path output initialization

Reserve space using the native waypoint element size and initialize the final
returned movement point to the entity's current position. Preserve the
source-defined coordinate prefix, count, search order and movement caller.

## Attack query input bounds

Validate required attack-query arguments, animation frames and vector indices.
Preserve valid attack values and source-defined scalar selector behavior.
Keep attack frame-table capacity independent of the script-editable frame count.
Preserve each profile's instance indexing and defined empty-property results.

## Defense query input bounds

Validate defense query arguments and indices against the configured table size.
Preserve valid table entries, model or entity values, optional selectors and
each profile's error results.

## GIF memory bounds

Keep GIF dictionaries, pixel writes, palettes and filenames within their storage
limits. Handle unavailable decoder storage cleanly and access packed screen
references through aligned local values. Preserve valid decoded pixel bytes.

## Level time limits

The 5134 and 6119 profiles retain their time-limit damage, countdown
display and timer callback order.

## Obstacle collision callbacks

The 5134 and 6119 profiles require the obstacle to lie strictly ahead on the
movement axis. On contact they set and clear the `self` and `obstacle` script
locals. Profiles whose original callback supplies `plane` set and clear that
local for both contact axes.

## Platform and wall contact

The 5134 and 6119 profiles report platform callback axes 1 and 2. Their wall
lookup ceiling is 999999 during movement and jumping. The `checkwall` script
function starts at 100000 and uses the caller's height when supplied.

## Script terrain queries

The 5134 and 6119 profiles bind `checkbasemapindex` to the height query.
Profiles that define `checkbase` expose it under its original script name.

## Script axis properties

The 6330 and 6391 profiles expose the original axis property functions.
Their principal-axis setters use the numeric `y` selector to write `x`.

## Script system variables

The 5134 and 6119 profiles preserve the original 117 system variable names
and their numeric selectors. Position, scroll and last-hit coordinate writes
use the original integer conversion.

## Script constants and typed level indices

The 5134 and 6119 profiles use their original state and platform constant
names. Their typed level getters and setters accept the original numeric
indices returned by `openborconstant`.
The 5134, 6119 and 6330 profiles retain the original decimal tag and integer
conversion for the legacy background speed queries. Conversions outside the
script integer range follow the standard refusal.

## Script text limits

The 5134 and 6119 profiles use their original lengths for script tokens, text
object values and music names from scripts and levels. The current track name
retains the profile's original length when a scene can restore it. Script text
keeps a terminating byte within the core's shared storage.

## Script decimal negation

Profiles whose original script interpreter evaluated decimal unary minus
through both numeric branches preserve the original result. The minimum
script integer retains its value under negation.

## HUD model validation

Player selection checks resolved models before drawing icons, joining, copying
names or selecting colours. Missing selections retain a stable joining state;
valid selections preserve native lookup timing, navigation and player changes.

## Slow motion counters

Slow motion retains each profile's counter width, activation and reset order.
Signed counter successors have defined results at the integer endpoint without
changing the stored fields.

## Vulnerable frame queries

Vulnerability queries retain native flag values, current-frame defaults and
argument errors. Unavailable animation or frame storage produces an empty result.

## Animation ID bounds

Animation, animation-property and attack ID translation preserve native
numbering and give unsupported integer endpoints a defined invalid result.
Attack and counter reactions select an animation only when its follow-up
entry is available.

## Entity property argument presence

An entity property query given only an entity and a property name sees an empty
value wherever a property reads an optional third argument, instead of storage
beyond the call. Calls that supply the argument keep their results.

## Player property inputs

Player queries and changes validate slots, name capacity and optional indices
before use. Valid stored values, conversion defaults and historical return
conventions are retained; invalid data produces a defined failure.

## Pickup inputs

Pickup navigation checks object presence before calculating movement. Missing
objects return without changing state; valid movement and animation are retained.

## Duck attack target

The AI skips the duck attack when its target search returns no entity.
When a target is available, the usual cooldown update precedes the stance check.
Profiles 8020, 8023, 8023-ncc-dev, 8025 and 8028 use the indirect damage permission for the AI's duck
decision and duck attack, matching their original compiled engines.

## Toss inputs

Toss script calls validate result storage and handle representation. NULL,
numeric defaults, movement and rejection results retain each profile behavior.

## Numeric argument inputs

Decimal conversion rejects missing input or output storage before use, retaining
valid numeric results and the destination value on failure.

## Script record alignment

Script records support their native packed containers while preserving existing
member offsets and sizes. Shared references use byte copies for pointer slots;
release order and ownership counts are preserved.
Packed script properties copy reference values for reads, writes and
diagnostic display.

## Script health arithmetic

Direct script damage uses a wide intermediate and defined signed health
endpoints. Representable results, the kill threshold and native argument and
callback order are preserved in each profile.

## Level consumer storage

Saved names display within their fixed-width record fields without changing
saved bytes. Selector replacement releases its previous owned string after the
new copy exists; fixed selector buffers retain their native limit and terminate.

## Restored player names

Restored player-name fields have an in-field terminator. The native fixed-width
copy, saved bytes and every already-terminated destination byte are preserved.

## Script heap entry types

Heap disposal checks the recorded object owner before reading a typed object.
Native tag predicates, destructor callbacks and release order are retained.

## Script heap lifecycle

A script cleanup callback can release other objects. The active script stays
live until its callback returns, and the original heap entry is removed even
if a nested release moves the cursor. Shutdown retains the callback's
traversal order and skips objects it has already released.

## Script heap index

Script `free()` finds an allocation through a pointer index instead of
scanning the heap list, and arrays are stored unnamed in that list so removing
one does not scan a shared name bucket. An unnamed heap entry is an array for
disposal and for the shutdown dump. Allocation order, ownership, nested
cleanup and the order of the list are those of the original. An allocation
the index could not record is found by the list scan. All profiles of the
3400, 3741, 3842, 4086, 4432, 6391, 7142, 7533 and 8028 engines run it. The index design was contributed by zanac in
[pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## Sprite name index

Loading a sprite looks up the already loaded entries of its file name through
a name index instead of comparing every loaded sprite. The entries of a name are
visited in the order of the original scan and each is still compared with the
case-insensitive name test, so the shared sprite, its offset check and the
returned index are unchanged. A missing name uses the original scan. All
profiles of the 3400, 3741, 3842, 4086, 4432, 6391, 7142, 7533 and 8028 engines run it. A script that rewrites the file
name of a loaded sprite makes the index start again from the names the entries
then hold. The index design was contributed by zanac in
[pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 8028-fab file cache

In the v4.0 8028-fab profile only, a PAK read blocked on a cache block is
served before stream read-ahead and returns as soon as its block is cached,
so many open streams cannot starve it. Every other profile keeps the original
file cache. The change was contributed by zanac in
[pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 8028-fab script functions

In the v4.0 8028-fab profile only, game scripts have two additions.
`rumble(player, msec)` asks the engine's own rumble path, under the player's
vibration setting and the Rumble option, to vibrate the pad of
player 0 to 3 and returns 1; a player or a duration out of range returns 0.
`openborvariant("credit_mode")` reads how the core takes credits: 0 Game
Console, 1 Arcade Machine in Free Play, 2 Arcade Machine with coins. Every
other profile rejects both names, as its official build does. The functions
were contributed by zanac in
[pull request 24](https://github.com/retrodiv/AnyBOR-libretro/pull/24) and
[pull request 29](https://github.com/retrodiv/AnyBOR-libretro/pull/29).

The profile also has `getglobalvarat(name, index)`, `setglobalvarat(name, index,
value)`, `getlocalvarat(name, index)` and `setlocalvarat(name, index, value)`.
They use the variable that `getglobalvar(name + index)` and the others use, so a
script can mix the two forms, without making a new string for the name. The
original functions are unchanged. zanac contributed them in
[pull request 37](https://github.com/retrodiv/AnyBOR-libretro/pull/37).

`hidejointext(player, hide)` stops the engine from writing the join text of a
player without an entity (Credit n, Press Start, Please Wait, INSERT COIN, GAME
OVER) when hide is not 0, so that a script can draw its own text in that slot,
and gives it back with 0. The HUD of a player in the game and the text of a
player who is choosing a character are not touched. It returns 1, or 0 for a
player out of range; a savestate keeps the choice and a new game clears it.
zanac contributed it in
[pull request 38](https://github.com/retrodiv/AnyBOR-libretro/pull/38).

## File cache blocked reader

A PAK read that the file cache cannot satisfy asks the cache for the block and
runs the cache until it arrives. When the open files and their read-ahead
windows protect every cache block, the block just read is the only candidate
for eviction and the cache reads the next block of its run over it, so the
reader waits for ever. A read that has waited longer than the cache needs to
refill itself is served first and returns as soon as its block is cached,
without another block read over it. Reads that finish in the original read the
same blocks in the same order. The 8028 engine runs it, which includes every
profile of that engine; the other engines keep their original file cache.

## Script array storage

Array creation validates its inputs and allocation size. Variable-list creation
checks internal allocations before initialization. Valid array contents and
results retain their native behavior; internal allocation refusal stops the
engine through its controlled exit.

## Script constructor storage

Script creation checks object and local-variable storage before initializing it.
A refused internal allocation stops the engine through its controlled exit.
Successful initialization retains native values and callback behavior.

## Script variable storage

Global variable initialization checks allocation sizes and refused storage.
Indexed table growth preserves existing values on allocation failure and keeps
a source slot valid when storage moves. Named-slot allocation failure leaves
the current list intact.

Optional table shrinking preserves its existing storage on allocation refusal;
the completed logical deletion and its result remain valid.

## Script variable ownership

Entities and arrays can share the same variable collection. Releasing one
owner keeps the collection alive for the others, including a model-copy
callback that borrows the previous entity's collection.

A registry of chained buckets maps each array handle to its collection.
Static engine data is part of every save state and rewind frame, so the
registry has a fixed 4096 buckets (32 KiB on 64-bit targets): 65536 buckets
would add 512 KiB to every state while making lookups with tens of thousands
of live arrays only slightly faster. A multiplicative hash of the handle
address spreads arrays evenly over the buckets. Lookups compare addresses
only, so bucket order is never observable. The multiplicative hash was
contributed by zanac in
[pull request 19](https://github.com/retrodiv/AnyBOR-libretro/pull/19).

## Text table ownership

Text operations use the initialized entries of the level's own tables.
Changing the visible collection or count preserves the script property values.
Level cleanup releases the tables the level allocated.

## Animation query inputs

The legacy animation property query uses the entity's current animation.
It validates the current animation and optional arguments before reading
their data. Model-copy callbacks can query the previous entity.

The walking animation uses the selected profile's direction value. Script
queries return the value used to select the next animation frame.

## Animation frame ownership

Repeated jump-frame and dive directives reset the animation's existing
jump-frame record before applying the new values.

Animation cleanup releases the initialized frame tables and collision entries
using their allocation counts. Script edits to the visible frame count do
not change which storage the animation owns.

Script loading stops on terminal preprocessing failures, EOF during error
recovery, or preprocessing or import nesting beyond 128 levels, and cyclic active imports. The error screen retains
the resource and source position while the frontend can close the content.

## Content error reason

Capture explicit engine shutdown diagnostics before cleanup through a bounded
session channel. Preserve the initial reason and use a bounded current-session
log only as fallback. Historical shutdown formatting retains its text within
the destination capacity.

## Hierarchical allocation links

Detached multimedia allocation records rebuild their internal sibling links after reallocation. Attached records retain their external links and child ownership.


## Historical argument and selection data

Argument reading and constant values retain profile-specific extents.
Selection text and saved-game records retain their native byte widths and
partial-read behavior.


## Native script call inputs

Seed, video and rounding calls reject missing argument slots before use.
Defined conversions, seed values, callback results and result ownership are
preserved. Integer truncation rejects values outside its signed 32-bit result.
Video calls retain native path and optional-flag forwarding; builds without
video playback report the supplied path with a defined diagnostic.


## Sample channel inputs

Sample script calls check missing argument slots before use. Per-channel pause
and query helpers retain access to every allocated channel slot and reject
indices outside that storage. Global pause changes the configured channels.
Native truth conversion, result writes and return conventions are preserved.

## Script and entity index bounds

Weapon changes treat animation slots beyond a model's loaded table as empty.
Bound-entity frame matching reads the current animation's frame count. Unknown
`staydown` subproperty names are reported without reading past the name list.
