# Caretaker Kit test record

## 1.0.0 release candidate

December 8, 2026. Host and SDK 1.0.0 passed all 189 tests on Windows with Python 3.12.13, Lua 5.4 and Chromium. The suite also passed after bootstrap preparation in a fresh, single-commit repository without the previous Git objects. The prototype, player and SDK builds completed. Repeated release packaging produced the same SHA-256 for each public archive.

| Candidate archive | Files | SHA-256 |
|---|---:|---|
| `CaretakerKit-1.0.0-player.zip` | 46 | `ad4112258d4fb547e52f3ebe8a71e367bfbd2ba40f53207659272444304280d8` |
| `CaretakerKit-SDK-1.0.0.zip` | 35 | `f238a3f868682b09bf60a04e907fe662a6576f785e5073ead6a27f84cc939138` |

The player digest above includes the SDK download URL stamped for `umanamente/tlc-caretaker-kit`. Both packages were verified locally. A plain player build from the checkout has an unset URL and a different digest.

| Check | Observation |
|---|---|
| Update 7 title menu | In a separate DX11 game copy (Steam build `27024100`, UE4SS `527a483b`), the packaged Demo Beta connected via protocol 1. Selecting **Ping Beta** in Mod Settings produced one `source=menu route=host` invocation. |
| Wheel editor and restart | The isolated profile started with 64 assigned and colored slots on eight pages. The installed host discovered the demo offers, then the editor saved **Label priority** with **OK**. After a full restart the editor displayed the saved mode and all 64 original assignments and colors were still present in `wheel.ck`. |
| Beacon Log INI | Applying the visibility and range edits through the game UI produced the expected INI fixture byte for byte. After restarting, the packaged demo reported `source=menu range=hidden`. |
| File limits and compatibility | Automated tests imported a legacy layout, applied colors to all 64 slots in one draft, recovered the backup after a damaged primary file, and reloaded all 4,608 slots of a full 12-set layout. Shared messages retained their original limits. |

Standalone and hosted hotkeys, quick-menu dispatch and native save behavior were exercised by automated fixtures in this run. The live checks above used the title menu, an isolated game profile and a separate local application-data directory.

## Developer archive and file-backed settings

Kit 0.16.0 with SDK 0.14.1 passed all 183 automated tests. The SDK patch keeps the group's revision stable when an unchanged JSON or INI file is decoded again. An actual external change still invalidates the pending editor revision. The test suite uses temporary profiles for the new examples.

| Check | Observation |
|---|---|
| Extracted Demo Beta | A single default key, host menu command and quick-menu command each produced one numbered entry from the expected source. |
| Extracted Beacon Log | A hosted edit changed the two mapped INI values to match the expected fixture byte for byte. The action reflected the change after unloading and starting a fresh standalone consumer. An intervening external edit returned `settings_conflict` and retained the edited file. |
| SDK README and recipes | The JSON and INI variants ran directly from the README snippets and accepted repeated hosted edits. The import, deferred write, missing capability, world readiness and staged-to-saved examples passed in the Lua fixtures. |
| Author navigation | Relative links and heading fragments in the author entry points resolved in the checkout and extracted developer package. |

