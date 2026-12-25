# Registrations: `id`, `invalidate()` and `unregister()`

Actions, bindings, pages and settings groups return registrations. [API index](../api.md)

| Member | Contract |
|---|---|
| `registration.id` | The local ID passed when registering. |
| `registration:invalidate()` | Requests a refreshed description. Returns `true` or `nil, "stale_registration"`. |
| `registration:unregister()` | Removes the current registration. Returns `true` or `nil, "stale_registration"`. |

Re-registering an ID in the same collection replaces its handle. Removing an action also removes its binding.

A settings registration has these members and its own methods. Most methods on a replaced or unregistered group give `nil, "stale_registration"`. [Settings group methods](prefs-get.md)

```lua
local mark = assert(mod.actions.register("mark", { label = "Mark location", run = function() end }))
print(mark.id)            -- "mark"
assert(mark:invalidate()) -- publish a refreshed description
assert(mark:unregister()) -- also removes its binding
```
