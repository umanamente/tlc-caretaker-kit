# `prefs:onChanged(fn)`

Subscribes to changes of a settings group. `prefs` is the handle returned by [`mod.settings.define`](settings-define.md). [API index](../api.md)

Registers `fn(prefs)` for subsequent value, revision, persistence or status changes. Returns `true` or `nil, "invalid_callback"`. The callback does not run for the current state, so initialize the consumer with a separate read.

```lua
local function update(group)
    local visible, status = group:get("showRange")
    if status == "ready" then print("Show range = " .. tostring(visible) .. "\n") end
end
assert(prefs:onChanged(update))
update(prefs)
```

Related: [`prefs:get`](prefs-get.md)
