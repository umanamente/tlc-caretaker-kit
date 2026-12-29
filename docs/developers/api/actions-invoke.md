# `mod.actions.invoke(ref)`

Runs one of the mod's own actions from its code. [API index](../api.md)

`ref` is a local action ID string or the current action registration. Call it on the game thread. Its event has `source="local"`. Ordinary actions run synchronously.

Returns `true` or `nil, reason`. A missing or replaced action, or a map transition, can yield `stale_action`. The action's own `canRun` and context checks apply. [`mod.actions.register`](actions-register.md)

For [guarded actions](actions-register.md#confirmation), `true, "confirmation_pending"` means the SDK opened a prompt. Only the handler indicates that the player accepted. The SDK returns `nil, "confirmation_unavailable"` if it cannot show the prompt in active gameplay, or `nil, "confirmation_busy"` if another prompt is open. Cancellation never calls the handler.

```lua
local ok, reason = mod.actions.invoke("mark")
if not ok then print("Mark was not run: " .. tostring(reason) .. "\n") end
```
