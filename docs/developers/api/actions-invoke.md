# `mod.actions.invoke(ref)`

Runs one of the mod's own actions from its code. [API index](../api.md)

`ref` is a local action ID string or the current action registration. The call is synchronous and local, on the caller's game thread. Its event has `source="local"`.

Returns `true` or `nil, reason`. A missing or replaced action, or a map transition, can yield `stale_action`. The action's own `canRun` and context checks apply. [`mod.actions.register`](actions-register.md)

```lua
local ok, reason = mod.actions.invoke("mark")
if not ok then print("Mark was not run: " .. tostring(reason) .. "\n") end
```
