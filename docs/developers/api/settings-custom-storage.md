# Custom storage: `storage.read()` and `storage.apply()`

Pass a table with these two methods as `storage` in [`mod.settings.define`](settings-define.md) to keep a group in the mod's existing store. [API index](../api.md)

| Call | Contract |
|---|---|
| `storage.read()` | Return a values table keyed by field ID and an optional stable source revision, or `nil, reason` while unavailable. Absent keys receive declared defaults. External providers can be polled on the game thread. Keep reads bounded and safe to repeat. |
| `storage.apply(changes, sourceRevision[, complete])` | Called with only actually changed fields, including `false`. Compare the revision if the backing data can change. Return `true` after the reader exposes the write, or `nil, reason`. One write at a time per group. |

Make the result visible to `read()` before returning success. A mod-owned memory snapshot is a valid source. The SDK rereads before writing and when refreshing the form. Menu calls arrive on the game thread. Local declarations and writes work standalone. [Reasons for an unavailable group](settings-unavailable.md)

```lua
local saved = { enabled = true }
local prefs = assert(mod.settings.define("display", {
    label = "Display",
    storage = {
        read = function() return saved end,
        apply = function(changes)
            for id, value in pairs(changes) do saved[id] = value end
            return true
        end,
    },
    fields = {{ id = "enabled", label = "Enabled", type = "boolean", default = true }},
}))
```

For a direct adapter read, capture `values, revision = store.read()` and pass that exact revision to `store.apply(delta, revision)`. Group consumers normally let `prefs:apply` perform this sequence.

## Asynchronous writes

With `async = true` on the group, `storage.apply(changes, sourceRevision, complete)` may return `"pending"`. Call `complete(true)` after writing or `complete(nil, reason)` on failure or cancellation. Complete on the game thread once `read()` exposes the acknowledged result. The client rejects concurrent edits to that group during a write.

The host waits up to 30 seconds from dispatch and reports an unknown outcome on timeout. Reconcile with a fresh read before attempting another write. The mod remains responsible for finishing an accepted operation.

Asynchronous forms require `settings/1/async`. Synchronous forms keep using `settings/1/define`. When calling locally, pass a callback to `prefs:apply(changes, nil, complete)` for a deferred result. A synchronous call returns its result directly. [`prefs:apply`](prefs-apply.md)

[Deferred provider example](../examples/deferred_settings.lua) · [File-backed adapter](client-settingsFile.md) · [Diagnosing storage failures](../troubleshooting.md)
