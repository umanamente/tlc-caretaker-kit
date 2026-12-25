# Settings and storage API

Use `mod.settings.define(id, spec)` to declare an ordered group. It returns a settings registration or `nil, reason`. It performs an initial read. A valid handle can exist while its data is loading or unavailable. Read both results from `get`. [Working INI group](../../demos/BeaconLog/Scripts/beacon_log/settings.lua) · [Advanced examples](examples.md) · [Lifecycle and capabilities](api.md)

## Group and field declarations

| Group option | Contract |
|---|---|
| `label`, `fields` | Required heading and ordered array with 1–24 fields. Limit of eight groups per mod, including an automatically created language group. |
| `schemaVersion` | Positive integer, default 1. A JSON document with a different schema version reports `settings_schema_version`. Supply an explicit migration when changing the stored format. |
| `storage`, `scope` | Omitted or `"local"` gives per-user JSON. `"session"` uses memory. A table supplies a custom reader/writer. `"save"` and `"mirrored"` require `scope="profile"` or `"world"`. Other stores omit `scope`. |
| `async` | Set true for a custom provider that can return `"pending"`. Scoped stores already support deferred writes. |
| `importFrom()` | Optional initializer for the default/local JSON store. Return mapped values, `nil, "missing"` or `nil, reason`. Runs while both destination and backup are missing. A successful import creates the destination, even when imported values equal defaults. |
| `validate(proposed)` | Called on a changed group before writing. Return `true` or `false, message`. The returned message may be localizable. |

Each field needs a unique `id`, display `label`, a `type` or `valueType`, and a valid `default`. `schemaVersion` is reserved as a field ID. The declaration order controls the form. A malformed declaration returns a reason such as `invalid_settings_schema`, `invalid_settings_field`, `invalid_settings_default`, `invalid_settings_widget`, `invalid_settings_scope`, `invalid_settings_storage`, `invalid_settings_import`, `settings_schema_too_large` or `settings_group_limit`.

| Type or domain | Values and options |
|---|---|
| `boolean` | Lua `true` or `false`. The normal widget is a toggle. |
| `number` / `integer` | Finite numbers, and integral values for `integer`. Use `domain={kind="range",min=…,max=…,step=…}` or top-level `min`, `max` and `step`. Step must be positive and is measured from min or zero. Use `input` for free values or `slider` with both bounds. A range slider also accepts `ui.stops` and `ui.editable`. |
| `string` | Single-line UTF-8 up to 192 bytes. `textarea` also accepts tabs and line breaks, `color` expects `#RRGGBB`, `quantity` expects `"all"` or a decimal string from `"1"` through `"2147483647"`. |
| `domain.kind="choices"` | Supply `values` with typed scalars or `{value=…,label=…}` entries. String choice values follow the ID rules. Choose `select` or `segments`, or use `slider` for numeric choices. The legacy `type="enum",options={{id=…,label=…}}` form accepts string IDs. `kind="free"` leaves the value unconstrained by a list. |
| `multiple=true` | Use string choices, a table of selected IDs as default, and `ui={widget="checkboxes"}`. The public getter returns an array in declaration order. Storage receives IDs joined with commas. |

