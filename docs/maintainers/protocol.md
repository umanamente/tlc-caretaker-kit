# Caretaker Kit wire protocol

UE4SS shared strings under `CaretakerKit/1/…` use the bootstrap format identified by the prefix. Peers negotiate the working protocol separately. Snapshots are limited to 32 KiB and 128 fields. Text lengths count bytes. Readers treat incoming strings as data and never evaluate them as Lua.

| Record | Writer and contents |
|---|---|
| `host` | The host advertises its version, session, working protocols and last publication time. |
| `missing-host-owner` | The install button owner publishes `owner`, `time` and `clientVersion`. The last field is absent on legacy clients. |
| `missing-host-preference` | The current owner writes `collapsed=1` or `collapsed=0` on user input. This session value outlives ownership changes and takes precedence over the local JSON file. |
| `roster`, `client/<modId>` | The client publishes ID ownership, timestamp, target session, snapshot revision, mod/SDK versions, protocols, SDK capabilities in `features`, and action/page descriptions. Since SDK 0.11.0, optional `modName` and `requested` carry its public name and requested capabilities. |
| `welcome/<modId>` | The host confirms owner and revision, selects the highest common protocol, and returns shared capabilities, host version, recommended client version and routes. An incompatible client retains standalone input. |
| `press/<modId>`, `grant/<modId>` | The client requests a key grant. The host checks the action generation and current binding. A reply matching the session, owner and sequence permits one invocation. |
| `command/<modId>`, `result/<modId>` | The host routes a menu invocation to its owner. The client replies with the same sequence, including on refusal or a handler exception. |
| `overrides` | Host assignments for this process. `bindings.ck` carries them across restarts. An empty string explicitly clears a binding. An absent field selects the author's default. |

When no host is live, the first client waits five seconds and checks that `CaretakerKit/Scripts/main.lua` is missing. A newer SDK can take over a live button immediately. Compare major, minor and patch as numbers. A tie keeps the current owner. A missing version ranks below all versioned clients. Verify the new token before removing existing markers. Older clients already check the token before handling clicks and release their hooks after a takeover. When only legacy clients remain, they display their original button.

The owner lists registrations from its own copy first, then reads matching live `client/<modId>` records from the roster. It uses the published name or the ID. The player can inspect the list without launching a browser. On an explicit toggle the SDK saves `collapsed` in `%LOCALAPPDATA%/CaretakerKit/host/install-notice.json` using the local JSON adapter. This works before a world loads. The list's open state is local to its menu.

In `a.<actionId>`, `show` controls shortcut visibility in Kit and `showGame` controls visibility on the native Keybindings tab. Both accept `0` or `1`. If `showGame` is absent it inherits `show`. Both editors call `Service:assign`, which persists the player's choice and updates the route in `welcome/<modId>`.

Registration and dispatch run on the game thread. The asynchronous `RegisterKeyBind` callback queues local events. Per consumer, each direction permits one outstanding request and a bounded queue. Commands include the registration generation. A new owner or session ignores old commands. An unknown outcome times out after three seconds. Automatic replay could repeat an action that already ran. The heartbeat refreshes every second and expires after five seconds.

The target UE4SS configuration uses `LoopInGameThreadWithDelay` with `EngineTick`. The loader guards `RegisterKeyBind` and game-thread queues with the same Lua mutex. Cross-mod delivery and timers depend on that revision's behavior. [UE4SS shared variables](https://github.com/UE4SS-RE/RE-UE4SS/blob/527a483b/UE4SS/src/LuaType/LuaModRef.cpp) · [UE4SS timers and keys](https://github.com/UE4SS-RE/RE-UE4SS/blob/527a483b/UE4SS/src/Mod/LuaMod.cpp)

The client registers the author's physical shortcut at load. For ordinary overrides, peers negotiate `bindings.1.controllerKeys`. The client reads new key edges through `PlayerController` on the game thread and uses the same `press` queue. Restoring the original chord reactivates its UE4SS handler. Overrides belong to the Kit installation.

For punctuation, keypad and lock key overrides outside the released client's controller table, the host keeps the actual chord in its binding model and sends an empty chord in the welcome route. This suspends the client's physical handler. The host rejects obsolete press grants, requires a released key after a route or input-context change and samples only during active gameplay. A matching edge uses the existing `quickMenu` command with the current owner, session and action generation. The host drops the edge if the command channel is busy. It never delays or replays the press. The game thread checks the client's action context and `canRun` as usual.

When the selected chord matches the registered default, the host returns the exact original spelling and leaves sampling to the client. The native selector, the settings dialog and the quick-action opening key use the same canonical names. The F1 reservation follows the current wheel binding. Test a rebind with an unchanged client, a held key across a menu, a busy channel, a clear, a restart and a default restore.

Additive fields keep the format. New capabilities negotiate independently. Changing an existing call's meaning requires a new major version. The host publishes protocol 1.

`ui.1.buttonLabels`, `ui.1.buttonHints` and `ui.1.actionConfirmation` add `b.<actionId>`, `h.<actionId>` and `c.<actionId>` alongside `a.<actionId>` in client snapshots and `preview-actions/<modId>`. The SDK samples the dynamic caption once per second and resolves its most recent reference again during a language preview. If the snapshot exceeds the size limit, the client retries without optional text. The action's `confirm=1` flag remains mandatory. Without a custom question, the player confirms the action name.

The menu includes the confirmed owner and action generation in the action request. A combined settings write carries the same stamp after the action ID, separated by `@`. Validate it before the write and preserve it through resume and command dispatch. A menu confirmation only applies to that registration and command. The SDK ignores menu approval on other routes.