Both archives were built locally. A live game pass with these exact packages remains open. [Quick start](../developers/quick-start.md) · [Expected INI files](../developers/examples.md#read-and-write-an-existing-ini)

## Earlier baselines

The press-to-toggle baseline passed all 150 automated tests. Its player archive contained 29 files and no DLL. Each in-game result below belongs to the build and checksum recorded for that run.

## English and Russian interface

December 6, 2026. Local Kit 0.12.1 with SDK 0.11.1 passed all 153 automated tests. The Lua tests exercised Russian game language tags, English and the fallback when language detection fails. Chromium rendered both languages for Mod Settings and quick actions. The settings fixture reopened the packaged screen in English, Russian and English again and checked the language and wheel preview each time. Mod-supplied labels retained their original text.

The player archive contains both sets of interface resources. The development archive includes all 20 English ADRs and the English SDK icon catalog. Verification of this localization build covered Lua, Chromium and the archives. Its appearance in a running game still needs a visual check.

## SDK compatibility diagnostics

December 6, 2026. Local Kit 0.12.1 and SDK 0.11.0 ran in an isolated The Last Caretaker Update 7 installation (`0.11.0.655540`, Steam build `27024100`, UE4SS `527a483b`) with a separate `-UserDir`. All 30 files matched after extracting the final ZIP with an unset `sdkUrl`. Archive SHA-256 `6c97081712d06d535724b03c186a9611c42cfd6f3586c51da6103b85ced59e59`.

### In-game results

| Check | Observation |
| --- | --- |
| Screen and versions | Opened from the title and pause menus. Archived SDK 0.5.1 and SDK 0.11.0 simultaneously negotiated protocol 1 and showed different capabilities. A test client labelled 0.13.0 used protocol 1 without an upgrade or downgrade prompt. |
| Notification | Only SDK 0.5.1 showed a banner at first launch. Hide dismissed it. On the second launch the banner stayed hidden and the row retained its badge. |
| Windows clipboard | Copied separate reports for SDKs 0.5.1 and 0.11.0. Verified mod IDs and versions, protocol, capabilities and the test URL under `.invalid`. With `sdkUrl = null`, a client without a common protocol reported the reason, an empty feature list and no URL. |
| Recommendation recipient | On the final ZIP, a test SDK 0.11.0 missing `ui.1.modIcons` directed the author to update the SDK. A test SDK 0.13.0 requesting `qa.1.future` directed the player to update Kit. Both copied reports matched. The newer SDK received no downgrade recommendation. |
| Standalone and late host | F6 and F7 each invoked once with `route=local` before a host existed. Starting Kit on pause in the same process added the settings button. The next presses each produced one `route=host`. A protocol-99-only client stayed standalone and F8 produced one `route=local`. |
| Hot reload | UE4SS reloaded the host and both clients with `Ctrl+R`. As before reload, F6 and F7 each produced one `invocation=1 source=hotkey route=host`. |
| New SDK with archived Kit | SDK 0.11.0 negotiated protocol 1 with Kit 0.7.6 from an archived ZIP. F7 produced one `route=host`. The `settings.1.scoped` subscription remained unavailable. |

### Automated tests

All 151 tests passed with `uv run --offline --no-project --with lupa --with playwright python -B -m unittest discover -s tests -v`. Lua covered both archived/current pairings, no common protocol, SemVer, recommendation recipients for requested features, notice history, a held key during handoff and rejection of a stale command after reload. Chromium covered navigation, dismissing the banner and three copy paths including selected text when clipboard writes were unavailable. Build tests checked a test URL in the ZIP manifest and rejected invalid URLs and a prerelease recommendation.

### Limits of the in-game run

Windows automation sent short key presses. Standalone fixtures covered holding a key during handoff and manual copying when clipboard APIs were forcibly disabled. The game check used the available Windows clipboard. The official SDK URL awaited release preparation.

The test process was closed. Recursive deletion was blocked, so the test installation was moved out of `steamapps/common` and the isolated profile retained under a different name. No writes targeted the live installation or saves.

## Quick actions before the first public release

December 6, 2026. A temporary player ZIP from `tools/build.py` was extracted to a separate Update 7 installation (`0.11.0.655540`, Steam build `27024100`, UE4SS `527a483b`). All 28 files matched byte for byte. Final ZIP SHA-256 `2d13b78ce0b69849ab09dd29df9a9c264e51a4d2f06f669e9a86798810d2a26d`. The game used its own `-UserDir` and a separately installed ten-action test mod. Several launches exercised input fixes.

| Check | Observation |
| --- | --- |
| Opening shortcut | The editor rejected F11 used by the test mod and native T. Ctrl+F9 survived a cold start and opened quick actions. A second press closed it without invocation. Restore default reinstated F1, which opened the wheel in toggle mode. |
| Mouse, keyboard and character input | On list page two, Down and Enter invoked action 09. A click after paging invoked action 10. After restart, clicking the top wheel slot invoked action 01. Each confirmation produced one `source=quickMenu`. Cursor, movement and look restrictions were released before dispatch. Mouse-wheel paging also worked. |
| Cancel | Esc returned to the character without incrementing the test mod's counter. |
| Sets and disabled mod | Created QA Deck, renamed it QA Bridge and saved action 01 with color `#334C39` in its top slot. After restarting with the mod disabled, the slot showed unavailable and `wheel.ck` matched byte for byte. Re-enabling restored action and color. The chosen set survived restart. Overflow created a second page in the original set. |
| Native wheels | T opened the native tool wheel and Ctrl+F9 left it open. With Kit already open, T did not open a second wheel. Injecting `IA_MacroRadial` via `InjectInputVectorForAction` showed `BP_MacroRadialMenu_C`. This exercised Enhanced Input command injection. Physical long-press T was not tested. |
| Standalone fixture | All 145 tests passed with `uv run --offline --no-project --with lupa --with playwright python -B -m unittest discover -s tests -v`. Lua covered repeat suppression, world changes, migration of assignments/colors, write failure and mod return. Chromium checked the editor and matching page, row and slot order. |
| Controller emulation | The Lua fixture covered right stick, D-pad, shoulder-button paging, confirm and cancel. All four XInput slots returned `ERROR_DEVICE_NOT_CONNECTED`. A physical controller check remains open. |
| Environment restoration | Closed the test process and removed its installation and profile. Checksums for 248 files in the live SaveGames and mods directories matched before and after the run. |


## 0.12.1 — local edits and native saves

December 6, 2026. Update 7 build `27024100`, UE4SS `527a483b`. The player ZIP ran in a separate game copy with `-UserDir`. A probe declared profile and world `mirrored` groups and read their values through the SDK before opening the editor.

| Check | Result |
|---|---|
| First edit before a native save | The title-menu profile value `PROFILE-LOCAL` reached `local_saved`. World value `WORLD-PENDING` in native slot `_0` reached `staged_local`. Two `.ck` files appeared in `Voyage/Saved`. |
| Unsaved exit | After exiting completely, all seven test `.sav` files kept their original SHA-256. A new process read the local profile. Slot `_2` retained its default. Slot `_0` recovered `WORLD-PENDING` and staged it. |
| Manual save | The game saved slot `_0`. Both values reached `saved`. The same seven native save files remained. |
| Clean directory | Manually copied only native slot `_0` to a clean `-UserDir`, without Kit data files or `Account.sav`. Loading recovered both `PROFILE-LOCAL` and `WORLD-PENDING`. |
| Autosave | In the clean directory the game wrote `WORLD-AUTO` to native `AutoSave_0`. Loading the autosave after a full restart returned that value with `saved`. |

The checked live Steam profile saves retained their SHA-256. Steam Cloud transfer testing was excluded from the work plan and first-release acceptance. This run confirmed local writing and restoration from a native save.

All 136 automated tests passed. Additional cases covered restaging after exit, absence of a native slot, changing account/world, replica conflict choice, edits during saving and a host restart before writing. File-layer tests verified read-only slot fingerprinting and local replacement of `.ck` files.

## 0.12.0 — profile and world settings and Steam Auto-Cloud

Historical run with a dedicated profile `.sav`. From 0.12.1 onward, Kit stores local profile settings in `.ck` outside `SaveGames` and stages a profile snapshot in the world's native save.

December 6, 2026. Update 7, Steam AppID `1783560`, build `27024100`, UE4SS `527a483b`. An isolated copy used `-UserDir`. All 27 installed files matched `CaretakerKit-0.12.0-player.zip`. Archive SHA-256 from the combined working tree used in-game was `9dbc9fa1ef38b053209ef1680451c0bbe81b24582a04cee3d064f99912f6b579`. Demo Alpha, Demo Beta and the Lua acceptance probe were installed separately. The probe declared two SDK groups and logged values from `onChanged` before the editor opened.

### Confirmed in-game

| Check | Observation |
|---|---|
| Profile A and two manual slots | A new process showed `PROFILE-A` at the title screen. Slots `_0` and `_2` recovered `WORLD-A-MANUAL` and `WORLD-B-MANUAL`. Both shared the same profile value. |
| Manual save and autosave | After edits, the SDK reported `staged`. Native `RequestSaveGame` and `RequestAutoSaveGame` produced successful `OnSaveGameCompleted` events with different autosave flags. The manual slot returned `WORLD-A-MANUAL`. After a new launch, `AutoSave_0` returned `WORLD-A-AUTO`. |
| Unsaved exit | `WORLD-B-UNSAVED-EXIT` stayed `staged`. All test saves retained their pre-exit SHA-256 after a full exit. A new process loaded `WORLD-B-MANUAL`. |
| Clean directory with copied saves | Only profile A's native `.sav` files were transferred. `PROFILE-A`, both manual values and the autosave returned. Local mirrors appeared after reading. |
| Isolated profile B and two independently started worlds | Wrote a new profile file from the title menu in an empty directory before creating the first save. After restart, `PROFILE-B` applied to the new game and an early copied slot. Their `GameProgress.CreationTime` values differed. The worlds returned `NEW-WORLD-B` and `WORLD-B-MANUAL`. A and B used separate `-UserDir` directories under one authenticated Steam account. |
| Divergent profile replicas | Replacing B's test profile save with A's while retaining B's mirror produced `settings_replica_conflict`. Explicitly choosing the local copy restored `PROFILE-B` and confirmed the save write. |

The probe confirmed that manual slot names use the Steam ID and slot number, while autosaves use a separate suffix. Two copies of old progress could share `GameProgress.CreationTime`. Kit stores the world ID with its data in the save. The native validator did not classify the dedicated profile filename as a game slot.

A profile with one test setting used 2,225 bytes and its mirror used 153 bytes. In run A, manual save completion arrived about 3.0 seconds after start, and autosave completion after 3.2 seconds. Restoring from `.sav` files alone exposed world values about one second after map load. The SDK grew from 81,303 to 87,515 bytes and from 1,790 to 1,912 lines. The ZIP grew from 113,096 to 122,042 bytes.

### Steam Cloud verification status

The saves were manually copied to a clean directory. Automated tests exercise local files and a simulated game API.

Local `appcache/appinfo.vdf` for AppID `1783560` declared Windows Auto-Cloud with root `WinAppDataLocal`, path `Voyage/Saved/SaveGames/{64BitSteamID}` and nonrecursive `*.sav` matching. Historical `logs/cloud_log.txt` showed the rule operating on normal saves and `Account.sav`. Live profile files retained their original SHA-256. [Steamworks Auto-Cloud](https://partner.steamgames.com/doc/features/cloud)

### Automated tests

All 130 tests in the combined working tree passed with `uv run --offline --no-project --with lupa --with playwright python -m unittest discover -s tests -v`.

- **Storage and transport.** Profile, world and multi-mod group isolation, manual and automatic snapshot restoration, unsaved exits, request owner/revision/expiry checks, replay protection, world changes during writes, timeouts, limits and older hosts. Cases also cover rebuilding a mirror, divergence, both resolution choices, damaged files and unknown schema versions.
- **File layer.** Temporary directories and a simulated game API cover profile and HUD selection, validation of staged files, failed writes and replacements, primary file recovery, external save replacement, format, size and encoding.
- **Editor.** Chromium covers field availability, persistence status, both replica-resolution commands and retaining draft edits across a revision change.

## 0.11.0 — shortcuts in Options → Keybindings

December 6, 2026. Tested the player ZIP on an isolated Update 7 installation, Steam build `27024100`, UE4SS `527a483b`. All 25 installed files matched the final ZIP byte for byte. Archive SHA-256 `10494818442711f89b8eb76c66ac18ee8440e191b8f37c86caa4daab35564af7`. Demo Alpha (SDK 0.8.1) and Beta (SDK 0.9.0) were installed separately.

| Check | In-game observation |
|---|---|
| Native tab → Kit | Assigned F6 to Ping Alpha in Mod keybindings. Demo Alpha's Shortcuts tab in Kit showed F6. |
| Kit → native tab | Confirming F8 for the same action in Kit immediately updated the native tab. |
| Conflict and editing | Assigning F8 to the second mod showed “Already used by Ping Alpha” and preserved Beta's shortcut. Clear removed it. Reset restored Ctrl+Shift+F7. |
| Multiple modifiers and cancellation | The game selector and log recorded Ctrl+Shift+F9 for Ping Beta. Esc during recapture preserved the value. |
| Both editors open | On pause, selected F6 for Ping Beta in Keybindings. Kit opened over that row showing F6. Assigning F8 in Kit updated the same native row and showed “Mod shortcuts updated” without reopening Options. |
| Full restart | Assigned Ctrl+Shift+F7 to Alpha in the game and F8 to Beta in Kit. Both editors showed those assignments after restart. `bindings.ck` matched its pre-exit copy. One F8 in the world produced one Demo Beta `invocation=1 source=hotkey route=host`. |

All 97 tests passed. Six new cases covered two-way updates, visibility in each editor, older SDK declarations, preservation of the native list, closing the tab and changing a binding from the other editor during capture.

## 0.10.3 — key capture in the main editor

December 6, 2026. Two new browser tests reproduced the 0.10.2 failure with empty `KeyboardEvent.code`. The fixed build passed all 91 tests. The cases open the mod page dialog, confirm a binding and verify the host command. Coverage includes F6, Ctrl+Shift+F7, physical K on a Russian layout, shifted number-row keys, Tab/Esc navigation, F1 conflict and repeat suppression.

The player ZIP ran on Update 7 (`0.11.0.655540`, Steam build `27024100`, UE4SS `527a483b`). SHA-256 `fb5e7faa7dc4522c895833b2e3b733d52602f2a8f091f3f97479a74d89cb6e05`. Verified all 24 files after extraction. Demo Alpha and Beta were installed separately in the test game copy.

The main title-screen editor assigned F6 to **Ping Beta** and Ctrl+Shift+F7 to **Ping Alpha**. The host logged `settings shortcut … saved` for both. In the world, one F6 invoked Beta once through the host. Two short automated Ctrl+Shift+F7 presses produced no Alpha invocation in that session.

After full exit and relaunch, both Shortcuts tabs showed the saved assignments. `bindings.ck` was byte-identical to its pre-exit copy. F6 produced one Beta `invocation=1 source=hotkey route=host`. With brief synthetic input the game controller registered F7 and left Ctrl press and release in one frame, with no Shift event in that frame.

A physical keypress in the same session registered held left Ctrl and Shift, F7 down at 05:50:47.498 and up at 05:50:47.602. Between those events Alpha logged exactly one `invocation=1 source=hotkey route=host`. No additional call followed release. Both assignments passed the post-restart in-world check.

## 0.10.2 — SDK fixes and a separate player build

December 6, 2026. All 89 tests passed on Windows with Lua 5.4 and Chromium. Before the fixes, four new tests reproduced duplicate invocation after re-registration, a stale draft revision after conflict, lost references on a page with long IDs and a consumer named `kit` colliding with the built-in page. After the fixes, checks also covered the last image on a 24-row page, retaining unrelated edits and returning to the wheel editor.

A fifth new test built the player ZIP, checked each installed path and the embedded SDK checksum, and compared two builds byte for byte.

### Update 7 player ZIP check

December 6, 2026. Used an isolated copy of The Last Caretaker `0.11.0.655540`, Steam build `27024100`, UE4SS `527a483b` and a test profile. All 24 files matched `CaretakerKit-0.10.2-player.zip` by SHA-256. Archive SHA-256 `9cde490e0b69751eedc3b0543d3e0a7938277f9335a79ef32cab5eeff74981e5`. Compatible Demo Beta was installed separately. `Ping Beta` logs source and invocation count to UE4SS.

| Check | Result |
|---|---|
| Title and pause menus | **Mod Settings** opened Demo Beta from both screens. The host logged `HTML mod settings ready from title` and `from pause`. Clicking Open on the title screen produced one `source=menu route=host`. |
| Main editor capture | On pause, F6 and physical K were rejected as unavailable. Cancel preserved the original chord. Clear binding followed by Confirm succeeded. After a desktop exit and restart the game showed `Unassigned`. |
| F6 assignment and in-world invocation | Temporarily blocked reading `mods.html` in the test installation to exercise the fallback Unreal editor. It accepted F6 and the host logged `raw=F6 modifiers=none result=F6` and `Shortcut saved`. One press in the world produced `invocation=1 source=hotkey route=host`. |
| Full restart with F6 | Reopened the game with HTML available. The main editor showed F6 for **Ping Beta**. Two separate in-world presses produced exactly two host invocations numbered 1 and 2. `bindings.ck` matched across restart. |

This run identified a release blocker in main-editor capture. A diagnostic run changed only the test copy's error text. For F6, the browser sent `code=""`, `key="F6"`, `keyCode=117`. Physical K also had empty `code` and `keyCode=75`. The editor then relied entirely on `event.code`. All files were checked against the original archive again after diagnosis.

Short synthetic presses of the original Ctrl+Shift+F7 produced no event in this run. The single-invocation check succeeded for the player-assigned F6.

## 0.10.1 — mod list alignment

In Chromium the catalog, PNG, wide SVG and missing-icon rows retained the same title offset. The cell measured 26×26 px at a window width of 1180 px and 20×20 px at 700 px. A 320 px-wide source SVG fit inside the cell. A failed icon preserved title position.

## 0.10.0 — mod icons

Lua checked preset IDs, local files, clearing icons, file size limits, invalid paths and an older host with a new client. The SDK catalog uses the same data as the mod settings screen.

Chromium tested HTML assembled by the game adapter. SVG and PNG loaded in `img`, and a damaged SVG disappeared. SVG scripts did not execute and external images were not requested. At 1180 and 700 px, rows without icons kept their spacing, alignment and pointer selection. The game ships CEF/Chromium 128. The separate rendering check used Chromium 158.

The `paint` SVG path used 213 bytes. Rasterized at 48×48 px, the same shape took 266 bytes as lossless WebP and 577 bytes as optimized PNG. A catalog selection transmits only its ID in the mod declaration.

## 0.9.0 — import and background write acknowledgement

Checks covered editing INI while preserving unknown keys, comments, BOM and CRLF, rejecting duplicate editable keys, reading back a custom codec's output and restarting after import. The original INI and an existing JSON remained intact. Isolated Lua states checked deferred acknowledgement, an older host and a reply after timeout. Chromium checked save progress and draft retention on error.

An end-to-end PaintManager fixture used the real queue controller and a test store. The host received success after writing, while the window showed its preview earlier. Queue tests covered cancellation on context changes and write failure. PaintManager's persistent-settings bridge targets build `25982825`. Its name toggle lasts until game exit on Update 7.

## 0.8.0 — typed settings

December 4, 2026. Windows Lua 5.4 tests covered standalone JSON reads and writes, persisted `false`, zero and empty strings, a prior copy after interrupted writes, write failure, damaged files and newer schema versions. Isolated Lua states tested transport. Two edited fields used one storage call and stale revisions were rejected. Chromium checked stored values, per-field reset and reassembly of long drafts without altering text.

In an isolated Update 7 installation (`0.11.0.655540`, Steam build `27024100`, UE4SS `527a483b`), three mods confirmed settings commands through the game service. Alpha read prepared JSON and wrote three fields. SharkLure received target `body` and level `400`. Ship Net Automation read existing `debug_enabled=true` and wrote `debug_enabled=false` to the same `settings.ini` through its handler. After a cold start with Kit disabled, Alpha and Ship Net Automation read the edited values. The game editor did not open on that installation. Browser form checks and in-game transport checks were run separately.

## 0.5.0 — dragging actions in the editor

Chromium and the Lua game handler exercised 4/8/12 slots, including at 75% and 125% scaling. Mouse cases swapped occupied slots, moved into an empty slot, assigned from and returned to the tray, and dragged from callouts. Other cases covered Esc, dropping over the center, and opening the editor with a click. Assignments matched after rereading `wheel.ck`. Lua also checked stale commands and disk write failure.

## 0.4.1 — empty slots

Chromium checked the wheel and editor with 4, 8 and 12 slots, including a fully empty layout and one action in the last slot. Empty sectors had no callouts. Clicking an empty sector opened its numbered assignment in the editor. Lua accepted the geometry and associated each callout with its slot for all 4,368 occupancy combinations.

## 0.4.0 — fullscreen mouse selection

Chromium checked 4/8/12-slot layouts at five window sizes, including 2560×1600 with HUD scale 1.481. Visible text coordinates went to the Lua game handler. Both modes were checked for every label, including labels in a different slot's sector, plus the center, edges and corners. At 1920×1080, the distance between the top and bottom wheel ticks was 1,073 pixels.

Lua tests checked that gameplay input stayed blocked while the mouse button was held, release dispatched the assigned action once, and cancellation discarded pending commands. Additional checks loaded old layouts and persisted the new mouse mode.

## 0.3.0 — quick-action wheel

Standalone tests used separate Lua states for host and mods. They covered layout saving and restoration, resizing, late registration, editor commands, sector selection, cancellation and a single invocation. Chromium compared the 880×370 wheel region against the approved mockup using identical data. Pixel comparisons matched for 4, 8 and 12 slots.

At this version, the first embedded browser display, input capture and return, stick selection while holding F1, opening the selected mod window and actual HUD scaling still needed an Update 7 run. No game was launched for this build.

## In-game checks for 0.1.0

December 3, 2026, San Diego time. Steam Update 7, game version `0.11.0.655540`, build `27024100`, UE4SS `527a483b`. The Steam manifest confirmed the build and `UE4SS.log` confirmed the loader revision. Runs used a temporary `-UserDir` profile.

## Game observations

| Scenario | Observation |
|---|---|
| Title screen | The native `ModsBtn` was hidden. The custom Mods entry opened Alpha and Beta. Clicking each button once gave `invocation=1 source=menu route=host` and host `menu result: ok`. Back closed the panel and the title menu still accepted input. |
| Loaded game | **Esc → Mods** opened the same panel. Each click increased that mod's count by one on pause. Closing the pause menu removed the panel. |
| Hosted shortcuts | After returning to the character, separate `Ctrl+Shift+F6` and `Ctrl+Shift+F7` presses each produced one `source=hotkey route=host` in the corresponding demo. |
| Standalone and late startup | Used the archived client and demo builds. A temporary wrapper delayed the original host `main.lua` until signalled. Beta logged `invocation=1 source=hotkey route=local` before both clients negotiated protocol 1. The next recognized Beta chord produced `invocation=2 source=hotkey route=host`. Clicking **Ping Beta** on pause produced `invocation=3 source=menu route=host` and `menu result: ok`. |

Some short synthetic presses produced no `Win32Async` events. The single-invocation result covers recognized presses, cross-checked against log counters. [UE4SS Win32Async input polling](https://github.com/UE4SS-RE/RE-UE4SS/blob/527a483b/deps/first/Input/src/Platform/Win32AsyncInputSource.cpp)

Loading a world exposed two adapter issues. After travel it needed fresh button-class references. The root of `BP_VoyageInGameMenu` was an `InvalidationBox`, so the shared pause panel uses its own viewport widget. After both fixes, entering the panel and invoking actions on pause passed the repeat run.

## Automated coverage for 0.1.0

Ten tests with independent Lua 5.4 states covered loading the standalone file, an absent/late host, mixed versions, unknown fields, incompatible or invalid replies, owner conflicts, menu dispatch, timeout, rebinding, clearing a shortcut, session changes, consumer unload and stale-command rejection. Mixed-version cases used synthetic host/client configurations.

## In-game checks still open at 0.1.0

- Holding a chord during route handoff, changing window focus, keyboard and controller navigation, and UE4SS hot reload.
- The Mod Settings entry in the native catalog on a build that displays the native Mods button.
- Live rebind and clear. In this prototype `Service:assign` was available to the service and tests. The in-game editor and persistent bindings followed in later versions.
