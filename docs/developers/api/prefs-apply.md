# `prefs:set(fieldId, value)` and `prefs:apply(changes[, groupRevision[, callback]])`

Write settings from the mod through the same validation and write path as the menu. `prefs` is the handle returned by [`mod.settings.define`](settings-define.md). [API index](../api.md)

| Method | Result |
|---|---|
| `prefs:set(fieldId, value)` | Convenience for one changed field, same result as `apply`. For deferred completion, use `apply` with a callback. |
| `prefs:apply(changes[, groupRevision[, callback]])` | Validate the complete proposal, submit the delta, reread and check the acknowledged values. Returns `true` (including no changes), `nil, reason` or `"pending"`. |

The optional revision is the SDK group's revision, distinct from an adapter's source revision. Ordinary consumer calls pass `nil`.

For `"pending"` the callback receives `true` or `nil, reason`. Handle synchronous returns yourself. A group returns `"pending"` when it is scoped to a profile or world, or when its custom provider is asynchronous. [Profile and world settings](settings-scoped.md) · [Asynchronous providers](settings-custom-storage.md)

A value outside the field's domain or rejected by a validator gives `nil, "settings_invalid_value"` or the validator's message. A replaced or unregistered group gives `nil, "stale_registration"`.

```lua
local function finished(ok, reason)
    if not ok then print("[My Mod] " .. tostring(reason) .. "\n") end
end
local result, reason = prefs:apply({ enabled = false }, nil, finished)
if result ~= "pending" then finished(result, reason) end
```