The gameplay prompt holds a short shared `action-confirmation` lease across SDK copies. Each frame it checks the controller, pawn, binding, action, session and time. A neutral frame precedes the Enter or A press and release. A quick-menu command returns `confirmation_pending` until the SDK sends the final result for the same sequence. The prompt expires after ten seconds and the host allows fifteen seconds for the round trip. Hotkeys and local calls use the same SDK guard without a command.

`settings.2.fields` adds typed choice lists, editor metadata and help to the existing preference snapshots. Large choice lists use 48 options per record at `preferences/<mod>/<group>/<field>/<page>`. The host checks owner, group generation, text revision and expected count before exposing the group. A language preview uses the settings command queue and a separate `preview/` namespace. Every projection carries its session and sequence. Previewing reads the catalogs without calling storage adapters or listeners.

`settings.2.sliderInput` adds `stops`, a comma-separated list of numbers, and `editable="1"` to the field record of a range slider. Without this capability the client publishes such a field with `widget="input"`.

With `settings.1.define`, client fields `s.<groupId>` reference `preferences/<modId>/<groupId>` snapshots by group generation and revision. The host checks both and the owner. Snapshots carry descriptions, status and current field values. A command with `group` and `changes` uses the action request/reply queue. The client validates session, owner, generation and base revision, reads the source, applies changed fields in one storage call and reads back the result. Groups from multiple owners in one window acknowledge their writes independently.

`settings.1.async` adds intermediate `settings_pending` with the same sequence. The host waits up to 30 seconds from dispatch and the editor displays progress. Completion updates the same record while session, owner and sequence match. New hosts accept synchronous forms from older clients. Clients publish asynchronous forms only after negotiating the capability.

### Save-backed settings

`settings.1.scoped` adds `scope`, `storage` and `persistence` to the `preferences` snapshot. The SDK validates the schema and values. The host handles game files and world transitions. Older clients continue publishing their previous snapshots.

| Record | Purpose |
|---|---|
| `save-state/<modId>/<groupId>` | The host publishes session, owner, registration generation, snapshot revision (`stamp`), availability, persistence status and group JSON. On a profile conflict it also includes the local replica JSON. |
| `save-request/<modId>/<groupId>` | The SDK sends the agreed revision and new JSON, or a choice of `save` or `local`. Requests carry a sequence and dispatch time. |
| `save-reply/<modId>/<groupId>` | The host publishes the current snapshot before acknowledging. The SDK checks session, sequence, owner and generation. |

The host refreshes snapshots before processing menu commands, checks the revision and backing source before writing, and revokes world snapshots on map change. It resolves the 17-digit Steam ID using `VoyageSaveGame.GetSaveGameUserId` for `VoyageGameInstance.GetPrimaryPlayer`.

In the native `PersistentHUDData` map, `CaretakerKit.Settings` holds world data and `CaretakerKit.Profile` holds the account snapshot at save time. The host changes only these two in-memory strings. The game serializes and writes the `.sav`. Local profile and world mirror files use `CaretakerKit.<SteamID>.<scope>.ck` in the parent of `SaveGames`. The host compares the bytes read before replacement and keeps one `.bak`. An older local profile mirror can supply the initial values.

For the first mirrored edit in a world without an ID, Kit checks the native load route and the current account's slot name. The fingerprint uses that name, file size and samples from both ends. Once written to a native save, the world ID connects subsequent snapshots. A brand-new world becomes identifiable after its first native save.

Format 1 keys groups by `<modId>/<groupId>` and stores revision ID, parent revision and group JSON. A pending local world edit also records its base revision. On load, Kit checks its lineage against the native slot before replay. Save start captures both scope strings. Successful completion confirms that specific snapshot and clears its pending marker. The local profile applies across worlds on the same account. A save snapshot restores a missing profile on a fresh install. Divergent mirrored replicas require an explicit choice.

The native save carries the profile snapshot and world data. The Kit mirror lives outside `SaveGames`. [Profile and world settings](../players/installation.md#profile-and-world-settings)

With `ui.1.modIcons`, a mod declares `iconPreset` or `iconRevision`. Presets use a catalog ID. For a file, the SDK publishes `mod-icon/<modId>` with owner, revision and image URL. The host checks owner and revision. Source files are limited to 8 KiB. Each mod transfers its image once and the UI renders it in an `img` element.

With `ui.1.modCategories`, a mod declares `category` and, for its own category, `categoryLabel`. `subcategory` and `subcategoryLabel` add one nested level. IDs are lower case. The host passes them to the settings page, which resolves built-in IDs from `UI/mod_categories.json`. The SDK drops these fields first, along with `modName` and `requested`, when a record exceeds the size limit.

The settings page owns the format of the player's list layout. It sends the layout as JSON text in a `modlist` command, and the host stores that text in `modlist.ck` without reading it. The host returns the text with the first model after each page load. Category IDs that start with an underscore belong to Kit and the player. Keep built-in category IDs stable, since both mods and saved layouts refer to them.

A settings retry queues a command for the advertised owner and group generation with `refresh=1`, the current revision and an empty encoded changes record. SDK 0.12.1 re-reads the group. Earlier settings clients run their normal preflight read with an empty delta. The host publishes recovered values through the usual group revision. With `settings.2.pausePolling`, the host sends `refresh=pause` without changes. The SDK checks the owner, generation, revision and write state, then publishes `settings_polling_paused`. That status suspends the group's provider reads and host-backed save snapshots. Retry releases the pause for the same registration.
