# Changelog

What each version of Devo's Map Doctor brought, the newest first. The downloads are on the
[Releases](https://github.com/devoltzz/devos-map-doctor/releases) page, with the notes of each version.

## 4.1.0 (2027-01-02)

### A cleaner interface, faster SLK and Buttonpos checks, and port fixes

This release brings a refreshed interface for the desktop program and the site, moves two more map checks into the native library, and adds the port fixes merged since 4.0.1.

### Interface and site

- New shared design tokens and a light theme for both the program and the site. The sun and moon button at the top switches between the dark and light theme, and the choice is remembered.
- The goals card ("What do you want to do?") is gone. The map card now shows the map name, its badges and the Diagnosis box; the modes stay on the left.
- The Fix, Editor, Port, Cheat packs, QoL, Translation, Inspect, Export models, Diagnose and Player guide screens were reviewed and restyled: clearer labels and option explanations, tidier groups of options, and better states for cards, badges, dependent options and trigger focus.
- The option rules were tightened: presets and remembered choices now cover both the main steps and the extras, applying a preset works even with "remember choices" off, dependent options only appear with their parent option, and mutually exclusive options clear each other.
- The command line exposes the missing step flags and validates option values.
- The site About page was rewritten in concise text with links filled from the site configuration, and the map queue and drop zone give clearer feedback. The queue uses the window's default Fix map options.
- A one-time, closable Happy New Year notice appears when the program or site opens. It is shown once and remembered.
- The player guide's generated page styles and labels were polished.

### Native SLK and Buttonpos kernels

- The row loop that reads the model column from SLK tables (`slk2skin.modelos_de`) and the line scan that completes Buttonpos entries (`buttonpos_fix.completa_linhas`) now run in the Blood library when it is present. The Python code remains the fallback, and the Python and Blood results were checked to be equal on synthetic cases and on the issue 363 map.
- Benchmarks on the issue 363 map:
  - Reading `Units\ItemData.slk` (25,081 lines, 1,313 models): 0.1007 s in Python to 0.0175 s in Blood, 5.75x faster.
  - Completing Buttonpos on the four `Units\*.txt` files (33,516 lines): 0.0306 s to 0.0219 s, 1.40x faster.
  - `slk_patch.patch` in a cold process: 0.442 s in Python to 0.329 s with Blood, 1.34x faster (1.31x faster than the previous Blood library).
  - `Diagnose` on the cold map with all Doctor Blood kernels: 2.760 s to 1.597 s, 1.73x faster.
- The Blood test suite now has 18 tests, all passing.

### Port and engine fixes

- Startup and order-event fixes from the Mapleoriginal work (issue 378) are now part of the generic port: pure trigger-action chains are split into a first step plus chained zero-second timers while keeping their order and thread budget, the deindex filter follows the ModifiedEvents order, local-player use in multiboards is handled, and calls to missing trigger functions and setup-only actions are handled without breaking initialization. These fixes only run where they apply and are idempotent.
- Single-player detection (issue 379) now counts humans on user-controlled slots and reads defeat messages, so maps that end the game, defeat the player or turn their save off are recognized correctly. The artifact audit no longer copies game-own `.dds` textures over `.blp` paths in the same folder, which could override game files and cause crashes.
- Re-porting a map that was already ported by an earlier Doctor (issue 380) now strips the previous injected layer first and recovers the map parts kept in it, avoiding clashes. When the option to remove the map's game files is enabled, every game-path override is removed.
- The name list learned from the issue 382 report adds 135 new file names.
- Native interface hiding in the wide-layout port is now opt-in (for the Doctor's wide HUD layout and explicit recipes), and the BACKDROP mouse-focus skip is an opt-in layer flag for recipes that need it.

### Translations

- All 16 interface languages were updated for the new and changed screen text: 4,058 of 4,058 texts in each language, including 373 new keys. No old translation was lost.

### Verification

- Blood kernels: 18 of 18 tests passed; synthetic comparison of Python and Blood passed for the SLK and Buttonpos kernels; the release translation gate passed with no missing names or texts; the desktop and Linux binaries were built from the release folder.
- The interface build and the site page were checked statically (JavaScript syntax and page checks). The release was not tested in game.

### Known limits

- The interface redesign, the theme and the new screens were checked by page tests and static checks, not in a game or by opening the window in this environment.
- The port fixes from issues 378, 379, 380 and 382 await the reporters' game tests.
- The new SLK and Buttonpos kernels keep the same output as the Python code; the speedup is on the affected tables and the full cold diagnostic run.

## 4.0.1 (2026-12-29)

### Map containers and interface fixes

I added support for the Moon Java AoS containers and finished the interface fixes for DHGR 1.5.2.

### Moon Java AoS containers (XW3X / XMPQ)

- The Doctor now opens `MoonJavaAoSv*.xw3x` maps and `MCBU1.xmpq` art packs directly. Both are chunked containers (ChaCha20 + LZSS with an encrypted chunk table); the reader uses pycryptodome when available and a built-in ChaCha20 fallback otherwise, and no separate DLL or license file is needed.
- `Diagnose`, `Files` and `Extract` work on both containers. `Fix map` unpacks an XW3X map into an ordinary `.w3x` map. An `.xmpq` opens as an art package with the embedded MPQ's files.
- Checked with the public v1.0.38 files: the map unwraps to 51,186,352 bytes (the expected MD5), `Diagnose` reads it as Moon Java AoS v1.0.38 with no protection found and the usual 3.0 SLK notices, and the art pack unwraps to 689,173,072 bytes (a PE image followed by a 5,315-file MPQ archive, all named).
- The file pickers and the site drop zone accept `.xw3x` and `.xmpq`.

### DHGR 1.5.2 port

- The wide-screen layout of FDF-based interfaces now rewrites template offsets for the fixed 16:9 block, scales FDF template widths, compacts the bottom HUD around the native minimap, and hides the native time-of-day clock when the map hides its interface. This fixes the overlapping hero and inventory panels, the off-centre bottom HUD and the missing gaps.
- Tooltips now flip to the left near the right edge for map helpers that call the detected tooltip builder without their own flip call, including the hero productivity button and the large item tooltip.
- Long real literals in the port layer were replaced with short ones so the classic JASS real parser cannot wrap them and shift the interface.
- The Reforged native bars stay hidden when a map supplies its own complete HUD and hides the interface.

### Other fixes

- Inflation RPG v0.6.0: direct camera follow and smooth camera timing, with a 16:9 fallback for its startup layout.
- M16/JN maps: the account is read from the local account name instead of the platform text file; the `JNUse` account gate is recognized (ILIAS RPG); single-player alias flags that guard a save lock keep the multiplayer value (MJSY2 RPG); movement locks and ability permanence are preserved through platform swaps.
- Translation keeps names and pattern texts searched by the map script translated together.
- The port no longer re-adds files it removes, and the MPQ rebuild matches removed names case-insensitively.
- Re-porting a map that was already ported by an earlier Doctor no longer clashes with the old injected layer, and an already deferred start-up is recognized instead of reported as a failure.
- RDG RPG 3.21.11: unknown columns in `Units\AbilityData.slk` are detected and removed for Reforged 3.0, which should fix the loading freeze.
- Updated the interface translations for all 16 languages.

### Verification

- Clean port of DHGR 1.5.2: G1/G2 PASS; the generalized port build passed pjass with 0 errors and kept the existing English translation.
- Synthetic XW3X and XMPQ containers tested through the reader, archive reader, diagnosis, Fix map, file listing and extraction.
- Release translation gate passed with no missing names or texts.

### Known limits

- The DHGR 1.5.2 interface fixes and the XW3X/XMPQ reader were checked without running the game. The reporter confirmed the DHGR interface fixes in game on an earlier test build; the final generalized tooltip/literal build was checked by the port gates and pjass only.
- The re-port fix and the unknown `AbilityData.slk` column removal await the reporters' game tests.
- Decrypting a large XMPQ art pack takes about a minute the first time in a process; the result is cached for the rest of the process (last four containers).
- Maps that require two or more players to start are still outside the Doctor's single-player module, which only covers maps that end the game, defeat the player or turn their save off when played alone.

## 4.0.0 (2026-12-27)

### Performance

I moved the Doctor's heaviest map analysis paths into native code (Rust and Blood), and shared the work that several checks used to repeat. The Python engine remains as the fallback for every native library, and all native paths were checked to return the same results as Python before they were kept.

The benchmarks use FNF RPG J 76 Reforged (`FNF_RPG_J_76_Reforged.w3x`), in seconds. "Cold" means a fresh `DOCTOR_CACHE` for that operation; "warm" means the same operation repeated with the cache already filled. "Python-only" means all native flags turned off. Timings vary a little with machine load.

### What changed

- **Storage, models and object tables:** native CASC storage tree and TVFS reads, a native MDX model walk, native graphics-layer kernels, and native object-table read and write kernels.
- **Script analysis and lint:** native JASS and Lua analysis for `single_player`, native script rules, native string/texture/model-citation checks, and native lint scans (local branch audit and FDF parsing/rules).
- **Shared map context and names:** one shared archive, name index and lookup cache per map; lazy compact CASC cache entry and lazy game paths; native name lookup and scan kernels; script rules over the shared JASS stream.
- **I/O and checks:** native numeric-name search and path-prefix kernels; faster `single_player` stream and WTS parsing; batch MPQ block validation, xor-mask scans and JPEG alpha-flat checks; native full MDX check (structure, camera and group limits) and cached game tables for the remaining checks.
- **CASC, JASS tree and game tree:** native compact CASC index/cache builder; native parsed-tree cache in the JASS checks with a native `runtime_names` static pass; native icon-twin name kernel and derived-name/name-map caches; a new native shared game-tree index for game paths, graphics modes, FDF and game-shadow checks. The `files` cold path also stops rebuilding the CASC index and name set in Python.

### Benchmarks: native engine versus Python-only engine

Same 4.0.0 build, on FNF RPG J 76 Reforged, each operation in a fresh process:

| Operation | Python-only | Native (4.0.0) | Result |
|---|---:|---:|---:|
| `files --json` | 55.9 s | 5.5 s | ~10x |
| `check --json` | 74.8 s | 13.6 s | ~5.5x |
| `check_items` | 45.7 s | 8.4 s | ~5.4x |
| `import_lint` | 37.9 s | 4.5 s | ~8.4x |
| `modos_graficos.scan` | 39.2 s | 5.6 s | ~7.0x |
| `fdf_lint.lint` | 38.3 s | 4.6 s | ~8.3x |
| `sombra_jogo.scan` | 37.4 s | 4.6 s | ~8.1x |
| `sombra_jogo.core_files` | 37.3 s | 4.4 s | ~8.5x |
| `nomes_do_mapa` | 34.5 s | 3.7 s | ~9.3x |
| `runtime_names.file_names` | 11.6 s | 1.8 s | ~6.4x |
| `single_player.analyze` | 6.5 s | 1.7 s | ~3.8x |

All eleven operations returned identical output digests with the native flags on and off; `files --json` produced the same 360,704 bytes and the same sha256 (`dbb19b6102931a0f`).

### Benchmarks: end-to-end on FNF

| Command | Before (3.0.40) | 4.0.0 cold | 4.0.0 warm |
|---|---:|---:|---:|
| `files --json` | 10.80 s | 5.70 s | 1.97 s |
| `check --json` | 30.08 s | 12.88 s | 8.81 s |
| `check_items` | 54.51 s (before the shared context) | 8.00 s | 3.28 s |

### Benchmarks by area

Each pair compares the same operation before and after that set of changes; the map is FNF RPG J 76 Reforged unless noted. Isolated targets use the shared context from the earlier changes.

**Storage, models and object tables**

| Target | Before | After |
|---|---:|---:|
| `files --json` (CLI) | 10.80 s | 9.20 s |
| `check --json` (CLI) | 30.08 s | 25.02 s |
| `CascWC3()` native vs Python | 1.80 s | 0.85 s |
| `model_check.scan` | 11.82 s | 9.29 s |
| `model_check` per model (628 cases) | 6.48 s | 1.53 s |
| `modos_graficos.scan` | 2.34 s | 2.00 s |
| Seven-scan probe total | 95.0 s | 38.6 s |

**Script analysis and lint**

| Target | Before | After |
|---|---:|---:|
| `single_player.analyze` | 5.18 s | 0.99 s |
| `script_rule_items` | 4.25 s | 0.71 s |
| `script_rule_items` (NOX RPG B4.2) | 8.97 s | 1.39 s |
| `local_branch_audit` | 2.58 s | 0.43 s |
| `fdf_lint.lint` | 8.97 s | 7.45 s |
| `game_frame_names` | 0.290 s | 0.031 s |
| `fdf_lint.lint_text` | 0.360 s | 0.044 s |
| `kk_textures` encrypted name scan | 0.576 s | 0.128 s |
| `xor4` batch scan | 2.06 s | 1.20 s |

**Shared map context and names**

| Target | Before | After |
|---|---:|---:|
| `check --json` | 100.51 s | 21.08 s |
| `check_items` | 54.51 s | 11.82 s |
| `files --json` (CLI) | 9.803 s | 5.553 s |
| `nomes_do_mapa` | 11.67 s | 4.27 s |
| `nomes_derivados` | 5.94 s | 0.72 s |
| `fdf_lint.lint` | 11.41 s | 6.16 s |
| `sombra_jogo.scan` | 10.74 s | 6.13 s |
| `modos_graficos.scan` | 12.15 s | 7.09 s |
| `model_check.scan` | 10.87 s | 5.99 s |
| `model_paths.scan` | 11.94 s | 6.34 s |
| `disabled_icons.missing_icons` | 10.48 s | 5.49 s |
| `native_loader.scan` | 9.98 s | 5.13 s |
| `blp_check.scan_map` | 10.10 s | 5.17 s |
| `script_rule_items` | 0.68 s | 0.53 s |

**I/O and checks**

| Target | Before | After |
|---|---:|---:|
| `check --json` (fresh process) | 21.08 s | 15.21 s |
| `check_items` (fresh process) | 11.82 s | 10.35 s |
| `files --json` (warm) | 5.553 s | 3.40 s |
| `script_rule_items` | 4.62 s | 0.45 s |
| `script_rule_items` (NOX RPG B4.2) | 9.01 s | 1.36 s |
| `single_player.analyze` (Python vs native) | 6.86 s | 0.95 s |
| `model_check.scan` | 5.94 s | 1.94 s |
| `requirement_check.scan` | 2.19 s | 0.28 s |
| `xor4.conta` | 1.18 s | 0.36 s |
| `xor4.sonda` | 0.256 s | 0.10 s |
| `kk_textures.scan` | 0.218 s | 0.132 s |
| `valida_leve_lote` | 0.127 s | 0.042 s |
| `blp_check.scan_map` (cold) | 0.522 s | 0.462 s |
| `blp_check.scan_map` (warm) | 0.176 s | 0.130 s |
| `reforged_check._script_items` | ~3.3-3.6 s | ~2.2-2.6 s |
| `single_player.analyze` (warm) | ~1.0 s | ~0.4-0.6 s |
| `wc3_versoes.detect_parts` | ~0.68-0.74 s | ~0.25-0.28 s |
| `single_player.read_map` WTS strings | 0.156 s | 0.029 s |
| `prefixos_de_caminho` | 0.25 s | 0.03 s |
| `map_files.list_files` | 5.95 s | 4.4-4.7 s |
| `files --json` (warm) | 4.14 s | 3.18 s |
| `files --json` (cold) | ~11 s | ~9.5 s |

**CASC, JASS tree and game tree**

| Target | Before | After |
|---|---:|---:|
| `files --json` (cold) | 10.8 s | 8.2 s |
| `files --json` (warm) | 3.0 s | 2.9 s |
| `check --json` (cold) | 20.8 s | 20.1 s |
| `check_items` (cold) | 10.7 s | 8.8 s |
| `CascWC3()` cold | 2.58 s | 0.81 s |
| `CascWC3()` warm | 0.043 s | 0.021 s |
| `import_lint.lint` cold | 7.65 s | 5.11 s |
| `import_lint` in Files job | 0.446 s | 0.227 s |
| `modos_graficos.scan` | 2.456 s | 1.479 s |
| `modos_graficos.scan` (second call) | 0.358 s | 0.267 s |
| `sombra_jogo.scan` | 0.528 s | 0.403 s |
| `sombra_jogo.core_files` | 0.355 s | 0.329 s |
| `modos_graficos.scan` inside `check_items` | 0.656 s | 0.353 s |
| `fdf_lint.lint` inside `check_items` | 0.117 s | 0.066 s |
| `runtime_names.file_names` (fresh) | 1.046 s | 0.674 s |
| `runtime_names.file_names` (warm stream) | 0.564 s | 0.349 s |
| `single_player.analyze` | 0.656 s | 0.399 s |
| `reforged_check._script_items` | 2.004 s | 1.465 s |
| `reforged_check.thread_items` | 0.545 s | 0.227 s |
| `nomes_derivados` | 1.14-1.26 s | 0.76 s |
| `nomes_do_mapa` | 4.39 s | 3.34-3.78 s |
| `files --json` (cold) | 9.35 s | 7.99 s |
| `files --json` (warm) | 3.14 s | 2.2 s |

### Verification

The outputs stayed identical: `check --json` digest `9cff6c449166e113`, `check_items` digest `d3c10119120b74a4`, `files --json` bytes and sha256, `import_lint` digest, `modos_graficos`, `fdf_lint`, `sombra_jogo`, `runtime_names`, `single_player`, `nomes_do_mapa` and `script_rule_items` were the same on the Python and native paths for FNF RPG J 76, FNF 1.36.1, NOX RPG B4.2, Dream Realm 2 RPG 10.2 and Fantasy World RPG 15.03. The comparisons cover 37,900 string/texture/model-citation cases, 8,215 I/O cases, the CASC index and cache bytes (175,346 files and 87,103 keys), 53 single-player scripts and the native object kernels; all matched. Disabling any native library or the shared context (`DOCTOR_BLOOD=0`, `CASC_NATIVO=0`, `MAP_CONTEXT=0`, `GAME_TREE_NATIVO=0`, `MDX_NATIVO=0`, among others) runs the same operations with the Python fallback and the same digests.

### Known limits

- Nothing in this release was tested in the game. The changes were checked with the automated tests and the comparisons between the native and Python paths.
- Maps ported with earlier versions need to be ported again to get the faster checks.

## 3.0.40 (2026-12-25)

### Fixed

- **Map fixing, platform seal with a StarWE/MemHack plugin (#344):** "Open in World Editor" on maps with this seal failed with `check: N different file(s), 0 missing`. Removing the seal changes the plugin block and decodes the protected model blocks on purpose, but the content check still compared those blocks byte for byte with the original map. Those changed blocks are now excluded from the content check while the files stay present in the output, and missing files are still reported.

- **Port to Reforged (M16 maps), wide-screen layout in Inflation RPG v0.6.0 (#346):** the root for the map's wide-screen frames could be created before the game had the Leaderboard or the ConsoleUIBackdrop, and a root born without one of those parents stayed inside the 4:3 area. The side panels were clipped there and appeared near the middle of the screen instead of at the edges. The root is now created only under a parent that allows full-screen frames, retried on the first map frame and by its clock.

- **Port to Reforged (M16 maps), camera shake in Inflation RPG v0.6.0 (#346):** the map interpolates its camera on a 0.01 s timer while moving the hero every 0.033 s frame, adding a fixed 0.01 s to its interpolation clock on each tick. Reforged runs a periodic timer at most once per game frame, so the clock fell behind the movement frame and the camera advanced in uneven steps that shook the screen. The interpolation step now uses the real elapsed time between timer ticks.

- **Port to Reforged (M16 maps), inventory context menu in Martial Arts RPG 2.5J (#347):** with the tooltip probe on, the automatic focus triggers were disabled for every frame. Frames built from the map's FDF templates, including the inventory buttons and the context menu, then received no mouse focus and `DzGetMouseFocus` returned nothing, so the right-click menu stopped opening. Frames created by type still use the probe without frame events, while FDF frames keep the focus triggers again.

- **Port to Reforged (M16 maps), default hero panel and inventory in Martial Arts RPG 2.5J (#347):** the hide clock stopped looking up missing frames after 600 ticks and only hid the unit detail panels and the hero level bar. A first selection after that window left the full Reforged hero panel visible over the map's interface. The clock now keeps looking up missing frames while it runs and hides the whole default hero panel (detail panels and icons, hero level bar, inventory bar and cover, and the portrait).

- **Port to Reforged (M16 maps), green selection circle fragments in Martial Arts RPG 2.5J (#347):** unit types with a negative Selection Scale (the classic trick to hide the health bar and selection circle) drew a broken green circle in Reforged when the mouse hovered or selected the training-area tombstone NPC (`ussc = -5`). Negative selection scales are now set to zero in the map's `war3map.w3u` unit data.

### Known limits

- The three-mode selection menu reported in the Inflation RPG v0.6.0 issue is not part of the original map script: there is no mode dialog or mode text in it, so the port cannot restore a menu the map never had.
- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.39 (2026-12-24)

### Fixed

- **Port to Reforged (M16 maps), hero info panel in Martial Arts RPG 2.5J (#339):** the layer hid the Reforged info panels once on the first tick and kept any frame that was still null as a permanent miss, so the default hero information panel showed up after the first unit selection and covered the map's own interface. The hide clock now keeps looking up the frames still missing for a while and also hides the Reforged hero level bar.

- **Port to Reforged (M16 maps), loading screen and preview image in Martial Arts RPG 2.5J (#339):** the port removed every map file under `UI\` as a replacement of the game interface, including the loading-screen model the map names in its `war3map.w3i`, so the game showed its own campaign loading screen. The loading-screen model named by the map is now kept. The map preview image (`war3mapPreview.blp` or a classic `war3mapPreview.tga`) is also applied as the Reforged preview map image, keeping the in-game minimap in a separate file.

- **Port to Reforged (M16 maps), cursor and buttons in MSA RPG 1.0C (#341):** the tooltip probe now also answers the map's `DzGetMouseFocus` queries, replacing the frame ENTER/LEAVE events that made the cursor duplicate and flicker and lost most clicks. The probe covers every button created by type, including the map's click handlers and buttons without their own hover. The top-bar system buttons answer `UpperButtonBarFrame` as their parent (and the Reforged button names) when the native parent is null, so the map no longer raises the platform connection warning and the top interface appears.

- **Port to Reforged (M16 maps), interface frames built in loops in Blc1.013_Fix1 (#342):** the frame-builder splitter counted only top-level frame calls, so heavy builders called inside loops were not split and the map's start-up timer ran out before the Combat Log trigger was registered. Frame calls inside loops are now weighted, and the heavy builders (including the BattleRecord window) are split.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.38 (2026-12-24)

### Fixed

- **Port to Reforged (M16 maps), chat frame position in Inflation RPG v0.6.0 (#338):** after selecting a character the map clears the chat frame points, sets its absolute point and then its size. The layer only applied the absolute point when a size had already been seen, so the move was dropped and the native chat stayed at the bottom left. The absolute point is now held until the next sensible size arrives, and both orders of the moves apply the same position. The map's chat frame (`ChatLog_GameChat`) now sits in the center area above the bottom panel.

- **Port to Reforged (M16 maps), hero model chosen at character selection in Inflation RPG v0.6.0 (#338):** the map changes the hero model with a path built by concatenation (`"war3mapImported\\hero\\c" + I2S(number) + ".mdx"`). The model carrier pass only read literal paths, so none of the 16 hero models got a unit type of their own and the hero stayed on the default model. Concatenated numeric model paths are now expanded against the extracted map files, and the 16 carrier unit types are added to the map's unit data so the selected character model shows on the hero.

- **Port simulator, disabled triggers in `TriggerEvaluate`:** the simulator returned false from `TriggerEvaluate` when the trigger was disabled, as if it had been discarded. In the game `TriggerEvaluate` only checks the conditions regardless of the enabled state, and the caller checks whether the trigger is enabled before executing it. The simulator now evaluates the conditions the same way and checks the enabled state where it runs a trigger, so port proofs that call `TriggerEvaluate` on a disabled trigger match the game.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- The other symptoms in the Inflation RPG v0.6.0 report (a mode menu and tutorial messages, camera following and screen shake, side panel placement) were not reproduced as port issues: the map's original script has no mode selection dialog or tutorial messages, and its own camera loop and panel positions behave as designed in the simulator.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.37 (2026-12-24)

### Fixed

- **Port to Reforged (M16 maps), account reported as changed after a title prefix (W3_MSA_RPG_1_0A #332):** the map adds a plain-text title in front of the player name (`"[유저] " + name`, without the `|` color prefix). The layer took the whole string for a BattleTag and overwrote the saved account name, so every later character creation and load failed with "Your login account has changed". The BattleTag check now rejects spaces, brackets and other title or delimiter characters before the `#`, and the account name keeps the original BattleTag when the live name only adds a prefix to it. A real account swap (a different name and `#` number) still updates the account.

- **Port to Reforged (M16 maps), mass discard, left-click context menu and item equip in Martial Arts RPG 2.5J Event (#330):** the map reads its checkboxes through memory at offset `468` (`0x1D4`) written in decimal, while the port only recognized the hexadecimal spelling, so the checkboxes never worked and mass discard by grade did nothing. The checkbox pass now also handles the decimal form on frame memory accesses without touching plain arithmetic. Warcraft III runs every condition of a trigger even after one returns false, so a condition added after the mouse event registration still ran on the wrong button and the left click opened the right-click context menu; conditions added after a mouse registration are now guarded by the mouse button check. Equip is done by double-click in the map (its menu has no Equip entry), and the left-click menu no longer blocks the double-click.

- **Port to Reforged (M16 maps), CashShop and item filter windows (Legend RPG S2.5 1.3O Event #333):** the frame offset pass skipped parentheses that contain quoted frame names, so the `CashShop` frames at `+$B0` kept the raw memory call; it now handles quoted strings inside the parentheses. The checkbox pass also covers the `AcquireItemFilter` checkboxes at `+468`, and the two context menu mouse handlers get the same mouse-button guard as above. The map has no icon, frame or hotkey labeled "Combat Log (Z)"; if something with that name still fails, a screenshot or the exact Korean label would help.

- **Fix map and Port, obfuscated asset paths and `EXExecuteScript` reads (PokemonRPG Ver0.63 #336):** the map builds its asset paths and its `jass.slk` reads by joining string literals with `+` (`"!PHud_"+"IcoCafe"+"."+"tga"`, `("(requi"+"re'jass"+"."+"slk"+"').unit[")`). The file-name recovery now folds adjacent string literals before looking for paths, and the script pass folds them in `EXExecuteScript` reads of `jass.slk`. Fix map and Port no longer delete 293 real files (including the UI `.toc` files and the icon textures) as fake entries, and the unit and item icons resolve again instead of returning an empty path.

- **Port, empty quest text written with `GetLocalizedString`:** the empty quest guard now recognizes `GetLocalizedString("...")` as well as plain string literals in `CreateQuestBJ`, so a quest whose title or description is an empty localized string becomes a space and no longer closes the game when the quest log opens.

- **Port to Reforged 1.36.1, ability cooldown percentage:** 1.36.1 does not have `BlzGetUnitAbilityCooldownPercent`; the compatibility layer now answers 0.0 for it, so the cooldown lookup falls back to the recorded deadline as it does on 3.0 for Channel-based abilities.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- For Legend RPG S2.5 1.3O Event, the `Combat Log (Z)` label was not found in the map; only the CashShop frames, the item filter checkboxes and the context menu handlers were fixed.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.36 (2026-12-23)

### Fixed

- **Port to Reforged (M16 maps), character creation stopped by a two-option dialog (LoDRPGN1.41G #323):** the port checks whether a script gates the platform interface with `JNUse()` and ends the game when it is off. The check now follows the call graph through helper functions up to functions that call `EndGame` or `RemovePlayer`, so a gate that reaches such a function through another call turns the platform layer on. On this map the character creation flow no longer reaches the dialog that ended the game.
- **Port to Reforged (M16 maps), stat buttons that did not answer the mouse (Blc1.013_Fix1 #320):** the port collects the interface buttons the script creates and passes them to the frame layer. It now also recognizes button names built by string concatenation (`"StatUpButton" + I2S(i)`, `"StatDownButton" + ...`) and names received as a function parameter, including `StatUpButton0..5`, `StatDownButton0..5`, `DpsStartButton` and `DecompCheck1`. Those buttons respond to clicks.
- **Port to Reforged (M16 maps), Auto Skill rotation using only two skills (Martial Arts RPG 2.5I Event #319):** the platform cooldown lookup now reads the deadline recorded at each cast and by the map's own cooldown changes before asking the cooldown percent, because for abilities based on Channel the percent can report a wrong value. Each cast also records the full cooldown from the ability data (`BlzGetUnitAbilityCooldown` / `BlzGetAbilityCooldown`, with a fallback to the level counted from 1), so the rotation waits the real cooldown of every learned skill.
- **Port to Reforged (M16 maps), character creation after saving failed on the read-back (W3_MSA_RPG_1_0A #324):** after a save the map resets the user object and initializes it again, but the preloader runs each file path only once per game and returned an empty object. Resetting a character now clears the one-time load marks, and loading the user object reads the saved snapshot the layer keeps for every file it read or wrote. The character is saved and loaded correctly.
- **Open in World Editor, a `.blp` file that is not a texture (群星坠入地下城 v1.17 #326):** the map carries `tiara.blp`, whose contents are a Windows program (MZ/PE) rather than a BLP image. The texture step tried to resize it and skipped it with a warning. Files with a `.blp` extension whose bytes do not start with a BLP header are now left untouched and without a warning.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- The cooldown fallback is not updated by direct calls to `UnitResetCooldown` or `BlzEndUnitAbilityCooldown`; maps that reset cooldowns through the platform interface are covered.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.35 (2026-12-23)

### Fixed

- **Port to Reforged (M16 maps), skipped boss in the training area (Martial Arts RPG 2.5I Event #304):** the map's bit operations in the port layer used a 31-step loop, and the Training area ran out of operations while computing its bit masks, so the boss never spawned. The layer's bit operations now call the game's single-operation bit natives (`BlzBitAnd`, `BlzBitOr`, `BlzBitXor`), with no loop.
- **Port to Reforged (M16 maps), Auto-Cast Q/W/E/R that sometimes does not activate (#304):** the map reads the remaining cooldown of its skills through the platform interface. For abilities based on Channel, the game can report a remaining cooldown of 0 while the ability is still cooling down. A new port block records the cooldown deadline each time a spell is cast with a synced trigger, and reads the remaining cooldown, then the cooldown percent, then that deadline. Setting or clearing the cooldown state updates the deadline too. The block is enabled only for maps that read or set ability cooldown state.
- **Port to Reforged (M16 maps), right-click context menu on inventory items (#304):** mouse button events now use a bit mask for the left, right and middle buttons without registering the same event or condition twice, and frame setup marks the hover state before saving it. The memory emulation for patch 1.28 now answers the game window size and cursor position offsets used by the menu. The context menu opens for left and right clicks as the map expects.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- Shift operations in the layer stay as loops because Reforged has no shift native. The cooldown fallback is not updated by direct calls to `UnitResetCooldown` or `BlzEndUnitAbilityCooldown`; maps that reset cooldowns through the platform interface are covered.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.34 (2026-12-22)

### Fixed

- **Export models and Files, war3-map-framework models and textures (issue #234):** a map from the war3-map-framework (such as 星塔少女 `1.w3x`) stores its 3D models as `.mdxs` (glTF 2.0 inside the framework's own wrapper) and its textures as `.tex` (a PNG behind a short header). The Files tab now previews `.tex` as images and lists the files with their real content. Export models now lists all 59 models of that map: it writes each `.mdxs` as a standard `.glb` and converts its `.tex` textures to `.png` beside it, and keeps exporting the 2 `.mdx` (`MDX2`) models with their textures as before. The 3D preview explains that an MDXS or GLB model is not drawn there, and points to Export models for the GLB with its textures. `.mesh`, `.shader`, `.skel` and `.atlas` are pieces of the framework's renderer, not models, and stay as plain files.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.
- The 3D preview draws Warcraft MDX models only. An `.mdxs` or `.glb` model is exported for viewing in a glTF viewer or 3D editor.

## 3.0.33 (2026-12-22)

### Fixed

- **Diagnosis, Port report and "Runs on Reforged?" check, Battle.net lobby download warning (TOFRPG B20.2 #295):** the warning now starts at 128 MB instead of 256 MB, so a ported map above about 128 MB (such as the 165.2 MiB ported TOFRPG) is flagged before players fail to download it or get disconnected in a Battle.net lobby. The advice stays the same: make the map smaller, or have every player copy the file into `Documents\Warcraft III\Maps\Download` under the same name before joining.
- **Doodad IDs written by optimizers (LoDRPGN1.41G #297):** some tools leave doodad IDs that start with `.` or `\` (such as `.D03`, `.D01`, `\D0K`). The Doctor now reads those IDs from the map's object files and SLK tables, counts the objects the map itself defines as valid, and no longer reports or rejects them in Fix map, Open in World Editor and Port. The Port also removes placed doodads whose object ID does not exist, so the editor and Reforged do not stumble on them.
- **Local interface frames created at map start (LoDRPGN1.41G #297, Last Third Story RPG S2 1.2f #300):** the pass that moves frames created inside local UI code to map start now runs its helper at the end of `main`, after the map's initialization triggers, TOC and parent frames exist. It stores the global handle when the fallback creation runs and hides every frame it creates, so frames are not duplicated and their parents are present.
- **UI files that replace the game's own (Story RPG v39.03 #283, DSKR 1.51 #286, Last Third Story RPG S2 1.2f #300):** the Port removes the map's `UI\` files whose path belongs to the game (14 on Last Third Story, 2 on Story RPG, 3 on DSKR). These replacements can leave the loading screen black or crash Reforged. The Port report lists the files it removed.
- **Classic object inheritance on SLK-profile maps (Martial Arts RPG 2.5I Event #278):** the Port now runs the classic object data pass on SLK-profile maps as well, so inherited fields such as empty ability requirements (`areq`) in the ported `war3map.w3a` and `war3map.w3t` come out right (the reported map's A002, A016 and A017 no longer end with an empty `areq`).
- **CzDoLib packed Lua modules (射完这支箭就下班 #282):** the module reader now understands `CzDoLib` packed containers (`_PACK_`) and exposes their Lua modules. The Lua route is kept when packed Lua modules carry the game, and `motor.lua` starts `package.searchers` with the four standard slots. The port and the simulator load the map's 398 modules.
- **KKWE decompiler, negative approximate reals (神庙生存 #285):** the decompiler caches the magnitude of a negative approximate real instead of rebuilding it for every comparison, so the restored script proof no longer reports a false literal difference (`POP` against `NEGATE`).
- **M16/JN save cost and success reply (DSKR 1.51 #286):** `kk_jn` caches Base64 conversions and takes a direct path for the standard Base64 regex (a 400 B save drops from about 271k to 91k operations), and the reply reader finds a success word contained in the result, such as `JNStringContains(result,"성공")`.
- **JNGetLocalDateTime emulated clock (W3_MSA_RPG_1_0A #288):** the native now reads the emulated clock and keeps its return on one line; maps that use it get the clock enabled by the port.
- **Heavy interface frame builders split across threads (Blc1.013_Fix1 #291):** a new `ops_chunks` pass and Port step 9d split functions that assemble interface frames in one call into sequential chunks and loop helpers, so no thread passes the game's operation limit. On Blc1 this splits 11 functions that the port report listed as local triggers.
- **war3-map-framework archives (issue #234):** the Doctor reads the signed `war3-license.bin` manifest (`W3LC0001`) to name MPQ files when the map has no `(listfile)`, and reads the `mpq-plus-tail-v2` archive after the MPQ. Files lists, extraction and model export now cover those archives, including MDXS preview and the MDX2 models decrypted with the map's own release.

### Known limits

- Nothing in this release was tested in the game. Smoke, the battery and the binary tests were not run in the Linux server session (Hub rule); the release was checked by the translation gate, the assembly's own tests and the host-built binaries' version and reference runs.

## 3.0.32 (2026-12-21)

### Fixed

- **Diagnosis, Runs on Reforged? and Port report, maps above 256 MB (W3_MSA_RPG_1_0A #275 and PRKR131 #276):** a Reforged Battle.net lobby downloads the map from the host to the players who do not have it, and above about 256 MB that download fails: the host plays and the other players are dropped or never receive the map. Both reported maps are above that size after the port. The Doctor now warns in the Diagnosis, in the Port report and in the "Runs on Reforged?" check (warning `map_too_large_bnet`) that a map above 256 MB may not reach the players in a lobby. It tells you to make the map smaller, or to have every player copy the file into `Documents\Warcraft III\Maps\Download` under the same name before joining. The existing 512 MiB limit is still a blocker.
- **Port to Reforged, character creation buttons that did not answer (W3_MSA_RPG_1_0A #275):** the map hides the game interface with `DzFrameHideInterface` and draws its own buttons in the bottom right corner. The game's command-button mouse area (child 5 of `ConsoleUI`, about 0.175 x 0.159) stayed in place over the hidden interface and swallowed the clicks on those buttons. `DzFrameHideInterface` now hides that area and moves it off screen, as the hand-made ports do.
- **Port to Reforged, login and character selection that never started (Legend RPG #262):** some M16 maps turn a platform flag off (`JNUse()` is false) when the server session only starts through `JNObjectMapInit`, `JNObjectCharacter*` or `JNObjectUser*`; the port answered `false` for that flag and the map's login and character selection never ran. The port now answers `true` when the map gates those server calls with it.
- **Port to Reforged, training units that stayed invulnerable (Martial Arts RPG 2.5I Event #267):** in Reforged, removing the `Avul` ability from a unit does not clear the invulnerable state that came from its unit type. The layer now removes the ability before turning invulnerability off, and the port also removes `Avul` from the ability list (`uabi`) of the unit types that the script creates and makes non-invulnerable, so those units are vulnerable from birth. The port report lists the changed unit types.
- **Port to Reforged, SProtect maps with many fake entries (Soul of Demon RPG 3.50 #269):** the SProtect detection missed an archive whose real entries were outnumbered by 147 fake entries, so the ported map kept the scrambled file table. The port now recognizes the `SProtect` header mark and forces the unprotected copy, which also removes the fake entries and writes a real file list. The SLK-to-skin step now finds `UnitUI.slk` and `ItemData.slk` without caring about capital letters (on the Linux build the maps saved on Windows missed them). The single-player lock rewrite now also treats `PauseGameOn` and `PauseGame(true)` as a lock and rewrites the condition function behind a trigger as well as the `IsGameSinglePlayer` variable.
- **Port to Reforged, old doodad IDs that Reforged does not draw (Story RPG v39.03 #271):** a few doodad IDs were renamed by a 3.0 patch (`ASbl` to `ASHB`, `NSra` to `NSr0`, `DTsb` to `DTs0`). A map that still places the old IDs gets no doodads (and the editor can close on them), which fits the black screen or freeze on load in Story RPG. The port now renames those IDs in the map's doodad file and object files, as Open in World Editor already did.
- **Port to Reforged, multiplayer desync when selecting a save or creating a character (DSKR 1.51 #272):** a helper that creates its window frames inside a `GetLocalPlayer()` branch creates them on the computer of the player who clicked, spending handle numbers there only; Reforged then drops players or desyncs. A new port pass finds map functions that create and destroy frames behind a boolean flag, creates those frames at map start on every computer and hides or shows them instead of destroying them. In the two-machine test of DSKR the traces and handle numbers stay equal through the character screen.

### Known limits

- Nothing in this release was tested in the game. The fixes for #262, #267, #269, #271 and #272 pass the port checks on fresh ports of those maps; the fix for #272 also passes the two-machine simulator test; the fix for #275's buttons and the size warning were checked on a fresh port of W3_MSA_RPG_1_0A. Smoke, battery and binary tests were not run in the Linux server session.
- The local-frame pass only rewrites a function taking one boolean whose branches create frames or destroy them. A map that creates frames locally in another shape is left as it is and listed in the port report.
- Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.31 (2026-12-21)

### Fixed

- **Fix map, maps that keep the whole map after the small archive (神之墓地 经典天赋版 4.6.4, #232 and #233):** these KK platform maps store the real map after the archive that opens them, and Fix map writes those files back into a normal map. On a map whose hidden archive repeats a name hash pair or keeps a file away from the slot the game looks it up in, the fixed map crashed in the game when a trigger started (`InitTrig_TYDWPX0` in this map). Fix map now writes each named file at the slot the game reads it from and keeps the last record when the archive has the same name twice, as the platform client does.
- **Port to Reforged, maps with fake file entries (Soul of Demon RPG 3.50, #226):** when the archive only needed its header fixed, the port took a shortcut that left fake entries and a broken `(listfile)` in the unprotected copy, and stopped with `slot 89 ((listfile)): block 103 did not read`. The port now removes the fake entries and files and writes a real file list before it extracts and rebuilds the map.
- **Port to Reforged, units that lose the `Avul` ability to become vulnerable (Martial Arts RPG 2.5I Event, #225):** in the old game, removing the `Avul` ability with `UnitRemoveAbility` also cleared the invulnerable state that a unit type can bring in its ability list. In Reforged the invulnerable state stays on, so the training monsters of Martial Arts RPG 2.5I stayed invulnerable. The port now rewrites those calls to a small wrapper that turns invulnerability off and then removes the ability, which gives the same result as the old game. The port report says how many calls it changed.
- **Port to Reforged, classic models with a broken bone index or an empty bounding box (#235, #237, #249):** some classic models (version 800 and older) have a geoset that points to a bone that is not in the model, or an empty geoset box. Reforged can close on load when it meets one of them; these models are in Story RPG 39.03, Digital Land 26.01 and AnimalRPG S2 3.9. The port now repairs every classic model with either defect and lists the fixed models in its report (among them `Death Revenant (HERO).mdx` and the AnimalRPG portraits and unit models). An extracted model with the defect is no longer skipped by that repair pass.
- **Port to Reforged, maps that move the console or message frames (#253):** maps such as ARS RPG 2.3 arrange the console and the game message frames through the old interface. In Reforged an off-screen console push or an unsafe move of the message frame could break the interface or crash on load. The port layer now captures `ConsoleUI` when the map looks it up, never applies an off-screen console push (it hides the bottom bar and moves the command and inventory bars and tooltips to the console, as the hand port did), and moves a message frame only with `ClearAllPoints`, a sane size and an absolute point or a safe pair of opposite corners.
- **Port to Reforged, local interface handlers that call a vJass struct method (#251, #247):** a local interface handler (a click, a dialog, character selection) that called a vJass struct method through its generated wrappers (`sc__X` / `TriggerEvaluate(st__X)`) started a thread on the acting computer only, which desyncs or drops players in multiplayer. The port now rewrites those method wrappers in local code too: DKRPG 3.0 went from 6 local thread functions to 0, and Legend RPG 2.5 from 195 to 51 (the rest are tooltip and interface wrappers).
- **Port to Reforged, a local interface handler that registers a callback back to itself (#256):** on a map whose click handler registers a callback that calls the registering function again, the port refused the whole script with a cycle between copies and left local threads in the interface. The local-code rewrite now turns a function reference inside a copy that closes the cycle into a `code` global (`KKHC_<function>`), filled by `main` with the original function. DSKR 1.51 went from 8 local thread functions to 1, and maps that did not need this come out byte for byte the same.

### Known limits

- Nothing in this release was tested in the game. The port of Martial Arts RPG 2.5I Event passes the port checks; the fixes for #235, #237, #249, #251, #247, #253 and #256 pass the port checks and, where run, the two-machine startup traces (ARS RPG and DKRPG); the fixed copy of 神之墓地 经典天赋版 4.6.4 was not opened in the game here.
- The port of ARS RPG 2.3 still shows 17 local thread functions in less common menu and save paths; the hand recipe fixed those map by map and they are not generic yet.
- Legend RPG 2.5 still has 51 local thread wrappers in tooltip and interface code after this release.
- The Soul of Demon RPG 3.50 report #257 repeats the port stop already fixed in this version; no map file was available here to check the invisible monsters it mentions. The files of #244 (not a Warcraft III map) and #234 (a custom `war3-map-framework` archive) are not Warcraft III maps and needed no change.
- Ports made by earlier versions need to be ported again to get these fixes. A fixed copy of 神之墓地 经典天赋版 4.6.4 made by an earlier version needs Fix map again.

## 3.0.30 (2026-12-19)

### Fixed

- **Port to Reforged (M16 maps), desync in multiplayer when the character window opens:** some maps look up a part of their own window by name with a number they compute, for example the icon of each save slot. In the old game that lookup cost nothing. In Reforged the first lookup of a window part creates a new game object, and these maps do it only on the computer of the player who opens the window. Martial Arts RPG 2.5I does it when its character window opens, for each slot that has a saved character. One computer then has an object the others do not have, and the game desyncs. The port already did these lookups in advance, on every computer, when the number was written in the script. It now does them for computed numbers too, for every number the map uses when it creates its windows.
- **Port to Reforged (M16 maps), players dropped or desynced while a character loads:** many M16 maps send the whole save to the other players at once, one message per field and per item. Martial Arts RPG 2.5I sends about 65 messages in the same instant when its character window opens, and about 200 when a character is loaded. The M16 platform spaced those messages out, but Reforged sends them all in the same frame. The port now sends them a few at a time, in the same order, so the map gets the same data a moment later. It does this only for a map that sends such a burst, and the port report says so in a new "Multiplayer sync" section.
- **Fix map and Port to Reforged, files that only the game reads were dropped:** some protected maps move the data of their main files away from where it normally starts. The game reads those files anyway, but the Doctor took them for fake files and left them out of the fixed map. PokemonRPG Ver0.62 lost its terrain, its unit data, its pathing and shadow maps, and its real script, so the port stopped at the terrain. The Doctor now reads such a file the way the game does, but only when the file has a known name and every part of it unpacks to the exact size. Fake files with the same trick are still removed.

### Changed

- **Port to Reforged:** when code that runs for one player only (an interface click, a key) calls a game function that creates something, the port no longer stops. It leaves that code as the map has it and lists the calls in the report, in a new "Multiplayer: code left as the map has it" section. On the old game that code desynced too. In PokemonRPG Ver0.62 it is the map's anti-cheat, which throws a cheater out of the game.

Ports made by earlier versions need to be ported again to get these fixes.

## 3.0.29 (2026-12-18)

### Fixed

- **Port to an older game (1.28 and older), fatal error while the game opens the map:** the script reader of the old game has a fixed amount of room, and a very long `if / elseif` chain goes past it: more than 115 `elseif` in one chain is enough. When that happens the game does not report an error, it crashes with an access violation. PumpkinTD v1.22 has two chains of 133 and 134. The port now splits such a chain in parts that run the same code in the same order, and does the same for a very long run of `or` or `and` on one line. The report says how many chains it split and where the first ones are.
- **Port to an older game (a map made for 24 players, ported to a 12 player game), crash right after loading:** asking the old game for a player number it does not have (16 or more) makes it read past its player table and crash, where the newer game simply answers "no player". A loop that goes one player too far is enough, and PumpkinTD v1.22 has five of them. The port now answers "no player" for a number out of range, as the newer game does. The report says how many calls got this.
- **Port to an older game (a map made for 24 players):** the player color numbers only the 24 player game has (12 to 27) are now written as the color the old game has in their place (0 to 15). The old game loads 16 team colors and has no check for a higher number.

### Changed

- **"Runs on 1.2x?":** the check now says when the script is too deep for the script reader of 1.28 and older, with the line and, when a long chain or a long run of `and`/`or` is behind it, its length. Until now it answered "probably" for a map that crashed the game.

### Known limits

- PumpkinTD v1.22 ported to 1.27a was tested in the game: it now opens and plays. No other map was tested in the game for this release.
- I read the limit of the script reader in the game code of 1.26, 1.27a and 1.28. I did not check 1.29: the port splits the chains there too, and the check only warns.
- A long run that mixes `and` with `or`, or a line that nests many calls, is not rewritten: the port warns about it in the report.
- The color change was not tested by itself: the game code has no limit there, but I did not see it crash.

## 3.0.28 (2026-12-18)

### New

- **Port to Reforged, single player:** some maps end the game, defeat the player or turn the save off when only one person is playing. Reforged 3.0 has no LAN, so playing alone is always single player and these maps could not be played solo. The port now opens that check: the map gets the answer of a multiplayer game. With two or more players nothing changes. The report lists each change under "Single player".
- **Port to Reforged, interface of patch 1.28:** some M16 maps arrange the game interface in ways the old game allowed and Reforged does not repeat. The port now redoes three of them, each one only on a map that uses it, and names them in the report under "Interface tricks of patch 1.28":
  - a game frame (the portrait, a minimap button, the unit details) that the map pushes off the screen with a single point is now really hidden. When the map moves or pushes out the first hero button, the hero bar moves or hides with it;
  - the size the map gives a command button becomes its scale, because in Reforged the icon and the cooldown only follow the scale;
  - the two corners the map gives the minimap become its size.
- **Port to Reforged, models set at run time:** on maps that keep their units in `war3map.w3u` and swap unit models while the game runs, the port now adds the unit types that carry those models, as it already did for maps with unit tables. A unit type with an empty model gets an invisible one, so the model has where to hang.
- **Port to Reforged, missing art:** when the map asks for a model, a texture or an icon it does not carry (green or white squares in game) and the same file exists under another path, in the map or in the game installed on the PC, the port copies it to the path the map asks for. The report lists the files under "Art found under another path".

### Fixed

- **Port to Reforged (M16 maps):** some maps read their check boxes straight from the memory of the old game, which Reforged does not have, so no box ever counted as checked. In the map from #219 the bulk drop of the inventory did nothing: you check the item grades, press the button, and no item is dropped. The item grade options of its left menu, which use the same check boxes, never took effect either. The port now keeps the state the game reports for each check box and answers the map with it. Thanks to coldCht for the report (#219).
- **Port to Reforged:** code that runs for one player only (an interface click, a key) and starts a trigger from there makes the game drop players in multiplayer. Until now the port only warned about it. It now calls a copy of the trigger's function directly where that is safe, and still warns about the cases it leaves alone.
- **Port to Reforged (M16 maps):** a map that reads the PC clock got 0 and could stop at its start ("Localtime is being synced to null"). It now gets the same emulated clock the port already gave for the server time.
- **Port to Reforged (M16 maps):** a map that stores its save code on the server and reads it back on `-load` received nothing. The code is now kept on disk and handed back.
- **Port to Reforged (M16 maps):** a map that only lets the player save and load when a plugin of the M16 client is loaded now gets the answer that it is.

### Changed

- **Port to Reforged:** the report now warns when the map waits for gold or lumber to be exactly 1000000, the cap of the old game. Reforged lets the value go past it, so that event may never fire (an automatic gold exchange that stops working, for example). The port does not change it.

### Known limits

- In the map from #219, checking the boxes by hand is what I expect to work. The "check all" button and the boxes clearing when the window closes depend on the game accepting a click made by the script on a check box, which I could not confirm outside the game.
- Nothing in this release was tested in the game. The three interface changes come from ports I fixed by hand, one map at a time; this is the first time they run as a general rule, so a map may behave differently from those. If the interface of a ported map looks worse than with 3.0.27, send me the map.

## 3.0.27 (2026-12-18)

### Fixed

- **Port to Reforged:** some maps have a broken ID in a list of their object data, with extra characters after the 4 letters: in the map from #218, the final-tier Night Lord's skill book is written `A0P0\` and the level-2000 unique item's shield `A1EI\`. Every other final-tier hero has its skill book written correctly in the same place, so the author meant the ID. I do not know how Reforged reads the broken form. The port now cuts each of these IDs back to its 4 letters and lists them in the report under "Object ID lists". Thanks to coldCht for the report (#218).
- **Port to Reforged (KK maps):** when a ported hero changes unit type, the port gives its skills back after the swap. It gave them back in their old order, so a skill that lives inside a hidden spell book could come back before its book and show up loose on the command card. The port now gives the spell books back first, then the rest.

### Known limits

- I could not run the game, so I do not know yet if this is what crashed the final-tier character in #218. If it still crashes, the crash file from `Documents\Warcraft III\Errors` will tell me where.
- Nothing in this release was tested in the game.

## 3.0.26 (2026-12-18)

### Fixed

- **Port to Reforged:** on some M16 maps, the game's unit panel stayed on screen after the port and showed "Level 1" with an empty XP bar, so it looked like the hero could not level up. These maps use their own level system and never use the hero's XP. The old game hid that panel through its memory, which Reforged does not have. The port now hides the panel the same way the map did. Thanks to coldCht for the report (#216).

### Known limits

- In the map from #216 the hero's own level was never the map's level, in the original game either: progress is the map's rank system (type `-정보` in game to see it).
- Nothing in this release was tested in the game.

## 3.0.25 (2026-12-18)

### Fixed

- **Site (doctor.devoltz.party):** on a big map, an action could stop with "JsException: RangeError: invalid or out-of-range index". The site's fast native code asked the browser for more memory and kept going when the browser said no. Now that piece of work falls back to the slower Python code and the action goes on. Thanks to blizzardsuck5 for the report (#214).

### Known limits

- The map from #214 was not attached, so I reproduced the error by refusing the memory on purpose, not with that map. On a very big map the site can still run out of memory as a whole; the desktop program has no such limit.
- Nothing in this release was tested in the game.

## 3.0.24 (2026-12-18)

### Fixed

- **Port to Reforged:** the mouse cursor disappeared in maps that store their own cursor model under a `.mdl` name (a binary model with the text model's extension). The classic game never read that file, but Reforged reads a `.mdl` as a text model, fails, and shows no cursor at all. The port now stores such a model under the `.mdx` name, and the port report lists it. Thanks to coldCht for the reports (#207, #209).
- **Port to Reforged:** on Korean M16 maps that check whether their own windows are open by reading the old game's memory, every menu button closed its window instead of opening it. The hunting-ground and boss-room lists never showed, and choosing another character removed the hero without bringing back the character slots. The port now answers that check with the real state of the window. Thanks to coldCht for the report (#211).
- **Port to Reforged:** on KK and M16 maps, a window the map had made see-through became fully opaque again when the map changed its draw order. The port now keeps its transparency.
- **Diagnose (Load markers):** on a map made by Port to Reforged, the markers stopped when the script's `main` ended, but a ported map runs its own start only after the loading screen. The markers now follow that start to its end, so a diagnostic copy shows where a ported map hangs during or right after the load. Thanks to coldCht for the report (#208).

### Known limits

- I could not find, from the files alone, why the port of `Mapleoriginal[Final]0.57` stays at about 95% of the load. A diagnostic copy with the Load markers, played once, will show where it stops.
- Nothing in this release was tested in the game.

## 3.0.23 (2026-12-17)

### Fixed

- **Extract and Fix map** now read the maps of a newer xmload runtime: a `war3map.jx` of the `JB3+` kind (its names table is encrypted), the new key file and the signed index of `game.pkg`. On the reported map "extract --source" found 0 Lua modules; now it writes all 888 of them and the JASS script, every file of the package opens, and Open in World Editor finishes. Thanks to hongbaibai for the report (#203).
- **Port to Reforged** now repairs models with more than 255 matrix groups in a geoset. Reforged hangs when the mouse passes over a unit that uses one of them. The port report lists the models it fixed. Fix map already did this. Thanks to coldCht for the report (#200).
- **Port to Reforged:** Korean maps that use the editor's own JN server bridge never got past its start-up check, so their difficulty selection never appeared, and a new player's empty save was taken as a failed load, so the map never saved. Thanks to coldCht for the report (#196).
- **Fix map** now opens a SProtect map whose MPQ header was rewritten with a signature over its first fields (the report said "only MPQ version 0 (v1) is supported; this one is 372"). On the reported map every file reads the same as before the fix. Thanks to coldCht for the report (#194).
- **Port to Reforged** stopped with "no Data\data in C:\Program Files (x86)\Warcraft III" on a PC with the classic game in that folder and Reforged installed somewhere else. The Port now also reads the folders the Battle.net app recorded and takes the first one that holds the Warcraft III game data. Thanks to wennuan1 for the report (#199).
- **Export models** said that models encrypted by the map's own Lua engine were "something else (a sound, an image, text)". It now says they are encrypted and were left out, and the list in the zip gives the reason for each one. Thanks to Closer-402 for the report (#191).
- **Port to Reforged:** on maps that call `JNStringBase64Decoding` it now decodes the text (it returned an empty text before), and the check that finds a map's "save succeeded" text now also follows a copy of the shared result variable.

### Known limits

- On maps of the newer xmload runtime, the models in the `MDB4` and `MDLB` formats and the textures in the `BLPB` format come out as they are: I cannot convert them yet.
- Models encrypted by a map's own Lua engine still cannot be opened when the key is not in the map.
- Nothing in this release was tested in the game.

## 3.0.22 (2026-12-15)

### Improved

- **Cheat pack injection** uses the updated script obfuscator. It writes only the helpers the script needs, so the injected script is smaller, and a function called by name (`ExecuteFunc`) from code that runs before the decoder is kept under its original name, so the call still finds it. A misspelled or out-of-range obfuscator option is now refused instead of being ignored.

### Fixed

- **Translation:** after a translation is applied in Fix map, the result now names the files it changed (the `.wts` and the object files) and how many texts it applied, instead of only the count of files identical to the original. A level list written in quotes (`"a, b","c"`) is now counted the way the checker counts it, so the number of levels asked for is right.
- **A map read right after it was written** could come back with the previous contents when both happened within one step of the Windows clock. The reader now waits for the file to settle.
- **Fix map** now recognizes a Lua script protected with the new block loader.
- **Port to Reforged:** names of `constant function` are now read as function names in the names-only check, and the pieces of a name written as concatenated literals in `ExecuteFunc` or `TriggerRegisterVariableEvent` are accepted. Maps that read the platform's server time now get the week of the year and the AM/PM marker, the emulated clock is turned on only for maps that read it, and maps that call `JNSetSaveCode` get the save-code support. A map with its own `Scripts\Blizzard.j` or `Scripts\common.j` no longer keeps those files in the ported map, which on Reforged caused a duplicate symbol error.
- **The Guides link** left the Doctor and its site because the guides site was archived.

### Known limits

- This release went out without the test battery or the binary tests.
- Nothing in this release was tested in the game.

## 3.0.21 (2026-12-14)

### Fixed

- **Fix map** failed completely ("CascError: no Data\data in ...") on a computer without Warcraft III Reforged, or with a classic game in the usual folder, when the map runs part of its game in Lua through a DLL. The step that makes that Lua run on Reforged reads the tables of the installed game on some maps. Now only that step is left out, the result says so and why, and the other steps run. Thanks to xuexi0012 for the report (#188).
- **Port to Reforged** stopped with the same raw error on those maps. It still needs the game there, and now it says that: install Warcraft III Reforged from Battle.net and try again.

### Known limits

- I do not have the map of the report. I reproduced the same message, and checked the fix, on another map with the same files missing.
- Nothing in this release was tested in the game.

## 3.0.20 (2026-12-14)

### Improved

- **Speed.** I spent this release only on making the Doctor faster. Apart from Shrink, the results are the same as before. These are times on my PC, before and after, added up over six maps from 4 MB to 130 MB:
  - **Runs on Reforged?:** 242 s to 89 s.
  - **Quality of life edits** (what the map has for each one): 63 s to 28 s.
  - **Open in World Editor:** 285 s to 160 s.
  - **Triggers:** 127 s to 78 s.
  - **Opening a map:** 19 s to 13 s.
  - **Translation** (the list of texts and the export): 64 s to 44 s each.
- **Shrink** has a new compressor of my own. It takes 2.3 to 4.3 times less processor time, and the three maps I measured came out about 0.1% to 0.6% smaller than with the old one. The largest (a 473 MB map) went from 146 s to 51 s.
- **Fix map:** 9% to 55% faster on six of the maps I measured, and about the same on others. Some KK platform maps gain little, because most of their time goes to steps I did not touch.
- **Port to Reforged:** a fifth to a third less processor time on the four KK and M16 maps I measured.
- **The window:** the tabs of a map load two at a time, starting with what is on the screen, and the program gets ready for the next job while it waits.

### Known limits

- The gain changes a lot from map to map, and a small map may feel the same.
- I checked the new loading order of the tabs in a simulation, not by timing the window itself.
- Nothing in this release was tested in the game. The full test battery over 82 maps found no regression.

## 3.0.19 (2026-12-13)

### Fixed

- **Open in World Editor for the old editors (1.24 to 1.29, or the version the map was saved for) refused some KK platform maps with a compiled script** (issue #184). The message was "the script came back, but the Reforged compiler (pjass) rejects it: ... Cannot convert integer to item in parameter whichItem in call to GetItemTag". These maps have their own function with the same name as a function that only exists in Reforged 3.0. I fixed this in 3.0.13 for the Reforged editor only; the old editors still got the refusal, although the script was fine for them. Now the copy is made, and the script keeps the map's own names. On the map of the issue, 120 triggers come back as GUI and 50 as custom text for World Editor 1.27b.

### Known limits

- I checked the saved script against the game files of 1.24 and 1.29, but I did not open the map in the old World Editor myself.

## 3.0.18 (2026-12-13)

### Fixed

- **"Runs on Reforged?" answered "unknown" for maps with a JASS script in 3.0.15, 3.0.16 and 3.0.17.** It stopped with "The script could not be checked (... 'operator' has no attribute 'read_data')" and skipped the rest of the checks. The cause was a mistake in how I build the release, so it did not show in my own copy. The same mistake also kept the Doctor from recovering file names that a script builds while it runs, and some details of the map card. If you checked a map with one of those versions, please check it again. My build now refuses this kind of mistake.
- **Fix map and Open in World Editor stopped on a map with a damaged shadow file.** Some old optimized maps store their archive in 512-byte sectors, and on one of them the terrain shadows (`war3map.shd`) are damaged in the map itself. That one file stopped the whole job. The copy now gets an empty shadow file of the right size, the report says so, and every other file stays the same. Any other damaged file still stops the job.
- **Port to Reforged: on YDWE Lua maps, abilities of level 3 and up could lose their cooldown and mana cost.** The ability table I rebuild for the map stopped at level 2 for those fields. It now has every field of every level.
- **Port to Reforged: KK platform maps that ask for the archive item or the user id through the `DzAPI.j` functions** got 0. They now get the same answer as the maps that call the natives directly.
- **Translation: a key built from a template could be offered for translation.** On a Lua map, a text like `name%d` that only builds the name of a saved value looked like screen text, and translating it made the map ask for a value that does not exist. It now stays out of the translation file.
- **Code after a comment that ends in a lone carriage return.** The game ends a `//` comment only at a line feed, so code after such a comment never runs, but the Doctor could read it as live code. It now reads it as the game does.

### Improved

- **Port to Reforged:** the 20 natives added by UjAPI 1.1.41 are known, and the nine that measure the distance between widgets, destructables and items work in the ported map. The other eleven do nothing there.

### Known limits

- I did not test these fixes in the game. The empty shadow file means that map has no terrain shadows.
- Distance checks between items, widgets and destructables measure from center to center. I do not know if the original function also counts the size of the object.

## 3.0.17 (2026-12-09)

### Fixed

- **Models of some YDWE Lua maps could not be extracted** (issue #168). These maps keep their models, textures and scripts in a ciphered format (`D7RSC001`) whose key is inside the map's own engine plugin. The Doctor now opens it in Extract, Extract models and Export models: on the first two maps of the issue, 2,116 and 1,990 models come out, where only 51 and 49 did before.
- **A translated map stopped with "[ModelEncrypt]Verify failed [0]"** (issue #171). That map's model plugin checks that the map name still contains its original title, and the translation had changed the name. The translation now keeps the map name when the map has that check, and an older translation file that changes the name reports that entry as not in the map.

### Known limits

- This release went out without the test battery.
- Issue #168: on the third map of the issue, 35 of 279 models still stay ciphered after Fix map. They use a newer build of that engine whose key I do not have yet.
- Issue #171: I found the cause by reading the map, and I did not test the translated map in the game.

## 3.0.16 (2026-12-07)

### Fixed

- **Models of some encrypted maps could not be extracted** (issue #164). These maps keep their files in a `game.pkg` package, and this one lists them in a layout the Doctor did not know, so it only showed the 125 models outside the package. It now reads both layouts: on the map of the issue, Fix map unpacks all 7,773 files and 3,624 models can be extracted.
- **Fix map stopped with "the name table says ... names"** (issue #162). The compiled script (`war3map.bin`) of that map is in a third layout. The Doctor now reads it, so Fix map saves the map and Open in World Editor turns the script back into JASS.
- **Cheat packs could close the game right after the loading screen** (issue #166). On a map with more than about 8,000 different texts in its script, the pack used a table larger than Warcraft III 1.28 and older can hold. The table is now split into pieces that fit.
- **Saving the World Editor copy could crash the Jass NewGen editor** with "Not enough storage" and "CustomObjectField". The copy made for a classic game listed object changes that were the same as the game's own values, and the editor ran out of memory while removing them. They are no longer written, and the copy of the map I had now saves.

### Known limits

- This release went out without the test battery.
- Issue #166: I did not have that version of the map, and I did not test the fix in the game. If you play on 1.29 or newer and the map still closes, please tell me.
- Issue #162: that map still needs Port to Reforged to run there, and I did not run the Port on it. The layout was worked out from that map alone, so another map may differ.

## 3.0.15 (2026-12-06)

### Improved

- **Speed.** I measured every job of the Doctor on real maps and fixed what was slow. The output of each job is the same as before, file by file. Some of the changes, measured on the maps I test with:
  - **Opening a map and the Files tab:** the reader that checks and opens the blocks of the map archive is now native code (a new library next to the program, `mpq_blocks`). Checking every block of a large map takes about a third of the time, and opening the same map a second time is close to instant.
  - **Fix map on KK platform maps in the CAME container:** about three times faster on the largest one I have (about 170 s to about 58 s), and its memory use fell from 10.6 GB to 1.1 GB.
  - **Port to Reforged:** two ports that took 9 and 15 minutes now take about 3 and 5.
  - **Triggers and Open in World Editor:** rebuilding the triggers of a large script takes less than half the processor time; opening the editor copy right after the Triggers tab reuses the work already done.
  - **Translation:** the image export of a map with thousands of textures fell from 18 minutes to 21 seconds; the text tabs of a large map answer in about a fifth of the time after the first one.
  - **Models and textures:** the model export is about a third faster.
  - **Saving the map:** the files of the new map are packed on several processor cores.
- **Open in World Editor 1.27 on a map made for a newer game** now says so at once. Before, it unprotected the whole map first and refused only at the end.
- **A map whose models sit in a `.cpg` package next to it** (issue #157): the Doctor opens the package in the Files tab, and Fix map saves a copy any MPQ tool reads.
- **Textures stored as WebP images under a `.blp` or `.tga` name** (issue #157): Fix map has a new step that converts them to real BLP or TGA, so the editor and other tools show them. On the map of the issue it converted 578 textures.
- **Port to Reforged of a KK platform map whose game is written in Lua, from the World Editor copy** (issue #158): the Port finds the Lua modules the copy carries, the game tables its configuration files list, and more of the platform's functions now answer. On the map of the issue the ported game starts and runs in my simulator without errors.

### Fixed

- **A map could crash Warcraft III with "The file data is corrupt" after the Doctor wrote files into it** (issue #160). Some maps carry a checksum table made for a different number of files. The game ignores such a table, so the original map plays. The Doctor rebuilt it at the right size and kept the old checksums of the files it had not touched, and the game then refused those files. Such a table is now left out of the saved map.
- **`files` and `extract` on a map still inside the CAME container** said nothing and wrote 0 files. They now tell you to run Fix map first (issue #157).
- **Fix map on a CAME map could come out with a slightly different file list from one run to the next.** When the map cites the same file with different letter case, the spelling written to the list was one or the other, by chance. It is now always the same one. The game reads both the same way.
- **Translation, the HTML export:** on a map whose object ids hold a line-break character, the export stopped with "did not read back the same". It now writes the file.
- **Translation:** a very long block of encoded data inside the script (20 million characters on one map) was offered as a text to translate. It is now left out and counted in the report.
- **Translation:** on a map whose own file list names only a few of its files, the text tabs now take the names the Files tab found.

### Known limits

- Nothing in this release was tested in the game.
- This release went out without the full test battery; each change was checked on its own, against the output of 3.0.14.
- Issue #158: the ported game was not seen in Warcraft III. The parts of that map that need its author's own server (the saved progress, the rankings) and the Windows calls its Lua makes have no effect in Reforged.
- Issue #157: the plugin's own effect files of that map (`CTEX`, `CVFX`) only get their extension; a WebP texture the Doctor could not name stays WebP.

## 3.0.14 (2026-12-05)

### Added

- **Start by what you want to do.** Before a map is open, the welcome screen lists the five things the Doctor does. With a map open, a "What do you want to do?" card offers the goals that make sense for that map, and marks the one the diagnosis points to: a port for a platform map, the fix for a protected map, the editor. Picking a goal opens its tab with the job ready; nothing starts by itself. A goal with nothing to do on that map is not offered.
- **Report a problem can send the map.** The "Report a problem" dialog of the program has a new box, off by default: "Also send this map to the Doctor's author". With it ticked, the open map goes to me together with the report, and the GitHub issue gets a short code of it instead of an attachment (GitHub takes no file above 25 MB, and most maps are bigger). The map goes only to me, is used only to fix that problem, and is deleted after 30 days. Maps up to 1 GB are accepted. The site and the command line never send a map.
- **`extract --source` on xmload maps now writes the natives of the map's DLL** (`dll/natives_map.txt`: each native with its C function and signature, issue #122). The programs now carry the CPU emulator this needs; up to 3.0.13 that file was left out and the README of the output said why. It needs the `game.dll` and `Storm.dll` of Warcraft III 1.27a: give their folder with the new `--game=<folder>` option (or the `XM_GAME_DIR` variable). Without it the rest of the output is written as before.

### Improved

- **KK platform maps in the CAME container, the Lua game in the EHTA package:** what the reader needs to open the package now comes from the engine file the map itself carries, not from a list kept per engine build, and a package that holds plain Lua source is read too. The map with the second engine build, which 3.0.12 left as a limit, now has all its modules written as .lua files by Fix map and by `extract --source`.
- **Port to Reforged, KK platform maps:** more of the platform's natives now do their work instead of answering empty:
  - the text ones (`DzStringContains`, `DzStringFind` and its variants, `DzStringReplace`, `DzStringTrim`, `DzStringInsert`, `DzStringReverse`) and the bit ones (`DzBitXor`, `DzBitNot`, `BitNot`, `DzBitShiftRight`, `DzBitGetByte`, `DzBitSetByte`). Before, `DzStringReplace` gave back an empty text and `DzStringContains` was always false;
  - the order queue (`DzQueueIssue...OrderById`, the group ones, `DzUnitOrdersCount`, `DzUnitOrdersClear`), the attack missile (`DzSetUnitMissileArc`, `Speed`, `Homing`), `DzSetEffectTeamColor`, `DzRemovePlayerTechResearched`, `DzExecuteFunc`, and frame queries (`DzFrameGetWidth`, `DzFrameGetChild`, `DzSimpleFrameShow`).

### Fixed

- **The same map could come out with a slightly different file from one run to the next.** When two models of a map cite the same texture with different letter case (`Red_Star2.blp` and `Red_star2.blp`), the name written to the map's file list was one spelling or the other, by chance. It is now always the same one. The game reads both the same way, so nothing changed in how such a map plays.

### Known limits

- Nothing in this release was tested in the game.
- The Windows program is now built without Control Flow Guard, a protection Windows offers to programs: the CPU emulator it carries stops under it. Python itself, which runs the Doctor from the source, never had it on.

### Licenses

- The Windows and Linux programs now include the Unicorn Engine, which is under the GNU General Public License, version 2. Its notice and the license text are in `THIRD_PARTY_NOTICES`, next to the downloads. The source code of this repository stays under the MIT License.

## 3.0.13 (2026-12-05)

### Fixed

- **Extract and the Files preview, StarWE/MemHack models** (issue #151): maps from that platform store their models in a format only its plugin reads, so "Extract models..." wrote them as unreadable files and counted 0 models. The key is in the plugin the map itself carries, and Extract now uses it: every such model comes out as a normal MDX with the textures it needs, and the Files tab previews it. An unnamed file in that format now counts as a model too. The command line says how many models it converted, and how many it left as they were when no key opens them.
- **Open in World Editor, KKWE compiled scripts with a function named like a new Reforged native** (issue #152): a map made for the old game can have its own function with the name of a native that only Reforged 3.0 has, like `GetItemTag`. The compiler then checked the map's calls against the game's native and refused the script ("Cannot convert integer to item"). The map's function now gets a new name everywhere it is used, so the calls still go to it, as they did in the old game.
- **Fix map on a copy of a KK platform map made by an older version** (issue #153): when the platform's sealed files (JRP1) are still in the copy but the container with their key is gone, Fix map no longer fails as a whole. It applies the other fixes and leaves the sealed files as they are. The diagnosis no longer says "click Fix map" there, and the messages now say to run Fix map on the original map from the platform, which opens those files.

### Known limits

- Models encrypted by a DLL that gets its key from an online server after the player logs in (the RCLD format of issue #151) cannot be opened from the map file alone.
- Nothing in this release was tested in the game.

## 3.0.12 (2026-12-04)

### Added

- **Translation log.** The Translation page now shows, while it runs, what is being translated, how fast (pieces per second, now and on average) and how long is left. Ctrl+L opens a log of every job of the session anywhere in the window, with the time each one took, and the last translation is also written next to the map as `<map>_translation_log.txt`. The command line prints the same summary at the end of a translation.
- **Port of maps made for the Korean TMO launcher.** The port answers the launcher the way it would (logged in, the server time). A map that saves only on the launcher's server keeps that save on this PC, in the map's save folder. A map that already runs on Reforged gets only this, and the rest of it stays byte for byte. The command line takes `--no-tmo` and `--tmo-save=local|server`.
- **Port of the old KK platform maps with the map hidden after the MPQ** (the "KK virtual MPQ", like an old 羁绊1). Before, Port refused them as encrypted. The diagnosis now says that the MPQ holds only the platform's loader and the map is stored after it (issue #133).
- **KK platform maps in the CAME container (issue #133, and the map of #126/#128):**
  - Fix map now opens the models and textures the platform wraps in JRP1 envelopes. The key is in the platform files the map carries, so the fixed map shows its art outside the platform. Before, they stayed sealed and the game showed green and missing textures.
  - The map's Lua game in the platform's EHTA package is opened too: Fix map writes its modules as readable .lua files under `ehta\` in the map, and `extract --source` writes them as a folder. One build of the platform engine is read; a map with another build says so, and the rest of it is still fixed.
  - A new Fix map option, **Keep the platform data** (off by default): the fixed copy also keeps the platform loader and its encrypted container, so it still starts on the KK platform. It is about twice as big. The command line takes `--keep-platform-data`.
- **`extract --source` for maps with packed Lua modules** (the xmload maps): the compiled Lua 5.3 modules come out as readable Lua text (issue #122).

### Improved

- **xmload maps (issue #122):**
  - The author's online services that a map calls are now answered on the player's PC, with the rules read from the map's own code. Rewards, the bag, pets, forging and check-in work again, and their data is kept in the map's local save.
  - `XMGetDamageAbility` now gives the attack ability on a normal attack. Before, it gave 0.
  - Port now keeps the map's own art that sits on game paths, and still removes the old client's copies.
- **Open in World Editor, GUI triggers:** more lines come back as GUI instead of Custom script. This covers 9-character rawcodes (a skin with its model) in Lua maps, and map functions with no parameter called from trigger actions, which come back as "Run Trigger".
- **Fix map and Open in World Editor:** a real file that has no name in the map now takes its name from the shared name list, when the list has exactly one match and it is not a decoy. The shared name list has 93 new names.
- **Models with more than 256 vertex groups:**
  - In the 2.0.4 output they are now split into parts the format can hold, and keep their HD materials. Before, they fell back to the classic format.
  - The 3.0 output is now checked by a strict reader too.
  - The classic output of ladder and bridge models no longer loses a chunk.
- **Open in World Editor:** screen texts that an optimizer left in string variables with short names now come back as plain text where the script uses them, so they read in the editor (issue #133, a Dota AI map). Nothing there was encrypted.
- **Port to an older version (1.24 to 1.28):**
  - A map made on Reforged now appears in the map list of the older game. Its file was copied as it was, without the map header the classic game needs to list a map (issues #149 and #150).
  - Port says when the file name is too long for the map list of the older game, and when the map ends the game at the start with too few human players (a check of the map itself, which Port keeps).
  - The map size notes now say that 8 MB and 128 MB are the limits of the unpatched game: the patches and loaders many players use raise them.
- **The progress bar estimate** now uses what the opened map contains, so it is closer to the real time. The Triggers tab is faster on big maps.
- **The site uses much less memory on big maps.** Port and Player guide of a 465 MB map now fit, and the page asks before a big job only when the map really needs it.
- The shared name list has the names of the 我在峡谷打僵尸 map from issue #133.
- The screen texts in all 16 languages were reviewed, and wrong or untranslated lines were fixed.

### Fixed

- A port layer function (`DzSetUnitAbilityButtonPos`) could create its data table on one machine only, which can desync a multiplayer game. It is now created at map load on every machine.

### Known limits

- Nothing in this release was tested in the game.
- `extract --source` does not write the table of the map's own natives in the released program: that table needs a CPU emulator that is not bundled. The README says why.

## 3.0.11 (2026-12-03)

### Fixed

- **Old KK platform maps with the map hidden after the MPQ** (the "KK virtual MPQ" with its whole map inside, like an old 羁绊1): "Fix map" now writes the whole map back as a normal map, and "Open in World Editor" opens it. Before, the program said the real map was not in the file (issue #133).
- **Open in World Editor, KKWE compiled scripts edited after they were compiled** (for example a trigger added by a map re-upload site): the script now goes back into JASS, and compiled again it still gives the same instructions as the map. The added trigger stays in the script as it is in the map (issue #133).
- **KK platform CAME maps without their usual marker** (like 我在峡谷打僵尸 1.0.62): "Fix map" now decrypts them. Files with the platform's JRP1 asset protection stay as they are (issue #133).
- **85 more KK platform natives** from a newer KKWE (item tooltips and ability fields, buff events and others) are declared (issue #133).
- **The program now forgets the result of an earlier diagnosis when it is updated**, so a map that an older version could not open is diagnosed again by the new one.

### Known limits

- Port does not take the old KK virtual MPQ maps yet: use "Fix map" first.
- Nothing in this release was tested in the game.

## 3.0.10 (2026-12-03)

### New

- **Faster map opening.** The quick tabs (Script, Cheat pack, QoL) now unlock first instead of waiting for the file list, the file names are worked out once per map instead of several times at once, and the results of each tab are kept for the map, so opening the same map again is almost instant. In my tests the Cheat pack tab unlocked in 17 to 38 seconds instead of 77 to 188, and a map opened again was ready in 16 to 44 seconds instead of 107 to 258. The "Runs on Reforged?" check is much faster on maps with many constants (46 s to 0.3 s on one map), and the game's own models are measured once instead of on every map.
- **A better time estimate on the progress bar.** The bar now knows how long each stage of a job usually takes (measured on real jobs), shows "about N min left" from the first run of a job, corrects itself from how fast the job is going, and no longer jumps backwards. The long stages of Open in World Editor and Fix map now report their own progress.
- **Open in World Editor, readable names (new option).** When a protector renamed everything to names like `OoOo00oo`, the copy gets names by role and type instead: triggers by their event (`Trig_UnitDeath_3`), variables by type (`unit_12`), functions by role. The original names cannot come back, but the script becomes readable. Normal maps are not touched (issue #133).
- **Script text split into single bytes** (a table indexed by `StringHash` sums, as in 武林浩劫) is joined back into whole sentences in Open in World Editor and in translation (issue #133).
- **The website opens maps up to 1 GB.** The page now reads the map from your file in pieces instead of copying it whole into memory, and the saved maps come out the same way. After opening a map it shows how much memory the big jobs will need, and before a job that may not fit it asks first ("Run anyway", or download the program) instead of refusing (issue #142).

### Fixed

- **Port with art packages:** file names the script builds (`"path" + I2S(n) + ".blp"`) and unit portraits are now brought from the packages; before, some UI animation textures were left out without a warning. The report also lists what of the packages was left out and why (issues #124, #133).
- **KK maps:** 39 more KK platform natives are declared, and three more platform server calls answer as if the server were there (the account id, the unit level, equipped server archive items). The report now says which natives come from the KK platform and which come from the japi/YDWE plugins (like `EXSetAbilityString`) instead of calling all of them KK (issues #133, #141).
- **Translation:** Chinese numbers written in words (一万, 十万, 百分之二十) become digits before translating, and very short texts are read in the map's own text encoding instead of a guess.
- **Masked art files** (the `Qimp` scheme): the names of most files that came back without a name are now recovered from the files themselves.
- **The shared file-name list** (`names.npz`) was cleaned: install folders, links, placeholders and other entries that are not map files were taken out. A name that any real map uses stays.

### Known limits

- The time estimate is still rough at the start of a long Open in World Editor (the number of triggers decides it and is only known half way).
- Nothing in this release was tested in the game.

## 3.0.9 (2026-12-03)

### Changed

- Small changes to the window, the command line help and the reports of the actions that save a map.
- Devo's Map Doctor is free. The only official download is https://github.com/devoltzz/devos-map-doctor/releases.

### Known limits

- Nothing in this release was tested in the game.

## 3.0.8 (2026-12-03)

### New

- **Translation, a third quality: "Large".** It uses Tencent's Hy-MT3 translation model (1.8B, Apache-2.0) through llama.cpp, and its translations are much closer to what a person would write than the other two qualities. The first time you choose it, the program downloads the model (1.35 GB) and llama.cpp (about 25 to 40 MB); after that nothing leaves your computer. It uses your graphics card when it has one (Vulkan), and the processor otherwise. It is slower: on a big Chinese RPG it took about 2.5 minutes with a graphics card, and it can take 30 minutes or more with the processor alone. "Best" stays the default.
- **Open in World Editor, KKWE compiled scripts (`kkmap.jc`) that call a platform native the program does not know:** the native's signature is now worked out from the compiled script itself, so the script still goes back into JASS. The two natives of the report are also added (`DzUnitUIClearLevelArrayInteger`, `DzSetUnitDataCacheReal`).

### Fixed

- **Cheat pack on a Lua map with many top-level local variables** (for example FiresOverEversong): the injected Lua pushed the map past Lua's limit of 200 local variables and the syntax check refused it. The injected code now runs in a function of its own and adds no local variable to the map's own. The same was done for the other code the program adds to a Lua map (the lobby image, the quality-of-life changes, the diagnosis copy). If the map alone is already over the limit, the message now says that the problem is in the map itself.

### Known limits

- The web page cannot open very big maps (about 2 GB of memory at most): use the program for Windows or Linux for those.
- Nothing in this release was tested in the game.

## 3.0.7 (2026-12-02)

### New

- **Maps whose art is encrypted for the platform plugin (万华镜 and the same family):** these maps keep their own models and textures under a 16-byte XOR that only the platform plugin reads, so in Reforged, or after "Fix map" turned the plugin off, they do not load. The diagnosis now counts them ("Runs on Reforged?" says so), "Fix map" decodes them in the fixed copy, and Port to Reforged decodes them by itself. On 万华镜 v0.188: 1,471 models and 3,441 textures decoded.
- **The texture names of those models:** the models name their textures like `MH-1060390113.blp`, but the plugin stores each texture under another name (a hash of `IMG-1060390113`). "Fix map" and Port now give each texture the name its models use, so the models show their textures without the plugin. This also applies to the `.asi` art packs: "Fix map" on a pack adds the names, and Port with `--package=` finds them (on `A_WanHuaJing_mod_0.2.asi`: 260 of 260 textures).
- **Port to Reforged, maps of the YDWE Lua engine that call its DLL through `japi` wrappers in the script:** the port now gives those wrappers a body in the layer where one exists, and says which ones answer 0.

### Known limits

- 万华镜 v0.188 ported with all its art is about 785 MiB, more than the 512 MiB Warcraft III opens.
- A map fixed this way is meant to be played without the plugin: the plugin's own texture names are replaced by the ones the models use.
- Nothing in this release was tested in the game.

## 3.0.6 (2026-12-02)

### New

- **"Runs on Reforged?" points at the likely cause of a desync:** a new item lists the script lines (JASS and Lua) that change the game inside a branch that runs for one player only (`GetLocalPlayer`), the usual cause of a multiplayer desync. It is a heuristic and only informs. The replay reader now points to it when a replay looks like a desync.
- **The crash reader reads the stack:** when the installed game is the same build as the one that crashed, the report of a `Crash.txt` now lists each stack frame with its function and, for C++ virtual methods, its class. Otherwise it says why it cannot (another build, no game found).
- **Translation:**
  - The Lua modules encrypted with TTP2 (the `maps_dz_rpg` family) are decrypted with the key of the map's own loader, so their texts can be exported and translated; a translated copy encrypts them again.
  - The text a GRT protector split into letters is joined back into whole texts for the export.
  - The standard Warcraft text of maps made with a Chinese client gets Blizzard's official English directly, instead of a machine translation.
  - New option, off by default: "Keep the original language too". The translation becomes the default text, and players whose game is in the map's own language still see the original (one map, the game picks). Not tested in the game yet.
- **QoL, new option off by default: "Hero keys Q W E R":** the four hero abilities of the bottom row on Q W E R, and the tooltips show the new key. Test the map in the game.
- **Script, new action: "Convert the script to Lua":** saves a copy of a JASS map with the same script in Lua, for the game 1.31 or later, and lists the cases only the game decides. Test the map in the game before sharing it.
- **Art packages (`.asi`) with models and textures under a 16-byte XOR** (万华镜): the diagnosis counts them, and "Fix map" on the package saves `<package>_fixed.asi` with them decoded. Port to Reforged with `--package=` reads them by itself.
- **Player guide:** units a trigger creates for an enemy are listed as monsters (waves), shop stock added through a variable or a table is listed, abilities a trigger gives to a hero are listed, and quests without text are kept with their objectives and the triggers that change them.
- **GUI triggers:** on Lua maps the rawcode in a number parameter (`FourCC("h000")`) is now a GUI value; maps whose script still holds raw vJASS (libraries, scopes, structs never compiled) now get the same trigger rewrites outside those blocks.

### Fixed

- **Open in World Editor for the classic game (`--editor-version=1.27`) on a KK/j2b compiled map:** the platform plugin's functions (`EXSetEffectSize`, `EXExecuteScript`, short names like `Bq0`...) were written as `native`, so the platform's 1.27 game showed an error window for each one. They stay functions now. On 羁绊1: 88 natives became the 61 the platform really has (issue 133).
- **Open in World Editor on a map with SLK object tables (英灵传说):** a new unit or item was written as a copy of the game object it looked most like, and that object's settings the map does not set came back. Hero cards got "Requires: Keep" and could not be bought, and a shop sold the Goblin Merchant's items. Those settings are now written empty, as the map has them (issue 133).
- **The simulated start of a Lua-route port:** an error in the simulated `main` was saved under one name and read under another, so it was never shown.
- **The GUI restoration of a raw vJASS map:** a vJASS block placed just before a trigger function could leave the header together with that function.
- **Public texts:** engine messages, report keys and option codes that were still in Portuguese are English now (option codes are `data:...`; the old `dados:...` is still accepted), and the model checker's rule ids in `MANIFEST.json` are English.

### Known limits

- Nothing in this release was tested in the game. The new options that change a map (keep the original language, hero keys, convert to Lua) are off until you turn them on.
- A map whose files are wrapped by the KK resource protection (JRP1) still cannot be opened.
- The art of the 万华镜 plugin's own renderer (glTF, WEBP, PNG with a header) cannot be used by Warcraft III.

## 3.0.5 (2026-12-01)

### New

- **Fix map on a StarWE/MemHack model pack (`.mix`):** the packs these maps ask you to put in the Warcraft III folder keep their models in the platform's encrypted format (`MHEC`), which only the platform plugin reads. Open the pack in the Doctor and click "Fix map": it saves `<pack>_fixed.mix` with every model as a normal MDX. Put that copy in place of the original pack (same file name). The key comes from the map that uses the pack: when you have opened that map in the Doctor once, the key is remembered on your computer and the pack can be fixed. On the command line: `fix <pack> --plugin=<map>`. On the reported 折光 packs: 671 of 671 and 1,300 of 1,300 models converted.
- **Port to Reforged 3.0 with `--package=`:** the MHEC models of the packs are now read as normal models and imported into the ported map, and the report counts them.

### Fixed

- **Port to Reforged 3.0, a map whose file table is almost full that receives many new files:** the step "Assembling the ported map" never finished (one CPU core at 100% and the memory growing for hours). The table now grows only as much as the new files need. On 折光 with both of its packs (11,185 files added) the port finishes in about 37 minutes.
- **Port to Reforged 3.0, a map with files wrapped by the KK resource protection (JRP1):** the port stopped with "could not be removed: None". It now stops with the real reason: the content is in envelopes whose key comes from the platform session, not from the map (issue 132).
- **The text about the JRP1 limit:** it now says that the envelopes hold the art (models and textures) and that the Lua game of those maps is in a separate encrypted block (`EHTA`).

### Known limits

- 折光 ported with all the art of its two packs is about 1,271 MiB, more than the 512 MiB Warcraft III opens.
- A map whose files are wrapped by JRP1 still cannot be opened by Fix map or Port: ask the author for a copy without the platform protection.
- Nothing in this release was tested in the game, and I did not run the tests or the battery for it.

## 3.0.4 (2026-11-30)

### Fixed

- **Fix map, the StarWE/MemHack maps (a verification popup that closes the game):** 3.0.1 turned off the platform plugin of these maps, which stopped the popup, but the same plugin was the only thing that could read the map's models: every model was kept in the plugin's own encrypted format (`MHEC`), so with the plugin off many models did not load. Fix map now also decodes those models into normal MDX models in the fixed copy (536 of 536 on the map that was reported). The model packs these maps ask you to put in the Warcraft III folder (`.mix`) use the same format, and this release does not decode a pack yet.
- **Open in World Editor, a KKWE map whose compiled script was patched after it was compiled:** a Lua loader inserted into `main` reused one register, so every register after it was one lower than a normal compile gives, and the proof refused the map ("the map has `MOVRLITERAL rce`, the restored text gives `MOVRLITERAL rcf`"). The proof now accepts exactly that case and nothing more: one stalled register counter, every later register shifted by one, and no value carried across that point. Any other difference is still refused. The map that was reported now opens in the World Editor. Thanks to zrlink for the analysis.
- **Port to Reforged 3.0, `Undefined type dzeffectgroup`:** a KK map can declare the platform's `DzEffectGroup*` natives without the `type dzeffectgroup` line (it came from the platform's own `common.j`). When nothing calls them they are now removed like the rest of that unused library, and when the map uses them the port declares the type, so the port no longer stops there.
- **Fix map, a KK map whose SDK key is unknown** ("CAME container ... the SDK is unknown"): the key was inside the SDK, between the 4-byte boundaries the search looked at. The Doctor now also tries the keys of the SDK builds it already knows and then searches the SDK at every byte offset, so issue 126's map (296 MB, SDK `231ccf80`) decrypts without a previous run.

### Known limits

- **A map whose files are wrapped by the KK platform's resource protection (JRP1):** each file (models and textures) is in its own AES-256-GCM envelope, and the master key comes from the platform session: it is not in the map, so neither "Fix map" nor Port can open them. The map Lua game is not readable either: it sits in a separate encrypted container of its Lua engine (the EHTA block), whose key is also not in the map. The report now names both instead of "the Lua modules are not in the archive" (issues 126 and 128). Ask the author for a copy without the platform protection.
- A StarWE/MemHack map already fixed by 3.0.1 to 3.0.3 (plugin off, models still encoded) is not recognized again: run Fix map on the original map.
- The decoded models turn off the platform layer of those maps (its video, screen effects and saved player data), as in 3.0.1.
- Nothing in this release was tested in the game, and I did not run the tests or the battery for it.

## 3.0.3 (2026-11-30)

### Fixed

- **Port to Reforged 3.0, a start-up that declares local variables:** the map's start (its `main` function) used to stay on the loading screen when it declared a local variable (the report said "it could not be moved past it (a local variable in main: local weathereffect we)"). Those variables now become globals, and the start runs after the loading screen like on every other map.
- **Port to Reforged 3.0, models with several dots in the name, in the object data:** the port already gave these models a copy under a name Reforged loads, and the script asked for the copy, but the unit, item and ability data (`war3map.w3u`, `w3t`, `w3a` and the rest) still named the dotted files, so those units and effects had no model in Reforged. The object data now names the copies too, and the "change those model paths in the object editor" warning is gone. On the map that was reported, 50 model paths were fixed (47 in the units, 3 in the abilities).

### Known limits

- Nothing in this release was tested in the game, and I did not run the tests or the battery for it.

## 3.0.2 (2026-11-29)

### New

- **Export models, `MDX2` models of War3JS protected releases:** maps whose models are kept in the encrypted `MDX2` format for the map's own renderer (a DLL the map loads at start) now export them. 3.0.1 only listed these models as "Unreadable". The Doctor reads the key chain from what the map itself ships (the release index and the key inside the map's renderer), decrypts each model (XChaCha20-Poly1305), decompresses it (zstd) and sends it through the normal export: the three targets, the preview and `MANIFEST.json`. The renderer is never run. I worked it out on the map that was reported, whose 1,120 models showed as "Unreadable".

### Fixed

- **Export models, file names with several dots:** each exported file now has one dot, before its extension. Models and textures whose original names contain dots (for example `Mr.War3_JW.mdx`, or a texture saved as `x.png.bak`) now come out as `Mr_War3_JW.mdx` and `x_png_bak.blp`, and the texture paths inside the models match. A name with a dot and no extension is no longer cut at the first dot.

### Known limits

- The `MDX2` decryption needs zstd. The Windows and Linux programs have it; on the site, where the page runs Python in the browser, an `MDX2` model whose zstd cannot be read is still listed as "Unreadable" with the reason.
- Nothing in this release was tested in the game, and I did not run the test battery for it.

## 3.0.1 (2026-11-29)

### New

- **Player guide, complete guides:** the guide now says much more about each map. On all 201 of my test maps the mean guide grade went from 1.76 to 4.08 out of 5.
  - It works on Chinese and Korean platform maps (KK, KKWE, YDWE, M16/JN). It reads their decompiled script, the units and regions the editor placed, the renamed placing functions, the numeric ids and the platform's encoded texts. A Saint Seiya map went from 0 pins to 267, and a Lusin map from 7 to 505. Maps that load their Lua through a loader now get items and recipes from that Lua.
  - Each item shows what it does (its tooltip, with the ability values filled in), plus its class, level and price. Each hero shows its base stats, armor, damage, and every ability with its tooltip. When a map gives the abilities ready-made, they are listed as "Has (not learned)".
  - I added "Monsters on the map", with each type's level, hit points, count and drops, and each camp gets its own pin. The atlas also has new Contact pins for units you talk to or trade with, NPC pins for neutral units a trigger places, and Boss pins. Hero types the map places for the enemy are listed as monsters.
  - Items and units that a trigger adds to a shop now show in that shop. I added a "Difficulty modes" table, and an "About the map" section with the map's own description and loading-screen text. If a map has no minimap, the atlas draws a sketch from its terrain.
  - I fixed broken characters at the end of long texts that old editors had cut. A text the map points to but does not have is now left out, so no raw `TRIGSTR_` shows.
  - On the site, the guide preview is now interactive: search, the sections and the links work, as they do in the exported HTML.
- **Export models, Reforged 2.0.4 keeps the HD materials:** the 2.0.4 target now writes models newer than version 1200 as version 1200, the version the 2.0.4 game's own models use, and keeps their HD materials. Before, it wrote them as version 800 and lost every HD layer. On my test maps the "HD materials lost" warning went from 2,626 models to 0. The strict model check now also reads version 1200 models. I have not tested the result in the 2.0.4 game yet.
- **Export models, MDL text models:** they are now converted to binary MDX, and the preview shows them. Before, they were kept as text that the game and the preview could not use. All 202 MDL models I took from 81 maps convert on the three targets, with no failure and no warning.
- **Export models, far fewer failures:** models with more than 255 vertex groups now export to the classic target (I split the geoset into parts version 800 can hold), and I leave out the extra LOD geosets of HD models, which the classic game drew all on top of each other. Models that ended with a few zero bytes after the last block are whole models: I cut the padding and they export. A light whose animation track has a tag no reader knows no longer makes the model fail. Together, the failures on my test corpus of 504 maps went from 45 to 1.
  - The strict reader's findings in the zip's `MANIFEST.json` and in the report are now plain English sentences. The fix steps also have a readable label in every page language. On the site, the export now downloads the zip by itself.
- **Port, also save a copy for the World Editor:** the Port tab has "Also save a copy for the World Editor" (`--editor-copy` on the command line): the Port also runs Open in World Editor on the ported map in the same job and saves both files.
- **Port, `kkmap.jc1` maps:** the Port now takes whole KKWE maps that carry the newer ciphered script container (`kkmap.jc1`): a real sample now ports with every function proved by recompiling.
- **Port, masked assets of YDWE Lua engine maps:** most of the masked textures and models that have no name anywhere in the map now come back: 266 of the 273 that stayed masked on the test map. Each one comes back only when a check proves the key (the JPEG tables and headers, the PNG checksums, a coherent paletted BLP header). "Runs on Reforged?" now says how many models and textures of a ported map are still masked.
- **Diagnose, a security warning:** maps that carry a program (a DLL, an EXE or an installer inside the map, even when its file name was changed to look like another kind of file) now get a warning that names each file. When the map also starts the old memory exploit that the 1.2x loaders used to run that code, the warning says so, and Port removes the exploit. A map that only declares extra natives does not get the warning.
- **Diagnose, the game's interface files:** an information item for maps that ship their own copy of one of the game's interface files (frame `.fdf`/`.toc` files and the `UI\` tables). Such a copy replaces the game's own file while the map runs. The item lists each file.
- **Fix map and Open in World Editor, more file names in protected maps:** a deeper scan crosses the map's folders with every known file name and the extension each unnamed file's content calls for. On my protected test maps it found 219 more names, so more of the map's files are kept.

### Fixed

- **Fix map, the StarWE/MemHack integrity check:** Fix map now turns off the StarWE/MemHack platform plugin that checked the map against its 6,080-byte signature and closed the game when it did not match; the plugin's video, effects and saved data stop with it. Reported in issue #124.
- **Open in World Editor, far fewer Custom script lines:** more of a map's code now comes back as real GUI triggers: 12,757 → 12,245 Custom script lines on my hardest test maps. Every rewrite is still proven by turning the triggers back into the script and comparing.
  - The locals of a trigger now convert one at a time. A local the GUI cannot hold (a multiboard item, a frame) stays a local, and the others still become generated variables.
  - A line that would pass the World Editor's 259-character limit now tries shorter variable names first.
  - A rawcode in a plain integer parameter, `UnitItemInSlot(u, 0)`, `set X = CreateTextTagUnitBJ(...)`, and `set X = null` / `X == null` of a type with no "null" choice in the editor now come back as GUI.
  - `ExecuteFunc("F")` now comes back as Run Trigger of a new trigger made of F, when that is the same program and the new trigger comes out as GUI.
  - I fixed a local array becoming a global variable: a local array starts empty on every run, and the global would have kept the values of the run before.
- **Open in World Editor, KKWE maps (issue #125):**
  - Maps that use a hidden native of the old 1.2x game (`ConvertUnits`, `IgnoredUnits`, `MergeUnits`) now open. The memory libraries declare these natives to call a function by its address.
  - A parameter or local with a broken name inside the compiled script now gets a new valid one. A text in the script with the same characters stays as it was.
  - The check of the restored script now handles typecast functions that declare a local with the same name as a global (the old compiler's trick), and negative real constants that the old compiler made from a too large number.
  - Maps with a memory library of the old game are no longer refused: the parts the Reforged compiler refused are the same ones the custom script already replaces.
- **Open in World Editor, faster on big maps:** it no longer reads the map again at every step, and it no longer diagnoses a map it already diagnosed. The output is byte for byte the same.
- **Port, xmload maps with the newer DLL:** the port stopped with "the game is in a DLL". That DLL takes the key of `game.pkg` from the map's own `game.pem`; the port now reads it from what the map ships and finishes, and the diagnosis also finds the package, so Fix map offers to unpack it. Reported in issue #122.
- **Port to an older game, Reforged maps that closed 1.27:** three fixes from one reported map, which now plays on 1.27a.
  - A Reforged map in SLK mode (its own unit, item and weapon tables) left every unit and item without a model. I now write those tables back in the columns the older game reads, with the values the map keeps in its text files.
  - The unit, ability and item tables now carry exactly the columns the older game has, and the abilities and buffs only Reforged implements are left out of them: a Reforged ability table no longer closes 1.27 right after the loading screen.
  - A compressed color mapped TGA image, or one whose size is not a power of two (a Reforged loading screen of 1920x1080), no longer closes 1.27 on the loading screen: I write it as a plain 32-bit TGA.
- **Export models, maps with `MDX2` models:** Export models found almost no models in maps that keep them in an encrypted format loaded by a platform DLL of the map. One reported map went from 1 model listed to 1,120. Those models are now listed as "Unreadable" with the reason, and the export still writes its zip. Taking those models out is not supported yet.
- **Export models:** no more false "HD materials lost" warning on models that have no materials at all.
- **Unlock, Shrink:** Shrink left the old checksum file behind as unused bytes after it rewrote textures. The map now comes out a little smaller (up to about 100 KB on big maps), and a second Shrink finds nothing left to remove. Every file still reads back the same and every rewritten texture keeps the same pixels.
- **Translate, Chinese maps (#85):** local translation now reads Chinese numbers written in words (一万, 十万) and refuses answers where the model returned web junk or left Chinese in the text. On the issue's map the texts left untranslated went from 71 to 12. A number with a thousands separator written right after a color code (`|cffffcc9910,000`) is now read as one number.
- **Runs on Reforged?:** when the desync or lock check cannot run on a Lua script, it now says so as an item instead of passing silently.
- **The site, memory:** before a job starts, the site now checks how much memory it will need. A browser gives a page about 2 GB; when a job would go past that (for example the Player guide or a Port of a very large map), I stop it before it starts and say how many MB it needs, instead of stopping half way with an unreadable result (#80, #81, #97). The program for Windows or Linux has no such limit.
- **The site, decompressor:** it no longer reserves memory for the size a file claims: a forged size in a few bytes could make it take a gigabyte.
- **The app:**
  - Two jobs on the same map at the same time no longer pick the same output file name. A failed or cancelled job no longer leaves an empty file next to the map.
  - Cancel now also removes the half-written file of a translation export.
  - On Linux, without `DOCTOR_CACHE`, the cache goes to your own cache folder, not to the shared `/tmp`. The file cache tells two versions of a file apart even when they were saved in the same second.
  - Linux: updating from a 1.x version is less likely to fail to reopen. The new version now restarts itself clean before it loads anything from the old version's temporary folder.
  - The command line help (`CLI.md`) now names the `export-models` and `guide` commands.

### Known limits

- On some KK maps with the CAME container, one decrypted file starts with `EHTA`. It is encrypted a second time with a key that is not in the map (the platform keeps it inside its protected SDK), so that file stays encrypted and the Lua modules inside it do not come back.
- Nothing in this release was tested in the game: the Reforged 2.0.4 models, the masked assets that came back, and the World Editor copy of the Port.

## 3.0.0 (2026-11-29)

### New

- **Export models (new page 08):** every model of a map comes out ready to use in your own map. The page lists the models of the open map, and you can add more maps to the same list. You browse them with a 3D preview that already shows the textures, the animations and the team colour, and you can switch between the exported model and the original. Pick the target game and export the ones you selected to a zip: Reforged 3.0, Reforged 2.0.4, or classic 1.24 to 1.31.
  - Every model gets its own folder with the textures the map brings for it, and its texture paths are rewritten to `war3mapImported\<folder>\`. Import the folder with those paths and the model finds its textures. Textures the game already has are not copied: the model keeps pointing at the game's file.
  - The protections KK maps put on models and textures are undone: the CAME container, the EMAM/EBAM ciphers, BLX1 textures, xor-masked files, MDB3 models and the renamed Model_Encrypt names.
  - The crash fixes of Fix map are applied. For the classic target, models are written as version 800 and DDS textures as BLP.
  - A model that appears in several maps is exported once. The zip has a `MANIFEST.json` with what was done to each model and a `README.txt`.
  - On the command line: `export-models <map> [<map>...] [--target=reforged|reforged204|classic] [--to=<file.zip>]` (Reforged 3.0 and `<map>_models.zip` by default).
  - Diagnose is now page 09.
  - "Compatible" means the strict model readers accept the result. HD materials lose their extra layers in the classic version, and in Reforged 2.0.4 for models newer than version 1200; the zip says which models lost them. The models still belong to their authors, so ask before you publish their work.
- **Player guide (new page 10):** I added a tool that makes one web page for players from what the map itself says: the quests and their objectives, the recipes, where each item comes from (placed, dropped by a unit, sold in a shop, given by a trigger), the shops, the heroes and their abilities, the chat commands, the dialog choices, the difficulty, and the minimap with pins. The map is only read, never changed. In the window: pick the sections, preview the page, read the Review, then Export HTML. On the command line: `guide <map> [--sections=] [--out=] [--review=]`. On the site the preview is a still picture, and the exported file works as usual.
  - The idea and the first version of the page came from @ludwigthron in #121. Thank you! I rebuilt it on the Doctor's own map readers so it works on any map.
- **Fix map and Open in World Editor, far fewer Custom script lines in GUI triggers:** more of the author's code now comes back as real GUI actions instead of `Custom script:` lines. `RemoveLocation`, `DestroyGroup` and natives that have a one-line Blizzard wrapper come back as their GUI actions, and `set bj_wantDestroyGroup = true` comes back as Set Destroy Next. The locals of a trigger function become generated variables (`udg_<local>_L<n>`) where that runs the same, including triggers that wait or fire their own event again: there each run keeps its own copy. Each rewrite is checked by turning the triggers back into the script and comparing. On my 12 hardest test maps, the Custom script lines inside GUI triggers went from 19,137 to 12,757, and 4,681 GUI triggers have no Custom script at all. No GUI trigger became a text trigger.
  - Some code has no GUI form, so it still comes back as Custom script or a text trigger: `GetLocalPlayer`, natives with no GUI action, functions with parameters or return values, the map's own header, and a few waits that are computed or different on each run. Lua maps get the first part only.
- **Open map, W3XE maps (the Reforged campaign container):** the campaign maps the game ships come in an encrypted container (W3XE, the whole archive under AES-256-CCM) and no tool of mine could read them. The Doctor now recognises it: the diagnosis says the map is W3XE, "Runs on Reforged?" has a new item for it, and Fix map decrypts the archive and writes a normal map. If the check at the end of the container does not close, the map is reported as an encrypted map that does not decrypt, with the reason, and nothing is written. I tried it on two campaign maps taken from the game's own files.
- **Runs on Reforged?, abilities that share an order:** a new information item. When one unit type carries two or more Channel, Spell Book or Neutral Spell abilities with the same order string, the game casts by the order, so the key of one can cast the other, or one of them never casts. The item lists the first unit types and their abilities. It is information only, because the map still runs. About one map in five of the ones I tested has it, and the cases I looked at were real. It does not see abilities a trigger adds, abilities of items, or the fixed orders of the game's own abilities.
- **Runs on Reforged?, a cut-short string table:** a new information item. When `war3map.wts` ends in the middle of a string (the last entry has no closing line), a reader that needs it drops that text, and where the map uses it a `TRIGSTR_` can show as raw text. The item names the string. I did not measure this in a game, and none of the 130 string tables I checked had it.

### Fixed


- **Port to Reforged, `DzBindEffect`:** four defects of the emulated bind of one effect to another. When the map destroys the bound effect, the copy that stayed on the unit is now destroyed with it (before, it was left behind, like a ghost wing). Unbinding gives the original its last requested transparency back, and `DzSetEffectVertexAlpha` on a bound effect goes to the copy. The copy is born with the original's scale and transparency, and through the effect-model filter when the map uses it. And an effect that reuses a recycled handle no longer inherits the model the previous one asked for. All of it runs in synced code. I have not tested it in a game.
- **Port to Reforged, ability icons per unit (maps that run in Lua):** `DzSetUnitAbilityArt` and `DzSetUnitAbilityUpdate` were empty stubs there, so a map that gives every hero the same slot ability and paints a different icon on each hero's copy kept the slot's empty button. The icon now goes on that unit's own ability at every level, and the update makes the command card redraw the button.
- **Port to Reforged, `DzSetUnitID` with the target in a variable:** the port turns a unit-type swap into a Chaos ability, and it only knew the target when it was written in the call. It now also follows a variable, a local one through its `set` lines in the function and a global one through its starting value and every `set` in the script, as long as every value it can hold is a rawcode. One value that is not a rawcode and the site is still reported as a failure, as before.
- **Port to Reforged, gold or lumber above 1,000,000:** UjAPI 1.1.39.385 and later let a map hold up to 100,000,000 of gold or lumber, and Reforged stops at 1,000,000. The port report now warns when the script gives a literal amount above that, with the amounts it found.
- **Port to Reforged, YDWE maps with a field name written in pieces:** step 2 (the `jass.slk` ability reads) stopped, saying the call did not have the three parts it expects, on a map that writes the end of the field name as several literals, `... + "]." + ( "Cool1" )`. The literal parts at the end are now joined into one, and a call with any non-literal part is left as it came.
- **Port, M16 maps with the `JNServer` library:** a map that keeps `JNUse()` in a variable (`set JNServer_Initialized = JNUse() and ...`) and only calls the character save when that variable is true got a closed gate, so the emulated save never ran and the map showed "Server Connection Failed" with no save screen. The gate now opens when a variable like that decides the character save.
- **Port, M16 maps, `JNStringCount` with an empty pattern:** it answered 0. The platform matches an empty pattern at every position, so it now answers the length plus one. A map that measured the box of a skill tooltip this way drew the box too short, the English text covered the icons below it, and the tooltip flickered when the mouse left the icon.
- **Port to a classic version, models of Reforged 3.0:** the conversion of a model of version 900 or above to version 800 refused models whose skin block is two bytes per element, which is how version 3.0 writes it (four 16-bit bone indices, then four 16-bit weights). It now reads both widths, and it checks the 256-group limit before it uses the index, so the error is the right one. It also helps the 3D preview of those models.
- **Translate images, TGA files with run-length packets that cross the end of a line:** the image reader stopped with "buffer overrun" on such a TGA and the scan skipped the image without a word, so its text was never found (the tabs of a decoration menu, in the map I met it on). The Doctor now reads these files the way the game does, and what is missing at the end becomes transparent.
- **Translation, Vietnamese numbers with a spelled multiplier:** the number check on an imported translation did not know that `20 Vạn Bạc` means 200,000 of silver, that `1 triệu` is 1,000,000 and that `tỷ` is a billion, so it flagged correct translations. It now reads them, in two ways when the word could also be the start of a name, and a list of levels is checked level by level.

## 2.5.10 (2026-11-28)

### Fixed

- **Open in World Editor, compiled scripts (j2b) with `null != null`:** on a map whose real script is `war3map.bin` bytecode, Open in World Editor stopped because the check that the restored JASS compiles back to the same bytecode found one instruction different out of about 6.5 million. The map compares two `null` literals (`if null != null then`, from a YDWE trigger), and the check's compiler typed the right-hand `null` as a handle. A `null` compared to a `null` now stays a `null` literal: the check closes on the reporter's map and the map is written for the editor. When this check fails on another map, the message now says which instruction differs, what the map has and what the restored text gives. Reported in issues #108 and #110.
- **Open in World Editor, CAME maps with a KKWE script:** on a KK map in a CAME container whose decrypted script is KKWE (`kkmap.jc`), Open in World Editor stopped with "the map script is cut off". The container hides the script, so the route was chosen from the encrypted map and the KKWE script was never turned back into JASS. The route now follows the decrypted map. Reported in issue #116.
- **The site, Fix map on CAME maps:** on doctor.devoltz.party, Fix map on any CAME map stopped with "CameError: missing Crypto": the page did not load the AES library the program uses. The site now loads it, as the Windows and Linux programs always did. Reported in issue #120.

## 2.5.9 (2026-11-27)

### Added

- **Maps of the wenhao_plugin Lua engine:** some maps of the Chinese platforms run their whole game in Lua through a plugin the map ships (`wenhao_plugin.tga`), and keep their Lua modules encrypted and their models and textures masked (one byte in four changed, with a `Qimp` mark at the end of each file). Only the platform client could read them, so on Reforged the map did nothing and every model and texture failed to load. The Doctor now opens both: the Lua modules are decrypted with the key chain the map itself carries, and each model and texture is unmasked, with the exact key when its file name is known and from the file's own structure when it is not; every file is checked by reading it back. "Fix map" turns on "Make the Lua run on Reforged" for these maps, and Port does the same. The diagnosis names the protection and "Runs on Reforged?" has a new item for it. On the map I tested, 9,500 of about 9,800 models and textures came back; small textures whose name the map never mentions can stay masked, and the Port report says how many.
- **Cheat packs, NZCP:** the NZCP cheat pack is the author's new version, and there is now an NZCP for Lua maps too. The Lua pack wraps the map's start, so it goes at the end of the script (before a final `return`, as protected Lua scripts have).

### Fixed

- **Fix map, xmload maps with some steps unticked:** on an xmload map whose encrypted files sit loose in the archive, Fix map stopped with "RuntimeError: nothing_selected" when the data fixes were unticked, and saved nothing. Opening the encrypted files is now the result, and the unticked steps are simply left out. The same was true after the JAPIW appendix and the restored NTFS or W3XE copy. Reported in issue #105.
- **Port to a classic version, maps that declare their own types:** a KK map that declares `type dzeffectgroup extends agent` (the DzAPI effect groups) stopped at the compile check of a 1.27a port with "Cannot convert handle to dzeffectgroup": the natives the old game lacks were replaced with versions that return `handle`. They now keep the map's own type, and the reporter's map ports to 1.27a. Reported in issue #107.

## 2.5.8 (2026-11-25)

### Added

- **Port to Reforged, the quick cast of M16 maps:** many M16 maps (FOCS, FGO RPG, Project Defence, ARS RPG and others) carry the `SmartCastSystem` library, which casts a skill at the unit or point under the mouse when you press its key. It runs only on the M16 client, so until now the port turned it off and those keys did nothing on Reforged. The port now rebuilds it with Reforged's own natives: the key press and the aim are sent to every player, the order goes out in synced code, and the skill orders come from the game's data instead of a table written by hand. It turns on only when the map has the library. It has not been tested in a game with two players yet. Reported in issue #104.

### Fixed

- **Runs on Reforged?, a map with a Reforged script per language:** some maps keep the M16 script at the root and a second script, written for Reforged, inside the language folders (`_Locales\<language>.w3mod\war3map.j`). Reforged runs that one, so the map plays fine, but the Doctor read only the root script and said the map could not run. It now reads the script of the English language folder, warns about the languages that have no script of their own, and the Files tab, the Script tab, the text diagnosis and the Port report name those scripts. Reported in issue #104.
- **Port to Reforged, the DzAPI frame functions:** a few of them now behave like the M16 client does. The callback that runs on every frame is a single one: a new one replaces the old one, and an empty one turns it off (before, they piled up). Inside that callback `DzGetTriggerUIEventPlayer` gives the local player. `DzFrameSetPoint` with no relative frame does nothing, as on the client. And when the map never reads the mouse position on the ground, the port no longer listens for every mouse move of every player. Found while looking into issue #104.

## 2.5.7 (2026-11-24)

### Fixed

- **Open in World Editor, a compiled script (`war3map.bin`) rewritten by another tool:** on a map whose compiled script had been changed by hand after it was compiled (in the report, by a "startfix" tool: new functions added after the game's own functions, and a few functions with jumps the compiler never writes, such as an early exit or many jumps to the same place), it stopped with "JUMPIFTRUE to ... outside a loop/and/or". The Doctor now finds where the game's functions really end, gives the added functions back to the map, and rewrites those few functions into the shape the compiler writes before it turns them back into JASS. It still proves the result: the JASS compiled again gives the same instructions as the map, function by function. Reported in issue #101.
- **Open in World Editor, KK maps with `kkmap.jc`:** while a map has `kkmap.jc` (or `kkmap.jc1`), the KK client runs that file and never reads `war3map.j`, so an edited `war3map.j` put back into the original map did nothing. The copy that Open in World Editor saves has no `kkmap.jc`; the result now says so, and that you have to delete that file from any other copy of the map that gets the edited `war3map.j`. Reported in issue #102.

## 2.5.6 (2026-11-23)

### Fixed

- **Open in World Editor, KK maps with a compiled script (`kkmap.jc`):** a map that calls some of the platform's natives (in the report, `DzAPI_Map_GetMapLevelRank` and `DzAPI_Map_Stat_SetStat`) stopped with "the signature of the native ... is not known". The script decompiler now knows those two and the other platform natives that were still missing from its table (`GetMatchType`, `IsRedVIP`, `IsBlueVIP`, `SavePublicArchive`, `GetPublicArchive`), so the script of that map comes back as JASS. Reported in issue #96.

## 2.5.5 (2026-11-23)

### Fixed

- **The site, a map too big for the browser:** on a very big map (in the report, 441 MB with a 56 MB compiled script), "Open in World Editor" on the site stopped half way with only "The engine stopped.". The engine that runs inside the browser most likely ran out of the memory the browser gives a page. The site now says that, and that the program for Windows or Linux has no such limit; the program opens that map. Reported in issue #97.
- **Port to Reforged, KK maps that run Lua:** a whole screen painted white: the interface panels the map writes at run time had a transparent background that Reforged drew white, and they are now drawn with their transparency. A world painted white: a terrain fog that ends before it starts turned the fog off on the old client and paints everything white in Reforged, and it now starts beyond the camera's reach. A green rectangle: a texture path written in the map's Lua that exists neither in the map nor in the game is now drawn transparent too, like the ones the port already found on the frames. The selected unit the platform returns, the measure of a wrapped text (tooltip boxes smaller than their text), the command card buttons the map reads, and the hero bar at the edge of the 4:3 area now behave as on the old client. The port also finds the Lua modules a map loads from a folder that only its data tables name (one folder per hero, one file per skill, for example), so they are no longer left out.
- **Port to Reforged, KK maps, a black unit portrait:** the platform's background frame that maps put behind the portrait and the buttons was created over the whole interface and covered them. It is now created under the game's console.
- **Translate, KK maps that run Lua:** a text that is a piece of a Lua module's path (a folder or file name the map joins at run time to load a module, or the start of a module name like `game.skill.hero.`) is no longer translated, so those modules still load.

## 2.5.4 (2026-11-22)

### Fixed

- **Port to Reforged, a map that keeps its table reads in a variable:** some JN maps read their object data through `(require'jass.slk')` in a text they run as Lua, and Reforged has no `jass.slk`. The port rewrites every such read into the value it stands for, but it stopped at step 2 when the map built the start of that text once, kept it in a local variable and added the rest at each read. The port now writes the start back into each read before it rewrites them, so these maps go past step 2. Reported in issue #93 (Bukesiyi K18.03).
- **Port to Reforged, the cursor flickering over the interface:** in Reforged, an interface frame that listens for the mouse entering or leaving it makes the cursor flicker while it moves over the frame. The port layer listened for that, and for the mouse wheel, on every button and backdrop the map created. It now does it only when the map's own script asks for the mouse focus or the wheel. When the map itself reacts to the mouse over its own buttons, the port now finds that through the button's tooltip instead of a frame event, and runs the map's reaction on every player's game the same way. The port only does this when nothing in the map destroys interface frames or sets their tooltips through the platform's functions; otherwise it leaves this part off and the report says so. A map that runs Lua or loads frames with xmload keeps the old mouse focus and wheel.
- **Port to Reforged, wide screen maps:** on a map laid out for a wide screen, the port set the size of the game's leaderboard frame again twice a second for the whole game, and the button under a still mouse could flicker. It now sets it again only when something changed it.

## 2.5.3 (2026-11-21)

### Added

- **Fix map, KK maps with a JAPIW appendix:** some maps of the Chinese KK platform keep part of their files after the MPQ archive, in a block that starts with `JAPIW`. Only the platform's plugin reads them there, so the World Editor and Reforged do not see those files. Fix map now finds this block and puts its files into the map. A file in the block replaces the map's file of the same name, as the plugin does.

### Fixed

- **Fix map, the KK CAME container:** a sector of the platform's SDK stored as raw deflate is now read too. When the SDK build is not one I know, the biggest program among the container's blocks is used to find the key, not the first one. Bytes after the last file no longer count as a file.
- **Port to Reforged, panel keys with Shift, Ctrl or Alt held:** in the ported KK maps, the key that opens the panel or the inventory window and Esc did nothing while Shift, Ctrl or Alt was held, because the game fires a key only with the exact modifiers it was registered with. They are now registered with every modifier.

## 2.5.2 (2026-11-21)

### Fixed

- **Translate, a translated map could crash:** Chinese tooltips often mark a hint with angle quotes, like 《提示》. The machine translation wrote them as `<Tip>`, but the game reads `<...>` in a tooltip as a reference to object data (like `<AHbz,DataA1>`), and the reported map crashed once translated. These quotes now become square brackets (`[Tip]`), and any other new `<...>` the translation writes that is not a data reference becomes `[...]` too. The translation check also refuses a new `<...>` in the map's object data, text tables (the `.txt` files) and strings (`war3map.wts`), whatever wrote the translation: the machine translation, an AI or your own file. Reported in issue #89.
- **Translate, Korean numbers before 만큼:** in Korean, 만큼 means "as much as", but the translation check read its 만 as the number 10,000. So `2천만큼` (as much as 2,000) had to be 20,000,000, and the right translation was refused and stayed in Korean. 만큼 is no longer read as a number. In texts where each letter has its own color, a line break no longer joins the numbers of two lines into one.
- **Port to Reforged, the quest log could close the game:** a quest with an empty title or description makes Reforged close when a player opens the quest log (F9). The port now writes a space in an empty quest title or description written in the script, so it looks the same on screen.
- **Runs on Reforged?, a new warning for interface files:** an `.fdf` file that uses `Font` inside a `TEXT` frame makes Reforged close when the map loads that file. The game's own files write `FrameFont` there. The report now warns about it, with the line.

## 2.5.1 (2026-11-19)

### Fixed

- **Remove map files that replace the game's own, the map's own art stays:** a map can save its own icons and textures under the names of game files, like hero skill icons named after game icons or a terrain tile that the map changes. The option took them out with the old copies of game files, so the map lost its icons and tiles. It now compares each picture with the game's own and keeps the ones that differ. Only the real copies go. This works the same in Fix map and in Port to Reforged.
- **Open in World Editor, effects and sounds of new abilities:** in a map that keeps its abilities in SLK tables, a new ability with no effect art has no effect in the game. Turned into World Editor objects, each new ability started as a copy of the ability it is based on, so it took that ability's effects and sounds. Towers got auras they never had, and default missiles and spell effects showed next to the map's own. These effects are now written as empty, as the tables had them.
- **Open in World Editor, abilities with more levels than their base:** when the base ability has fewer levels, the World Editor filled the extra levels with the base's values. An ability with no mana cost then asked for mana at level 5. The levels past the base's own data are now written too.
- **Open in World Editor, maps of a platform client:** a map that still declares the natives of its platform client (JN, KK, JAPI, YDWE) cannot be saved in the World Editor 3.0, because JassHelper refuses each of them. The report now says so, and that the map needs Port to Reforged first, then Open in World Editor on the ported map.
- **Port to Reforged, opening the ported map in the World Editor:** the ported map keeps what the game reads, not the World Editor's files, so the editor refuses to open it. The port report now says to run Open in World Editor on the ported map and open that copy instead.

## 2.5.0 (2026-11-19)

### New

- **Port to Reforged, xmload maps without game.pkg:** some maps of the xmload framework keep their Lua modules, models and textures encrypted inside the map itself, with no `game.pkg`, and the Port stopped with "native code in a DLL". These maps now port and play. Their encrypted files are opened in the ported map, the framework runs on Reforged, and the platform DLL's own functions (frames, unit and item attributes, damage and missile events, big numbers) now have a Lua version. The server save works locally, and the framework's interface replaces the game's, laid out for a wide screen.
- **Fix map, xmload maps without game.pkg:** the new "Open the encrypted xmload files" step turns their Lua modules, models and textures into normal files in place, and puts the real script back as `war3map.j`.
- **KKWE maps with `kkmap.jc1`:** the newer KKWE compiled script file, `kkmap.jc1`, is now read like `kkmap.jc`. Fix map, Open in World Editor, Port to Reforged and the script, card and translation tabs all handle it.

### Fixed

- **Fix map and Open in World Editor, more triggers come back as GUI:** a trigger with its own events or conditions now stays a GUI trigger even when all its actions are custom script lines, as the author made it. Before, it went to text. A custom script line is compacted before the World Editor's 259-character limit is checked, so fewer triggers go to text for it. JassHelper's renamed locals (`l__`) are read back to the author's names. On the hardest test map, 386 of the author's 390 GUI triggers now come back the same, against 368 before.
- **Port to Reforged, the Forsaken interface could crash online:** Reforged does not load the Forsaken interface files for a map in the classic format. On a ported map hosted online, a player with the Forsaken interface closed the game while the map loaded. The ported map's `war3mapSkin.txt` now points the Forsaken interface at the Human files.
- **Port to Reforged, KK maps:** the `DzBitSet` native of the platform now works (newer saves use it). A button looked up by name no longer desyncs the first time the mouse passes over it.
- **Port to Reforged, maps with ability and item tables but no unit table:** the unit data now comes from the map's object data, so the units are no longer missing from the port's table.
- **Port to Reforged, maps on the YDWE Lua route, Chinese names:** the compiler stores many `StringHash("text")` calls as numbers worked out with the 1.28 algorithm, and Reforged returns a different number for non-English text. Lookups by Chinese text then failed without any error (a button that did nothing). The port now uses the 1.28 algorithm.
- **Port to Reforged, Lua maps with large numbers:** Reforged's Lua integers are 32-bit, so 64-bit limits in a map's code wrapped around. The save check of a map failed because of it. Those numbers are now kept as real numbers where the code allows it.
- **Port to Reforged, KK maps that hide the game's resource bar:** showing, hiding, moving or destroying a text or texture of the game's own bar, found by its name, closed the game. The port now hides it through its color and leaves the rest alone.

## 2.4.0 (2026-11-17)

### New

- **Translate, text in images redrawn like the original:** the translated text now looks like the text it replaces. Only the letters are erased (the band, frame or ornament behind them stays), and the new text copies the original's fill gradient, outline color and width, uses the map's own font when it has Latin letters, and is sized to the original letter height, narrowed before it shrinks. The text reader also sees light letters on transparent images and small labels and icons, and an animated title kept as numbered frames gets the same reading on every frame, so it no longer flickers between the translation and the original. Translated images are saved at a better quality, so thin Latin letters no longer break into blocks. Contributed by caiohsr14 in pull request #88.

### Fixed

- **Fix map and Open in World Editor, files that replace the game's own were lost on save:** some maps replace game files that the game reads by their path and that no file of the map cites, like empty ability tables (a map in SLK mode blanks the game's own so its tables are the only ones) or a terrain texture. Those files had no name in the file list, so they were left out of the editor's import list, and the World Editor dropped them when it saved: on the reported map the abilities got the game's icons and effects back on top of their own, and the custom terrain turned into Ashenvale leaves. They are now named and listed, and the World Editor keeps them. Reported in issue #86.
- **Open in World Editor (Reforged), a ported map now saves in the World Editor 3.0 and keeps working:** the custom script the World Editor gets from a ported map stopped it from saving or broke the map after the save, and each case is now handled. A comment at the end of a line no longer fails the check that the code stays the same. A name of the map that clashes with the editor's own skeleton gets a different prefix. A local variable with the name of a function or a global is renamed, since JassHelper refuses it. A trigger with a custom script line longer than the 259 characters the World Editor keeps is sent to text instead of being cut. The World Editor reads the custom script like a format string and drops every `%`, which broke the save and load codes of the ported map, so the `%` inside texts is now written twice and comes back as one. Reported in issue #86.

## 2.3.3 (2026-11-16)

### Fixed

- **Open in World Editor (Reforged), the World Editor 3.0 could not save maps with memory hacks:** some old maps read the memory of the 1.2x game (the `SmartCastSystem` library of many JassNative Editor maps reads an array as its address). The World Editor 3.0 refuses that when it saves ("Index missing for array variable"), and Reforged has no such memory anyway. The custom script now gets the same change Port to Reforged already makes to it: the array read becomes 0, the typecast functions use the Reforged equivalent or a neutral value, and the report says what changed so you can check those features in game. Reported in issue #86.
- **Open in World Editor (Reforged), abilities from SLK tables lost their empty values:** in a map that keeps its objects in SLK tables, an empty cell means 0 to the game. When the editor files were made from the tables for Reforged, an empty cell was left out, so a new ability got its parent's value instead. After a save in the World Editor the game used it: on the reported map the hero pick wisp could not pick because its ability now cost the 75 mana of Storm Bolt. Empty cells are now written as the game reads them, as the classic editors already got. Reported in issue #86.
- **Translate, object data of newer Reforged maps:** the object files in format 3 (Reforged 2.0 and newer) are now read and written back, so their names and tooltips can be translated.
- **Translate, small things that broke a map:** object TXT files with mixed line endings come back as they were; file paths with Chinese, Korean or Japanese names and raw codes split by a line break are no longer taken as text (a translated path made the sound or model vanish); the keys of `StringHashBJ` and of the YDWE `...ByString` tables are no longer translated.
- **Translate, images:** translated BLP images keep their colors closer to the original, the new text is aligned to the left like the old one, and the old text is erased in its box.
- **File list, unnamed button images:** a button image without a name can now be named from its twins (the same icon with the game's other prefixes: passive, disabled). The idea comes from wc3ctl's name recovery (Apache-2.0); the code is new.
- **Port to Reforged:** a fake MPQ format version in the map header no longer stops the port; maps whose editor rewrote the game's functions to avoid leaks are recognized again; the platform's mouse frame native reads the player of the event.

## 2.3.2 (2026-11-14)

### Fixed

- **Translate, Chinese numbers written with "w" stayed untranslated:** Chinese maps often write `5w` or `10W` for 5万 or 10万 (50,000 and 100,000). The translation check already read `5w` as 50,000, but the machine translation passed `5w` on as it was, so the check saw a number that did not match and left the whole text in Chinese. On the reported map that was about 375 item, ability and quest texts, every time it ran. The machine translation now writes these numbers out (`+15w` becomes `+150000`), like it already did for `5万`. Reported in issue #85.

## 2.3.1 (2026-11-13)

### Fixed

- **Linux, the window did not open on Arch Linux (and other systems newer than the build's):** the program carried its own copies of some libraries that only the system's GTK and WebKitGTK use (brotli, fribidi, libthai, graphite2, libbsd...). A newer system's libsoup then got the old brotli and WebKitGTK failed to load ("undefined symbol: BrotliDecoderAttachDictionary"). Those libraries now stay the system's; what Python itself needs is still inside, so the command line runs on a bare system as before. Reported in issue #84.
- **Windows, the command line is now a file of the release:** `doctor.exe`, the console launcher, now comes with every release next to `DevosMapDoctor.exe` (and in `SHA256SUMS.txt`), so the command line works without opening the window first. Keep both in the same folder. The program still puts its own copy next to itself when the window opens.

## 2.3.0 (2026-11-12)

### Added

- **Fix map, "Remove the recognized comment blocks":** some authors paste the same long comment block into every script of the map. When the Doctor finds blocks it recognizes, this option comes up ticked. Only those comment lines go; the rest of each script stays byte for byte, and every file is read back and compared before the map is saved.
- **Port to Reforged, maps with the B0 loader:** these maps load their Lua code through a DLL that asks the author's server for a key, so a port could never start them. The new option "Remove the B0 loader and inventory the Lua modules" (ticked when the map has one) turns the loader off so the map's own start takes its plain path, and the report lists every encrypted Lua module: which ones the readable code requires, which plain text was found and where, and which ones stay out. The port never decrypts, re-signs or patches anything. A module is only used when a plain file with the same SHA-256 and size as the map's list is found next to the map. On the command line, `--keep-b0` leaves the loader in place.
- **Runs on Reforged?, icons that exist nowhere:** a new info line counts the icon paths in the object data that name a file neither the map nor the game has, so the game draws those buttons with the missing texture. The idea comes from W3Proj Studio's check of the files used by object data (MIT).

### Fixed

- **Port of a compiled script (j2b) built without Blizzard.j:** some compilers leave the game's Blizzard.j out of the compiled program and write the map's functions in source order. Turning the script back into JASS stopped at the first call to a Blizzard.j function ("CALLJASS SetAmbientDaySound with 1 argument"). It now comes back and is proved instruction by instruction, as before.
- **Port of compiled scripts with hidden calls (j2b "2SAJ3raw"):** the compiler hides every function call behind a 32-bit token. Until now the Doctor guessed most tokens from how they were used and stopped when some stayed open, as on two big KK maps where 400 of about 1,330 tokens could not be guessed. I found how the platform's script engine computes a token from the function name, so every call now comes back from the map's own name table, with no guessing, and the script is proved instruction by instruction as before.
- **Fix map, the count of the comment blocks:** the long Lua comment form (`--[==[ ... ]==]`) was removed but not counted.
- **Port of KKWE maps built against newer KK runtimes:** turning the script back into JASS stopped with "the signature of the native is not known" when the map called the platform's server, ladder, lobby, VIP or guild functions as natives. Those signatures are now known. The placeholders a map keeps for the platform's EX natives (`EXSetEventDamage`, `EXGetEffectX`...) now come back as natives in both compiled forms, so the port's own version of them runs instead of an empty function. Suggested by caiohsr14.
- **Port, the YDWE file check:** a map that checks the hash of its own files at start (`EXLoadFileHashKey`) never matched after a port and stopped its start forever. On the JASS route that check is now commented out, line for line. Suggested by caiohsr14.
- **The lobby name of a KK map:** a longer name could not be written because the platform fills the rest of the map header with random bytes. It can now, as long as no part of the archive lives in that header. Suggested by caiohsr14.

### Note

- On the map that brought the B0 loader, the Lua modules, 1,811 resources and a native DLL are all encrypted with a key from the author's server, so the ported map starts without the map's game. The report says so.

## 2.2.1 (2026-11-09)

### Fixed

- **Open in World Editor with a classic editor as target (1.24 to 1.29, JassNative Editor, KKWE):** a trigger with a text of more than 299 bytes crashed the editor while it loaded the map, usually with "Not enough storage is available to process this command. Object: .PAVCWETriggerFunction@@". The 1.21 editor that the JassNative Editor and KKWE are built on reads a trigger parameter into a buffer of that size and loses its place in the file after a longer one, so the crash came with translated maps, where the texts grow. The fix applies to every classic target. Such a trigger now comes back as a custom text trigger, with its code whole, and the report says how many. The same goes for a variable with a very long initial value, and a map that already has a trigger file with such a text gets its triggers rebuilt. I found this by reading the editor's code and I could not run it here, so please tell me if a map still does not open.
- **A file that is not a map:** a file with no map inside, a download that was cut short or an archive that does not open used to load like any map, with a green "No MPQ protection" badge and the Fix map button ready. Now the header says the map cannot be read, and every tab and both actions say why.
- **A tab that never got its data** opened blank after its time limit. It now opens on what happened, with "Try again".
- **Answers of the previous map:** the review of a translation's images could show the images of the map opened before, when the next map loaded a translation file with the same name. "Read the raw codes" and "Find recipes" could do the same when another map was opened at that moment.

### Changed

- **Cancel:** after the click the job card says "Cancelling..." and the button turns off until the job ends, so a cancel that takes a moment no longer looks like a dead button. The card also shows the moment you start a job, not when the program answers.
- **Updates:** while a new version downloads no job can start, because the program restarts when the download ends and a job in progress was lost. A second click on the update no longer downloads it twice.
- **Browser version:** on the first visit, a job asked while the engine is still loading says what is loading (Python, its libraries, the engine) instead of a "Checking the map..." that did not move.

### Known issue

- The same report also showed KKWE stopping at "Terrain decorations loading 1 / 7203", before it reads the triggers. The doodads of that map check out against KKWE's own tables and I did not find the cause, so this one may still happen.

## 2.2.0 (2026-11-08)

### Added

- **Maps that keep their game in `game.pkg` and `war3map.jx`:** these maps ship their art and Lua inside an encrypted pack and load it with a DLL that Reforged cannot run. Both forms of the pack can now be opened with only what the map itself carries.
  - **Fix map** unpacks it into normal files: textures, Lua, and models converted back to MDX. It also puts the real JASS of `war3map.jx` back as the map script. You can choose to keep `game.pkg` instead, so the map still works with its own loader.
  - **Port to Reforged** replaces the DLL with a runtime that links the map's JASS and Lua. I tested two maps of this kind on Reforged: one loads and starts with its terrain and units, the other reaches gameplay.
  - What does not come along: any interface the map draws through its DLL (cocos2d-x), and the answers of the author's server, so saved progress, rankings and rewards do not work. The port report says so.
- **Fix map, "Make the Lua run on Reforged":** for maps whose game is Lua run by a DLL (the YDWE Lua engine and the maps above). It does the same work as Port for these maps, so the script becomes Lua and it takes minutes. It is off by default and appears only where the map can have Lua.

### Fixed

- **Open in World Editor with a classic game as target:** real numbers of 10 or more digits no longer come out of KK compiled scripts, because the classic compiler wraps them into a much larger value. A real with no exact short form now uses the nearest decimal instead of refusing the map, and the report counts them. Suggested by caiohsr14.
- **Translation:** the two keys of the `YDWE...ByString` table functions are no longer translated, so the map still finds what it saved. The value stays translatable. Suggested by caiohsr14.
- **Translation of protected maps:** object ids whose bytes contain a line break or a quote are no longer split when the script is read. On one protected map, 202 ids silently turned into other ids.
- **Map card:** a map rebuilt with a larger file table could be refused with "The entry of block ... changed in the new map".

## 2.1.3 (2026-11-08)

### Added

- **Port to Reforged, run the map's start on the loading screen:** since October the port starts a map's heavy part
  (units, models, triggers) right after the game begins, so the loading screen is fast and nobody is dropped from
  multiplayer while it loads. On some big maps that start freezes the game for a while: Windows says "not responding",
  then time runs too fast and the character selection can be skipped. A new option under "More options" of the port
  (`--start-on-loading-screen` on the command line) runs the start on the loading screen again. The reporter of issue 59
  tested two maps on Reforged 3.0.1.24371 with it, and both work. The loading screen takes longer, and on a very heavy
  map a player can drop in multiplayer while it loads, so this stays off by default. The port report names the option.

## 2.1.2 (2026-11-07)

### Added

- **Keep the texts left out only by their wording:** when a translation file is checked, some texts are left out. A new
  box in the Translation tab (`--translation-keep` on the command line) applies the ones refused only for how they are
  written: numbers that changed (like a Korean `2000만` written as `20M`), a text much longer than the original, or
  Chinese, Japanese or Korean left in it. The other texts left out would break the map, so they stay out with the box
  ticked.

### Fixed

- **Big maps on the site:** "Fix map" on a 448 MB map broke on the fourth run in the same tab, with `offset is out of
  bounds` in the extras and a page error about text that is not valid JSON. Each run loaded the whole map into the
  engine's memory, and that memory never shrinks. Maps of 200 MB and more are now read piece by piece, outside that
  memory: six runs in a row in the same tab worked, and the fixed map is byte for byte the same as before. The Windows
  and Linux programs are not affected.
- **The site no longer waits for ever when the engine breaks:** an answer from the engine that cannot be read now ends
  the job with an error, and the next job starts on a fresh engine.
- **Port, KK maps that clear the minimap buttons:** a button the map cleared stayed in Reforged over the map's side menu.
  The port now hides it. I found this while porting Apocalypse ORPG.

## 2.1.1 (2026-11-04)

### Changed

- **KK maps in the CAME container, Fix map keeps every file:** in 2.1.0 a file the Doctor could not name was left
  out of the decrypted map (5,475 of 9,711 on the map I measured). The fixed map now keeps all of them: the unnamed
  files go into the archive by the two hashes of their names, with a table the game searches to the end, so the game
  finds each file by the name it already knows. On that map the result has all 9,711 files, and StormLib (the library
  the game's tools read maps with) opens it and finds the script, the map info and an image the Doctor could not name.
  The copy for the World Editor and the Port to Reforged still use only the named files, because they need the names.
  Not tested in the game yet.
- **CAME, two more map layouts read:** the key block is also searched before the header when it is not where the
  measured maps keep it, and a closing `MHAU` block at the end of the file is skipped. No map I have uses either; they
  come from a script the KK community shared.
- **CAME, one package less:** the zstd decompression now comes from Python itself (3.14), so `zstandard` is no longer
  shipped; `pycryptodome` still is (for AES-GCM).

### Fixed

- **The shared list of file names now has the names you sent:** the "New file names" issues the Doctor opens were
  answered and closed, but a mistake in the repository's workflow meant none of the names was ever saved. I fixed the
  workflow and recovered 7,386 names from the 23 issues sent so far; they are in this version's `names.npz`, so the
  Doctor names more files in the maps they came from. Thank you to everyone who sent them.

## 2.1.0 (2026-11-04)

### Added

- **KK maps in the "CAME" container (Fix map, Port to Reforged):** the newer KK platform maps keep the whole map
  encrypted outside the MPQ archive (AES-256-GCM, each file compressed with zstd); the MPQ inside holds only a few
  bait files and the platform's SDK. The Doctor now recognizes them: the diagnosis shows the new code `kk_came` with the
  number of files, their size and the SDK. "Fix map" decrypts every file into a normal map with a `(listfile)`, and the
  port decrypts the map before it reads it. The key comes from the platform's SDK, which is shipped inside the map: it
  is recognized by its SHA-256 or searched for in the SDK's readable sections, so the key that changes from map to map
  needs nothing from you.
  - A file in the container keeps only two of the three hashes of its name, so a file the Doctor cannot name cannot be
    put back into the new map. On the map I measured, 4,236 of 9,711 files were named; the other 5,475 (art the
    script and the models never cite by name) are counted in the report and left out. Every file decrypts; the
    limit is only the names.
  - Not tested in the game yet.
- Two new packages ship inside the binaries for this: `zstandard` and `pycryptodome`.

### Fixed

- **Port to Reforged, KK maps whose whole game is Lua (the YDWE Lua engine) written in TypeScript (issue 69):** the
  ported map started empty: no selection, nothing on the screen. Three things stopped its Lua before it did anything:
  - The platform's network time (`EXNetGetTime`), which the map reads at start, was missing. It now answers like the
    platform server: the same date and time on every player's machine (a fixed date plus the game time), so it cannot
    desync.
  - The game's Lua on Reforged has 32-bit integers, and a large number in the map's compiled Lua (the `4294967295`
    limit of the TypeScript string split) turned into -1 there, so every text split came out empty. A number like that
    is now written as a decimal number when the map only compares it or does arithmetic with it; bit operations keep
    the old form.
  - The map looks up every global name in the engine's libraries. The port's engine answered "a function that does
    nothing" for any name, so the map's own lists (`TargetAttach`, `DamageType`, `unpack`...) became functions and the
    map stopped. Only names shaped like the engine's functions get that answer now; the rest are empty, as in the
    original engine.

  With the three, the map of the issue loads its 573 Lua modules and runs two minutes of game in the Doctor's
  simulator with no error (before: 115 modules, then the stop). Not tested in the game yet.
- **Port to Reforged and Runs on Reforged?, "InitGlobals / RunInitializationTriggers is defined and nothing calls it"
  (issue 59):** a false alarm on maps compiled before (optimized maps, and the Doctor's own editor copies), whose
  `main` does that work itself. The line now shows only when the work of that function is really not done anywhere.
- **Port to Reforged, KK maps that turn on the platform's wide screen (`DzEnableWideScreen(true)`):** on the platform
  the map's interface filled the whole 16:9 screen; in Reforged it was squeezed into the 4:3 area in the middle (an
  inventory cut on the right, command buttons out of place). The port now sees that call and lays the interface out on
  the wide screen.
- **Port to Reforged, Lua-engine maps that turn a handle id back into a unit or item through a fog state** (the
  `ConvertFogState` trick of the old libraries): in Reforged's Lua the table kept the fog state, and reading the item
  under the mouse stopped with "item expected, got fogstate". The handle now comes back as the unit or item it was.
- **Translate images, text over a transparent background** (name plates floating over units): the English was drawn
  on a dark box. The box now stays transparent and the English is written alone, light with a dark outline, like the
  original.

## 2.0.2 (2026-11-01)

### Fixed

- **Open in World Editor for the older editors (1.24 to 1.29 and the JassNative Editor), the memory-library typecast
  (issue 59):** a save of the 2.0.1 copy in the JassNative Editor still stopped with "Index missing for array variable
  l__SmartCastSystem__MemoryBlock_block". The logs of that save showed why: the file JassHelper compiled was the map's
  own `war3map.j`, not a script the World Editor wrote from the custom script, and 2.0.1 had put the pjass mark
  (`//# +nosemanticerror`) only in the custom script. `war3map.j` now has the mark too, around the function that reads
  the array without an index. The mark is a comment, so the game runs the same code. The pjass of the JassNative
  Editor accepts JassHelper's output of that save with the mark added; the save itself is not tested in that editor.
- **Port to Reforged, "RebuildError: hash table full for ... (larger fator_hash needed)":** when the port has to
  rewrite the whole map file, the table that finds each file by its name was always twice the size of the map's own,
  and a map that gets many new files (a Naruto Legend 3.0a) did not fit. The table now grows until a quarter of it is
  free. Maps that fitted come out the same as before.
- **Port to Reforged, JassNative maps with the exact wait `TriggerSleepActionByTimer`:** that wait reads the game's
  memory to find the trigger it wakes, which Reforged does not have, so it slept forever (revive abilities and portals
  that never acted, on the ARS RPG). It now becomes the game's own wait for the same time.
- **Port to Reforged, M16 saves:** a research or item text with `<` or `>` lost everything after that sign when the
  save was loaded; those signs are now escaped in the save. Saves made before stay as they are.
- **Port to Reforged, KK and M16 maps that read Shift, Ctrl or Alt:** the keys are now seen as held down also when
  only the left or the right key of the pair is pressed.

## 2.0.1 (2026-10-31)

### Fixed

- **Port to Reforged, a map saved by the World Editor while JassHelper did not compile it ("the script chain stopped
  at 12 (injection)"):** when JassHelper fails, is off, or does not compile the map you saved, the map keeps the
  script the World Editor writes before JassHelper: the custom script as it was written, with the `//! inject main`
  block as a comment and its code outside any function (or with its own globals block after the editor's functions),
  so the game cannot load the map either. The port now compiles that script the way JassHelper compiles the Doctor's
  editor copies (the `//! inject` blocks become main and config, the globals blocks join) and goes on. A custom script
  with other vJass still needs JassHelper.
- **Port to Reforged, KK and M16 maps that put the command buttons in a layout of their own:** the buttons now stay
  where the map put them. Reforged puts the command buttons back in their own places at every selection, so they came
  back mixed.
- **Port to Reforged, KK and M16 maps that read the object tables while the game runs (`EXExecuteScript` with
  `jass.slk`) through a helper function that also takes the table as a parameter:** those reads came back empty,
  because the port did not find the fields they ask for; it now does.

### Changed

- **Open in World Editor for the older editors (1.24 to 1.29 and the JassNative Editor), the memory-library typecast
  (the fix of 1.10.3):** the custom script now declares only the local variable the map was written with (the one
  1.10.3 added), which JassHelper renames onto the array as it did when the map was first compiled, and keeps the two
  pjass marks; `war3map.j` keeps the compiled code the game runs. 1.10.3 had declared both that local and the map's
  compiled one. A save of such a copy stopped with "JASSHelper Error: Out of memory"; the added local and the two pjass
  marks of 1.10.3 were the only lines that differed from a copy that JassHelper had processed the day before, so
  declaring both locals is the likely cause; this is not tested in that editor. Save such a copy with Save: saved with
  Save Map As, it can stop again with "Index missing for array variable" (the error 1.10.3 fixed), most likely because
  JassHelper then compiles the file you opened, whose `war3map.j` keeps the compiled code. When a typecast has no form
  that JassHelper can rebuild, or the map keeps its own trigger files, nothing in it is changed and the report warns
  (2.0.0 called the second case done).
- **Diagnosis:** says when the map script was saved without JassHelper compiling its custom script, and what to do.
- **Port to Reforged, the warning "the map has no Units\AbilityData.slk":** it now shows only when the map changes
  unit types through the KK platform (`DzSetUnitID`): the port adds the Chaos abilities those changes need to that
  table, so without it they are missing. Without that table there is nothing to fix for ability levels 5 and 6 (a map
  saved by the World Editor keeps its abilities in war3map.w3a), so the warning only made a working map look broken.
- **Open in World Editor for the JassNative Editor:** the report now says to save with Save (Ctrl+S), not Save Map
  As. A copy saved with Save Map As can be left uncompiled by the JassHelper of that editor, sometimes with no error
  shown, and the game cannot load it (the likely cause in issue 59, not confirmed in that editor). After saving,
  Diagnosis says whether the script was compiled.

### Note

- **Updating from 1.11.0 or older:** the new program restarts itself once after the update. If it does not open,
  start it again.

## 2.0.0 (2026-10-31)

Version 2.0 is a full review of the program. Twelve AI review agents read every module of it, from the MPQ reader to
the updater; every problem they reported was then checked by other agents that tried to prove it wrong, and only what
held was fixed. Around 140 problems were fixed this way, most of them in rare maps or in what the program reported,
and a few in common flows. Maps that already came out right come out byte for byte the same, except the ports of KK
maps written in Lua: their converted code changes (see "Port to Reforged, KK maps written in Lua" below).

### Added

- **Fix map and Port to Reforged, the console pieces beside the map's own console (a suggestion from the Discord):**
  since 1.29 the game console has two more pieces, beside the command card and at the top. A map made for an older
  game that replaces the console with its own art does not cover them, so Reforged draws the default stone over the
  map's interface. The port now makes those two pieces transparent, and Fix map does it as a new extra, ticked when
  the check finds them. Maps saved by the World Editor of 1.29 or later are left alone: their authors saw those pieces.
- **Runs on Reforged?:** reports those console pieces.

### Fixed

- **Extract all, KK maps with hidden files:** a hidden file whose name has `..` could be written outside the folder
  you picked, replacing a file that was there. Every name is now cleaned and kept inside the folder.
- **Cancel and closing the window, the downloaded program:** the job kept running after Cancel (and after the window
  closed), so it could still write the output it was asked to drop. Cancel now stops the whole job, with the tools it
  started. The `doctor.exe` command line also stops the whole job on Ctrl+C.
- **The update check:** the downloaded program is now checked against the SHA-256 that GitHub publishes for it before
  it replaces the old one, and the download only follows GitHub addresses. A download cut in the middle no longer
  damages the file name index, and if the program cannot be replaced the old one is put back.
- **After an update from 1.11.0 or older:** the old updater started the new program inside the old version's unpacked
  files, which the old version deletes when it closes: the first session could show the old window, lose files while it
  ran, or not open at all. The new program now restarts itself once when that happens. If it still does not open, start
  it again.
- **Without Warcraft III installed (the Linux program, or a PC without the game):** every Port to Reforged stopped with
  "common.ai could not be read", and Runs on Reforged? said "yes" for maps that call natives of a platform client. The
  program now carries the files of the game it needs (the 3.0 `common.ai` and `TriggerData.txt`): without the game,
  Port to Reforged and Runs on Reforged? work, Open in World Editor brings the triggers back as GUI (it put them all in
  the custom script, "Because: internal error"), and Port to an older game no longer fails on the triggers.
- **Port to Reforged, M16 maps:** the daily reward, the daily gachas and the tower never paid in maps that check the
  daily answer against a Korean text (the IS9 pattern).
- **Port to Reforged, KK maps written in Lua:** on Windows with a user name that has accents or Chinese letters, the
  port silently lost the interface files the map writes while it plays. And the map's JASS code, as the port converts
  it to Lua, now behaves as in JASS when an integer goes into a real, when two reals are compared with `==` (the game's
  0.001 tolerance) and with the smallest integer.
- **Port to Reforged, "Classic look of the game effects":** it undid the other changes to the object data (the
  balanced numbers, the fixes for the classic data, the translation of the abilities and items).
- **Port to Reforged:** maps whose own `Blizzard.j` is not in UTF-8, frame and font names that are not English, and
  platform natives declared as `constant native` no longer stop the port or come out wrong. The report now says when
  the map's start-up still has to run during the loading screen.
- **Port to an older game:** the output gets its name only after it is checked, and an archive the writer cannot handle
  ends with a report instead of an internal error.
- **Open in World Editor with an extra ticked (map card, translation, single player):** a map that already opened in the
  editor lost the extra, and a protected one also lost its unprotection. The copy is now written.
- **Open in World Editor:** maps whose object data ends in a few zero bytes came out without the skin files that keep the
  3.0 editor from closing on them.
- **Open in World Editor for the older editors (1.24 to 1.29):** a script whose start runs the initializers of a vJass
  library (or an `ExecuteFunc` of the author) was taken as the editor's own, and the map saved in the editor no longer
  called them. Those maps now keep their start.
- **Open in World Editor, Lua maps with an obfuscation loader:** code the author put before the loader was dropped.
- **Maps marked "not allowed to edit" inside a campaign** were edited; they are now refused like the map alone.
- **Open in World Editor for the older editors:** a texture resized to a power of two keeps much more of the picture.
- **Cheat packs:** injecting a cheat pack failed on maps that carry a copy of the script in the `scripts` folder.
- **Fix map:** the check after Fix now notices a file lost on the way; an unreadable object file no longer stops the
  model path fix; Shrink models leaves the day and night models alone.
- **Fix map and the window:** an extra with nothing to do no longer shows the sentence of a done change, a failure shows
  its real reason, and a step that was skipped is shown instead of hidden.
- **Translation:** the reasons a translation is refused came out partly in Portuguese or twice in the downloaded program;
  an export of the texts (JSON or for Google Translate / DeepL) or a local machine translation saved over the map itself
  is now refused (it replaced the map); a name the script reads as data is left out of the translation also when the
  map keeps it in `war3map.wts`.
- **The command line:** a command that fails exits 1 (and `extract` 3 when it wrote only part), and options given before
  the command work.
- **Export of the script:** it saves the script as the map has it, byte for byte (it changed the line breaks and some
  characters).
- **Reading damaged or hostile files:** maps, replays, crash reports and images built to use huge amounts of memory or
  time are now refused early, and a few rare archives the game reads are now read the same way.

## 1.11.0 (2026-10-30)

### Added

- **Fix map, the graphics lock of the lobby ("the map author has restricted play to Reforged Mode only"):** the map
  info can let only some graphics modes (Classic, Reforged, Definitive Edition) create or join the map's lobby, and a
  player in another mode is turned away. Every mode loads the same data, so Fix map, Open in World Editor and the port
  now let every graphics mode in. Only that setting of the map info changes.
- **Fix map, model paths that name no file:** when a unit, item, ability or doodad of the object data names a model
  that is neither in the map nor in the game, but the map has exactly one model with that name (or the path only
  repeats the `war3mapImported` folder), Fix map points it at that model. Those units and effects were invisible, and
  the game tried to load the missing file every time one was created. Script strings and empty placeholders are left
  alone.
- **Runs on Reforged?, a game that may stay locked:** a new check for a script that pauses the game, takes the control
  away from the players, turns the cinematic mode on or pauses every unit, when no function the map can reach ever
  undoes it. A freeze right before the victory or defeat screen is shown as info only.
- **Runs on Reforged?, models with values that are not numbers:** the model check now also reports a texture coordinate
  or an animation key that is not a number (or absurdly far), next to the vertices and normals it already checked.

### Fixed

- **Fix map, items locked in a shop on 3.0:** a custom item built on a game item now inherits a requirement that only
  the 3.0 game data has (the Orb of Slow asks for a Castle), so a shop of a map without that building could not sell
  it. The requirements fix now writes an empty requirement on those items too, as it already did for abilities.
- **Runs on version X?:** the natives that came with Reforged 3.0 (the equipment and HUD natives and the new ability
  fields) are now dated with the 3.0 patch they came in, from the community's annotated `common.j` (jassdoc), instead of
  "1.30 or later".
- **Port to Reforged, KK maps written in Lua (the YDWE Lua engine), since 1.9.4:** the downloaded program skipped the
  step that runs the map's start to collect the interface files the map writes while it plays, so the ported map came
  out without them (a custom interface could be missing) and without the fix for the textures the map's frames name
  but no file has (Reforged paints those green). A file the step needs was looked up where only the source tree has
  it. The step runs again.
- **Port to Reforged, KK maps:** the effect filter of the port's layer asks each player slot's controller once and keeps
  the answer, instead of asking again for every effect a player creates.
- **The bundled pjass** is the 2026-10-13 release: a text longer than 1023 characters is no longer an error (it only
  matters for maps that load an engine saved game, and the Doctor already ignored it).

## 1.10.3 (2026-10-30)

### Fixed

- **Open in World Editor for the JassNative Editor, a save that stopped at pjass ("Index missing for array variable"):**
  some maps use a memory library that reads the address of an array through a local variable with the array's own
  name. The JassHelper of that editor builds that name when the map compiles, and the author's code told pjass to skip
  that spot, but an optimizer had stripped those lines from the map. Compiled a second time, the trick broke and the
  save failed. The editor copy now writes that part the way the map was compiled: the pjass mark is back, and the
  local is declared so that JassHelper renames it onto the array again. The game runs the same code.
- **Open in World Editor for the older editors (1.24 to 1.29 and the JassNative Editor), the editor closing while it
  loads the units:** a texture whose size is not a power of two (511x512, 514x512...) is now resized to the nearest one
  in the editor copy. The old World Editor can write past such a texture while it loads a unit that uses it and close,
  on some PCs only; the game reads both, and the picture stays the same.

## 1.10.2 (2026-10-30)

### Added

- **Port to Reforged, maps whose script has no text of its own:** some maps of the Chinese KK platform keep every text
  and most numbers outside the script. The script reads them from a table that a platform DLL (disguised as a texture)
  fills in at startup, running a hidden Lua program stored in unnamed files of the map. Reforged never loads that DLL,
  so the map showed no text at all and those numbers were 0. The port now reads the hidden table and puts every text
  and number back into the script, and removes the DLL from the map.
- **Runs on Reforged?:** a new blocker for those maps ("The script has no texts of its own"), with the port as the fix.
- **Open in World Editor:** for those maps the texts are put back into the editor copy too, so the restored triggers
  show the messages instead of table reads. The copy still plays like the original.

### Fixed

- **Port to Reforged, Chinese text cut in two:** the step that moves the map's start out of the loading screen split a
  text when one of its characters contains a certain byte (for example `免`), and the text came out broken in two lines.
- **Open in World Editor for an older editor (1.24 to 1.27):** the copy now carries the editor number those World Editor
  versions write (6059, as their worldedit.exe does), not 6052, which is the number of the 1.21 editor and of the
  editors built on it.
- **Translation:** an object whose name the script reads as data (a number or a save key hidden in an ability name,
  read with `GetObjectName`) no longer has its name exported for translation: translating it broke those reads without
  any error. Its tooltip is still exported, and a name the script only shows on screen is exported as before.

## 1.10.1 (2026-10-29)

### Fixed

- **Open in World Editor for an older editor (1.24 to 1.29, JassNative):** when the map was protected and an extra ran
  before the editor step, the copy for the old editor got the Reforged data fixes (the models moved to the skin files,
  which the classic game does not read). The old editor now gets the map without them, as it already did without the
  extras.
- **Object files made from the SLK tables for a classic game** came out with their fields in a different order each
  run (the same objects, other bytes). The order is fixed now, so the same map always gives the same file.
- **Fix map on a campaign** whose maps were all ready already ended as "failed" with an empty list. It now saves the
  unprotected campaign.
- **A leftover `.part` file next to your map** when a step failed on Windows (the file was still held open while it was
  removed), and a map named `X.part.w3x` saved as `X.w3x` could be overwritten by its own copy. Both are handled now.
- **An extra that answered "failed" but left a file** was counted as applied.
- **Window:**
  - two settings saves at the same moment could leave the settings file broken, and all settings were lost at the
    next start;
  - a damaged cached diagnosis made every job on that map fail until the map changed;
  - closing the window while a job was running left the `.part` file and the job folder in TEMP;
  - Cancel clicked just as a job finished replaced the saved map with "cancelled";
  - job folders left in TEMP by windows the system closed are removed when the program starts (only folders older
    than a day that no open window uses).
- **Page:**
  - a double click on Fix map, Port or QoL started two jobs on the same map;
  - Cancel of a job the program no longer knew left the page "running";
  - a lobby image picked and then cancelled ran Fix map without it, without a word;
  - the browser's harmless "ResizeObserver loop" notice showed as an error.
- **Site (doctor.devoltz.party):**
  - Cancel removed the files of the earlier jobs, and Download then failed with a read error; it now says why;
  - a read on an engine that was restarted never answered;
  - after a crash of the engine (out of memory), the next jobs went to the same broken engine;
  - a failed zip of the queue said "written".
- **Command line:**
  - `script --to` and `recipes --out` into a folder that does not exist gave a traceback, `script --to` with `--json`
    did not write the file, and a map that failed wrote an empty file;
  - the exported script keeps CRLF line ends when the map has them, and says when it was cut;
  - Ctrl+C or an error while `fix` and `editor` diagnose the map gave a traceback;
  - `files`, `card`, `rawcodes` and `translation groups` on an unreadable map printed nothing;
  - `DevosMapDoctor.exe` started without a console with a path that no longer exists did nothing: it opens the window.
- **Compare:** two long generated scripts took over a minute to compare (50,000 lines: 67 s, now 0.2 s).
- **Linux:** the check for a new version never worked outside Ubuntu (Fedora, Arch, openSUSE): the program did not find
  the system's certificates.

### Changed

- **Command line, the same defaults as the window:**
  - `fix` turns on by itself the extras the window ticks when its check finds them: the models that crash the game,
    the model names, the leveled data pointers, the KK textures, the green icons, the file checksums, the graphics
    modes, the requirements and the frame file lists. `--no-<extra>` leaves one out (`--no-models`);
  - `port` keeps the icons and the textures on, as the window does (`--no-icons`, `--no-textures`).
- **Command line, exit codes:** `diag` of a file that is not a map the Doctor can read (not a map, incomplete,
  unreadable) and `check` whose answer is "no" now exit with 1. `diag --json` says which in `state`.
- **Page:** the dialogs close with Escape and keep the keyboard focus, the notices are read by screen readers, a click
  on the text of an option ticks it, and the page fits a narrow window. The file table says "showing 3000 of N" when it
  cuts, a preview shown as bytes says why, a failed port offers its chain log, and the Triggers tab shows the custom
  script.

## 1.10.0 (2026-10-29)

### Fixed

- **Open in World Editor: 9.7 C03 crashed Warcraft III 1.28.5 at load** (issue 59): the SLK tables the object files are
  made from stayed in the map next to them. The game reads the map's SLK rows as its own objects and then applies the
  object files on top, so each new object was created twice and the game crashed while loading. The tables that were
  converted now leave the map, and what they held goes into the object files: the changes to the game's own objects,
  the rows of a new object the file already had, and the cells the table leaves empty (an empty cell is a value: a new
  unit with no abilities no longer gets its parent's). The 9.7 C03 made this way loads and plays in 1.28.5, and opens
  and saves in the JassNative Editor. A Reforged map keeps its tables as before.
- **Objects measured against the wrong game's tables** (issue 59): the object files made from a classic map's SLK
  tables were compared with Reforged's data. They are now measured against the tables of the game the map is for (the
  editor you chose in "Open in World Editor"; in the SLK option of "Fix map", the version the map was made for), with
  the balance layer the map asks for. I measured that layer in 1.28.5: a custom map uses the custom tables (the Knight
  has 800 hit points), the same map marked melee the melee ones (835). The report says which game it used.
- **JassNative Editor: "Identifier redeclared: nu" when saving** (issue 59): on FOCS ver192 the Doctor renamed a local
  variable named like a function or a global in the trigger text, but not in the map's `war3map.j`, which the editor
  also reads when it saves. It is renamed there too; the name of a local changes nothing in the game.
- **Port between game versions refused maps with a run-time pjass error they already had** (issues 62 and 63): Age of
  Myths 3.7F and Enmity Campaign Beta79b were refused to 1.24a, 1.27b and 1.29.2 because pjass found a local variable
  read before it gets a value. That error is in the original map too, and it does not stop the game from loading the
  script: only the thread that reaches that line stops, as before the port. The port now accepts the map when every
  pjass error is of that kind (a local read before it gets a value, or a text over 1023 characters) and was already in
  the original; the report lists them. Any other error, or one the port made, is still refused. "Runs on 1.2x?" shows
  these as a warning instead of a blocker.

### New

- **Maps made for one graphics mode** (Classic, Reforged or Definitive Edition): "Runs on Reforged?" says which game
  files the map uses are missing in the other modes, and the new "Fix map" option "Make the map work in every graphics
  mode" copies them from the game into the map at the same paths, as many as fit below 512 MB (the terrain first, then
  the models, then the textures); what did not fit is listed. Needs the game installed. A map that uses Definitive
  Edition art (the Lordaeron Capital tiles have no Classic texture at all) can lack 500 files in Classic.
- **KK maps with hidden files** (the "virtual MPQ" of the KK platform, StormLib issue 426): the map keeps most of its
  files after the MPQ archive, encrypted, where no MPQ tool sees them. The diagnosis now counts them, "files" lists
  them with the names the Doctor finds, and "extract --all" writes them (the real script included) under `hidden\`.
  Measured on a map from the KK servers: 5,058 hidden files, 404 MB. A playable copy outside the platform is not made
  from them: the game asks for the files without a known name by their real names.
- **Lua scripts obfuscated by WC3Fuscator 2.1**: the diagnosis names it, and "Open in World Editor" takes the loader
  layers off without running the map, so the script comes back as it was except the local names (they stay
  `__L0`...).
- **"Runs on Reforged?": a Lua script that creates handles while it loads, outside any function** (the desync reported
  by Luashine): a warning when a function later sets the same global again, a note otherwise. Also a note for a map that
  uses the Balnazzar/Tichondrius skin `Udrb`, which the 3.0 game data no longer has.
- **Save games:** `doctor save <file.w3z|file.w3v> [--to=<folder>]` reads a save (the container, its checks, the map
  and the game) and writes its parts.
- **Diagnosis:** a map whose script carries the "Map deprotected by WC3MapRepacker" line is named as repacked by it.
- **Shrink:** the report says why each removed or merged file went (no table entry points to it; the same bytes as
  another file).

### Changed

- **Maps with 512-byte MPQ sectors** are no longer reported as a protection: the MPQ Editor opens them since
  2026-10-03 (StormLib 744ec1d). "Fix map" still rewrites them to the usual sector size.
- **Command line, a versioned `--json`:** every `--json` result now carries `schema` (the contract version, `1`),
  `doctor_version`, `command` and `exit_code` on top of the same keys as before, and a wrong command line or a failed
  job also prints one JSON object (`outcome: "failed"`, `error`, `error_kind`). `doctor --json-schema` (or
  `doctor schema`) prints the contract: each command's options and the result keys with their types, made from the
  tables the command line itself uses. What may change without a new `schema`, and the old option names that keep
  working: [CLI.md](CLI.md). An option a command does not take is now refused everywhere (`files <map> --to=x` ran
  before and ignored it); in fix and editor it stays a warning.
- **Every report line the page shows** is in the 16 languages of the page, including the ones added since 1.9.0.

## 1.9.4 (2026-10-28)

### Fixed

- **Port between game versions, maps whose script ends its lines with a lone carriage return** (issue 61): Regicide
  v2.12 keeps its script with CR line ends and a byte order mark before `globals`, so the port to 1.29.2 and older saw
  the whole script as one line and converted nothing. The script is now prepared the way the port to Reforged already
  did it: to 1.24a, 1.26a, 1.27b, 1.28.5 and 1.29.2 it converts the 29 uses of the return bug and the compiler accepts
  every one.
- **Open in World Editor: abilities shown as "Unknown"** (issue 59): FOCS keeps the levels above 4 of some abilities as
  a change to a game ability that uses the id of a new ability from the map's SLK tables. I took that id as one the map
  already had and did not add the new ability. Those now become the new ability with the changes of the file on top
  (291 on FOCS ver192, 242 on 9.7 C03).

### Changed

- **Port to Reforged (KK and M16 maps):** loading a large local save is faster (a part is checked again only when its
  middle came back short).
- **Translation:** a key that `war3mapMisc.txt` or `war3mapSkin.txt` repeats in more than one section gets its section
  in the id, so each one is translated on its own; a translation made with the old ids still applies.

## 1.9.3 (2026-10-27)

### Changed

- **The line of the sites:** the program no longer shows the small line at the top of the left column that switched
  between the devoltz.party sites; only the site has it now. On the site it gained Home (devoltz.party), it opens the
  other sites in the same tab, and its items are a little narrower. Nothing else changed: the engine is the one of 1.9.1.

## 1.9.2 (2026-10-27)

### Changed

- **The look of the window and the site:** the Doctor now shares its colors, its frame and its buttons with the other
  devoltz.party sites (DevoProtect and the map releases), so the three look like one family. The top of the left
  column has a small line to switch between them (Doctor, Protect, Releases); in the program they open in your
  browser. The site has its own icon in the browser tab. Nothing else changed: the engine is the one of 1.9.1.

## 1.9.1 (2026-10-27)

### Fixed

- **Open in World Editor: the abilities made from the SLK tables, again** (issue 58). A tooltip the map keeps as one
  line split by commas (`Tip=level 1,level 2,level 3`) went whole into level 1 when the list had more parts than the
  ability has levels: on FOCS ver192, tooltips of up to 1,131 characters. Each level now gets its own part, as the game
  reads the list, and no ability gets a value for a level it does not have (983 of them on ver192). The JassNative
  Editor still closed with "not enough memory" on FOCS ver192 made by 1.9.0; the long tooltips were the one thing those
  abilities had that the ones of FOCS3, which opens, did not. I could not run that editor to confirm this was the
  cause.
- **Port to Reforged of maps of 1.23 and older:** 1.9.0 sent the vJass string cast (`SH2I`, a function that returns
  the global that holds its parameter) through the handle table instead of converting it by its type, as 1.8.9 did. It
  is converted by its type again; Regicide v2.12 and Neverwinter Nights RPG v2.2c still pass the compiler gates.
- **Port to Reforged (KK and M16 maps), from the ports of the last days:**
  - the local save of M16 maps writes a value with `;`, a backslash, a quote or a line break as an escaped record with
    no backslash at all (on a Korean RPG such values came back cut, and the backslashes doubled on every save); the
    saves without those characters stay byte for byte the same, and the load reads both;
  - the save records how many records it wrote: a load that comes back with fewer (a save the game cut) is kept for
    the game, and nothing writes over it in that game;
  - the save folder of a KK map: a player name the panel cut (a BattleTag of 6 digits or more) keeps the full account.

## 1.9.0 (2026-10-26)

### New

- **Port to an older game: Reforged 2.0.4.** A map made for Reforged 3.0 can now go back to 2.0.4 (build 23745, the
  last before 3.0), in the Port tab ("Reforged 2.0.4") or with `port <map> --to=2.0.4`. Every map the 3.0 editor
  saves calls natives 2.0.4 does not have, even an empty one (`SetPlayerRaceSkin`, `SetHDWaterParamsEx`), so it does
  not open there as it is. The port gives each native of 3.0 the 2.0.4 equivalent where there is one (the fog, the
  destructables with pitch and colour, the random item drops) and makes the rest neutral, in JASS and in Lua maps; it
  takes out the camera lines of 3.0; it writes the map info, the doodads, the units, the cameras and the regions in the
  formats 2.0.4 reads; it takes out the object fields only 3.0 has; and its report lists what the map uses that 2.0.4
  does not have (objects, terrain, weather, game files). A map saved by 2.0.x comes out the same. I have not tested the
  ported maps in 2.0.4 yet.
- **Translation: finish a translation done in parts.** `translation machine <map> <out.json> --keep=<your file>`
  keeps every text you already translated and sends only the empty ones to the translation model (issue 57).
- **Port to Reforged (KK and M16 maps): nothing on the loading screen.** The map's own start (its units, its triggers,
  the tables of the port layer) now runs right after the game starts, a piece per frame, instead of on the loading
  screen. On a big Korean RPG that stopped at 50 to 60% of the loading screen in multiplayer, the loading screen became
  almost instant.
- **Port to Reforged: a map AI that is a 1.2x memory exploit is switched off.** An AI script that reads and writes the
  memory of the old game at fixed addresses (to load a platform DLL) closed Reforged while loading.

### Fixed

- **Open in World Editor for the editors of 1.24 to 1.29 and the JassNative Editor: the placed units** (issue 49). The
  units made from the script went in with the neutral players numbered like the Reforged editor (27 for neutral
  passive), which a 12 player editor has no player for, the units whose model is a map file were left out (that filter
  is for the Reforged editor), and the file was in the Reign of Chaos layout. On FOCS3 9.7 C03 all 124 units now go in,
  the neutral ones as player 15, in the layout every Frozen Throne map has.
- **Open in World Editor: the abilities made from the SLK tables** (issue 49). Each column `DataA` to `DataI` of an
  ability is a different field for each ability, and every converted ability got the fields of Blizzard (1,049 on FOCS
  ver192). Now each one gets its own (Evasion's `Eev1`, and so on), for the parent the file names. The JassNative
  Editor closed with "not enough memory" on FOCS ver192 made by 1.8.9; I could not run that editor to confirm this
  was the cause.
- **Port to Reforged of maps of 1.23 and older** (issues 55 and 56): Regicide v2.12 and Neverwinter Nights RPG v2.2c
  now pass the compiler gates. A function that hands back a handle kept in a game cache as an integer goes through the
  handle table, the `return 0.0` after an integer return no longer gets `I2R`, and the real-in-a-location casts of the
  CSCache library are made neutral (the report lists them).
- **Port to Reforged (KK and M16 maps), from the ports of the last days:**
  - a map that turns a feature off when the platform server is missing (`if not JNUse() ... return`; on a Fate/Grand
    Order map, the hero choice) now gets the answer as if the server were there;
  - the black borders a map removes with a sum that gives 0 (`((0)*1.0)`, as the GUI writes it) are removed, so the
    console strip no longer takes the clicks on the map's buttons at the bottom of the screen;
  - a terrain of more than 65,536 height runs ports (it stopped at the compiler gates);
  - `DzGroupGetCount` skips the units already removed from the game, as the KK platform does (a boss phase that waited
    for its group to reach 0 never ended);
  - the SLK reads a Korean port wraps in a `pcall` are found;
  - the local save of M16 maps sizes each piece by its length in the file (a value with many `;` or quotes made the
    game cut the line and the save did not load), and a save part that does not load is left untouched.
- **Translation check: a number like `1,000,`** (the thousands followed by a sentence comma) reads as one number. The
  Korean `금괴 1,000, 당첨 3%` read as 1 and 000, and the right translation failed the check.
- **Translation: a Misc or Skin text file with mixed line endings** keeps every text on import.

## 1.8.9 (2026-10-24)

### New

- **Open in World Editor: JassNative Editor.** A new editor in the list (`--editor-version=jn` on the command line),
  for the Korean editor many classic maps were made with (World Editor 1.21b with Grimoire, JassHelper and UMSWE). It
  writes the map like the 1.27 target but reads that editor's own trigger data, which knows 246 more functions and
  types, so more triggers stay GUI: on FOCS3 9.7 C03, 1,042 GUI triggers and 5 custom text ones (1,016 and 31 with the
  1.27 target), and GUI variables of types like `boolexpr` stay GUI variables. The editor's trigger data comes with
  the Doctor, credited in the third-party notices. The diagnosis also says when a map was compiled in that editor.
- **Translation archive for M16** (`translation override <map> <file>`, and a new card in the Translation tab). For a
  map that has to stay the original, as in M16 rooms: the translation goes into `<map>_translation.mpq` and the map is
  not touched. Only files outside the map checksum go in, so the texts of the script and of the checksummed object
  files stay as they are, and the result says how many of your texts made it. On DragonBall RPG v21.08 the archive
  holds 14,913 of the 19,020 Korean texts; the 4,088 of the script stay in Korean. The Doctor does not make the loader
  that puts the archive over the map (the community "mix" files do that, and only the ones that open it above the map
  work). I have not tested it in the game.

### Fixed

- **Open in World Editor: saving in JassNative Editor failed** (issue 32). Two things in the map stopped the save,
  and I tested both fixes together in that editor: with a map made this way, Save and Save As both work.
  - A map that keeps its script only in `scripts\war3map.j` (FOC does) kept it there, and the editor looks for
    `war3map.j` when it saves ("could not access the file"). The script now goes to `war3map.j`, with the same bytes,
    for every editor target.
  - The line `constant boolean REFORGED_MODE = false` that JassNative Editor writes at every save was already in the
    map, in the custom script and in the old script, so the next save had it twice and the compile stopped. For the
    classic targets the line now leaves both places when nothing in the map reads it, and the report says so.
- **Three short values changed by my release build.** The step that turns the code into English also renamed the
  Japanese language code in the translation modules, the letter of the artifact item class in the random item IDs
  of the editor files, and a label of the game data layers in a report line. They are back as they should be, and the
  release build now stops on any short value it would change, and on a call whose argument name it would break (the
  cause of a 1.8.8 problem I fixed before publishing it).

## 1.8.8 (2026-10-24)

### New

- **Maps marked as not allowed to edit.** A map can now carry a mark that says its author does not allow edits,
  and the Doctor respects it. On a marked map it still says what protects the map, shows its card
  (read only) and checks whether it runs, but it does not unprotect, fix, port, translate or extract it: the window
  shows "Not allowed to edit", every other tab says why it is empty, and the command line answers with the same
  message and exit code 1. The three independent marks are a small file inside the map, a script comment and an MPQ
  header signature; any one of them is enough, even in a protected map with no file list.

- **Port to an older game.** The Port tab now also takes a map back to an older version: a Reforged map (or a map of
  a newer classic game) to 1.29.2 and down to 1.24a. What the older game does not have is written into the map's own
  script. Functions of the newer blizzard.j are copied in. Natives with an equivalent in the older game get it: the
  units, items and destructables created with a skin, the player count functions, the maximum life and mana, the group
  size, the bitwise functions, and the any-unit damage event of 1.31, done the classic way (every unit on the map gets
  the unit damage event). The rest become neutral: they compile and do nothing, and the report lists each one. The map
  info, the object data (with the skin files merged back in), the terrain and the doodads are written in the older
  formats; the triggers and the files only the World Editor reads are written the way the older editor reads them (a
  GUI trigger that uses a function the older editor does not know becomes custom text). Models of version 900 and later
  are written as version 800 (they keep only their diffuse texture), DDS textures become BLP, and FLAC and OGG sounds
  become MP3 when ffmpeg is installed. The script is checked with the game scripts of the target version before
  anything is saved. A Lua map, a map of a platform client (KK, M16) and a map with more players than the target has
  are refused. I could not test this in the game itself: what I checked is that the script compiles for the target,
  that every file reads back in the older format, and that "Runs on <version>?" and the older editor's checks pass.

### Fixed

- **Port to Reforged: a local variable declared twice in the same function** (issue 46, Age of Myths 3.7F). The old
  compiler accepted it, and from the second declaration on the name meant the new variable; the Reforged script
  checker stopped the port with "already defined". The second declaration and the lines after it now get their own
  name.
- **Map detection: scripts with old Mac line endings** (a carriage return only). A map made for 1.23 was read as one
  for 1.24 to 1.28, without the return bug; the natives such a script declares were also missed by the port's platform
  check.
- **Open in World Editor: custom skills shown as "Unknown"** (issue 32, FOC). A map that keeps its abilities in the
  AbilityData.slk table can also carry a small war3map.w3a with a few of them, and "Open in World Editor" only made the
  object files a map lacked, so the editor showed every ability missing from that file as "Unknown". The abilities only
  the table holds are now added to the map's own w3a, and what it had stays as it was: FOCS3 Another 9.7 C03 gets 877
  (445 different skills were "Unknown"), FOC Another 10.0 A06 1,041 (586 were). The step now also runs on a map that
  has its unit and item files and only the ability table.
- **QoL edits: "The map could not be written (MPQ v1 only)".** A map whose archive header a protector or another tool
  had changed could not take the edits: the Doctor only writes the standard MPQ header. The copy now gets the same
  header fix as Fix map first, every other file is checked to read back the same, and the report says so. The other
  steps that write into a map the same way (the editor object files from SLK tables, the lobby image, the object data
  as SLK tables, the port to an older game) get it too.
- **Local machine translation: Korean texts left untranslated** (reported on Discord with DragonBall RPG v21.08).
  A text whose translation fails the number check stays in the original, and several of my own steps made correct
  translations fail it: a compound number (`1억 4000만`) went to the model as two numbers and came back glued; a number
  the model wrote as a word right after a color code (`|rFive`), as "300 million" or as an ordinal ("second" for
  `2차`) was not put back in digits; and the check read a multiplier inside a color code with the code's own digits.
  The model also dropped the level at the end of a name (`Lv2`), which now stays out of it, and read the stat
  abbreviations `이속`/`공속`/`모능` as numbers ("2 speed"). A piece that still loses a number is now cut at its
  numbers, and only the words between them go to the model. On that map 18,981 of the 19,020 Korean texts are translated
  (18,488 before).
- **Port to Reforged, KK maps: a unit changed with `DzSetUnitID` lost its abilities.** That native only changes the
  unit's type and keeps its abilities, but the port made the change with a Chaos morph, which swaps the whole ability
  list for the new type's (in one map, changing a backpack's skin took every ability off it). The change now keeps the
  abilities the unit had.
- **Translation: a circled number before a Chinese multiplier** (`③千里眼`, the item 3 of a list) was read as 3000, so a
  correct translation was refused by the number check. A circled number is now read as the list number it is.
- **Command line: "not used" for step flags that were used** (issue 32). `doctor editor <map> --editor-files
  --gui-triggers --script-objects` printed that those flags were not used, while the job did use them.
- **Shrink: BLP textures with gaps between their mipmaps.** The lossless rewrite of BLP textures skipped a texture
  whose mipmaps had unused bytes between them or after the last one, a layout some exporters write. Those are now
  rewritten too, with the mipmaps back to back: the same pixels, checked one by one, and a smaller file (141 more
  textures on 12 test maps).

## 1.8.7 (2026-10-23)

### New

- **Port between versions and "Runs on 1.2x?": the real map size limit of each classic game.** I measured it in the
  Game.dll of every version from 1.24a to 1.28.5: 1.24a to 1.27a take maps up to 8 MB, and 1.27b and later up to
  128 MB. The Doctor had 4 MB for 1.24a and 8 MB up to 1.28, which was the World Editor's limit, not the game's. The
  limit also only applies to a game with other players (the host sending the map, a player looking for it on disk);
  played alone, or against computers only, a bigger map opens. So a big map is no longer refused by the port between
  versions, and "Runs on 1.2x?" shows it as a warning that says exactly that. The places where the game checks the size
  come from the reverse engineering DooMWhite did in Tinker, used with permission (credited in the third-party
  notices).

### Fixed

- **Port to Reforged, M16/JN maps: saves bigger than 8 KB.** The game cuts every string at 8192 bytes, and the port
  built the whole save in one string before splitting it: a big save came out cut, and the next load failed with "A data
  communication error occurred". The save is written in parts now (a part that did not change is not written again),
  and the load reads it back over several game ticks. A save of up to 8 KB is written byte for byte as before.
- **Port to Reforged, KK and M16 maps: hotkey buttons declared in the map's FDF files** (a `ControlShortcutKey` on a
  button with nothing to draw, the "hotkey board" of some Korean maps). Reforged does not press them; the port layer
  does now.
- **Port to Reforged: a frame callback the map keeps in a global variable** (the compiled vJass hotkey board). Like the
  callbacks the map registers directly, it now runs only for the player who acted, so it cannot desync the game.
- **Translation tab, images: small text stays sharp**, and the translated image is saved in the format of the original.

## 1.8.6 (2026-10-22)

### New

- **Port to Reforged: a `.zip` of the map's art as an art package.** Some authors ship the models of a map in a zip for
  the player to drop into the game folder ("Touhou Def of Omagun" has its heroes in `DefOmagan.zip`). Reforged does not
  load them from there, so the hero select showed white boxes you could not click. "Add an art package..." now takes the
  `.zip` too: it is read as data, nothing is extracted, and the files the map asks for go into the ported map.

### Fixed

- **Port to Reforged: the "Local Handle Vars" of patch 1.23 and older** (issue 41, "Enmity Campaign Beta 79b").
  - The function that reads a stored handle back is declared as returning a generic handle, and its caller hands that
    on as a unit. The Reforged compiler refuses that ("Cannot convert returned value from handle to unit") and the port
    stopped. The function now returns the type its callers use.
  - The port keeps the real handle in a table so a number can turn back into it. That only worked when every call
    stored a unit, a timer or another "agent", and one of the map's 123 calls stores a lightning effect: nothing was
    kept, and every handle the map read back came back empty. Each value is kept where the map stores it now.
- **Port to Reforged: the map's own Blizzard.j returning `0` from a function that returns a real** ("Touhou Def of
  Omagun"). The compiler gates stopped on it ("Cannot convert returned value from integer to real"). The fix that
  already ran on the map's script runs on its Blizzard.j too.
- **Fix map, "Let it run in single player": an anti-cheat armed only in single player** (issue 45, "FFERPG 0.9.7.5c").
  Maps from the LAN days count the players at the start and, with only one, turn on triggers that defeat everyone when
  they see a cheat code; in a LAN game you could play alone with that off. Reforged has no LAN, so playing alone is
  always single player. The option now finds that check (here the players are counted in a force the map fills itself)
  and makes the map take its multiplayer path, one line of the script.

## 1.8.5 (2026-10-21)

### Fixed

- **Open in World Editor: doodads and destructables whose ID a patch renamed.** Reforged renamed a few objects of the
  old game data and kept the same model and settings under a new ID: the "Ruined Blocks" doodad `ASbl` is `ASHB` now,
  the vertical Force Bridge `DTsb` is `DTs0` (the "Archway" `NSra` was already handled since 1.8.3). The game draws
  nothing for the old IDs and the editor of today crashes on them.
  - Before, the Ruined Blocks were taken out of the map. Now they get the new ID and stay where the map put them.
  - A map that also changes the properties of the old object kept the old ID as if it were valid, and the editor still
    crashed ("DotA Outland 4.6a" changes the Ruined Blocks and places 30 of them). Now those are renamed too, together
    with the map's changes.
  - A custom doodad or destructable based on one of the old IDs had no parent in Reforged ("Cyber RPG 7.804" has six
    based on the Ruined Blocks). It is based on the new ID now, with the same changes.
- **Open in World Editor, maps optimized to SLK: unit names.** When the map's own profile files did not set the name
  of a unit, the unit came back with its internal name (`footman`, `workshop`, `keep`) as its name. It keeps the
  game's name now.

Found while comparing the Doctor with a set of SLK fixes a friend made on top of W3x2lni Reforged.

## 1.8.4 (2026-10-21)

### New

- **Port to Reforged: items and units you could not click in Reforged graphics.** Some maps use an effect or a doodad
  of the game as the model of an item or a unit. In Classic graphics the click hits it; the Reforged graphics file of
  many of those models has nothing a click can hit (no collision shape, no geoset box), so the item or the unit could
  only be selected with a drag box. The port now points them at a copy of the classic model, which the click hits in
  both graphics, and "Runs on Reforged?" lists them.

### Fixed

- **Port to Reforged: what a KK map reads in its first seconds** (issue 39). On "尘封古域ORPG" a trigger at 0.01 s
  reads the save and puts the players in a group; another at 0.2 s goes through that group and reads the shop, the
  archives and the daily quotas. In a ported map the saves arrive over the network a moment after the start, so the
  first one waited for them and the second one ran on time with the group still empty: every archive slot was locked,
  the dungeons said "Not activated yet!!!" and the Tower of Babel had no runs left. Now every timed trigger of the
  start, from the first one that reads the save on, waits for the saves and then runs in the map's order, with the same
  gaps between them.
- **Port to Reforged: a shop item asked only to catch cheat clients** (issue 39). The same map asks the platform for a
  shop item nobody can buy, and whoever "has" it is marked as a cheater and never gets the archives activated. The port
  answers "owned" for every shop item, so it marked every player. It now also recognizes a question whose answer
  writes the same mark the map's cheater block writes, and a question with a nested player argument; for those it
  answers "not owned". The other shop items stay unlocked.
- **Port to Reforged: the map level ranking.** The port answers first place, so a map's archive or reward for the top
  of the ranking unlocks (a player has one place: the rewards for the other places stay locked, as on the platform).
- **Port to Reforged: maps of patch 1.23 and older** (issue 40, "DotA Outland 4.6a").
  - A script that starts with a byte order mark stopped the port at the injection step ("injeta.main returned 1"). The
    mark is removed now.
  - A map that hands back a group or an event through a `handle` variable (`set iK = g`, `set g = null`, `return iK`,
    the way maps of that time returned a handle without a leak) had those functions return nothing after the port:
    every "units in range" or "units in area" of the map came back empty. The variable is an `agent` now and the value
    comes back through the handle table.
- **Port to Reforged: a key or mouse event registered with a function** gets its own trigger. When the map passed a
  trigger of its own too, the key also ran that trigger's actions (on "Pride RPG" the TAB key ran the login sync out
  of turn, and the game closed or the save broke).
- **Port to Reforged, multiplayer: two players reading the save at the start.** A trigger that waits for the saves
  took the same slot of local variables for both players and read only the last one.

## 1.8.3 (2026-10-20)

### New

- **Translation: the texts of Lua code.** The export now takes the screen texts of Lua scripts too, with the rule it
  uses for JASS, one decision per copy of a text: a text goes out only when no copy of it is compared, used as a table
  index or key, cut or matched by position, passed to `require`, or passed where a function of the map does one of
  those with it. It reads the `war3map.lua` of a Lua map, the Lua modules a KK map of the YDWE Lua engine ships (all of
  them, also the ones the name list misses), and the modules a map ported by the Lua route keeps in its `war3map.lua`.
  The import writes each translation back into every copy, with the quotes each one had, and reads the script back
  token by token. On "尘封古域ORPG" the item tables, the exchange panels and the reward lists of its Lua modules come to
  4,132 texts.

### Fixed

- **Translation: the texts a script keeps in a table** (issue 37). A text the script saves under keys made by
  `StringHash` (`SaveStr(table, StringHash("52" + I2S(4)), StringHash("Name"), "Weekly Quest 4")`) was taken for a
  hash key and left out of the export, because a `StringHash(` came shortly before it on the line. Only a text inside
  `StringHash(...)` is a key now. The quest lists, bestiaries and item panels a map builds this way are in the file:
  on "尘封古域ORPG" the script texts go from 608 to 2,198.
- **Translation: file paths with a space in their name** were exported as texts (`war3mapImported\Earth Kill 1.mp3`,
  `...\01 Angel of Justice Wing.tga`), and a translated one broke the sound or the icon. They stay out now: up to 474
  of them on one test map.
- **Translation: a map ported by the Lua route** (issue 37). The texts of its converted script are not exported, and
  the Translation tab didn't say so: a KK map ported first and translated after kept its quests, dialogs and menus in
  Chinese. The tab says it now, with what to do: translate the original map (export, then Fix map with the translated
  file) and port the translated map, which keeps the translation. The QoL edits go the same way, on the original map.
- **Open in World Editor: the Archway doodad.** Patch 3.0.1.24371 renamed the game's Archway doodad from `NSra` to
  `NSr0`. A map that placed it had a doodad with no object for the game and for today's World Editor, which crashes
  on it, and "Open in World Editor" removed it. It gets the new ID now and stays on the map.
- **Port to Reforged: units that change type through a Chaos ability.** The port's layer checked the change right
  away and took the Chaos off, but the game changes the type on its next tick, so no unit changed (a guardian's
  Rooting, a Morpheus). The Chaos stays until the type changes now, and what the change wipes and the map had added
  (abilities, invulnerability, the life and mana of the old type) comes back. Measured in game.
- **Port to Reforged, M16/JN maps:** `JNR2I` took any value under 0.001 for zero (the game compares reals with that
  tolerance). It tests the exact zero now.
- **Open in World Editor, maps in SLK mode:** in the object files made from the SLK tables, the second part of a
  `Buttonpos` read the first one cut off, so every command button came out at row 0.
- **Cheat packs: the FSCP and haxorico packs.** Their locals went after the first statement of `main`, which the game
  refuses, and the check let it through as a warning. The locals go first now, a script with a byte order mark in the
  middle reads right, and any complaint about the map's script fails the check.
- **Make it single player: a lock kept in a file.** Some maps (the RPG Creator pattern) run a file of the map through
  `Preloader("<file>")`, and that file renames the players and ends the game in single player. The option finds that
  file now and makes it harmless; the script is not touched for it.
- **Runs on Reforged?: models.** A texture animation entry of 4 bytes is valid (it was reported as a texture animation
  that does not exist). A model with geosets and no node at all, and a texture whose mip chain has a dead tail, are
  listed as information.

### Changed

- **The game reference is Reforged 3.0.1.24371.** The checks of the port and "Runs on Reforged?" know its 4 new
  natives (`BlzUnitIsAlive`, `BlzSetHUDScale`, `BlzLockHUDScale`, `BlzUnlockHUDScale`), its 110 new ability fields and
  the 2 new `blizzard.j` functions, `UnitIsDeadBJ` and `UnitIsAliveBJ`: a map script that defines a function with one
  of those names no longer compiles in the game, and "Runs on Reforged?" says so. The site reads the game data of this
  version.
- **The name list:** the names of files of other games are out, and a community list came in: 5,251,623 names
  (`names.npz` 131.9 MB). The auto-update offers it to anyone with the old one.
- **Shrink** compresses on several threads in the program for Windows and Linux (it used one there; the source
  version already used several processes).

## 1.8.2 (2026-10-17)

### Fixed

- **Open in World Editor: the objects of a map in SLK mode** (issue 32). Since 1.8.0 the Doctor writes the editor's
  object files (`war3map.w3u`, `war3map.w3t`) from the SLK tables of an optimized map, so the classic editors show its
  units instead of "Object ID: U004". In the program and on the site this step always failed (an error in how the
  release is built; the report gave "Object files made from the SLK tables" as the reason), so the editor showed
  "Custom units (0)" and every placed custom unit as "Object ID". It works now: on "Fight Of Characters 9.7 C03" the
  editor gets 760 new and 311 changed units and 231 new items. When the step fails, the report gives the real reason.
- **Open in World Editor: the editor crashed loading the units of those maps** (issue 32). "Leave out the units that
  crash the editor" knows a unit's model only from the object files, and in a map in SLK mode those were made after it
  ran, so it left nothing out. They're made first now: on "Fight Of Characters 9.7 C03" it leaves out 46 units whose
  model is a file of the map.
- **Open in World Editor: "Undeclared variable" when saving** (issue 32). A map's own buff in "Unit - Add Expiration
  Timer" became that GUI action, which only takes the game's expiration timers; the 1.26/1.27 editor then wrote the
  buff without quotes (`B025`) and the save failed. Those lines stay as custom script now (46 in "Fight Of Characters
  9.7 C03").
- **Port to Reforged: players dropped in multiplayer** (issue 33). The port's layer created some of its tables and
  timers the first time they were needed, and its save engine could build part of itself again after a player's own
  save was read. Both could happen on one player's PC only (only that PC has that save, or only that player clicked a
  menu), and a game object made on one PC only makes Warcraft drop a player. The save engine is now built once at load
  on every PC, and everything the layer created "the first time" is created at load too. The save diagnostic file no
  longer goes to a "DreamS5" folder.
- **Open in World Editor for a classic editor: memory libraries** (issue 32). Since 1.8.0 a local variable with the
  name of a function or a global is renamed, because JassHelper refuses it. A memory library reads the address of a
  global array through a local with the same name, and renaming that local stopped the map in the game. That local
  keeps its name now, and the report says so.

## 1.8.1 (2026-10-15)

### New

- **Port between versions.** The "Port to Reforged" tab is now **Port**, with a **Port to:** picker: Reforged as
  before, or a newer version of the classic game (1.24a to 1.29.2) for a map made for an older one. The map's return
  bug gets its equivalent, the names the newer game also declares are renamed, and the script is checked with the
  scripts of that version; the rest of the map stays as it is. A map that already runs on the version you pick comes
  out unchanged. KK and M16 maps go to Reforged only, and the picker says why a version is not available for a map (a
  platform map, a map that needs a newer game, a map too big for that game, a protected map that Fix map has to open
  first). On the command line: `port <map> --to=<version>`.

### Fixed

- **Port to Reforged: tilted effects** (issue 31): an effect the map tilts up or down is drawn at its angle again. In
  1.8.0 the fire of the Hoshino R in gggf8952 went straight up instead of along the shot.
- **Port to Reforged: menu sounds in multiplayer** (issue 31): the hover sound of some menu cards played for every
  player when one of them moved the mouse over the card; now it plays only for that player.

## 1.8.0 (2026-10-15)

### New

- **Share new file names.** When a map has file names the shared name list does not know, a notification offers to
  share them: a GitHub issue opens in your browser with the names of the files inside the map only (never the map, its
  name or its folder), and you decide whether to send it. The names are merged into the list on their own, and the
  next release carries them. In the program for Windows and Linux.
- **Copies of the game's files** (issue 30): "Runs on Reforged?" says how many of the map files at the game's own paths
  are byte-for-byte copies of the game's file, and Fix map can take out only those copies (`--remove-game-copies`),
  which changes nothing the map shows. The port report counts the imported files that are copies of another file of
  the map, of an art package or of the game, and the art list next to the ported map (`<map>_reforged.art.tsv`) says
  which, for pruning.
- **Port to Reforged: "Classic look of the game effects"** (off by default; `--classic-effects`). Reforged shows many
  of the game's spell effects in their HD variant, which is another effect; with this option the ones the map uses keep
  their classic (SD) look: copied into the map under new names, the references rewritten.
- **Open in World Editor: "Make identical textures distinct"** (off by default; `--identical-textures`), the old
  workaround for a World Editor 3.0 crash, now a step you choose. The identical textures themselves are harmless.
- **Port to Reforged:** the report says the unit level cap it wrote when a unit type is above the map's MaxUnitLevel.

### Faster

- The local machine translation is about a third faster, with the same result: the text goes to the model in several
  batches at once.
- The text in the images reads two image sets at a time, about twice as fast, with about the same memory.

### A clearer window

- **Fix map and Open in World Editor:** what this map needs is in view; more options and the steps the map does not need
  are folded, and the window remembers what you opened.
- **Runs on Reforged?:** the answer in one line, a summary ("2 blockers, 3 warnings... Fix map takes care of 4"), what
  matters first, filters by severity and by "Fixed by Fix map", every detail one click away. Long reports (the
  diagnosis, the results, the port, Diagnose) get a "What matters" box and the same filters.
- **Port to Reforged:** the recommended options in view, the rest under "More options".
- Every notification has a close button. Compare says what it could not read. A tab loading in the background gives up
  after 5 minutes instead of waiting for ever.
- Clearer English (the messages name the buttons as the window shows them), and every text of the window in the 16
  languages, the report lines of the checks included.

### Fixed

An audit of the whole program found 385 problems, 24 of them serious: every serious one is fixed (one of them in
part), and most of the others too. The ones you could notice:

- **Open in World Editor:** without the game installed, every standard doodad was taken for an invalid one and removed.
  Units of a map in SLK mode showed as "Object ID: U004" in the classic editors: the object files are made by default
  now. Saving no longer stops with "Identifier redeclared" on obfuscated scripts. A step that failed now says so ("A
  step was skipped") instead of "Ready", and opening a map no longer tries a download.
- **Fix map:** a sound file with a long dialogue text was taken for an "inflated" one and replaced by an empty one,
  losing every sound. A shrunk texture left stale checksums and the game called the map corrupted. A unit edited by hand
  in the script no longer makes the editor copy fail. Minify kept a `constant real` as an integer, which changed
  divisions in the map.
- **Broken or hostile maps:** a map without a valid header lost its whole diagnosis; a cut compressed block gave a
  script with a zeroed tail, without an error; a tiny file declaring a huge size could take gigabytes of memory; a
  `war3map.wts` without a closing brace froze the window. All refused or read right now.
- **Map card:** the names and authors of GBK and Korean maps showed as garbage.
- **Runs on Reforged?:** a check that crashed vanished from the list, so the answer could be "yes" with a check that
  never ran; it is an item with the reason now. A commented `AbilityId("exec-lua:...")` no longer counts as one.
- **Models and textures:** a damaged or hostile model or texture could keep the Files tab, the checks or Shrink busy
  for minutes and fill the memory; it stops with an error now.
- **Triggers:** a timer trigger whose period comes from a variable got 0.0 after the restore to GUI; such triggers
  stay as they are now. A Lua map that loops for ever no longer freezes the trigger check. A map with raw vJass no
  longer loses its triggers to a check that cannot run on it.
- **Translation:** a script text that spans a line break was translated one line at a time, half of it left in the
  original. Scanning the images no longer keeps every picture of the map in memory (6.6 GB on a large map).
- **Port to Reforged:** setting a unit's life, mana or their maximum by number did nothing, so units could have no
  life; Chinese only in the script's texts was not found, so the Chinese fonts were left out and the text vanished.
  An art package that does not open stops the port with the reason, instead of being dropped in silence. A failed or
  canceled port leaves no temporary file beside your map.
- **Issue 31**, fixed in the port (the proof is in the game): Hoshino's W dash, the flames of Hoshino's R going
  sideways, the crash of Azusa's Q with a skin (a model tagged for Reforged on the old layout) and the menus that
  stuttered and repeated a sound. The game's tooltip box no longer stretches into a huge empty box or jumps between two
  places when a map moves it: it stays in the game's own place, in every port. The game's unit detail panel no longer
  shows under a map's own HUD, the skills of the M16 LoLHUD can be clicked, and a map that writes Korean gets fonts with
  Korean letters for the game's own messages and chat. A unit paused and transformed at the same moment no longer stays
  paused for ever. The port's own effect carrier is no longer counted as missing art (issue 30).
- **Diagnose:** a crash file was recognized by its name, so `Crash (1).txt`, a `.dmp` or a UTF-16 `Crash.txt` gave
  "Nothing the Doctor knows was found"; it is read by its content now. Files left by an earlier run show their date. A replay or
  log above 64 MB is refused (a hostile replay could inflate 1 MB into 1 GB). The text you copy hides your Windows
  user name.
- **The window and the site:** a job whose result never reached the page, or a browser worker out of memory, left
  "Working..." for ever; a save that failed on the site showed "Done"; a button whose call failed showed nothing. All of
  them end with a message now.
- **Command line:** a misspelled `--flag` ran the job with the defaults; unknown options are refused now (a warning for
  `fix` and `editor`).

### Thanks

- fratleyslaye, for the idea of comparing the contents of the files and not only their paths (issue 30).
- gggf8952, for the detailed reports from the game (issue 31).

## 1.7.9.1 (2026-10-14)

A small release on top of 1.7.9. If you are on 1.7.8 or 1.7.9, update: the buttons that open a map were broken.

### Fixed

- The buttons that open a map ("Open a map", "Open another map", and picking the other map in Compare) did nothing in
  1.7.8 and 1.7.9: only dragging a map onto the window opened it. The map filter of the open dialog had a character
  the window library refuses, so the dialog never appeared. The site was not affected.

### New

- **Port: a folder as an art package** (issue 30). Some maps leave their art out of the `.w3x`, to get past the size
  limit, and the game reads it from its own folder with "Allow Local Files" (`war3mapImported\...` next to the game).
  Next to "Add an art package..." there is now **"Add a folder..."**: pick the game folder that has `war3mapImported`
  inside, or the `war3mapImported` folder itself. The files the map uses from it stay OUT of the ported map, so the map
  stays under the game's 512 MiB, and the port writes them next to the ported map, in `<map>_reforged_local_files`,
  with a README: copy its `war3mapImported` folder into the game folder (`Warcraft III\_retail_`) and turn on
  "Allow Local Files". Every player needs the same files. From the command line, `--package=` takes a folder too.
  Tested on CWG RPG 3.96 with its art pack: 757 files (641 MB) stay outside, the ported map is 489 MiB (with
  everything inside it was 914 MiB); not tried in the game yet.

## 1.7.9 (2026-10-14)

### New

- **Diagnose**, a new section, to find out why a map fails in the game without one test per guess:
  - **Make a diagnostic copy**: a copy of the map whose script logs, once a second while you play it, to
    `Documents\Warcraft III\CustomMapData\DevosMapDoctor\<map>.pld`: the functions the game started and never finished
    (their thread probably stopped there: the instruction limit, a division by zero, a null value a native refuses), the Lua
    errors with the line of the map's script, and the last things that ran. "Mark every function" goes finer; "Load
    markers" writes one file per step of the load, at once, for a map that hangs on the loading screen.
  - **Read a diagnostic log** says what broke first.
  - **Read a crash report**: the game's own crash report and log (`Documents\Warcraft III\Errors`): the module it closed
    in, the models it could not create, the interface frames it refused (names over 62 characters), units set above
    their maximum level, the classic Crash.txt of 1.24 to 1.31, the desync files, and, for the crash in ClientSdk.dll,
    how many of the game's own textures the map carries at the game's paths.
  - **Read a replay** (.w3g): the players, who left and when (a burst of leaves is reported as a suspected desync), the
    chat, the sync and frame events, the state checksum of every turn; two replays compared give the first turn they
    disagree on.
  - From the command line: `doctor diagnose <map> [--all|--init]`, `doctor log`, `doctor crash`, `doctor replay`,
    `doctor replay-compare`.
- **Runs on Reforged?** checks more:
  - the start of a JASS script (config, main and the timers of the first 5 seconds) runs in the Doctor's own
    interpreter, and a thread that does much more work than the game lets one thread do is reported;
  - frame files (.fdf, .toc) with problems the game skips; map files at the game's own paths (3.0 has closed on maps
    that ship them); abilities locked by a requirement inherited from the base ability that the map does not define;
    model paths that resolve to nothing in the map or the game; the lobby (war3map.w3i) against the script's config();
    stale checksums in (attributes);
  - handle locals never set to null, the item type numbers of before 3.0, the natives renamed in 1.29, and signs of code
    grafted onto the editor's skeleton (shown as signs, never as a verdict);
  - the model and texture sanity (references, animation tracks, BLP mipmaps and headers), with the Reforged model format
    (version 1300 to 1800) read correctly;
  - for an older game (Runs on version X?): the models, textures and sounds that version does not load.
- **Fix map** extras: redo the file checksums; remove map files that replace the game's own (off by default); unlock
  abilities that require a tech the map lacks; fix frame file lists; null handle locals; minify the script; shrink
  models (lossless, or lossy within 0.05 units); make the editor object files from the SLK tables of an optimized map
  (needs the game installed); your own lobby image; two test variants of "Fix black portraits" (the model version 1800,
  and the 3.0 layout: untested in game, try one hero first); and, for a map still above the game's 512 MiB after the
  lossless shrink, smaller art (the biggest textures at half size, WAV sounds mono at 22 kHz). The Port has the same
  512 MiB option (`--lossy`).
- **Files tab:** a 3D preview of models (versions 800 to 1100; the Reforged 1800 models are not drawn yet).
- **Map card:** the World Editor that saved the map, by the build table. **Runs on version X?:** write the map info in
  that version's format (the first stage of taking a map back; the report lists what is not converted).
- **Cheat packs:** a readable copy in the map's triggers, so the pack can survive a save in the World Editor (the call to
  it needs a custom text trigger; not tried in the editor).
- **Names:** names the script builds while it runs, and names crossed with every folder of the map, are found; a name
  stored with `/` is found too.
- The progress bar follows the real work, so a long step no longer leaves it at 97%. Jobs start at once: two workers
  are kept ready (before, every job waited about 3 seconds for its worker on Windows). The window has an About.

### Fixed

- The Doctor's script interpreter (the map card's values, the cheat pack chat, the new checks) runs the start of
  Reforged scripts to the end: the game's player counts come from natives in Reforged's scripts, and its loops over the
  players never ended.
- The model readers (the model checks, the texture list, the deep model check) read the Reforged model format; the
  game's own models were all reported as an unknown version.
- The map info of format 27 is read with its game version; string files with `string` in lower case and a `}` inside a
  text are read right.
- The command line help: `translation export` writes `.json` (or `.html`), and art packages include `.w3mod`.

### Thanks

- The projects whose code, data or measurements these checks use, listed in THIRD_PARTY_NOTICES: GodMephisto's wc3ctl,
  sumneko's 5211MapCheck, w3champions, Tasyen's FDF, Drake53's War3Net and War3App, speige's WC3MapDeprotector, PBug90's
  w3gjs, scopatz's w3g notes, UnrealKaraulov's WC3CrashAnalyzer, 4eb0da's war3-model, flowtsohg, Darithos, Retera,
  Dr Super Good, WarRaft, Vexorian's jasshelper, Son-Guhun, YElwiddi and inwc3.

## 1.7.8 (2026-10-13)

### New

- Art packages: `.mix`, `.asi`, `.dll`, `.mpq` and `.w3mod` files, and any file with an MPQ archive inside that is not a
  map, open as art packages. Before, a model pack renamed to `.w3x` was taken for a protected map with scrambled
  tables. The diagnosis says what the package holds; Fix, Port and Open in World Editor explain that it is not a map
  (issue 29).
- Files tab: a select-all box (it selects what the filter shows), "Extract all..." and "Extract models...". Extract
  models writes every model together with the textures and particle models it uses, at the paths the model expects,
  so a model viewer opens them. From the command line: `doctor extract <file> --all` or `--models`.

### Fixed

- Port to Reforged, Gutsy Geoid Game: the hero selection screen builds again. Its start-up ran past the game's
  per-thread instruction limit because of the port's own checks on every frame call (thousands of them for about 200
  hero cards), so the screen stayed open under the mode screen, the select button stayed on "10" and the pick fell
  back to the tavern. Those checks are constant-time now and the start-up costs about 30% less (issue 28, checked in
  game).
- Port to Reforged, the map's own skill bar: every visible skill gets a button (the E and Z icons were missing), the
  skill that replaces another one by making it unavailable shows in its place with its cooldown (Raiden's RR, Iori's
  versions of R), the attack slot and the attack value show (the port's unit table was missing `showUI1`), and the
  item buttons are shown again (issue 28).
- Port to Reforged: effects that turn around their axis point where the skill goes. Reforged 3.0 does not turn many
  effect models; the port draws them on a helper unit and turns the unit (Jotaro's Q and R, issue 28).
- Port to Reforged: the text template for Chinese text is only used by maps that write Chinese or Japanese characters.
- Translation: a translation file still applies after the map is ported again, even when the port stores a data file
  with other upper and lower case in its name.

### Thanks

- Kroda2, for testing Gutsy Geoid Game again and again with screenshots (issue 28).
- coldblade01, for the art packs that started the art package support (issue 29).

## 1.7.7 (2026-10-12)

### New

- Port to Reforged: a new option, "Remove the game's own files" (off by default). Some maps carry old copies of the
  game's own icons, textures and interface models under the game's paths, and on Reforged they replace the game's
  files; the ported Naruto Castle Defense crashed on 1,486 of them. The option removes them from the ported map, and
  the port report always says how many the map has. From the command line: `port --remove-game-files`.
- Port to Reforged, KK maps on the Lua route (YDWE): many more maps start and play. The main module named in quotes
  (`exec-lua:"..."`) is found, the game start and damage events of the `MH*` platform API work, clicks reach the map's
  own buttons, the stats no longer show -0.00 (a number formatter overflowed in the game's 32-bit Lua), the data files
  the map loads through escaped paths are found, large RLE textures no longer show white, floating bars no longer move
  with the camera, and the platform shop "bait" items that mark cheaters answer "not owned" (issues 23, 24 and 26).
- Port to Reforged: maps that hide the default interface and then move the hero, item and minimap buttons into their
  own HUD now show those buttons (issue 21).
- Faster: "Open in World Editor" no longer compiles the same script several times, and a map whose script is cut off
  went from 12 minutes to 13 seconds; shrinking a map again reuses what was already compressed.

### Fixed

- Port to Reforged: the terrain height table of very large maps no longer stops the port (issue 27, EvolusionRPG).
- Open in World Editor: a script that starts with a UTF-8 byte order mark before its header comment is accepted
  (issue 22).
- Port to Reforged, KK maps: the map's own Chinese and Korean texts show in the interface (the port sets interface
  fonts with those characters when the map does not set its own), and the game panel no longer shows under the map's
  own panel (issue 23).

## 1.7.6 (2026-10-10)

### New

- Port to Reforged: maps that draw their own interface by reading the memory of the 1.28 game through the MemUI
  library (M16 maps like Gutsy Geoid Game and Blc1) now show it. The portrait unit, the mouse position, the tooltip
  frame, the frame layout and the skill bar the map reads from the command card are answered with Reforged natives.
  Before, the portrait read came back empty and the map hid its whole HUD. Checked in game (issue 20).
- Port to Reforged: a skill placed on the attack button slot keeps the slot and its hotkey on Reforged, and the hero
  still attacks on its own. Only the attack button is hidden, on the unit types that have a skill on that slot.
- Port to Reforged: formula tooltips built with `JNStringRegex` and many string replaces (which were native calls on
  1.28 and run as script on Reforged) are cached. A tooltip built again costs about a fifth of what it did, and the
  first build about a third, so the frame rate no longer drops over them.
- Port to Reforged, KK maps: the platform server is emulated a step further, from the design of the KK CloudScript
  runner: the backend logic requests answer with the sync messages a map waits for, the daily quota and the player
  GUID (stable per account) answer as the server would.

### Fixed

- Translation: words the map script looks for inside its own texts (like the formula keywords of the tooltips) and
  texts it compares with chat or uses as keys could be translated, which broke those features. The Doctor now follows
  each text through the map's own functions and variables, and keeps untranslated only what the script searches for,
  compares with something from outside (chat, object names, accounts) or uses as a fixed key. Everything else is
  translated as before. Thanks to the user who reported it with issue 20.
- Translation: a profile value with quotes that lost one in the translation is now refused by the check.
- The Translation tab listed the texts of a big map only after every other tab had loaded, so the export ran with
  nothing picked. The list now loads first, and the export waits for it.

## 1.7.5 (2026-10-10)

### New

- Item recipes. The Files tab has an "Item recipes" card: "Find recipes" lists the item combinations the map script
  makes, with the ids and names of the items, the gold, lumber or level a recipe asks for, and where in the script it
  is. It reads the recipes written as triggers (the block that takes the items and creates the new one) and the tables
  of the recipe libraries: ItemCombine, the vJass sjRecipe, the YDWE formula and DDItemCombine. "Save as..." writes
  them as .txt (one recipe per line), .json or .csv. Command line: `doctor recipes map.w3x --out=recipes.csv` (`--all`
  also lists one item swapped for another and the blocks that make several items). On my 110 test maps it found 6,901
  recipes in 34 maps, every item with its name. Recipes kept in a hashtable or in a compiled script (KKWE, j2b) are not
  seen. Asked for by a user.
- [README-translation.md](https://github.com/devoltzz/devos-map-doctor/blob/main/README-translation.md): a guide to
  every way of translating a map, step by step: the local machine translation, the file translated by hand, with an AI
  chat or with Google Translate or DeepL, reviewing a translation, the text in the images, applying it to the map, the
  file format, what the Doctor checks, what is never translated and why, common problems and the command line.

### Faster

The same output, byte for byte (each change was checked against the old code on my test maps), in less time. Some
hot loops now run in native code: C (`mpqcrypt`, the MPQ cipher and the JPEG layer of BLP textures, also on the site
as WebAssembly) and Rust (`jass_checks`: the JASS and Lua tokenizers, the SLK and INI readers). The Python code stays
as the fallback. CPU time measured on big maps (under Python's profiler, which slows everything down, so the program
itself runs faster than these numbers):

- QoL tab on a big Lua map (Castle Fight): about 17 minutes -> 80 s. "Runs on Reforged?" on it: 308 s -> 60 s,
  and "Runs on version X?" (1.27): 189 s -> 5 s.
- A big protected M16 map (Lusin): opening it 26.6 s -> 4.1 s, Fix map 75 s -> 22 s, six actions together
  450 s -> 149 s.
- Shrink of a map with many textures (Abyss): 315 s -> 133 s.
- Cheat packs 2 to 3 times faster (Forest Defense 10.6 s -> 3.8 s, FOCS3 25.8 s -> 9.9 s).
- Translation export, check and import about 1.5 to 2 times faster (export: Forest Defense 13.4 s -> 7.1 s, Lusin
  16.5 s -> 10.3 s).

### Fixed

- Issue 19: the machine translation of a map made for the classic game could make an object text longer than the 1023
  bytes the classic game reads, and that broke every item of the map (empty shops, no drops). On a classic map that
  keeps to that limit, a translation that is too long is now cut at a line break, or left untranslated when no cut
  keeps it whole, and the checks report a hand translation that is too long. A text the script compares with a player
  name stays untranslated.
- Port to Reforged: a KK map closed after picking a skill. The crash report points to a frame event, which Reforged
  sends over the network one turn later, reaching a frame the map had already destroyed (the skill picker). The port
  layer now hides the frame and destroys it 2 seconds later.
- "Open in World Editor" showed outdated placed units when the map script had been edited by hand: the editor's unit
  file is now rebuilt from the units the script creates.
- Shrink refused the Fix map output of maps whose archive sits after protector bytes.
- Cheat packs failed on maps with object ids made of non-ASCII bytes (LineageHardcore, DisRPG), and on a protected
  archive they now say so before working on it: "unprotect it first".
- The command line shown under Fix map wrote `--translation` without the file name.
- The Windows program shrank maps with zlib instead of zopfli (a library zopfli needs was missing from the exe), so
  its maps came out bigger than they should. Now it gives the same file as the Linux program and the source (Abyss
  RPG: 11.66 MB -> 11.57 MB); the shrink takes longer for it (Abyss: about 7 s -> 75 s).

### Thanks

- To the user who asked for the recipe export, and to [@nhammen](https://github.com/nhammen) for issue 19 and the
  maps that showed it.

## 1.7.4 (2026-10-10)

### New

The Doctor now works with maps of the classic game too, and keeps their version:

- "Runs on version X?": the "Runs on Reforged?" tab has a "Check against:" picker, from 1.24 to 1.29. The script is
  checked with pjass against the `common.j` and `Blizzard.j` of that version, so a native the version does not have
  shows up. Reforged 3.0 is still the default. Command line: `doctor check map.w3x --game=1.27`.
- "Made for": the diagnosis says which version a map was made for (before 1.24, 1.24 to 1.28, 1.29, or 1.30 and newer),
  with the reasons: the map info, the editor, the player count, the natives it uses, the return bug, Lua.
- "Open in World Editor" in the editor of the map's own version: the copy is written in the formats the World Editor
  of 1.24 to 1.29 reads, and the GUI triggers are rebuilt with the `TriggerData.txt` of that version. Command line:
  `doctor editor map.w3x --editor-version=1.27` (or `auto`).
- The game data of the old versions (the SLK tables, `TriggerData.txt` and the other text files) is not in the
  program. It is downloaded once from the site (4 MB) the first time an old version is needed, checked by size and
  sha256, and kept in your data folder. The script rulers of 1.24 and 1.29 come with the program.

Port to Reforged: a bridge for what the old game allowed and Reforged does not.

- The return bug of 1.23 and older is adapted, not just switched off. A variable that carried a handle disguised as
  another type gets its real type back (the Stone Prison of Wintermaul keeps its game cache), a `handle` parameter
  becomes `agent` so the handle table keeps the real handle, and a return of another type goes through the table.
- Names the newer game created after the map was made (a function of the map named like a Reforged global, a global
  named like a Reforged native) are renamed, and the report says since which patch Reforged has each one.
- The interface memory hacks of the 1.26 community (the MemHackAPI) are found and reported. 91 of its functions become
  Reforged natives by what they do: frames, special effects, unit and ability fields.
- Maps made for the UjAPI (the JASS API that extends 1.24e to 1.28f) port too: their types and constants are mapped to
  Reforged, 384 natives exist as they are, 190 have an equivalent and 97 are written in JASS. The rest do nothing, and
  the report lists the ones the map calls.

Port to Reforged: natives measured from the platforms' own clients.

- M16 (JN): the `JNString*` natives work as the client does them, `JNI2R`/`JNR2I` keep the bits of the real, and the
  DzAPI aligns text by bits and reads `DzGetColor` with the alpha first. Maps that raise the movement speed cap through
  memory get `MaxUnitSpeed` in their gameplay constants, and the report has a "Movement speed cap" section.
- KK: the same DzAPI alignment and colors, `DzIsKeyDown` (it was always false), key, click, move and wheel events
  registered by name, the japi unit states as the japi reads and writes them, `DzGetUnitNeededXP`, and the KK server
  emulated as if it were there (saved data, VIP, shop, daily quota, the RPG lobby).

### Fixed

- Cheat packs could not be added to a map with the return bug (Wintermaul Final Frontier): pjass already refused the
  map's own script, and that blocked the cheat pack. Now only a new complaint blocks it.
- Port to Reforged broke array indexes and long texts in some maps (13 of my 107 test maps, among them Gaia's ORPG,
  TKoK and BlackRoad): a hex number like `$b8` was read as the array `b8`, and the second line of a long text was read
  as code. Both fixed.

### Thanks

- Unryze ([github.com/UnryzeC](https://github.com/UnryzeC)), for [UjAPI](https://github.com/UnryzeC/UjAPI) (the porter
  reads its declarations), [MemHackAPI](https://github.com/UnryzeC/MemHackAPI) (the catalog the porter uses to
  recognize it) and [WFE](https://github.com/UnryzeC/WFE-Release).
- garden-hose ([github.com/garden-hose](https://github.com/garden-hose)), whose
  [DzAPIConverter](https://github.com/garden-hose/DzAPIConverter) is the base of the `EX*` data natives of the port
  layer since 1.5. This time I sent something back:
  [pull request #2](https://github.com/garden-hose/DzAPIConverter/pull/2).

## 1.7.3 (2026-10-09)

### New

Local machine translation, in the Translation tab:

- The texts of a map in Chinese, Korean, Japanese, Russian, Vietnamese or Thai are translated into English on your
  computer, with an open translation model (OPUS-MT, University of Helsinki). Nothing is sent anywhere.
- The model the map needs is downloaded once, from the release `translation-models` of this repository, and checked
  before it is used. "Best" is a bigger model that reads game texts better (Chinese, Korean and Russian, 200 to 220 MB);
  "Fast" is the small one (60 to 70 MB). A big RPG takes 2 to 4 minutes on a common processor.
- The model only translates sentences, so the program prepares each text for it: the color codes, line breaks, `%s`,
  numbers and tooltip data never go through the model, a name with one color per letter is translated as one name and
  recolored, lists of levels go level by level, common game words (stats, damage, cooldown, item slots) come from a
  word list, and a piece that loses a number is translated again until it keeps it.
- The result is the same translation file an export gives, already checked against the map: tick "Apply the
  translation" in Fix or Editor, or open the file, review it and load it again. What fails the checks keeps the
  original text.
- Command line: `doctor translation machine map.w3x english.json [--quality=best|fast]`.

A machine translation is a first pass: names and some game words come out literal.

The text in the images, with "Also read the text in the images" (the export and the local translation):

- Every image of the map (BLP, TGA, PNG, JPG) is read by a text reader (PaddleOCR, on this computer, its models
  downloaded the first time: 15 to 27 MB). The four parts of a loading screen are read as one picture; a title in two
  lines is translated as one sentence; the glyph sheets of a font are left alone; a lone character on a texture (what
  a text reader finds in leaves and stones) is ignored.
- "Review the images": each image as it is and as it will be, side by side; the English of every line can be
  corrected, or the line left out; "Update preview" redraws it and "Save the changes" writes the translation file.
- On a plain background the original text is erased and the English is written in its color; on a picture the English
  goes on an opaque band, so nothing of the original shows. The image is written back in its own format.
- Command line: `--images` on `doctor translation export` and `doctor translation machine`.

The text of the frame definitions (FDF files: the `Text` of each frame of a custom interface) now goes out with the
other texts of the export and comes back with the import.

### Fixed

Port to Reforged, for maps of the M16 (JN) platform (issues #17 and #18, both confirmed in game):

- A hero that could not move after being picked (#17): maps that read their data with the platform's text pattern
  function (`JNStringRegex`) now get its results, so the hero has its speed, life and range again, its monsters spawn
  in the hunting areas, items drop and the save validates.
- A new character could not start its first stage (#18): the port now gives the map the save reply it waits for when
  that reply travels over the network, so the "save before playing" lock ends; the village button works.
- Monsters that spawned already dead (#18): a unit with a huge life in the map's data (1,000,000,000) died when the map
  lowered it, because the game keeps the life with little precision at that size; the port now lowers it in steps.
- A white square over the interface (#18): the game's portrait, which the map hides by removing its anchors (the old
  game hid it that way, Reforged does not), now goes off screen.
- Also for these maps: the bottom black band of the interface is gone, the map measures the window right (the
  tooltips stay at the mouse), and unit states the map writes through a named constant reach the units.

- "Runs on Reforged?" stopped with an error (AttributeError) on any map that has a model. It came from how the program
  is assembled for release: one model check function got a new name in its own module, and the two modules that call
  it still used the old name. The same mistake had stopped "Compare two versions" since 1.6.8. The release build now checks every
  call between the program's modules and refuses to build when one points to a name that does not exist.
- Translation: the game cache keys of a script (`StoreInteger(cache, mission, key, value)` and the rest of that
  family, and their `...BJ` versions) were treated as if the key were the first two arguments, so the real key could
  be translated and the value stored under it was no longer found. They now stay as they are.

## 1.7.2 (2026-10-09)

### Fixed

Port to Reforged, for maps of the KK platform (issues #15 and #16):

- A map whose game runs on the YDWE Lua engine now gets its interface. These maps write the definitions of their
  frames while they run; the port collects them by running the map in a simulated game, and until now only the source
  version of the Doctor could do that, so the program left them out and the map started on a black screen. The
  simulator now ships with the program (#16). This was the known issue of 1.7.0 and 1.7.1.
- A map no longer closes during the loading screen when its interface anchors a frame to a background that grows with
  its own text (the text pinned to the bottom of the background, the top of the background pinned to the text). The
  old game resolved that loop point by point; Reforged closes without a log as soon as another frame is anchored to
  that background. The port now keeps the same layout without the loop (#15).

Both fixes turn on only where a map needs them; every other port comes out the same.

## 1.7.1 (2026-10-09)

### QoL: a quality of life version of a map

A new tab, QoL. Many old RPG maps were made for long sessions of grinding; a "QoL version" makes them easier to play,
and until now each one was edited by hand. The Doctor now makes it from the map's own script, with the multipliers you
choose, and writes an edited copy:

- Experience: the experience of every player from kills, and the experience the map's triggers give.
- Gold and lumber: every gain, from kills, triggers, mining or selling. A map with a save/load code gets a note: what
  a load gives back is a gain too.
- Item drop chance and craft success chance: the rolls of the script that decide whether an item comes are found and
  their chance multiplied (100% at most). A roll that picks between two items is left alone, and tiers stay tiers: a
  rare item stays rarer than a common one. The item tables of the World Editor (the drops set on a unit in the editor)
  are multiplied too: each item weighs more, and the "nothing" share gives up what they take. A roll on an item read
  from a loot table (a boss that drops one of its items) counts as a drop.
- Hero revive time: the waits and timers of the hero revive are shortened (0.5 is half the time), and so is a delay
  that the map passes to its revive function. The revive at an altar follows too (the map's gameplay constants). A
  duel timer that revives the heroes at its end is not a revive timer and is left alone.
- Monster respawn time: how long a dead monster takes to come back. The delay many RPGs keep in the unit's Point
  Value, a "creep respawn" trigger that makes the same unit again after a wait, and the timers of a respawn system
  are shortened; the Point Value itself stays, since maps also use it for other things.
- The -noshake chat command: each player turns the camera shakes of the map off and on, optionally off from the start.
- The whole map revealed from the start.
- VIP for everyone: the map's checks of a player name against its own list answer as for a listed name. The same
  checks may guard the author's commands, which open up too: the tab says so.

Maps ported from the KK platform are read too: a roll turned into a percentage before it is compared, a revive
through the port's helpers or a timer the YDWE keeps in its local slots, the success roll of an upgrade scroll.
Gold and lumber a load gives back from a save are not multiplied, so a save does not grow on every load.

The tab shows what the map has for each edit before anything is written (how many rolls, waits, calls), and the report
lists what was changed. The edited script is checked by pjass, and every other file of the map is read back the same.
On the RPGs measured, no script got a complaint it did not have before. Lua maps take every edit too, the rolls and
the revive waits of their code included. KK maps: Port to Reforged already unlocks the
mall items, the map level and the VIP of the platform; a KK map takes the QoL edits after the port. The command line
has it too: `doctor qol map.w3x` shows what the map has, `doctor qol map.w3x --xp=2 --gold=2 --drop=2 --respawn=0.5`
writes `map_qol.w3x`.

Test the map in game before sharing it.

### vJass

The Doctor's JASS parser now reads vJass too: libraries, scopes, structs, methods and operators, interfaces, modules,
static ifs, textmacros, block comments, member access with a dot. Plain JASS reads exactly as before. A map whose
script still has vJass that was never compiled gets a clearer report in "Runs on Reforged?" and in the QoL tab: what
the code declares (libraries, scopes, structs), since the game cannot run it until the World Editor compiles it.

### Also

- The pjass check of an edited script now runs in the program too. It was skipped there (only the archive ran it) for
  the single player lock removal, the early preload and the ability lists moved to the script.
- "VIP for everyone" leaves the "WorldEdit" name alone: it is the name of the player of a test run from the World
  Editor, which maps use for their test mode.

Known issue: Port to Reforged of a map whose game runs on the YDWE Lua engine does not yet add, in the program, the
frame definitions the map writes while it runs; the report says so, and the map's custom interface may not show.

### Fixed

Port to Reforged, for maps of the M16/JN and KK platforms (issues #10 to #14):

- A map that ended the game as soon as it loaded when the platform server was missing, or when the server plugin
  was older than the map asks for, now goes on (FWD RPG, Story RPG).
- The login of the platform save accepts a new account, so the character selection opens (NOX RPG, and the same
  login in twrpg).
- The minimum damage the platform reports now counts the hero's primary attribute: attacks no longer do 0 or 2-12
  damage (AnimalRPG S2, NOX RPG).
- Frame texts colored with `|c00` (an alpha the old game ignored) are visible again, a button made from the map's
  own frame definitions answers its click, the game's own Menu button is the one the map asks for, and a login that sends an empty sync message goes through (Blc).

Each fix turns on only for a map that needs it; every other port comes out the same.

### Thanks

- sangje_wc3 ([github.com/hachamacha106](https://github.com/hachamacha106)), for
  [w3x2lni-reforged](https://github.com/hachamacha106/w3x2lni-reforged), the community fork of w3x2lni updated for
  Warcraft III 3.0 maps. It showed the gaps the Doctor covers in its own code (no code of the fork is in the Doctor).

## 1.7.0 (2026-10-08)

### Port to Reforged: maps whose game runs on the YDWE Lua engine

Since 1.6.3 the Doctor recognized the KK maps whose game is Lua run by the YDWE Lua engine (a DLL only the old game
loaded) and stopped there. Now it ports them: the map becomes a Reforged Lua map.

- The map's JASS goes through the same port as before (the platform natives implemented, checked by pjass) and is then
  turned into Lua.
- The Lua modules of the map are found and named (the archive of these maps has no file list: the names come from the
  debug info, from the names the Lua itself cites and from the folders already seen). Their Lua 5.3 bytecode, which
  Reforged does not load, is translated back to Lua source, one statement per instruction, including the KK engine's
  shuffled opcodes.
- A runtime gives the modules what the engine gave them: `require` by the map's own paths, `jass.common`, `jass.japi`,
  `jass.slk`, `jass.storm` with the map's data files, `jass.bignum`, the key and mouse hook.
- The written `war3map.lua` is checked: it compiles with Lua 5.3 and its main chunk loads.
- On the Lua maps of our test folder (KKWE and j2b, obfuscated ones, UTF-8 identifiers) 83 to 99% of the modules load
  in our simulator with no error. What the old engine did in the game's memory, or with the platform's server, has no
  Reforged equivalent and stays out. Test the map in game: the simulator proves the script's path, not the screen.
- A game written as native code in a DLL the map ships cannot be ported; the report says so.
- Tested in game on a KK Lua map up to its custom interface: Reforged's Lua is 32-bit, so the runtime keeps every
  number and library call inside 32 bits; the frame files the map writes at run time are put in the map; the KK UI
  framework gets the mouse position, the per-frame update and the clicks it expects; and textures the old engine never
  drew stay invisible instead of green.

### Balance huge numbers

A new option of Port to Reforged. Some Chinese maps give units life, damage or attributes above what the game's integer
holds on Reforged (2,147,483,647), and the numbers wrap around. "Balance huge numbers" scales life, damage, mana, armor
and attributes down so the biggest stack fits, keeping the proportions, and converts the script's calls where the
script talks to the game. It works on the Lua route too.

### j2b: the newer encryption

Maps whose `war3map.bin` starts with `2SAJ3raw` are now decrypted. Their compiler also hides every function call
behind a token; the Doctor finds the target of most tokens by inference, without running anything of the map (the
game's scripts compiled as a reference, the number and the types of the arguments, the order of the functions). On the
measured map 79% of the tokens (95% of the calls) are found; the port still stops while some are open, and says how
many.

### Older KK maps

- Open in World Editor: the `return` statements the old compiler accepted and the 3.0 one refuses are fixed (the same
  fixes the port makes), including an integer returned from a function that returns real.
- KK maps compiled with `null` on the left of a comparison come back to JASS.
- A ported map that moved the game's message frames (chat, unit, top messages) crashed after the loading screen; those
  frames now keep the game layout.

### Translating a ported map

Issues #6, #7 and #8: maps ported by the Doctor worked, but after the translation they broke. Port to Reforged adds its
own code to `war3map.j` (the local save, the hash tables, the object data tables) and the translation treated it as map
text, so the save code was translated too. The port's code now stays out of the export and comes back byte for byte on
import. If you translated a ported map before, port the original map again and translate it with this version.

### Ported models

From pull request #9 by caiohsr14: every model a map gives to `DzSetUnitModel` gets a unit type of its own, so the
unit shows that exact model with neutral scale and color, and a unit going back to its own model uses its own skin.
Models whose names are not UTF-8 (an obfuscation of some Chinese maps) get unique names, so they no longer fold into
one.

### Object data of the 3.0 editor

Maps saved by the 3.0 World Editor write their object data in a newer format (version 3). The repairs that rewrite
object data (new object ids, Balance huge numbers, the classic data fixes) refused those maps; they work on them now.
The map info reader follows the published version thresholds, and the unit portrait and indexed models are checked
like the other models.

### Fix map

- New option "Remove the script indentation" (Fix map, Open in World Editor, Port to Reforged and cheat packs): the
  spaces and tabs at the start of each script line go, the code stays the same (checked token by token).
- The single player lock removal finds more locks: the count of human players, `bj_isSinglePlayer` and cheat code
  probes, punished by ending, restarting or crashing the game, or by disabling or breaking the save. A check that only
  shows a message or adapts the difficulty is left alone.

### Also

- Faster: the JASS and Lua parsers, the trigger proof and the SLK passes now run in native code (Rust), with the same
  results as before. Opening a big KK map in the World Editor took 83 s and now takes 71 s on our test map.
- A new README with a tour of the window.
- The reference game scripts are the ones of Reforged 3.0.1.
- The program now carries Lua 5.3 and 5.4 (Lupa), which check the Lua script of a ported map and of a map opened in the
  World Editor; before, the Lua of a ported map was written unchecked.
- The name search of the Lua modules runs in native code (Rust).

### Thanks

- caiohsr14, for pull request #9 (the models of `DzSetUnitModel` and the non UTF-8 model names).
- sangje_wc3, whose w3x2lni with Warcraft III 3.0 support pointed out the gaps above, now covered in the Doctor's own
  code.

https://doctor.devoltz.party has it too.

## 1.6.10 (2026-10-07)

### Translations: words glued together and numbers with commas

A report from Discord: after translating a map's file with an outside service and importing it back, some item names
showed with no spaces ("FireRainBow").

- In many Chinese maps each character of an item name has its own color. The translation keeps those color codes, and
  the service put them between the English words without a space, so the game showed the words glued. On import, a
  color code between two words now gets the space back ("Fire Rain Bow"). A name colored letter by letter stays as it
  is.
- A translation that wrote a number with a thousands separator ("100,000" for 10万 or 100000) was rejected. It is
  accepted now, except in the lists of levels, where the comma separates the levels.
- The exported file explains how to keep the codes between whole words.

https://doctor.devoltz.party has it too.

## 1.6.9 (2026-10-07)

### KK maps with a hand-patched script

Some KK maps had their compiled script edited after it was compiled: the platform calls (`DzAPI_Map_*`), in their
wrappers and inline, were replaced by fixed values, one comparison became a constant and one `if` lost its condition.
"Port to Reforged" stopped on them ("unexpected instruction POPN").

The decompiler now recognizes those patches and brings each one back to JASS as the constant it became. The functions
it touches are checked statement by statement; every other function is still checked instruction by instruction. The
port report lists them. Thanks to @caiohsr14 for the fix (#4).

https://doctor.devoltz.party has it too.

## 1.6.8 (2026-10-07)

### Faster on big maps

Measured on the largest test maps (260 to 470 MB), before and after:

| map, action | 1.6.7 | 1.6.8 |
|---|---|---|
| Anime Choice Arena (473 MB), Fix map | 44.1 s | 20.8 s |
| Anime Choice Arena, Open in World Editor | 72.4 s | 46.5 s |
| Twilight's Eve Evo RPG (332 MB), Fix map | 23.2 s | 13.6 s |
| Twilight's Eve Evo RPG, Open in World Editor | 42.8 s | 28.8 s |
| Aspect of Doom RPG (278 MB), Fix map | 19.4 s | 11.5 s |
| LineageHardcore (258 MB), Port to Reforged | 19.9 s | 17.0 s |
| Opening a map (diagnosis) | 2.4 to 6.0 s | 1.7 to 4.6 s |

What changed:

- Each file of the map is decompressed once per action, not 8 to 10 times: the checks after a fix compare the stored
  bytes when the file was copied as it was.
- The script checks (handle leaks, start-up functions, globals never set) run in native code, written in Rust: about
  12 times faster, the same results. The page on the site keeps the Python version.
- The MPQ name hashing runs in native code (C), in batches.
- The list of the game's doodad ids is read from the game once per game version, not on every map.

### Fixes

- "Apply the map card changes" and "Fix black portraits" failed on every map with an `(attributes)` file since 1.6.4
  ("The entry of block N changed in the new map"): their final check did not expect the `(attributes)` update that keeps
  the game from calling the map corrupted.

### Cleaner source

The public source has no long comments any more: every file carries one line on top saying what it is.

https://doctor.devoltz.party has it too.

## 1.6.7 (2026-10-07)

### Everything on screen in your language

With another language picked, parts of the window stayed in English: the reports (the diagnosis, the result of each
action, the port report), the "What changed" table, the cheat pack options and the file kinds. All of that is now
translated, in the 16 languages.

What you copy ("Copy report") and what "Report a problem" sends to GitHub stay in English, whatever the screen shows,
so every report reads the same.

The translations were made with AI. If something reads wrong in your language, open an issue with the text and a better
wording.

### Fixes

- A cheat pack option ("Player name that activates it") came out half translated.
- The map's own texts (its name, description and loading screen in the map card) are never translated.
- The page loads only the language you use, not all 16 at once.

https://doctor.devoltz.party has it too.

## 1.6.6 (2026-10-07)

### Linux

The Doctor now runs natively on Linux: `DevosMapDoctor-linux-x86_64`, one file, like the Windows exe. Keep it next to
`names.npz` and `chmod +x DevosMapDoctor-linux-x86_64`. It runs on x86-64 systems with glibc 2.35 or newer (Ubuntu
22.04+, Debian 12+, Fedora 36+, Mint 21+), and it writes the same bytes as the Windows exe (fix, editor, port and
translation checked on 17 test maps).

The window uses the system's GTK and WebKitGTK, as the Windows one uses WebView2. If they are missing, the program
says what to install (`sudo apt install gir1.2-webkit2-4.1` on Debian and Ubuntu). To port maps, point `WC3_GAME` at
your Warcraft III 3.0 folder (Wine, Lutris).

### Command line

Everything the window does now also runs in a terminal, with the same options:

```
doctor fix map.w3x --unprotect --listfile --portraits
doctor editor map.w3x
doctor port map.w3x
doctor cheat map.w3x --pack=nzcp --set activator=-cheat
doctor translation export map.w3x texts.txt
doctor --help
```

The command under each action in the window is the one to type. On Windows, `doctor.exe` appears next to the program
the first time you open it; on Linux the program is the command (`./DevosMapDoctor-linux-x86_64 fix map.w3x`). `--json`
gives the result as JSON, for scripts.

### 16 languages

French, German, Italian, Polish, Czech, Turkish, Ukrainian and Traditional Chinese join the eight of 1.6.5. Traditional
Chinese is picked for systems set to Taiwan, Hong Kong or Macau (they got Simplified before). The translations were
made with AI: if something reads wrong, open an issue with a better wording.

### Fixes

- Maps encrypted by the KK platform with the newer loader (the real map stored after the archive, hundreds of MB) were
  taken for ordinary KKWE maps and offered "Fix map". The Doctor now says the real map is encrypted outside the file and
  only the KK client opens it.
- The select boxes (language, presets) are drawn by the page in its dark colors.

https://doctor.devoltz.party has it too.

## 1.6.5 (2026-10-07)

### The Doctor in your language

The page now speaks Portuguese, Spanish, Russian, Chinese, Korean, Japanese, Vietnamese and Thai, besides English. It
opens in your system's language (English when it is not one of these) and the picker under the name changes it at any
time, without reloading; the choice is remembered (in the program's settings, or by the browser on the site).

What is translated is the page itself: the modes, buttons, steps, options, progress and messages. The reports the engine
writes (the diagnosis and the result of each action) stay in English for now, as do file names, raw codes and scripts.

The translations were made with AI. If something reads wrong in your language, open an issue with the text and a better
wording.

https://doctor.devoltz.party has it too.

## 1.6.4 (2026-10-07)

### Cheat packs on protected maps

A cheat pack added to a protected map could leave a map the game refused to start ("There was an error trying to load
the selected map. The map is unavailable or corrupted."). The script was fine: the map's `(attributes)` file, which keeps
a checksum of every file, still had the checksum of the old script. The Doctor now updates those checksums for every
file it writes, so this is fixed for everything that writes into a map without rebuilding it: cheat packs, translations,
the Fix map extras and the port. ([#1](https://github.com/devoltzz/devos-map-doctor/issues/1))

### KK maps with code pasted in by another tool

Some KK maps carry functions that another compiler made and someone pasted into the compiled script later; on the map
of [#2](https://github.com/devoltzz/devos-map-doctor/issues/2) they were chat commands that give gold and an item. Those
functions stopped the port ("`if` without the JUMP before the label"). The Doctor now turns them back into JASS too,
checks them statement by statement, and the port report lists them by name, so you can see what they do.

### Port: the two extras work in the program and on the site

"Decrypt the KK textures" and "Fix the green icons" in Port to Reforged failed in the program and on the site since
1.6.2 ("No module named ..."). They work now.

### Faster on maps compressed with PKWARE

Maps whose files are compressed with the old PKWARE method, each file in one big sector, opened slowly: a 291 MB map sat
about 3 minutes on "Checking for fake files". That decompression now runs in native code (the DLL in the program,
WebAssembly on the site), with the same output: the same map opens in under 5 seconds.

### Cheat packs

OzzyCP's "Search objects by numeric id" now says when it is needed: only for maps whose object ids are scrambled, and
not after Fix map restored them.

https://doctor.devoltz.party has it too.

## 1.6.3 (2026-10-06)

### A new look

The page (the program window and the site) is reorganized: the modes are buttons on the left, each one with its own
screen, so fixing a map and preparing it for the World Editor no longer share a page.

- **Fix**, **Editor**, **Port**, **Cheatpacks**, **Translation** and **Inspect** (files, script and compare).
- Each action shows the command its ticked options make (`$ doctor fix "map.w3x" --unprotect --listfile ...`).
- The cat in the corner sleeps; while a job runs it wakes up and shows a progress bar with the time left. The time is
  learned from your earlier runs of the same job, so the first run shows the time so far and the next ones an estimate.
- Same tick boxes everywhere, themed scrollbars, and the site reloads itself when a new version is out.

### Translation: pick what to export

The Translation tab lists where the map's texts come from (map info, trigger strings, the script, units, items,
abilities, buffs, the skin files...) with how many each has, and exports only what is ticked.

**Fixed:** the texts of the script never went into the exported file in the program (the release had a mismatch in how
it classified the script's strings). They do now: on one test map the script went from 0 to 380 texts.

### Raw codes with names

Inspect > Files > Raw codes lists every object id of the map with its name (as the Object Editor shows it), its kind
and the file it comes from, with a filter by kind and a search by id or name.

### Chat commands in a table

The map card lists the chat commands as a table: the command, how the game matches it (the whole message, or a message
that contains it) and how many triggers listen to it, plus the texts the script compares the chat message with.

### Maps whose game runs in the YDWE Lua engine

Some KK maps keep their whole game in Lua that a DLL inside the map runs (the YDWE Lua engine, loaded by a memory trick
of the old game). Reforged cannot load that DLL, so the map starts and nothing happens. The Doctor now says so in
"Runs on Reforged?" and the port stops with that reason, instead of porting a map that does nothing. When only part of
a map is Lua, both only warn.

### World Editor

- Map info of the newer editors (format 34 to 39) is read and written back.
- The cameras of 3.0 maps are rebuilt from the script, and the Undercity day/night models are kept.
- A campaign file shows its name, author and maps.

https://doctor.devoltz.party has it too.

## 1.6.2 (2026-10-06)

### No more green icons

Reforged draws a button GREEN where it shows it disabled (a dead hero, the items of another player's unit) when the
map imports the icon without its disabled art. Common in KK and M16 maps, often hundreds of icons. The Doctor now
makes that art from each icon:

- **Fix map**: the new extra "Fix the green icons" (on by default, offered when "Runs on Reforged?" finds them).
- **Port to Reforged**: the new option "Fix the green icons" (on by default).

### The KK platform's encrypted textures

Some KK maps keep their textures encrypted (BLX1), so only the platform's client shows them: on Reforged the models
come without their textures and the icons are green. The Doctor now decrypts them back into plain BLP: the new extra
"Decrypt the KK textures" in Fix map and the same option in Port to Reforged (both on by default). The image preview
reads them too.

### Cheat packs on several maps (site)

The "Several maps" card of the site has a new action, "Add a cheat pack": after picking the folder, each map shows the
packs its script can take and the pack's activators, with the defaults, so every map can get its own pack and
activators ("Same as the first map" copies the first one's choice to the others).

### More file names

The file name index (`names.npz`) now has 4.66 million names (it had 2.2 million), cleaned of junk entries, so more of
the files of protected maps get their name back.

### Faster on big maps

More of the work runs in native code (the DLL in the exe, WebAssembly on the site), with the very same output:

- maps with lots of sound in the old Storm compression: a 98 MB map that took minutes now opens in about 2 s and
  fixes in under 20 s;
- maps whose protector adds hundreds of thousands of junk entries: a 130 MB map that took minutes now opens in
  about 20 s and fixes in about 75 s.

https://doctor.devoltz.party has it too.

## 1.6.1 (2026-10-06)

### Much faster on encrypted maps

The MPQ decryption now runs in native code (a small DLL in the exe, WebAssembly on the site) instead of Python: about
200 times faster, with the very same output. Maps whose protector encrypts every file open and fix in seconds instead
of minutes — for example a 348 MB map: opening 69 s → 5 s, Fix map 10 min → 27 s (in the browser: 46 s).

https://doctor.devoltz.party has it too.

## 1.6.0 (2026-10-06)

### The Doctor in your browser

**https://doctor.devoltz.party** — the same program, run in your browser. Your map never leaves your computer; the
page works offline after the first visit. Chrome, Edge and Firefox on a computer; maps up to 450 MB (bigger ones need
this Windows program).

- Fix map, Open in World Editor, Port to Reforged and every tab, with the same results as the Windows program
  (checked file by file on 46 test maps).
- **Several maps at once**: one action on every map of a folder (Chrome and Edge save each result next to its map;
  Firefox gives one zip).

### Fixes

- **Port to Reforged stopped with "Cannot read properties of undefined (reading 'slice')"** on every map whose port
  left a called stub. Fixed.
- Port to Reforged stopped at the compiler gates with "Unrecognized character (ASCII 8)" on maps whose script has a
  stray control character outside a string (the old game skipped it). Fixed: it becomes a space.
- Port to Reforged stopped at the terrain step on maps saved by the World Editor of 1.32 and later, and on Reign of
  Chaos maps. Fixed.
- "Open in World Editor" and "Fix map" now read the doodads of Reign of Chaos maps.
