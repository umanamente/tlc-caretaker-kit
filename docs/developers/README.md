# Develop a mod with Caretaker Kit

The Kit host adds shared mod settings, shortcuts and quick actions. SDK **1.2.0** is the private Lua client you ship with your mod. One consumer package serves players with UE4SS alone and players who also install the host.

Download `CaretakerKit-SDK-*.zip` under **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). Every host release includes the current SDK, including releases that only update the player interface.

## API

| I want to… | Start here |
|---|---|
| Run a mod from the ZIP and check one input | [Quick start with Demo Beta](quick-start.md) |
| Copy a finished mod, edit an INI or reuse a storage adapter | [Example files and expected results](examples.md) |
| Connect an existing shortcut, window and settings store | [Migration guide](migration.md) |
| Look up a method, feature or return value | [SDK API reference](api.md) · [Settings, storage and INI reference](settings-api.md) |
| Give an AI agent an integration task | [Consumer workflow and ready-to-use prompt](ai-integration.md) |
| Diagnose a missing action or failed write | [Troubleshooting](troubleshooting.md) |

The recipes below cover forms, storage and visual assets in more detail. [SDK distribution and license instructions](../../sdk/README.md)

## Compatibility report

Players can enable **Debug** in Mod Settings and copy a report from **Caretaker Kit → Compatibility**. Since SDK 0.11.0, the client sends public `modName` and feature requests. If the name is absent, Kit uses a page heading or mod ID. Declaring an action, setting or UI element, or subscribing through `whenAvailable`, records feature use. Calling `supports` alone only queries availability.

A recommendation to the author means Kit offers a requested feature that the embedded SDK lacks. Replace the whole private `CaretakerKitClient.lua` and test with Kit installed and in standalone mode. A player recommendation means the SDK requests a feature missing from their host. The recommended SDK version is informational. The negotiated protocol and capabilities determine the working route.

## Settings

A host with `settings/1/define` presents fields in declaration order. Session, local file and adapter settings work standalone. Profile and world groups receive their values from the host.

```lua
local prefs = assert(mod.settings.define("display", {
    label = "Display",
    schemaVersion = 1,
    fields = {
        { id = "enabled", label = "Enabled", type = "boolean", default = true },
        { id = "scale", label = "Scale", type = "number", default = 1, min = 0.5, max = 2, step = 0.25 },
    },
}))

local function update()
    local enabled, status = prefs:get("enabled")
    if status == "ready" then
        print("Display enabled: " .. tostring(enabled) .. "\n")
    end
end
assert(prefs:onChanged(update))
update()
```

Existing `type = "enum"` declarations take `options` as `{id, label}` pairs. Existing `boolean`, `number`, `string`, `hint`, `unit`, `restart` and `legacyAction` declarations continue to work. Use the previous action ID in `legacyAction` to replace its row in the editor.

### Reporting unavailable settings

For a custom storage provider, return `nil, reason` from `read()` while the group is unavailable. Put independently available fields in separate settings groups. Return the actual values and revision when ready. Kit 0.14 displays one notice per visible group and keeps available groups editable.

| Reason | When to return it |
| --- | --- |
| `settings_requires_world` | This group needs a loaded world. |
| `settings_waiting_account` | The game is still resolving the active account. |
| `settings_loading` | Another prerequisite is temporarily pending. |
| `settings_account_unavailable` | The attempt to identify the account failed. |
| `settings_read_failed`, `settings_invalid_file` | Storage could not be read or its contents are invalid. |
| `settings_provider_error` | The mod failed to supply the group. SDK 0.12.1 also reports this when a read callback throws. |

**Retry** requests a fresh read of the group. Make `read()` safe to call repeatedly. A provider that caches a transient failure needs to recheck its source so the new read can recover. The report contains the group ID, versions, menu context and a predefined code. Keep paths and exception details in the mod's own log.

Kit 0.15 and SDK 0.13 negotiate `settings.2.pausePolling`. **Stop waiting** suspends the selected group's provider reads, including calls through `prefs:reload()`. Other groups continue polling. If your mod prepares data outside the provider on its own timer, check `prefs:isPollingPaused()` before that work. A paused handle reports `settings_polling_paused` until **Retry** resumes polling. The pause belongs to the current group registration and survives closing the editor and changing worlds.

