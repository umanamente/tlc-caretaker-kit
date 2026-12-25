# `mod:supports(namespace, major, feature)`

Queries whether a capability is negotiated in the current session. [API index](../api.md)

Pass a namespace, an integer major and a feature separately, for example `mod:supports("settings", 2, "fields")`.

Returns `true` for a negotiated capability, otherwise `false, reason`. Reasons include `invalid_capability`, `client_unsupported`, the current connection status and `host_unsupported`.

This query does not subscribe, and it does not record feature use in the compatibility report. Use [`mod:whenAvailable`](mod-whenAvailable.md) for work that should run once the feature appears.

```lua
if mod:supports("ui", 1, "rowImages") then
    -- The host shows illustrations on settings rows.
end
```

[Capability names and fallbacks](capabilities.md)
