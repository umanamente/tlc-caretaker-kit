# `prefs:persistence()` and `prefs:resolve(choice[, callback])`

Inspect how far a profile or world group has been saved, and settle a conflict between its two copies. `prefs` is the handle returned by [`mod.settings.define`](settings-define.md). [API index](../api.md) · [Profile and world settings](settings-scoped.md)

## `prefs:persistence()`

Returns persistence status and scope for a scoped group, or `nil, "stale_registration"`. Local and session groups normally have no persistence metadata.

| Status | Meaning |
|---|---|
| `default` | Nothing has been saved for this group yet. |
| `local_saved` | Written locally. |
| `staged` | In memory only, waiting for a native save. |
| `staged_local` | Written locally and staged for a native save. |
| `saved` | Confirmed written to or read from a save. |
| `save_failed`, `mirror_error` | The native save failed, or the local copy could not be written. |

## `prefs:resolve(choice[, callback])`

On `settings_replica_conflict` with `mirrored`, choose `"save"` for the loaded data or `"local"` for the local replica. Returns `"pending"` if submitted, or `nil, reason`. Choosing the local replica validates its values against the schema first. Errors include `invalid_settings_resolution` and `settings_conflict`.

```lua
local value, status = prefs:get("snap")
if status == "settings_replica_conflict" then
    assert(prefs:resolve("save", function(ok, reason)
        if not ok then print("Conflict not resolved: " .. tostring(reason) .. "\n") end
    end))
end
```
