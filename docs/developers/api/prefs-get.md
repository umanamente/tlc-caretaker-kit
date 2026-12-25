# `prefs:get(fieldId)`

Reads one value of a settings group. `prefs` is the handle returned by [`mod.settings.define`](settings-define.md). [API index](../api.md)

Returns `value, status`. Use the value for gameplay when status is `"ready"`. An unready group can expose defaults or previously cached values. An unknown field gives `nil, "unknown_settings_field"`. A replaced or unregistered group gives `nil, "stale_registration"`.

A field with `multiple=true` returns an array of IDs in declaration order.

```lua
local enabled, status = prefs:get("enabled")
if status == "ready" then
    print("Display enabled: " .. tostring(enabled) .. "\n")
end
```

Other methods of the handle: [`prefs:set` and `prefs:apply`](prefs-apply.md) · [`prefs:onChanged`](prefs-onChanged.md) · [`prefs:reload` and `prefs:isPollingPaused`](prefs-reload.md) · [`prefs:persistence` and `prefs:resolve`](prefs-persistence.md) · [`prefs:invalidate` and `prefs:unregister`](registrations.md)