### Field domains and controls

SDK 0.12.0 and Kit 0.13.0 negotiate `settings.2.fields`. The value type, allowed values and control can be chosen independently.

```lua
local L = assert(mod.i18n.define({
    sourceLocale = "en",
    catalogs = {
        en = {radius = "Scan radius", short = "Distance from the ship.",
              help = "Choose a **distance**.\n- The default is 35 metres.",
              language = "Language", ["language.auto"] = "Follow game language"},
        ru = {radius = "Радиус поиска", short = "Расстояние от корабля.",
              help = "Выберите **расстояние**.\n- По умолчанию 35 метров.",
              language = "Язык", ["language.auto"] = "Как в игре"},
    },
    names = {en = "English", ru = "Русский"},
    picker = {widget = "segments"},
}))

local scan = assert(mod.settings.define("scan", {
    label = L:key("radius"),
    fields = {{
        id = "radius", valueType = "integer", default = 35,
        domain = {kind = "choices", values = {35, 40, 45, 50}},
        ui = {widget = "slider"}, unit = "meter",
        label = L:key("radius"), shortDescription = L:key("short"), description = L:key("help"),
    }},
}))
```

| Value and domain | Controls | Declaration |
| --- | --- | --- |
| Boolean | Toggle | `valueType="boolean"` |
| Number or integer, free or bounded | Numeric input, bounded slider | `domain={kind="range",min=0,max=100,step=5}`. Each constraint is optional for numeric input. A range slider needs both bounds. Add `editable=true` to `ui` for a typed value and `stops={...}` for convenient positions. [Sliders with typed values](settings-api.md#sliders-with-typed-values) |
| Typed choices | Dropdown, segmented buttons, numeric stepped slider | `domain={kind="choices",values=...}` and `ui={widget="select"}`, `"segments"` or `"slider"`. Use scalar values or `{value=...,label=...}` entries. A discrete slider has one position per option. Up to eight options also get captions under the stops. When the captions would touch, Kit gives the slider the whole row, then hides the ones that still do not fit. The current choice is always shown beside the slider. Keep captions short. |
| Several string choices | Checkboxes | Set `multiple=true`, use a table of IDs for the default and `ui={widget="checkboxes"}`. The SDK getter returns a table in declaration order. Storage adapters receive comma-separated IDs. |
| String | Single-line input, textarea, RGB color picker, positive count or “All” | Use `"input"`, `"textarea"`, `"color"` or `"quantity"`. Colors use `#RRGGBB`. Quantity values are strings. |

An omitted widget uses the standard editor for its domain. Numeric choice values stay numeric in callbacks and storage. Catalogs with more than 12 choices are transmitted in pages. Existing group, value and transport byte limits still apply. On earlier hosts, the SDK projects basic controls and validates writes against the full schema.

For extra checks, return `true` or `false, message` from `field.validate(value, proposed)` or `group.validate(proposed)`. The SDK checks the entire proposed group before calling the storage writer. A localizable message can be an `L:key(...)` reference. When tightening a domain, supply `acceptStored = function(value) ... end` for specific valid historical values. They survive reads and unrelated edits. New selections use the current domain.

`shortDescription` appears below the label. The optional `description` opens on hover, focus or click and supports paragraphs, list lines starting with `- `, **bold** and inline code. HTML is displayed literally. Units appear beside values. The return-arrow icon shows the default on hover and reserves its space when the value is already at its default.

A field or action may declare `tags={"debug"}` for development tools or `tags={"cheat"}` for gameplay advantages. Players enable these categories in the global filters. Every tag on a row must be enabled for it to appear. Set `alwaysVisible = true` on a field to keep it visible with its tag icons regardless of these filters. Each hidden field contributes once to each disabled tag that hides it. Additional stable tag IDs get their own filter. For example, a mod can use `experimental` for features being tested.

### Mod translations

Pass one dictionary or lookup function per locale in `catalogs`. Lookup functions take a message key and may return nil for missing entries. Use `L:key(key, fallback)` anywhere a field, option, unit, action or group accepts display text. Plain strings also work. The game-language detector tries the regional tag, then its parent tags. `aliases` maps additional lower-case tags to supported locales. Missing translations fall back to English and then the author's source locale.

With several catalogs the SDK adds a language preference automatically. Select `picker={widget="select"}` for a dropdown or `"segments"` for buttons. The default preference follows the game. Set `picker=false` to follow the game without a selector. To reuse an existing preference, use `picker={bind="display.uiLanguage",widget="segments",autoKey="my.auto"}` before declaring the `display` group. A language edit previews the translated form before OK. Revert restores the saved language and clears the form's drafts.

The default per-mod, per-group file is `%LOCALAPPDATA%/CaretakerKit/mods/<modId>/<groupId>.json`. Uppercase ID characters are encoded to distinguish Windows filenames. Format v1 contains `schemaVersion` and scalar fields. Writes preserve unknown scalar keys. Invalid documents and unknown versions produce errors. Choose `storage = "session"` for in-memory values.

For an existing store, pass a table with two synchronous methods in `storage`. `read()` returns current values and an optional stable source revision. `apply(changes, sourceRevision)` receives only changed keys, including `false`, and returns `true` after saving or `nil, reason`. Make the result visible to `read()` before returning success. A mod-owned memory snapshot is a valid source. The SDK rereads before writing and when refreshing the form. Return `nil, reason` for unavailable data. Menu calls arrive on the game thread.

`prefs:get(key)` returns value and load status. `prefs:set(key, value)` and `prefs:apply(changes)` use the same validation and write path as the menu. `prefs:reload()` rereads and publishes changes. `prefs:onChanged(fn)` notifies on subsequent changes of value, revision or status.

### Steam profile and world saves

Loading a copied native save can restore its embedded settings. Steam Cloud transfer remains unverified. Negotiating `settings/1/scoped` means the host supports profile and world storage.

SDK 0.10.0 and host 0.12.1 support `settings/1/scoped`. Set `save` or `mirrored` and one scope for the whole group. Declare separate groups for account-wide and world-specific values.

```lua
local profile = assert(mod.settings.define("preferences", {
    label = "Profile",
    scope = "profile",
    storage = "mirrored",
    fields = {{ id = "language", label = "Language", type = "string", default = "en" }},
}))

local world = assert(mod.settings.define("construction", {
    label = "World",
    scope = "world",
    storage = "mirrored",
    fields = {{ id = "snap", label = "Snap to grid", type = "boolean", default = true }},
}))

local function updateWorld()
    local snap, status = world:get("snap")
    if status == "ready" then
        -- Apply snap to the current world.
    end
end
assert(world:onChanged(updateWorld))
updateWorld()
```

Profile data becomes available after identifying the primary local player. Both policies write profile edits immediately to a local `.ck` outside `SaveGames` and stage a snapshot in the current world for its next native save. On a fresh install, a native save containing that snapshot can restore the local profile.

For world groups, `save` uses only the native save. `mirrored` writes locally first and stages the edit for the next native save. After an unsaved exit, loading the matching world stages it again. A native slot fingerprint identifies a world without a stored ID. Until a new world has such an anchor, `mirrored` returns `settings_world_anchor`. Restoration runs before the editor opens. During world transitions the SDK returns defaults with `settings_loading`. Apply values on `ready`.

`prefs:apply(changes, nil, callback)` returns `"pending"` when the request is submitted. Acknowledgement means a local write for profile or mirrored data, or an in-memory world write for world-only `save`. `prefs:persistence()` returns status and scope. `local_saved` means written locally, `staged_local` also means staged for a native save, `staged` means in memory only, and `saved` means confirmed written to or read from a save. Other statuses include `default`, `save_failed` and `mirror_error`.

On `settings_replica_conflict` with `mirrored`, call `prefs:resolve("save", callback)` to choose loaded data or `prefs:resolve("local", callback)` for the local replica. The SDK validates local values against the schema. After a pending edit is confirmed, loading an older slot restores that slot's own snapshot.

Group JSON is limited to 8 KiB. Profile and world each have a separate 32 KiB aggregate limit including metadata. Existing `session`, local JSON, `settingsFile` and external adapters retain their behavior. To migrate, read the old source and explicitly submit validated values with `apply` after the new scope becomes available.

### Existing files and one-time import

If your mod lacks read/write methods, pass `client.settingsFile(path, codec)` as storage. Implement `decode(bytes) → values, document` and `encode(changes, document, values) → bytes`. The codec gets `document` back unchanged. For a missing file, `decode("")` can return an empty document. The client limits files to 32 KiB, checks the original revision, reads back new values and publishes the prepared file with a backup.

INI support ships separately in `SDK/CaretakerKitIni.lua`. Copy it alongside the private SDK when using INI.

```lua
local ini = require("my_mod.vendor.CaretakerKitIni")
local legacy = assert(client.settingsFile(configPath, assert(ini.codec({
    enabled = { key = "debug_enabled", type = "boolean" },
    scale = { section = "Display", key = "Scale", type = "number" },
}))))
```

To keep using that file, set `storage = legacy`. The codec edits mapped keys and preserves sections, comments, BOM and existing line endings. Section and key lookup is case-insensitive. Booleans, numbers and single-line strings are supported. Duplicate editable keys produce an error and leave the source intact. Supply a custom codec for a different INI dialect.

To migrate to default JSON storage, set `importFrom`. The loader calls it only if both the JSON and its backup are absent. The example takes field IDs from the INI mapping.

```lua
importFrom = function()
    local values, revision = legacy.read()
    if not values then return nil, revision end
    if revision == "" then return nil, "missing" end
    return values
end
```

Return `nil, "missing"` if the old file is absent. A table means the source was read, even if all values equal their defaults. The client validates fields and creates JSON once. The original remains available for rollback. An import error or a corrupt destination leaves the source intact.

### Asynchronous writes

With `async = true`, `storage.apply(changes, sourceRevision, complete)` may return `"pending"`. Call `complete(true)` after writing or `complete(nil, reason)` on failure or cancellation. Complete on the game thread once `read()` exposes the acknowledged result. The client rejects concurrent edits to that group during a write. The host waits up to 30 seconds from dispatch and reports an unknown outcome on timeout. The mod remains responsible for finishing an accepted operation.

Asynchronous forms require `settings/1/async`. Synchronous forms keep using `settings/1/define`. When calling locally, pass a callback to `prefs:apply(changes, nil, complete)` for a deferred result. A synchronous call returns its result directly.

## Mod icons in the settings list

Call `mod.ui.setIcon` after `connect`. It applies to the whole mod. Action rows and the F1 wheel have separate appearance options.

```lua
assert(mod.ui.setIcon("inventory"))
```

The development archive lists built-in icons and IDs in `SDK/CaretakerKit-IconCatalog.html`. An unset or unknown ID, or a failed image load, produces an outline ring while preserving title alignment.

Place custom icons under the mod directory, for example `Mods/MyMod/UI/settings.svg`.

```lua
assert(mod.ui.setIcon({ file = "UI/settings.svg" }))
```

Use UTF-8 SVG, PNG, WebP or JPEG, up to 8 KiB per file. A square SVG `viewBox` such as `0 0 24 24` works well. For raster icons, 48×48 or 64×64 pixels usually suffice. The SDK sends an image and the UI fits it proportionally into a 22×22 px cell, or 20×20 px on narrow screens. The mod name supplies the accessible button label. [SVG image mode](https://www.w3.org/TR/SVG/latest/conform.html#secure-animated-mode)

Support is negotiated as `ui/1/modIcons`. Older hosts still display pages and actions. When supporting an older embedded SDK, check for `mod.ui.setIcon` before calling it.

## Mod categories in the settings list

Call `mod.ui.setCategory` after `connect` to suggest where the mod appears in the Mod Settings list. Kit translates the headings of its built-in categories. Choose one of them when it fits, so mods by different authors share a heading.

```lua
if mod.ui.setCategory then assert(mod.ui.setCategory("power")) end
```

| ID | English heading | Typical mods |
|---|---|---|
| `interface` | Interface & HUD | HUD panels, markers, radars, maps |
| `character` | Character & skills | Movement, health, skills, camera, clothing |
| `inventory` | Inventory & storage | Stack sizes, storage, hauling, sorting |
| `crafting` | Crafting & production | Recipes, fabricators, production, recycling |
| `building` | Building | Build grids, placement, structures, decoration |
| `power` | Generators & batteries | Generators, turbines, batteries, charging |
| `wiring` | Cables & sockets | Cables, sockets, extenders, wireless links |
| `fluids` | Fluids & heating | Pumps, tanks, water, fuel, heaters |
| `ship` | Ship | Autopilot, hull, mooring, winches, cranes |
| `transport` | Transport & portals | Rockets, small vehicles, portals, teleports |
| `salvage` | Salvage & fishing | Nets, fishing, loot, resources |
| `creatures` | Creatures & companions | Sea life, drones, robots, pets |
| `weapons` | Weapons & defense | Weapons, turrets, mines, armor |
| `world` | World & weather | Weather, day and night, locations |
| `visuals` | Graphics & sound | Paint, textures, lighting, sound |
| `tools` | Tools & cheats | Developer menus, item spawners, utilities |

For a group of your own mods, pass a stable ID and a label. Mods with the same ID share the category even when their authors differ, so start the ID with your author name. IDs ignore case. The label accepts text up to 160 bytes or a `mod.i18n` key. Use the same label in each mod.

```lua
assert(mod.ui.setCategory({ id = "author.mods", label = "Author's Mods" }))
```

An optional second argument places the mod in a nested category, inside a built-in one or your own. Kit supports one nested level.

```lua
assert(mod.ui.setCategory("wiring", { id = "author.sockets", label = "Longer sockets" }))
```

`mod.ui.setCategory(nil)` clears the suggestion. A mod without a category, or with a built-in ID this Kit does not know, appears under **Uncategorized**. The category is a starting point: players can move and reorder mods, rename categories and add their own. Kit keeps a player's placement when you change the suggestion. Set `modName` in `connect` for the name shown in the list.

Support is negotiated as `ui/1/modCategories`. Older hosts show the mod in a plain list. When supporting an embedded SDK without this call, check for `mod.ui.setCategory` first, as in the first example.

## Images in settings rows

Place PNG, JPEG or WebP under the mod directory, such as `Mods/MyMod/UI/collection.webp`. Pass a path relative to that directory to `ui.image`. Supply short alt text for an informative image and an empty string for a decorative one.

```lua
local picture, reason = mod.ui.image("UI/collection.webp", "Paint samples in the collection")
if reason then print("Caretaker Kit image: " .. reason .. "\n") end

assert(mod.ui.registerPage("main", {
    label = "My Mod",
    buttons = {
        { action = openCollection, image = picture },
        toggleNames,
    },
}))
```

Only the `openCollection` row receives the example image. Files may be up to 18 KiB. Encoded images and alt text share a 32 KiB budget per page. Query support with `mod:supports("ui", 1, "rowImages")`. Older hosts render the page with ordinary buttons.

## Quick-action slots

```lua
assert(mod.quickMenu.offer(action, {
    text = "NET",
    background = "#5C452B",
    foreground = "#FFE1A7",
    direction = "E",
}))
```

The `label` from `actions.register` appears at the end of a callout. Use `text` for up to four Unicode characters inside the slot. Supply a cooked Unreal texture in `icon`, for example `/Game/MyMod/UI/T_Net.T_Net`. Include text as fallback if the texture fails to load. Without explicit text the framework uses initials from the label. Background and foreground accept separate `#RRGGBB` values. The player can override the background.

For initial placement, `direction` accepts `N`, `NE`, `E`, `SE`, `S`, `SW`, `W` or `NW`. An occupied position falls back to a free slot. Set `defaultPinned = false` to let the player add the offer from the catalog. Assignments use the stable mod/action ID pair and survive restarts and temporary mod removal. Appearance negotiates as `quickMenu/1/appearance`. Calls without options remain compatible with early SDK versions.

Test the same mod archive with and without Kit installed. For optional features, call `supports` or register `whenAvailable`. Use the client version for diagnostics and negotiated capabilities to decide which calls to make.
