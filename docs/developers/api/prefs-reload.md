# `prefs:reload()` and `prefs:isPollingPaused()`

Reread a settings group from its store. `prefs` is the handle returned by [`mod.settings.define`](settings-define.md). [API index](../api.md)

| Method | Result |
|---|---|
| `prefs:reload()` | Re-read, revalidate, publish and notify if changed. Returns `true, "ready"` or `false, status` for a current group. While paused, reports `settings_polling_paused`. |
| `prefs:isPollingPaused()` | Boolean. Check before doing mod-owned background preparation for this group. The SDK suspends its own reads separately. Returns false on a stale group. |

The player pauses a group with **Stop waiting** and resumes it with **Retry**. This needs `settings.2.pausePolling`. [Unavailable groups](settings-unavailable.md)

```lua
if not prefs:isPollingPaused() then
    local ok, status = prefs:reload()
    if not ok then print("Settings are not ready: " .. tostring(status) .. "\n") end
end
```
