# `mod.settings.define(id, spec)`

Declares an ordered group of settings and returns its handle. [API index](../api.md)

Returns a settings registration or `nil, reason`. It performs an initial read. A valid handle can exist while its data is loading or unavailable, so read both results from `get`. [`prefs:get`](prefs-get.md)

| Group option | Contract |
|---|---|
| `label`, `fields` | Required heading and ordered array with 1–24 fields. Limit of eight groups per mod, including an automatically created language group. [Field types and controls](settings-fields.md) |
| `schemaVersion` | Positive integer, default 1. A JSON document with a different schema version reports `settings_schema_version`. Supply an explicit migration when changing the stored format. |
| `storage`, `scope` | Omitted or `"local"` gives per-user JSON. `"session"` uses memory. A table supplies a custom reader/writer. `"save"` and `"mirrored"` require `scope="profile"` or `"world"`. Other stores omit `scope`. [Choosing a store](settings-storage.md) |
| `async` | Set true for a custom provider that can return `"pending"`. Scoped stores already support deferred writes. [Custom storage](settings-custom-storage.md) |
| `importFrom()` | Optional initializer for the default/local JSON store. [One-time import](settings-import.md) |
| `validate(proposed)` | Called on a changed group before writing. Return `true` or `false, message`. The returned message may be localizable. |

A malformed declaration returns a reason such as `invalid_settings_schema`, `invalid_settings_field`, `invalid_settings_default`, `invalid_settings_widget`, `invalid_settings_scope`, `invalid_settings_storage`, `invalid_settings_import`, `settings_schema_too_large` or `settings_group_limit`.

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

Related: [Field metadata and validation](settings-field-options.md) · [Unavailable groups](settings-unavailable.md) · [Working INI group](../../../demos/BeaconLog/Scripts/beacon_log/settings.lua) · [Advanced examples](../examples.md)