`ui.widget` selects the control. The SDK picks a default when omitted. `unit` appears beside a value. `shortDescription` (or `hint`) supplies the short explanation. `description` accepts up to 8 KiB of help text, including paragraphs, list lines, bold and inline code. `restart=true` marks a change needing restart. `legacyAction` associates an old action row with a new field. `tags` lists filters and `alwaysVisible=true` keeps a tagged field visible. `validate(value, proposed)` can reject a changed field before group validation. `acceptStored(value)` can admit specific historical values when reading a tightened domain. It does not authorize new edits outside the current domain. [Examples of field declarations](README.md#field-domains-and-controls)

### Sliders with typed values

A range slider accepts two optional `ui` settings. They can be used separately or together.

| `ui` option | Contract |
|---|---|
| `editable=true` | Replaces the reading beside the slider with a number field. A typed value must satisfy `min`, `max`, `step` and the `integer` type. |
| `stops={…}` | 2–32 numbers in ascending order, starting at `min` and ending at `max`. Every stop must be allowed by the domain. The slider selects only these values and spaces them evenly. Up to eight stops get captions. |

```lua
local cabinet = assert(mod.settings.define("cabinet", {
    label = "Cabinet",
    fields = {{
        id = "capacity", label = "Capacity", unit = "kg", valueType = "integer", default = 300,
        domain = {kind = "range", min = 50, max = 3000},
        ui = {widget = "slider", stops = {50, 100, 200, 300, 500, 1000, 1500, 3000}, editable = true},
    }},
}))
```

The player can drag to 500 or type 750. At 750 the thumb stands halfway between 500 and 1000, and the next arrow key press moves to the neighbouring stop. Stops position the slider and leave the domain unchanged, so `prefs:set("capacity", 750)` and a stored 750 are valid even without `editable`.

These options negotiate `settings.2.sliderInput`. An older host with `settings.2.fields` shows a number input with the same bounds. Stored values and validation are the same on every host. Stops outside the domain, unsorted stops, or either option on a choices domain or another widget return `invalid_settings_widget`.

To convert a choices slider, replace `domain={kind="choices",values={…}}` with a range from the first to the last choice and move the values to `ui.stops`. Existing numeric values remain valid. Custom choice captions have no equivalent in `stops`, so keep the choices domain when the captions carry meaning. [Working example](../../demos/BeaconLog/Scripts/beacon_log/settings.lua)

### Settings that need a game restart

Mark a persistent field with `restart = true` if the mod reads it once when initializing gameplay. The SDK still writes, rereads and publishes saved values immediately. Keep the value used for the running game in your mod. This example uses a connected `mod` and the local JSON store.

```lua
local startup = assert(mod.settings.define("startup", {
    label = "Startup",
    fields = {
        { id = "extraLights", label = "Extra lights", type = "boolean", default = false, restart = true },
    },
}))
local lightsAtLaunch, status = startup:get("extraLights")
if status == "ready" then
    print("Extra lights for this run = " .. tostring(lightsAtLaunch))
end
```

The host compares the first ready value of each marked field with subsequent published values in the same run. Double-check the initial status for delayed stores. A mod that connects late supplies its first ready snapshot at connection time. A new host instance starts a fresh comparison. Keep group and field IDs stable. Profile and world groups have independent baselines. Session-only storage loses edits on restart and is unsuitable for this flag.

With a fresh store, enable **Extra lights** and choose **OK**. The running value remains false and the shared list shows Off → On. Restoring the startup value and choosing **OK** clears this entry. Older hosts can show the per-field hint without the shared list. The existing field declaration works with either host.

## Settings registration

| Method | Result |
|---|---|
| `prefs:get(fieldId)` | `value, status`. Use the value for gameplay when status is `"ready"`. An unready group can expose defaults or previously cached values. Unknown field gives `nil, "unknown_settings_field"`. |
| `prefs:reload()` | Re-read, revalidate, publish and notify if changed. Returns `true, "ready"` or `false, status` for a current group. While paused, reports `settings_polling_paused`. |
| `prefs:isPollingPaused()` | Boolean. Check before doing mod-owned background preparation for this group. The SDK suspends its own reads separately. |
| `prefs:set(fieldId, value)` | Convenience for one changed field, same result as `apply`. For deferred completion, use `apply` with a callback. |
| `prefs:apply(changes[, groupRevision[, callback]])` | Validate the complete proposal, submit the delta, reread and check the acknowledged values. Returns `true` (including no changes), `nil, reason` or `"pending"`. The optional revision is the SDK group's revision, distinct from an adapter's source revision. Ordinary consumer calls pass `nil`. For `"pending"` the callback receives `true` or `nil, reason`. Handle synchronous returns yourself. |
| `prefs:onChanged(fn)` | Registers `fn(prefs)` for subsequent value, revision, persistence or status changes. Returns `true` or `nil, "invalid_callback"`. Initialize the consumer with a separate read. |
| `prefs:persistence()` | Returns persistence status and scope for a scoped group. Examples include `default`, `local_saved`, `staged`, `staged_local`, `saved`, `save_failed` and `mirror_error`. Local/session groups normally have no persistence metadata. |
| `prefs:resolve(choice[, callback])` | During a mirrored replica conflict choose `"save"` or `"local"`. Returns `"pending"` if submitted or `nil, reason`. Choosing a local replica validates its values first. Errors include `invalid_settings_resolution` and `settings_conflict`. |
| `prefs:invalidate()` / `prefs:unregister()` | Refresh the published description or remove the group. Most methods on a replaced/unregistered group give `nil, "stale_registration"`. `isPollingPaused()` returns false on a stale group. |

```lua
local function update(group)
    local visible, status = group:get("showRange")
    if status == "ready" then print("Show range = " .. tostring(visible) .. "\n") end
end
assert(prefs:onChanged(update))
update(prefs)
```

## Storage selection

| Policy | Lifetime and acknowledgement |
|---|---|
| `session` | Values last for this registration in this run. Works with just the mod. |
| Default / `local` | One JSON per group under `%LOCALAPPDATA%/CaretakerKit/mods/<modId>/<groupId>.json`. IDs are encoded as Windows path components. Preserves unknown scalar keys and uses a backup for a missing primary. A malformed primary surfaces an error. |
| Custom `{read,apply}` or `client.settingsFile` | The mod chooses lifetime, path and format. Local declarations and writes work standalone. |
| `save` with `profile` / `world` | Profile writes update the local profile then stage a snapshot in the current world when available. World writes stage data for the next native save. |
| `mirrored` with `profile` / `world` | Local acknowledgement can precede the next native save. A mirrored world needs an identifiable saved slot. Handle replica conflicts explicitly. Group data is limited to 8 KiB, profile and world aggregates to 32 KiB each including metadata. Steam Cloud transfer remains unverified. |

A scoped group may report `settings_loading` during map changes, `settings_storage_unavailable` with an older host, or `settings_world_anchor` in an unsaved new world. On a deferred write, distinguish acceptance, local persistence and confirmation in a native save. [Scope, conflict and restoration scenarios](README.md#steam-profile-and-world-saves)

### Moving existing local settings

Each embedded SDK migrates its own registered groups. On first access the adapter moves a valid legacy primary and backup from the Local AppData root, preserving the original bytes. It prefers an existing new store, including a recoverable backup, and preserves a conflicting legacy document for inspection. The mod-provided importer runs when neither layout has saved data. A fresh group uses its declared defaults until a save or an import. Multiple installations and Vortex profiles under one Windows user share these groups.

Before downgrading a consumer, close the game and copy the current JSON and its available backup to the old SDK’s flat filenames. Keep a copy of both layouts when resolving conflicts. Custom adapters still use the path the author provides. An INI shipped in a mod archive can serve as the source for a one-time import into local storage. Read gameplay settings from the same group handle afterward.

## Custom adapters, files and INI

Call `client.prepareUserFile(modId, name, options)` at startup when a mod ships a settings template or previously wrote to an installed INI. It returns a usable path under `%LOCALAPPDATA%/CaretakerKit/mods/<encoded modId>/`, or `nil, reason`. It works before `connect` and without a Kit host. Pass this path to the gameplay reader and to `client.settingsFile`. Older embedded SDKs can be identified by checking for the function.

An existing user file wins. If it is missing, the SDK copies the first available file in this order: the user's `.bak`, `options.legacyPath`, its `.bak`, then `options.defaultPath`. Both options are optional paths supplied by the author. A successful copy preserves the exact bytes, including comments, BOM and line endings. Source files and deployment links stay intact. An empty source is valid. Unreadable or oversized files report an error. If every source is missing, the result is `nil, "missing"`. When a manager removes the old INI during an upgrade, only a surviving copy can supply those settings.

Use a single filename of 1–64 ASCII ID characters. The file keeps its name. Choose a distinct filename from your local JSON groups. Windows device names, trailing dots and SDK sidecars (`.bak`, `.tmp`, `.import`, `.lock` and `.lock.*`) are reserved. Invalid arguments return `invalid_settings_path`. File reads are bounded to 32 KiB. Preparation can also return `settings_path_unavailable`, `settings_read_failed`, `settings_invalid_file`, `settings_write_failed` or `settings_conflict`. A caller can retry after a competing writer finishes. [Packaged INI example](examples.md#read-and-write-an-existing-ini)

| Call | Contract |
|---|---|
| `storage.read()` | Return a values table keyed by field ID and an optional stable source revision, or `nil, reason` while unavailable. Absent keys receive declared defaults. External providers can be polled on the game thread. Keep reads bounded and safe to repeat. |
| `storage.apply(changes, sourceRevision[, complete])` | Called with only actually changed fields, including `false`. Compare the revision if the backing data can change. Return `true` after the reader exposes the write or `nil, reason`. For an async provider, returning `"pending"` transfers completion to `complete(true)` or `complete(nil, reason)` on the game thread. One write at a time per group. |
| `client.settingsFile(path, codec)` | Creates a synchronous adapter in an existing writable directory. Returns an adapter or `nil, "invalid_settings_codec"`. Read/write up to 32 KiB. The adapter checks revisions, validates an encoded round trip and uses a temporary file and backup. |
| `codec.decode(bytes)` | Return `values, document` or `nil, reason`. An absent file may call `decode("")`. A document can retain formatting, comments and unmapped data. |
| `codec.encode(changes, document, values)` | Return the new bytes or `nil, reason`. The adapter passes back the document from decoding and the current source values. Include untouched data when encoding. |
| `ini.codec(mapping)` | From the optional private `CaretakerKitIni.lua`. Map field IDs to `{section=…,key=…,type=…}`. Defaults are the section before the first header, the field ID itself, and `"string"`. Types are `boolean`, finite `number` and single-line `string`. Returns a codec with `decode` and `encode`, or `nil, "invalid_ini_mapping"`. |

INI section/key matching is case-insensitive. Duplicate mapped keys, invalid values or a bad mapping surface errors. The codec retains unrelated lines, BOM, comments and existing line endings. For a direct adapter read, capture `values, revision = store.read()` and pass that exact revision to `store.apply(delta, revision)`. Group consumers normally let `prefs:apply` perform this sequence. [Source and expected INI files](examples.md#read-and-write-an-existing-ini) · [INI codec source](../../sdk/CaretakerKitIni.lua)

The editor can report an unknown outcome after 30 seconds waiting for a deferred provider. Reconcile with a fresh read before attempting another write. The provider still owns any operation it accepted. [Deferred provider example](examples/deferred_settings.lua) · [Diagnosing storage failures](troubleshooting.md)
