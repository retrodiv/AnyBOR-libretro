# Changelog

## 0.3.142

- The v4.0 8028-fab profile adds the script function `hidejointext(player,
  hide)`: a game can switch off the engine's Credit, Press Start, Please Wait,
  INSERT COIN and GAME OVER text of an empty player slot and draw its own there.
- This change is based on zanac's contribution in
  [pull request 38](https://github.com/retrodiv/AnyBOR-libretro/pull/38).

## 0.3.141

- The v4.0 8028-fab profile adds the script functions `getglobalvarat(name,
  index)`, `setglobalvarat(name, index, value)`, `getlocalvarat(name, index)`
  and `setlocalvarat(name, index, value)`. They use the variable of
  `name + index`, faster.
- This change is based on zanac's contribution in
  [pull request 37](https://github.com/retrodiv/AnyBOR-libretro/pull/37).

## 0.3.140

- Games whose scripts keep many variables or arrays run faster: looking up a
  name takes less time and the arrays take less memory, in every profile.
  Scripts get the same results.
- This change is based on zanac's contribution in
  [pull request 36](https://github.com/retrodiv/AnyBOR-libretro/pull/36).

## 0.3.139

- In an arcade machine, coins inserted while the engine is loading are no
  longer lost: they are counted when the game reads the controls again, and a
  saved state keeps the ones still waiting.
- This change is based on zanac's contribution in
  [pull request 35](https://github.com/retrodiv/AnyBOR-libretro/pull/35).

## 0.3.138

- Fix a compiler warning in the `.controls` support that stopped test builds
  with newer GCC releases. The core behaves as before.

## 0.3.137

- Rumble now offers Game-Defined, Enabled and Disabled. Game-Defined, the
  default, follows the vibration setting of the game for each player, which
  starts off: turn it on in the key setup menu or choose Enabled. Enabled and
  Disabled also hide that menu row. Builds before 6229 never vibrate and do
  not show the option. Earlier On or Off choices return to Game-Defined.

## 0.3.136

- Update the source tests for the arcade credits of 0.3.132, the refused
  property writes of early builds and the device menu of build 7369. The core
  is unchanged.

## 0.3.135

- Implacable March, Multihit Glitch and Touch of Death now offer Game-Defined,
  Enabled and Disabled, and Health and Energy offer Game-Defined, Normal and
  Infinite. Game-Defined shows the value of the loaded game, and Lives and
  Credits show Infinite when the game turns that cheat on. A game can no
  longer change a cheat you have forced. Choices previously stored as On or
  Off return to Game-Defined.

## 0.3.134

- The v3.0 7369-dev, v3.0 7391-dev and v4.0 8023-ncc-dev profiles read and
  write `<game>.controls` and `default.controls` in the format of their
  original builds, so those files can be exchanged in both directions; files
  in the former format are converted.

## 0.3.133

- Draw large blended boxes (full screen tints, fades and flashes) faster, in
  every profile. The drawn pixels are unchanged.
- This change is based on zanac's contribution in
  [pull request 34](https://github.com/retrodiv/AnyBOR-libretro/pull/34).

## 0.3.132

- In an arcade machine with individual coin slots, `getplayerproperty(player,
  "credits")` counts the coins that player has inserted before joining, as the
  engine's own title does. The v3.0 3020-dev to 3482 profiles are unchanged:
  as in those builds, a script reads no property of a player who has not joined.
- This change is based on zanac's proposal in
  [issue 33](https://github.com/retrodiv/AnyBOR-libretro/issues/33).

## 0.3.131

- Settings files: after a file of another version or an unreadable one, the
  Exit keys are kept as the original builds keep them (every key word on
  builds before 7404). 6330-lns-010g writes its own default attack 2, jump and
  special keys.

## 0.3.130

- v3.0 3366 to 3551 profiles: when a script sets a zoom with a negative scale
  whose window misses the screen, the previous frame stays on screen under the
  layers above the zoom, as in those builds.

## 0.3.129

- Update the source tests for the level loading fixes of 0.3.125 to 0.3.128.
  The core is unchanged.

## 0.3.128

- v3.0 3143 to 3208 profiles: warnings for nonnumeric "loadingbg" values are
  logged left to right, as in those builds.

## 0.3.127

- v3.0 3880 profile: when a spawn "@script" ends the level file, the loading
  bar gets the same position as in that build.

## 0.3.126

- A negative or too large "alpha" in the layers or spawn entries of a level no
  longer makes the core fail; the level loads with the value as written.

## 0.3.125

- v3.0 3500 to 3738 profiles: a level with a "frontpanel" line with several
  images before its first "panel" loads, as in those builds.

## 0.3.124

- Fix an unstable build test of extracted ZIP content that depended on the clock.
  The core is unchanged.

## 0.3.123

- Fix a build test of the early settings records that did not compile on macOS.
  The core is unchanged.

## 0.3.122

- Game settings files (`<game>.cfg` and `default.cfg`) can be exchanged in both
  directions with the original Windows builds of the profiles: they use the
  original format and the original keyboard and joystick numbers. Files saved by
  earlier AnyBOR versions are converted. The separate controls file of the
  7369 to 7391 and 8023-ncc-dev profiles keeps the core's format.

## 0.3.121

- Fix build tests of the player status, time-over and level update order contracts
  that did not provide the arcade start-waiting query. The core is unchanged.

## 0.3.120

- v3.0 3761-dev to 3824 profiles: `openborconstant("ANI_FREESPECIAL")`, without a
  number, gives the animation number again, as in those builds.

## 0.3.119

- v3.0 3761-dev to 3824 profiles: `openbor_transconst("ANI_FREESPECIAL")`, without a
  number, is left untranslated, as in those builds.

## 0.3.118

- Fix a build test of the level update order that did not provide the arcade
  start-waiting query. The core is unchanged.

## 0.3.117

- v3.0 7391-dev and 7420-dev: the debug log written for a child spawn setting
  shows its type and option numbers as those builds did.

## 0.3.116

- v4.0 8028-fab: game scripts can read how the core takes credits with
  `openborvariant("credit_mode")`: 0 Game Console, 1 Arcade Machine in Free Play,
  2 Arcade Machine with coins. Other profiles are unchanged.
- This change is based on zanac's contribution in
  [pull request 29](https://github.com/retrodiv/AnyBOR-libretro/pull/29).

## 0.3.115

- v4.0 8028-fab: game scripts can vibrate a player's pad with
  `rumble(player, msec)`. Other profiles are unchanged.
- This change is based on zanac's contribution in
  [pull request 24](https://github.com/retrodiv/AnyBOR-libretro/pull/24).

## 0.3.114

- Find the array of script `get()`, `set()`, `size()` and `add()` calls faster
  when a script reads the same arrays repeatedly among a very large number of
  live ones, in the v3.0 6997-dev, 7039-dev, 7086-dev, 7091-dev, 7123-dev, v4.0
  7142-alpha, v3.0 7369-dev, 7391-dev, 7420-dev, v4.0 7530, 7533, 7555, 7556,
  7612-dev, 7735, 8020-dev, 8023-dev, 8023-ncc-dev, 8025-dev, 8028-dev and
  8028-fab profiles. Results are unchanged.
- This change is based on zanac's contribution in
  [pull request 28](https://github.com/retrodiv/AnyBOR-libretro/pull/28).

## 0.3.113

- In an arcade machine with individual coin slots, a level without players, such
  as a title the game plays as a level, no longer ends at once while a player can
  still start: with coins inserted, or in Free Play before anybody has played.
  The game could loop through its game over and hall of fame without reaching the
  title.
- This change is based on zanac's proposal in
  [pull request 30](https://github.com/retrodiv/AnyBOR-libretro/pull/30).

## 0.3.112

- v4.0 4011: a special move that may only be cancelled from the idle animation keeps that condition.

## 0.3.111

- Correct the native file ABI regression fixture for file sizes.

## 0.3.110

- Correct the ZIP member name regression test for hosts that use UTF-8 paths.

## 0.3.109

- Correct the historical path lookup regression probe and its assertion boundary.

## 0.3.108

- Correct the regression tests for the ZIP loading option registration.

## 0.3.107

- Extract a ZIP member whose name is not UTF-8 on Windows and macOS. Such a name
  is in the legacy CP437 code page the ZIP format defines for it; those hosts
  open files by UTF-8 names only, so extraction failed with "Could not extract
  ... from the ZIP". The name is now transcoded from CP437, and the in-place
  and extraction routes use the same name, and so does a ZIP nested in another
  archive. Other hosts keep every byte of the name.

## 0.3.106

- A zero-byte PAK or SPK inside a ZIP is no longer a candidate game. The
  original engine loads the loose `data` folder beside it, so a ZIP holding an
  unpacked game, an empty PAK and program files loads that folder, in place
  when it is stored and from the cache otherwise. Before, the empty PAK was
  refused as an "unrecognizable PAK or data/models.txt candidate".

## 0.3.105

- Read a stored loose game or PAK directly from its ZIP when the ZIP also holds
  program files, such as a tool or an engine executable. The programs are
  verified and identify the engine build exactly as after extraction. A program
  that carries an archive after its sections, a bare RAR5 stream, a nested ZIP
  and a compressed program beside a PAK still use the cache.

## 0.3.104

- Load a ZIP of up to 131072 entries. The limit was 8192, which refused games
  made of many small files, whether stored or compressed, with the generic
  "Could not load a single OpenBOR game from the ZIP" message. Nested archives
  inside a ZIP keep the shared 8192-entry quota.
- A ZIP refused during preparation now names the reason on the error screen
  and in the log: entry count, unsafe path, link, size or expansion limit,
  free space, several games, or no game.

## 0.3.103

- The regression fixtures of the v3.0 6330-lns-010g profile cite the
  [gonzalomvp/openbor](https://github.com/gonzalomvp/openbor) source commit
  recorded in its provenance instead of the uploaded copy of it. The profile
  itself is unchanged.

## 0.3.102

- Credit gonzalomvp, author of the v6330-fflns branch of
  [gonzalomvp/openbor](https://github.com/gonzalomvp/openbor), as the source
  of the v3.0 6330-lns-010g profile, and record that
  [AveyondFly/openbor-fflns](https://github.com/AveyondFly/openbor-fflns),
  uploaded by yizhigai, holds a copy of that branch. The profile itself is
  unchanged.

## 0.3.101

- Read a loose game directly from its ZIP when every file is uncompressed and
  no content transform applies, instead of extracting it to the cache. The ZIP
  stays read-only; saves, settings and logs keep their usual locations. ZIP
  Loading Mode in Development is now `Read Stored ZIP Content In Place`
  (default) or `Always Extract to Cache`; the earlier option key and its value
  `Read Stored PAKs In Place` are removed without migration. Compressed
  members, nested archives, descriptors and transforms use the cache.

## 0.3.100

- Read a supported uncompressed PAK directly from its ZIP when no content
  transform applies. ZIP Loading Mode in Development can force extraction
  to the cache. ZIPs that require preparation use the cache in either mode.

## 0.3.99

- The script API of the v3.0 6392-dev profile has no `backtotitle` function;
  selection-screen title requests use `gotomainmenu(9)`.

## 0.3.98

- The profiles of builds 3020 to 4905 no longer vibrate the controller, as
  their original builds did not.

## 0.3.97

- The profiles of builds 3020 to 3062 start a new `OpenBorLog.txt` on each run,
  as their original builds do.

## 0.3.96

- In the profiles of builds 3761 to 3813, a script file search whose path starts
  with a slash or repeats one stops the game with the same error as the
  original build.

## 0.3.95

- A script call to `checkplatformbetween` with three arguments reports no
  platform in the v4.0 profiles instead of reading past its arguments.

## 0.3.92

- In the v3.0 3400 profiles, the draw method fields `flag`, `flipx`, `flipy`
  and `transbg` are signed one-bit fields as in the original builds, so a set
  field reads back as -1 in layer properties and `setdrawmethod`.

## 0.3.90

- On Linux, the memory kept free for the system scales with the total memory
  of the machine (one sixteenth, between 32 and 128 MB) instead of a fixed
  128 MB, so devices with little memory can load larger scenes. Machines with
  2 GB or more keep 128 MB.
- This change is based on cjom's work in the REG-Linux fork
  ([7a5440f2](https://github.com/REG-Linux/AnyBOR-libretro/commit/7a5440f287e40b9783a7ec5b4ad7eaed29f118a4)).

## 0.3.89

- On Linux ARM64, the core links at an address that fits kernels with a
  39-bit user address space, so save states from an earlier session load again
  there instead of being rejected.
- This change is based on cjom's work in the REG-Linux fork
  ([5c20f988](https://github.com/REG-Linux/AnyBOR-libretro/commit/5c20f988326cc3184b0068ff49579ede14d38240)).

## 0.3.86

- Fix a crash in the v4.0 profiles when a level with more than 150 entities
  ends and the next input refresh reads a player entity that had been released.

## 0.3.83

- Run faster in scenes with many entities when none of the loaded models has a
  platform, in every profile. The results are unchanged.
- This change is based on zanac's contribution in
  [pull request 23](https://github.com/retrodiv/AnyBOR-libretro/pull/23).

## 0.3.77

- Draw multiply blending faster on x86-64, ARM64 and RISC-V, in every profile
  except the v3.0 profiles before 3454. On macOS it applies to screen layers,
  not to sprites.
- Draw colour-keyed screen layers faster on Linux and Windows, x86-64 and
  ARM64, and on Android.
- Convert 32-bit frames faster on Linux and Windows.
- The drawn pixels are unchanged.
- This change is based on zanac's proposal in
  [issue 21](https://github.com/retrodiv/AnyBOR-libretro/issues/21).

## 0.3.64

- Find the array of script `get()`, `set()` and `size()` calls faster in
  content that keeps many script arrays alive, in the v3.0 6997-dev, 7039-dev,
  7086-dev, 7091-dev, 7123-dev, v4.0 7142-alpha, v3.0 7369-dev, 7391-dev,
  7420-dev, v4.0 7530, 7533, 7555, 7556, 7612-dev, 7735, 8020-dev, 8023-dev,
  8023-ncc-dev, 8025-dev, 8028-dev and 8028-fab profiles. Results, save states
  and rewind are unchanged.
- This change is based on zanac's contribution in
  [pull request 19](https://github.com/retrodiv/AnyBOR-libretro/pull/19).

## 0.3.62

- Opening a row of the key setup menu discards the pending key in the v3.0
  profiles from 3020-dev to 4129, as the desktop builds of those versions did,
  so the button that opened the row is no longer bound to it at once.

## 0.3.61

- In the engine's own key setup menu, a button pressed while a row waits for a
  key binds to that row and stays bound, in every profile that edits each
  player's key row. The menu and the key scan now read the same press, so the
  press no longer acts a second time on the menu: it does not clear the row
  again, move the cursor or, with the escape button, leave the menu and discard
  the changes. Escape while a row waits cancels only that row, as in the
  original engines.

## 0.3.60

- Settings saved by the engine keep each player's key row as stored, even when
  it has no binding, in the v3.0 6997-dev, 7039-dev, 7086-dev, 7091-dev,
  7123-dev, v4.0 7142-alpha, v3.0 7420-dev, v4.0 7530, 7533, 7555, 7556,
  7612-dev and 7735 profiles, as in the original engine. Players 2-4 receive
  their own default RetroPad bindings when no settings are saved.

## 0.3.59

- State in the README that DIP switch settings are supported and that
  compatible games can run as a game console, the default, or as a
  coin-operated arcade machine.

## 0.3.58

- Settings saved by the engine keep each player's key row as stored, even when
  it has no binding, in the v4.0 8020-dev, 8023-dev, 8025-dev, 8028-dev and
  8028-fab profiles, as in the original engine. Players 2-4 receive their own
  default RetroPad bindings when no settings are saved.

## 0.3.57

- While coins are accepted (an Arcade Machine System Type, or Allow Inserting
  Coins On) and every player is out, a coin restarts the engine's countdown
  before the end of the game from its full value, and a press of attack, jump,
  special or Start skips the rest of its current unit. Start from a player
  with a credit available still joins or continues. The game console without
  coins is unchanged.

## 0.3.56

- Rename the Default value of Lives, Credits, Health, Energy and Coin Slots to
  Game-Defined, which is also the stored value; a stored `Default` is no longer
  recognised and selects Game-Defined, the default. System Type keeps Default
  (Game Console) and Coins Per Credit keeps 1 as its default.

## 0.3.55

- Add Coin Slots (`anybor_coin_slots`) to the DIP Switches category, after
  Coins Per Credit and shown only with an Arcade Machine System Type. Default
  follows the game's `noshare`; Shared gives all players one coin slot and one
  credit pool; Individual gives each player their own coin slot, credit pool
  and count of coins towards a credit. The title, Coins Per Credit and the
  in-game insert text follow the chosen pools.

## 0.3.54

- With an Arcade Machine System Type, or with Allow Inserting Coins On, a
  player who is not playing and has no credit available sees a blinking INSERT
  COIN during play where the engine shows GAME OVER, in the same font and
  position; on an Arcade Machine, a credit that costs 2 to 9 coins shows INSERT
  N COINS or INSERT 1 COIN instead. The engine's Press Start prompt returns once
  a credit exists and stays with Coins Per Credit 0 (Free Play).

## 0.3.53

- Add Coins Per Credit (`anybor_coins_per_credit`) to the DIP Switches
  category, after System Type and shown only with an Arcade Machine System
  Type: 1/4 and 1/2 give four or two credits for each coin, 0 (Free Play) lets
  Start alone begin a game with FREE PLAY on the title, 1 (the default) gives
  one credit per coin, and 2 to 9 need that many coins for each credit. Until
  a credit is complete the title shows INSERT N COINS or INSERT 1 COIN with the
  coins still missing; those coins are kept until they complete a credit, also
  between games, and with `noshare` each player counts their own. An Arcade
  Machine hides the Credits option and ignores it: the machine starts with no
  credits, and free play comes only from Coins Per Credit 0.

## 0.3.52

- With an Arcade Machine System Type, the title with credits inserted shows
  PRESS START one line above the row of INSERT COIN and CREDIT 1, or CREDITS N
  for more than one credit, one line below it, instead of alternating PRESS
  START and CREDIT N on that row. PRESS START keeps the engine's blink and the
  credit line stays on screen. With Credits Infinite (Free Play) the lower line
  reads FREE PLAY. Without credits the title still shows INSERT COIN on the
  engine's PRESS START row.

## 0.3.51

- Keep the core options in their Video, Input, System, DIP Switches and
  Development categories after content is loaded. When the frontend read the
  running core's information again, the options declared with the game's
  "Arcade Machine: <mode>" values became one flat list without categories.
  The visibility rules are unchanged.

## 0.3.50

- Fix a crash in every engine and profile when an entity changes model (for
  example by picking up or dropping a weapon) and the destination model's
  animation table has to grow: other entities using that model, and models
  that share the table through `subclass`, kept the address of the released
  table. A grown table now moves to new storage, and every model and entity
  that uses it follows it before the old table is released.
- This change is based on zanac's contribution in
  [pull request 18](https://github.com/retrodiv/AnyBOR-libretro/pull/18).

## 0.3.48

- Add System Type (`anybor_system_type`) as the first DIP Switches option.
  Default (Game Console) changes nothing. Arcade Machine runs the game as a
  coin-operated machine in every engine profile: the title shows INSERT COIN,
  or FREE PLAY with Credits Infinite (Free Play); each inserted coin adds
  one credit on every screen; Start with a credit leads to the game's mode menu,
  without the main menu or the options; Start during play does not pause the
  game, while a player who is not playing still joins or continues with Start;
  and a finished game returns to the title. Credits Default starts the
  machine with no credits, 1 to 9 with that many inserted. Once the game is loaded, one "Arcade Machine: <mode>" value
  per mode of the game starts that mode directly. Arcade Machine hides Unlock
  All Secrets and Allow Inserting Coins and treats both as On. The DIP
  Switches category reads "Machine type, secrets, credits, lives, health and
  energy settings."
- Rename Allow Inserting Credits to Allow Inserting Coins, with the key
  `anybor_allow_inserting_coins` (was `anybor_allow_inserting_credits`); the
  Select action in the controls list to Insert Coin; and the `credit` name of
  `[controls]` and `[labels]` in `.anybor` descriptors to `coin`. Each coin
  adds one credit. The Credits option keeps its name and key.

## 0.3.47

- Show Back in the in-game Video Options menu of every engine and profile, on
  the line where that build's desktop original draws it. Brightness, Gamma and
  Window Offset keep their lines; the desktop rows that do nothing in a core
  (display mode, backend, scale, filters, frame limit, fullscreen type) are
  not drawn and the selector skips them. Selecting Back returns to the options
  menu.

## 0.3.46

- Rename the Cheats option category to DIP Switches and list its options as
  Unlock All Secrets, Allow Inserting Coins, Lives, Credits, Health and Energy.
  Unlock All Modes is renamed Unlock All Secrets (`anybor_unlock_all_secrets`);
  it unlocks the game's secrets (locked modes, secret characters and
  unlockable backgrounds) as if the game had been completed, in memory only.
  The other option keys are unchanged.
- Label the Infinite choice of Credits "Infinite (Free Play)"; the stored value
  stays `Infinite`. With it, the player slots and the continue prompt draw
  Free Play in place of the credits text, at the same position and in the same
  font. Infinite credits turned on through the game's own cheat menu, or by the
  content, keep the original "Credit N" text.
- Infinite Lives chosen with the Lives option shows 9 lives. The count stays at
  9 after a death and when extra lives are earned, and players who join or
  continue start with 9. The game's own infinite lives cheat keeps its
  original behaviour and display. Default changes nothing.

## 0.3.45

- Move Content Override Directives (`anybor_content_overrides`, On by default)
  to the Development category, as its first option. It now governs the whole
  override channel of `AnyBOR.ini` rules and `.anybor` descriptors, not only
  the presentation directives: the engine profile, scoped presentation, declared
  CRT mode, game resolution, controls and labels. Off ignores them and says so in
  the log; payload selection, named input preparation and all validation
  still apply. The engine, controls and labels are read at content load;
  presentation follows the option during play. A manual engine option wins in
  both states.

## 0.3.44

- Require a `Signed-off-by` line certifying the Developer Certificate of Origin
  1.1 on every commit of a pull request, as described in CONTRIBUTING.md.

## 0.3.43

- Give players 2-4 their own default RetroPad bindings in the v4.0 8020-dev,
  8023-dev, 8025-dev, 8028-dev and 8028-fab profiles, so a second, third or fourth
  RetroPad can join. Saved settings in which a player has no binding at all
  receive the defaults; a row with any binding is kept.
- This change is based on zanac's contribution in
  [pull request 17](https://github.com/retrodiv/AnyBOR-libretro/pull/17).
- Map the RetroPad R2 button to the engine's screenshot key in every engine,
  listed as "Screenshot" in the controls list. Scripts read it with
  `playerkeys(player, 1, "screenshot")`. The new Screenshot Key Saves Images
  option (`anybor_screenshot_files`, Off by default) lets the engine save its
  usual image to the game's `ScreenShots` folder; Off saves none. Descriptor `[controls]` and `[labels]` accept `screenshot`.
- Fix the RetroPad layout: L2 is Escape/menu, R2 the screenshot key, Select the
  new Insert Credit action, and L3 and R3 the special-move macros, which
  collect up to two sequences per character (option label "Special Move Macros
  (L3/R3)"). Descriptor `[controls]` and `[labels]` accept `credit`.
- Add the Cheats option category with Allow Inserting Credits
  (`anybor_allow_inserting_credits`, Off by default, read at content load).
  With On, each press of the credit button adds one credit (up to 99) while a
  level is played, and the continue countdown keeps its full ten seconds when
  no credits are left. Off leaves credits and the countdown exactly as the
  game defines them.
- Add the Cheats options Unlock All Modes, Lives, Credits, Health and Energy
  (`anybor_unlock_all_modes`, `anybor_lives`, `anybor_credits`,
  `anybor_health`, `anybor_energy`), all Default or Off, read at content load.
  Unlock All Modes treats the game as completed in memory and never writes the
  saved game. Lives and Credits replace each game mode's own number (1 to 9) or
  turn on the engine's infinite cheat; Health and Energy turn on theirs. Energy
  applies in the profiles whose engine has that cheat (v3.0 7391-dev and later). A
  choice other than Default removes the matching entry from the game's own cheat
  menu and sets that cheat's state itself; the menu keeps its layout and
  selection for the entries that remain.
- Keep the engine's log text in a bounded in-memory buffer (the most recent
  512 KiB, reset at each content load). The load-failure message and Forward
  Game Log read that buffer instead of the log file. The new File Logging
  option (`anybor_file_logging`, On by default, read at content load)
  decides whether `OpenBorLog.txt` and `ScriptLog.txt` are written, exactly as
  before with On, flushed line by line; Off creates and writes neither file.

## 0.3.42

- Fill the core loading bar in proportion to the work it measures. Extracting
  an archive, verifying an existing extraction and repairing a PACK span the
  whole bar instead of stopping near a third of it and jumping.
- Read an input transform's data only as far as its program looks. A program
  that declines a PACK after checking its header no longer costs a pass over
  the whole file on every launch; programs that read more advance the bar by
  the blocks they read.

## 0.3.41

- Keep a script sprite or screen that is freed after being queued with
  `drawsprite()` or `drawscreen()` until the queue has drawn it, in every
  engine. Content that freed its loading-screen sprites right after queueing
  them could stop with an invalid memory access at the end of loading.

## 0.3.39

- Find the array of script `get()`, `set()` and `size()` calls and the handle
  of animated GIF calls through the script heap index in every profile of the
  3842 engine.

## 0.3.38

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 3400 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.37

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 3741 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.36

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 3842 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.35

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 4086 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.34

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 4432 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.32

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 6391 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.30

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 7533 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- This change is based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.29

- Find loaded sprites through a file-name index and script heap allocations
  through a pointer index in every profile of the 7142 engine, which shortens
  loading and `free()` in content with many sprite frames or script arrays.
- Keep the sprite name index of the 8028 engine in step with a script that
  rewrites the file name of a loaded sprite.
- These changes are based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.23

- Add selectable OpenBOR profile v4.0 8028-fab: build 8028 with a file cache
  that serves a blocked reader first, selected by the 8028-fab build tag or
  the core option.
- Find script heap allocations and loaded sprites through indexes in every
  profile of the 8028 engine, which shortens loading and `free()` in
  script-heavy content.
- These changes are based on zanac's contribution in
  [pull request 14](https://github.com/retrodiv/AnyBOR-libretro/pull/14).

## 0.3.15

- Add selectable OpenBOR profile v4.0 8025-dev, the upstream master build 8025.
- Select v4.0 8025-dev for builds 8024 and 8025 and v4.0 8028-dev for builds 8026 and later.

## 0.3.11

- Add selectable OpenBOR profiles v4.0 8023-ncc-dev and v4.0 8028-dev.
- Run v4.0 8020-dev and v4.0 8023-dev as the upstream master builds. The
  controller-branch behavior moves to v4.0 8023-ncc-dev, which scripts that
  read the player device and button names select when no build tag is present.
- Select v4.0 8028-dev for builds 8024 and later.

## 0.2.66

- Reuse prepared PACKs and loose files when the input, recipe, core version,
  and sampled output match. Preparation runs on a cache miss.

## 0.2.65

- Support Unicode names in Windows content, system and save paths.
- Control game vibration from the Rumble core option at the intended strength.
- Apply the game's brightness and gamma controls on supported profiles.
- Simplify the content, save-state and rewind documentation.

## 0.2.54

- Add selectable OpenBOR profiles v3.0 3185-dev, v3.0 3787-dev, v3.0 3792-dev,
  v3.0 3826-dev, v3.0 3880-dev, v3.0 3896-dev, v3.0 4077-dev and v3.0 4097-dev.

## 0.2.53

- Add selectable OpenBOR profiles v4.0 7612-dev and v4.0 8020-dev.
- Preserve the original script properties, drawing and audio behavior in 7612
  and the original per-player controller editor in 8020.

## 0.2.52

- Add selectable OpenBOR profiles v3.0 7369-dev, v3.0 7391-dev and v3.0 7420-dev.

## 0.2.51

- Add selectable OpenBOR profiles v3.0 6997-dev, v3.0 7039-dev and v3.0 7091-dev.

## 0.2.50

- Add selectable OpenBOR profile v3.0 6453-dev.
- Preserve its script constant numbering, entity binding hooks and model unload support.
- Match the original v3.0 6412-dev output when binding arguments are refused.

## 0.2.49

- Add 17 selectable OpenBOR profiles from v3.0 6175 through v3.0 6390, including v3.0 6301-dev.
- Preserve the original script, animation, projectile, controller and save behavior for each profile.

## 0.2.42

- Added selectable OpenBOR profiles v3.0 4905, v3.0 5134 and v3.0 6119.
- Match the original combat, script, controls and save behavior for each profile.

## 0.2.41

- Added selectable OpenBOR profiles v3.0 4574, v3.0 4580, v3.0 4583, v3.0 4596, v3.0 4624, v3.0 4626, v3.0 4642, v3.0 4665, v3.0 4682, v3.0 4701, v3.0 4742 and v3.0 4750.
- Reproduce profile-specific drawing, terrain, projectile, combat, settings and script behavior through build 4750.

## 0.2.40

- Added selectable OpenBOR profiles v3.0 4454-dev, v3.0 4456 and v3.0 4510-dev.
- Matched their script behavior for level and set properties, scrolling layers,
  drawing, time queries and animation and collision handles.

## 0.2.39

- Add 48 selectable OpenBOR v3.0 profiles from 4283-dev through 4431.
- Preserve build-specific scripts, settings and save records, collision selection,
  controls, display behavior and gameplay defaults.

## 0.2.38

- Add selectable profiles v3.0 4161-dev, v3.0 4183-dev and v3.0 4213 with
  source-specific script, animation, entity, level, drawing and settings behavior.

## 0.2.37

- Bound Linux runtime groups to ten profiles to retain headroom within the
  existing rewind test limit.

## 0.2.36

- Complete LNS v0.10g palette, animation-property and drawing-diagnostic contracts.
- Preserve the LNS source locations in drawing assertion diagnostics.

## 0.2.35

- Extract palette loading implementations for native contract probes.
- Supply selectable-player metadata and quick-selection animations in nested
  rewind fixtures for metadata-only startup profiles.
- Check complete buffer clearing after refused state captures.

## 0.2.34

- Name the LNS v0.10g profile `v3.0 6330-lns-010g` consistently in selection,
  configuration, executable identification and storage paths.
- Complete modified 6330 coverage in native contract fixtures and retain current
  runtime drawing-record layout checks.
- Load deferred models explicitly before checking attack-bound diagnostics.

## 0.2.33

- Avoid video reinitialization when larger internal images keep the same CRT
  output size, preserving resolution transitions and live option changes.

## 0.2.32

- Read large configured inputs lazily with 64-bit offsets, preserving transform
  checks and bounded mutable buffers.
- Apply explicit descriptor functions to loose files resolved from ZIP archives,
  using relative filename metadata and a separate prepared tree.
- Keep archive-reader process storage outside engine snapshots on ELF and PE.

## 0.2.31

- Build the bundled archive reader with its supplied generated scripts,
  independently of checkout timestamps and maintainer Autotools versions.
- Link its Windows random provider against the system library.
- Retain explicit modified 6330 coverage in native text-argument contracts.

## 0.2.30

- Add the v3.0 6330-lns-010g profile with deferred model loading, character selection,
  Hall of Fame, settings, combat, script and HUD behavior from its own source.
- Recognize the variant through explicit tags, verified engine identities and
  exclusive native directives in the bound level-order metadata.
- Read PACK 1.1 numbered volumes with large-file I/O and desktop video metadata
  across volumes; reject incomplete or invalid volume sets.
- Keep profile settings and state identity separate, defer states during model
  changes, and guard selection, cache fallback and absent music-buffer reads.

## 0.2.29

- Retain the pinned archive reader's Android large-file header and provide
  its include path when building the static reader for Android.

## 0.2.28

- Compile the static archive reader and its caller with the Windows static
  interface contract, retaining only libretro exports in the core DLL.

## 0.2.27

- Accept bounded byte-buffer functions directly in content descriptors, with
  independent ZIP routing and cache identities, without a system configuration.

## 0.2.26

- Verify warm ZIP cache bytes against current decompression streams, including
  routing descriptors with colliding CRC32 values.
- Yield between archive entries during metadata scans, extraction and game
  selection so cancellation remains responsive with empty files.

## 0.2.25

- Check rejection of altered cached descriptors and recovery from the original
  archive configuration under the verified-cache contract.

## 0.2.24

- Link a fail-fast content-error observer in the standalone script cleanup VM
  contract, keeping valid-script lifetime expectations unchanged.

## 0.2.23

- Observe balanced import scopes in the standalone initialization contract for
  every engine family, preserving its original ownership and diagnostic checks.

## 0.2.22

- Link bounded import guards into the standalone script-library probe and
  observe terminal parser rejection without changing its historical oracles.

## 0.2.21

- Check balanced import scopes in the historical script-control test harness
  while retaining its original failure and post-reset call expectations.

## 0.2.20

- Exercise shutdown diagnostics in the historical cleanup test with the actual
  bounded reason callback, preserving its per-profile output and cleanup checks.

## 0.2.19

- Resolve bounded nested ZIP and RAR5 containers, including structurally validated
  PE self-extractors, without executing their wrappers.
- Verify reused extraction streams, retain ordinary engine selection and reject
  incomplete or ambiguous content before publishing a cache.

## 0.2.18 — external build flags

- Keep isolated engines and their dependencies in native object form with inherited LTO flags.
- Normalize native 64-bit Linux file declarations, probe their actual bindings early and preserve supported integrator flags.

## 0.2.17 — descriptor controls and preparation

- Configure logical input mapping and functional labels in external content descriptors.
- Select a named external input transform while preserving engine-selection priorities and original payload bytes.

## 0.2.16 — precise content diagnostics

- Preserve the engine's explicit loading failure before cleanup and retain the first cause.
- Bound log fallback work and prevent reuse of another loading session's diagnostic.

## 0.2.15 — terminal content errors

- Stop terminal script loading failures and excessive preprocessing nesting with a resource and position diagnostic on the error screen.
- Preserve finite historical parser recovery and keep content unload available.

## 0.2.14 — ZIP content settings

- Select profiles with distinct ZIP and PAK imohash rules in `AnyBOR.ini`, deriving the file size from the digest.
- Load ZIPs through external `.anybor` descriptors with the same content selection, validation and save namespace as direct ZIP loading.
- Prioritize manual choices, ZIP rules, PAK rules, external descriptors and internal ZIP descriptors before automatic detection.

## 0.2.13 — external content settings

- Select an engine with external imohash rules in `AnyBOR.ini`.
- Load `.anybor` descriptors directly or inside ZIPs to choose a packed payload and optionally an engine.
- Preserve manual engine priority and validate explicit profile names and descriptor targets.

## 0.2.12 — Linux header compatibility

- Build with older Linux kernel headers that omit filesystem identifiers, preserving filesystem notification detection.

## 0.2.11 — loading diagnostics

- Show the engine loading error instead of shutdown memory-accounting lines.
- Preserve fault messages and diagnostics from the active profile.

## 0.2.10 — automatic engine selection switch

- Offer Automatic engine selection as an On/Off switch. On detects the engine and hides the manual ranges; Off shows them.
- Keep automatic detection when every range is empty, and retain the last populated range as the manual priority.

## 0.2.9 — engine selector labels

- Display More... and - in the engine selectors, preserving visibility rules and selection priority.

## 0.2.8 — grouped engine selection

- Keep Engine build limited to Auto (detect from file) and More. More shows five build ranges, each starting with None.
- Auto takes priority over stored range selections. With More, the last range with a selection in the menu wins; None in every range uses automatic detection.
- Check range coverage, option visibility, conflicting selections and legacy registration at the ABI limit.

## 0.2.7 — paged option regression checks

- Validate the complete core-option order across legacy and paged interfaces, including continued engine lists and cache controls.
- Keep CRT geometry, pixels and state checks active with large profile catalogues.

## 0.2.6 — core option categories

- Preserve option categories with large profile catalogues by continuing the engine selector across bounded lists. Select More... to use the following list.

## 0.2.5 — precomputed loading artwork

- Restore builds without Pillow by refreshing the precomputed loading image after generator filename changes.
- Check the master and generator signatures during source validation and test the cached-image path without Pillow.

## 0.2.4 — source filename consistency

- Use the `anybor_` prefix for glue and port support filenames and update their includes, build inputs and tools.

## 0.2.3 — short ZIP cache names

- Name ZIP extraction folders after the archive stem and an eight-digit locator, retaining full identities in completion markers and resolving short-name collisions without overwriting other entries.

## 0.2.2 — imohash cache identities

- Use standard imohash for ZIP extraction cache identities, limiting hash reads to three 16 KiB samples for ZIPs of at least 128 KiB.
- Record imohash values in engine executable provenance after verifying each complete payload against its SHA-256.

## 0.2.1 — model loading and CI setup

- Keep model loading stable when animation tables grow on demand.
- Skip CI package downloads when the required native packages are installed; retain bounded mirror recovery otherwise.

## 0.1.86 — core stability

- Validate script arguments and preserve the original results of valid queries in each profile.
- Keep animation, collision, text, colour-map and script data within their allocated storage and release them according to ownership.
- Preserve directory prefixes when resolving asset names with different filename case.
- Make the music, drawing and CI checks portable across supported test hosts.

## 0.1.85 — modern historical profiles and loading display

- Add official v4.0 7530, 7555, 7556 and 7735 profiles.
- Preserve each profile's scripts, combat, palettes, audio, defaults and save formats.
- Match imprecise build tags to source-defined script API availability.
- Display a preparation frame before ZIP inspection and extraction.
- Use `anybor_*` identifiers for all core options.

## 0.1.84 — historical profiles through 4085

- Add 13 official profiles from 3978 through 4085 and exact-tag/manual 3968-dev and 3970-dev.
- Preserve each profile’s script, model, frame, movement, combat and loading behavior.
- Keep campaign fixtures compatible with Clang’s unused-function checks.
- Balance native runtime groups with the measured profile costs.

## 0.1.83 — engine identity and ZIP content selection

- Identify verified engine executables by SHA-256 without executing them.
- Include preserved engine programs and installable packages across platforms.
- Prefer a manual profile, then the identified engine, then filename and content evidence.
- Recognize a unique ZIP game from its model references and ignore identifiable auxiliary audio.
- Retain directory prefixes when finding unpacked assets with different filename case.
- Reject ambiguous content while retaining extraction quotas and configured input preparation.
- Complete historical probe dependencies and per-profile source references.

## 0.1.82 — historical profiles through 3854

- Add v3.0 3846, v3.0 3847-dev, v3.0 3849 and v3.0 3854.
- Preserve each profile’s scripts, character selection, fonts, colour maps and scrolling.
- Match content requirements to native script-function availability.
- Preserve graphics-query results with bounded coordinate indexing.
- Present the README profile list in an ordered six-column table.
- Keep projectile argument probes compatible with Clang's conversion diagnostics.
- Keep native HUD and debug probes compatible with ARM64 Mach-O linking.

## 0.1.81 — historical profiles through 3665

- Add 61 official profiles from 3500 through 3665.
- Preserve each profile’s script, model, level, input, graphics, audio and save behavior.
- Keep valid historical results with bounded data access and controlled engine stops.
- Match Auto requirements to literal API availability and balance native CI coverage using measured costs.

## 0.1.80 — native alignment checks and CI scheduling

- Preserve image ownership when copying references from packed records.
- Keep historical layer probes compatible with native alignment sanitizers.
- Balance native runtime groups using measured per-profile costs.

## 0.1.79 — historical profiles through 3482

- Add 25 official profiles from 3406 through 3482.
- Preserve each profile's script values, saved data, movement, layers, sprite rendering and audio behavior.
- Retain original diagnostic messages with controlled engine stops and bounded data access.

## 0.1.78 — CI compilation and native scheduling

- Compile callback-order checks from a case table while retaining every assertion.
- Balance native runtime groups using measured profile costs and bounded family estimates.
- Keep complete per-profile coverage while reducing queued macOS Intel jobs.

## 0.1.77 — early historical profiles

- Add 56 official profiles from 3057 through 3397 and the exact-tag/manual 3020-dev profile.
- Preserve source-defined script, model, level, graphics, audio and save behavior for each profile.
- Keep script file records independent of live table storage and validate names, values and references.
- Retain behavior-boundary regression coverage with the complete private matrix.

## 0.1.76 — native CI corrections

- Keep script allocation and cleanup stable for packed pointer records.
- Preserve native regression checks across host compiler and sanitizer differences.
- Retry bounded package acquisition through an alternate official mirror.
- Group native checks using measured costs while retaining every profile.

## 0.1.75 — bounded CI jobs

- Install host tools by target with bounded download retries and step deadlines.
- Run shared source checks once and partition native regression coverage.
- Let each state job depend on its own platform's build artifact.
- Record individual suite timings and grow runner partitions with the profile list.
- Retain source-bound behavior transitions in the public regression fixtures.
- Write captured images by row while preserving their exact pixel bytes.

## 0.1.74 — historical profile fidelity

- Add the remaining source-defined profiles from 3666 through 3773, with 3742-dev
  and 3761-dev available by exact tag or manual selection.
- Preserve each profile's script results, combat, palette, font, audio and save
  behavior, with bounded input handling and data ownership.
- Retain assertion diagnostics and stop the active engine safely on failure.
- Keep every profile available in the core-option list.

## 0.1.73 — native historical profile

- Add the native v3.0 3741 profile with its script, font, audio and save formats.
- Keep periodic damage updates inside the declared effect slots.
- Validate startup, resource reconstruction, state continuation and shutdown ownership.

## 0.1.72 — optional sprite-mask safety

- Keep absent sprite masks safe during clipping and transformed drawing without changing pixels.
- Collect all macOS regression failures and close font-probe output streams.

## 0.1.71 — portable development checks

- Cover explicit profile variants in palette, text-ownership and selection regression checks.
- Use supported native sanitizer features on each host.

## 0.1.70 — explicit historical variants

- Add v3.0 6391-mod with its four-attack history, default multihit correction
  and character-selection exit behavior.
- Resolve explicit variant words from the profile table, including partial
  and range labels, without changing ordinary numeric or content selection.
- Keep variant settings and state identities separate and reject mismatched
  states before restoring engine memory.
- Treat executable build labels with no number as inconclusive.

## 0.1.69 — historical runtime and raster fidelity

- Preserve absolute model clips in earlier profiles and the native level-property
  runtime mapper boundaries, including literal and computed arguments.
- Recalculate completed-game bonuses at each profile's original loader or menu
  call sites, retaining failed and partial-load behavior.
- Preserve historical font pixels and reject missing or undersized true-color
  font palettes before copying their entries.
- Measure encoded sprite storage without null-pointer arithmetic, bound clip
  endpoints and reject empty viewport intersections before raster access.

## 0.1.68 — early profile fidelity

- Add five source-backed early profiles and their native script, image, layer,
  audio and menu contracts, with exact-only eligibility for the unofficial
  development snapshot and automatic selection for official releases.
- Preserve original system-variable numbering, native argument and result
  contracts, palette refusals and media introduction boundaries per profile.
- Bound cache, format, path and PNG access, retain strict sprite validation and
  release temporary parser, layer and audio ownership safely.
- Check each profile against independent observations from its own upstream
  source and record the origin of imported media components.

## 0.1.67 — content checks for unavailable exact profiles

- Check exact filename Build tags without their own profile against proved
  content requirements and choose the nearest compatible profile when needed.
- Preserve existing routing for available exact profiles and manual choices;
  report conflicting requirements when no compatible profile exists.
- Bound the native entity `animation` getter contract to builds through 4201,
  with source-backed observations for every selectable profile.

## 0.1.66 — profile palette fidelity

- Preserve each profile's native raw RGB palette routing, conversions and refusals
  while keeping PCX sprite header validation separate.
- Bound raw palette writes to the declared allocation without changing its
  native in-range layout.
- Check palette contracts against the original source for every selectable profile,
  with the published-source basis stated for the reconstructed test profile.

## 0.1.65 — rewind history and native CI scheduling

- Clear supported capture buffers when saving a state fails, keeping refused
  captures stable for frontends that retain them in rewind history.
- Publish native macOS test packages after build and inspection; run baseline
  regressions and state-contract groups on workers using the verified package.

## 0.1.64 — CI runtime scheduling

- Run complete state-contract profile groups on independent runners using the
  exact packaged core, with separate rewind and state-option timing steps.

## 0.1.63 — panel-order safety

- Skip undeclared panel layers while preserving their slots in the level order.
- Bound shutdown of guarded process trees, including descendants that ignore termination.
- Allow complete platform regression groups to finish within the CI job budget.

## 0.1.61 — documentation

- Generalize setup, compatibility and publishing guidance without product-specific examples.
- Keep the complete ordered profile list together and document implementation details in the technical profile reference.

## Earlier changes

- For Rewind Frames 10 and Rewind Buffer 256 MB: We only recommend enabling
  rewind on a Raspberry Pi 5 (quad-core Cortex-A76 at 2.4 GHz) or a device with
  an equivalent or faster CPU.

- Add development compatibility revisions and update the later branch reference,
  preserving divergent animation, combat, model, script and menu contracts.
- Bound unknown-property diagnostics by their actual mapping table lengths.

- Preserve historical combat, camera, script, model-loading and audio-result
  contracts at their revision boundaries while retaining safety corrections.
- Add a documented reconstruction of published test-build behavior,
  with four-hit history, its native cheat toggle and return-to-title requests.
- Reuse owned text-object storage when replacing text in older profiles.
- Make supported stable releases automatic selection candidates.
- Refine imprecise build declarations with syntax-scoped content evidence,
  preferring compatible stable or automatic profiles. Preserve exact tags and
  log contradictions without overriding the declared interval.

- Select historical profiles automatically from declared build tags,
  accompanying engine versions and existing bounded content evidence. Preserve
  the fallback without a declaration and select the highest available profile
  inside an inclusive filename build range.

- Preserve historical macro-name, level-setter, text-setter and unknown-constant
  tolerance at each revision boundary, while retaining parser safety.
- Bound text-property name lookups and reject incomplete or oversized legacy
  preprocessor string tokens without reading outside their input or buffers.
- Partition runtime profile checks into bounded CI groups without reducing
  coverage, and verify Windows test-host arena release after core unload.

- Store complete script variable names safely in older engines, preserving
  distinct names without truncation or a fixed name-length bound.
- Add historical selectable profiles. Select player-property
  names, numeric IDs, AI-flag properties, setter results and rejected-value behavior at their
  upstream revision boundaries while retaining safe error handling.
- Preserve earlier player spawn coordinate limits and ordered, cached level
  spawn scripts in the corresponding historical profiles.
- Use generic GNU/Linux targets with an optional glibc requirement ceiling.
  Enable input labels, content-derived pad mappings and notifications on all
  targets without distribution-specific compile-time exclusions.
- Add Linux RISC-V64 LP64D builds, preserved integer/floating-point coroutine
  contexts, protected-page and hot-page tracking, fault locations and fixed
  addresses compatible with Sv39.
- Keep glibc fault recovery compatible with separately allocated coroutine
  stacks when the toolchain enables fortified nonlocal jumps.
- Declare content-sized video bounds, reserve both native and CRT output, and
  grow allocation only when a larger runtime mode requires it. Preserve bounds
  while loading states and report restored geometry before presenting frames.

- Present the complete restored video and audio while the frontend reports
  rewind, including rejected history entries, without advancing into model
  preparation or restarting movie workers. Resume normal input and execution
  immediately when reverse playback ends.

- Copy the transform work buffer only when an external program writes to it.
  Keep unchanged input slices alive through preparation without a second full
  archive allocation, preserving the configured program's buffer semantics.

- Enable supported macOS snapshot policies, including guarded dirty-page
  tracking, advance preparation, bounded pool maintenance and the synchronous
  encoder helper. Retain native Windows write tracking across classic decoder
  workers and enable its native encoder helper and thread CPU clock.
- Keep diagnostic frame prefixes, capture ranges and native function caches
  outside saved engine state. Validate protected-page I/O bindings and native
  signal chaining in the platform checks.
- Drain any interrupted encoder helper after state-fault recovery, before
  reusing its workspace or releasing the engine.

- Keep managed build artifacts in separate target directories and verify their
  recorded identities before runtime checks, preserving ordinary make output.

- Enable guarded dirty-page tracking, registered decoder-worker tracking,
  advance state preparation, bounded encoder-pool maintenance and the
  synchronous compression helper on supported Android targets.
- Learn frequently written pages within a bounded budget. These pages remain
  writable and are always treated as dirty by snapshot proofs.
- Reuse validated resource-recipe metadata and merge allocation-range changes
  while preserving complete snapshots and global nonoverlap checks.

- Avoid clearing complete resource manifests before overwriting active records; inactive records remain fully zeroed.
- Invalidate refused capture headers so a frontend cannot silently load an older
  state left in its buffer. Verify failed captures, intact continuation and
  successful recovery across all profiles and state writers.
- Reuse bounded geometric resource-manifest storage while the catalogue grows,
  including after state loads, without changing serialized bytes or format.

- Preserve live process TLS indices when loading states built with emulated
  thread-local storage. Exclude compiler-generated control descriptors even
  when they are emitted inside an engine object, and audit the final layout.

- Return to the frontend between newly completed models during model-list and
  level preparation, including nested loads. Defer save/load callbacks until
  preparation cleans up, and preserve ordinary scripted gameplay loads.
  Loose content still completes its initial load inside `retro_load_game`.

- Default to Smart save state content with compression On on every platform,
  including Android and macOS, while retaining the existing platform scope of
  runtime optimizations. Keep the intentional same-module-address requirement
  for both Smart and Full, including after restarting the frontend on macOS.
  Document the performance limit when loading Full states in Smart sessions.

- Exercise successful state loads within each CRT/profile test session, handle
  ASLR independently in cross-process tests, and prevent address-refusal probes
  from aliasing a real module base. Retain native CI failure diagnostics.

- Add System options for save state content (Smart/Full) and compression (On/Off).
  Apply selections at content load, retain diagnostic
  overrides, and accept compatible states independently of the active writer.
  Refuse relocated Smart and Full states before changing the current game.

- Keep statically linked process runtime storage outside game states and pristine
  reset images. Preserve thread/TLS registrations, exit handlers, locks and
  exception bookkeeping across cold loads; audit final link ownership and
  exercise handled Windows exceptions after unloading every engine profile.

- Bind native file calls to the matching SDK/CRT ABI in every engine. Preserve
  session-relative paths with Windows function imports and Darwin's versioned
  stat, directory and stdio entry points; verify caller bindings during builds.
- Ignore optional model defense and offense entries outside the configured attack
  range with a log warning. Keep valid entries and prevent heap corruption in all
  engine profiles.
- Keep Darwin extension declarations visible in POSIX port files. Resolve
  Windows path-stat wrappers through native CRT exports on older and newer MinGW.
- Verify repeated movie restoration against original video and full PCM for
  both decoder adapters, including nested-worker teardown.
- Exercise fixed-capacity rewind and cold loads with both the current block
  transport and the raw fallback, retaining independent layout/padding checks.
- Sample live controls on the first frame after an ordinary state load in all
  engine profiles. Retain saved controls only while the frontend reports rewind.
- Accept inputs up to 1.5 GiB for configured buffer preparation, retaining
  bounded 64-bit instruction budgets and allocation-failure rejection.
- Finish writing newly prepared content before the engine reads it, keeping
  loading progress responsive. This avoids moving delayed filesystem
  writeback into gameplay.
- Group complete unchanged state blocks into bounded proof queries, preserving
  per-block fallback, lossless contents and the existing rewind capacity.
- Check the live working directory before Windows engine switches and restore
  the frontend directory after each call. Skip redundant directory changes and
  stop the engine if restoration fails.
- Add opt-in, bounded latency records for video preparation, frontend video and
  audio callbacks, profile output and the complete active frame scope.
- Preserve Linux engine and frontend directory identities with bounded file
  descriptors across coroutine switches. Avoid repeated pathname lookups on
  userspace filesystems and release handles on load failure, reset and unload.
- Select a bounded, single-helper compression pipeline on Linux from observed
  encoding CPU work and changed blocks. Preserve byte-identical complete states,
  serial fallback and capture frequency without additional rewind history.
- Use complete, independently loadable compressed states on Windows x86-64
  and Linux x86-64/ARM64, with a fixed 64 MiB transport and a recommended
  maximum rewind history of 256 MiB at granularity 10.
- Let engines declare reconstructible sprite bodies and resident PCM ranges.
  Verify their bytes in the common state layer, retain modified resources as
  mutable state, and reconstruct from content when loading with an empty cache.
- Prepare state blocks around observed capture intervals and maintain their
  slots within bounded work budgets, without changing capture frequency or
  keeping additional rewind history.
- Preserve write tracking for engine-owned classic movie workers on Linux;
  retain conservative invalidation for the asynchronous movie adapter and
  reject captures while decoder workers are active.
- Fill the preparation bar from completed I/O and verification work instead
  of animating a moving segment. Keep progress monotonic across optional
  phases and reserve a full bar for successful preparation and engine boot.
- Validate macOS release exports against the linker symbol list, including the
  optional rewind interface. Wait for cooperative initialization before rewind
  regression captures and after Reset, retaining the original buffer capacity
  and reporting host diagnostics on failure.
- Read game video settings before showing preparation artwork, using native
  320x240, 480x272 or 640x480 backgrounds derived at build time from one master
  and an ephemeral centred Lanczos3 resize for other sizes. Share video geometry and CRT adjustment with
  native loading and gameplay so their output modes agree at transition.
- Preserve inline animation allocation handles and next-animation timestamps
  across the shared 6330, 6391, 6412 and 6510 profiles, allowing scripted
  cutscenes to finish and retaining exact animation scheduling.
- Show the credited OpenBOR artwork with a blue preparation bar
  before packed-content I/O, then pass through the game's original loading
  screen and progress bar.
- Present the game's loading screens and real progress during cooperative
  resource initialization, reserving state capacity from packed resources
  and learned peaks before the frontend allocates its rewind buffers.
- Preserve the current session's content and save paths when restoring a
  state from another session.
- Capture engine-owned random state so restored gameplay follows the same
  random sequence independently of frontend activity.
- Add optional Linux ARM64 rewind captures with complete states, conservative
  change ranges and explicit buffer ownership across load, reset and unload.
- Avoid copying the allocator's unused top space while retaining live data
  and allocator metadata, with ordinary serialization as the fallback.
- Accept explicit Autoconf host and build triplets for external toolchains,
  with compiler-host and native-build detection available through `auto`.
- Respect inclusive filename build intervals, including unknown endpoints,
  and report when no eligible profile can be selected.
- Release the snapshot arena on macOS module unload by keeping fault guards
  in temporary pthread slots instead of compiler thread-local storage.
- Reject macOS cores with compiler TLS during binary inspection and probe
  arena release with an exact, non-overwriting Mach reservation.
- Resolve partial filename build tags to the highest available profile in
  their interval, or route the interval's upper endpoint when none exists.
- Add profile v3.0 4453, selectable by its core option or an explicit Build 4453
  filename, with its original 32-bit color and palette behavior.
- Preserve native settings and separate saved data for 4432 and 4453.

## 0.1.6 — eight selectable profiles

- Add profile v4.0 7533 and replace v4.0 8020 with v4.0 8023-dev.
  Core Options offers eight profiles plus Auto.
- Bridge the controller branch to four RetroPads, including saved button
  mappings and in-game reassignment. Align player state so the Windows core
  can enter gameplay safely.
- Open structurally valid PACK archives whose four-byte header is damaged.
- Keep external transform programs in the frontend system directory's
  `AnyBOR.ini`.

## 0.1.3 — release regression checks

### Recent changes

- Validate the exact outgoing Git revisions before pushing, and check source
  inventories before CI starts platform builds or release packaging compiles.
- Boot every Windows engine under Wine with fresh and existing saves, preserving
  existing user data and checking visible frames and runtime notices.
- Bound Linux build and test process trees with separate memory and time limits.
- Keep release notes and generated source inventories synchronized.

## 0.1.2 — Windows startup compatibility

### Recent changes

- Create the content's save tree through the platform's own directory attributes
  instead of `stat()`. An engine header can set `_FILE_OFFSET_BITS` once the C
  library headers were already read, and the Windows C library then bound the call
  to a larger structure than the one the caller had reserved; the write crossed the
  stack frame and crashed the boot of exactly the engines that expose that define,
  the 8020 build among them.

## 0.1.1 — the macOS targets build

### Recent changes

- Finalize the engine objects for Mach-O during the build: the moved commons are
  aligned and their references relocated, the arm64 page relocations are
  migrated, the region segment grows to hold the packed layout and the linker
  emits the `LC_UUID` dyld requires, so both Mach-O targets link with current
  Apple linkers.
- Probe the linker for the `-d` commons switch instead of assuming it: Xcode 15
  and later define tentative definitions themselves and refuse the option, while
  older toolchains keep it.
- Reserve the snapshot arena through macOS's native virtual-memory interface and
  give ARM64 its own free base, so content loading no longer depends on
  the kernel granting an address hint.
- Build every engine with the macOS SDK headers and satisfy the SDK's
  `ucontext` guard.
- Clear the diagnostics the Apple toolchain reports: room for the button-name
  table's exit entry and `intptr_t` for the values carried through the
  pointer-typed sound APIs.
- Read linker maps tolerantly when a build records its archive members, and stop
  denying dyld the `LC_UUID` it requires.

## 0.1.0 — first released version

### Recent changes

- Show `OpenBOR (AnyBOR)` as the core's name in frontends and the Core
  Downloader; the core name, library name and file names stay `AnyBOR` and
  `anybor_libretro`.
- Publish the core-info version as `Git`; the runtime version comes from
  `src/pin.json` and advances with each published state.
- Ship a commit hook that refuses a published state whose version did not
  advance, and confine version literals to the version records.
- Select desktop macOS toolchains for libvpx on x86-64 and ARM64,
  preserving the configured minimum macOS version.
- Drop the retired PowerPC-era cpusubtype switch from the bundled Xiph build
  scripts so dependency builds link with current Apple linkers.
- Make native test-host descriptor and memory checks portable to macOS.
- Run rewind and CRT runtime regressions in Linux CI as well as macOS CI.
- Allow auxiliary local files during normal builds while retaining strict
  source inventories for publication checks and release packaging.
- Include matching source archives inside platform release ZIPs.
- Reject failed binary inspections and require the expected architecture,
  dependencies and exports in release checks.
- Bound Mach-O export parsing, preserve section addresses when collecting
  engine state, and query the Apple linker version through its native interface.

- Build the two Mach-O targets (x86-64 and ARM64) with clang and
  Apple's linker, keeping save states, rewind and cross-process state loads.
- Flatten and shorten prepared-content cache paths for filesystem compatibility.
- Separate persistent game saves from disposable caches and manage cache cleanup.
- Isolate settings for unpacked content and read uncompressed indexed PCX images
  in the legacy engines.
- Bound rewind state capacity when the frontend supplies smaller buffers.

### Core implementation

- Include the supported upstream revisions with the shared libretro runtime,
  build tools and source inventories.
- Support PAKs, unpacked `data/models.txt` mods and single-game ZIPs.
- Provide save states, rewind, four-player controls and frontend configuration.
- Supply build profiles for Linux, Windows, ARM64 and Android.
- Include the portable circle, endian and ADPCM implementations, resource
  lifecycle corrections and script/audio/animation memory improvements.
- Bundle pinned dependencies and their original notices for offline builds.
- License original AnyBOR work under BSD-3-Clause while preserving each component's
  terms, including OpenBOR 3400's conditions on sale.
- Include source checks, original diagnostic fixtures, binary build receipts
  and release packaging with the complete notice dossier.
