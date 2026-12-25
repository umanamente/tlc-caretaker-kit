# Unavailable settings groups, Retry and Stop waiting

Which reason a provider returns while a group cannot be read, and how the player's Retry and Stop waiting reach the mod. [API index](../api.md)

For a custom storage provider, return `nil, reason` from `read()` while the group is unavailable. Put independently available fields in separate settings groups. Return the actual values and revision when ready. Kit 0.14 displays one notice per visible group and keeps available groups editable. [Custom storage](settings-custom-storage.md)

| Reason | When to return it |
|---|---|
| `settings_requires_world` | This group needs a loaded world. |
| `settings_waiting_account` | The game is still resolving the active account. |
| `settings_loading` | Another prerequisite is temporarily pending. |
| `settings_account_unavailable` | The attempt to identify the account failed. |
| `settings_read_failed`, `settings_invalid_file` | Storage could not be read or its contents are invalid. |
| `settings_provider_error` | The mod failed to supply the group. SDK 0.12.1 also reports this when a read callback throws. |

**Retry** requests a fresh read of the group. Make `read()` safe to call repeatedly. A provider that caches a transient failure needs to recheck its source so the new read can recover. The report contains the group ID, versions, menu context and a predefined code. Keep paths and exception details in the mod's own log.

## Stop waiting

Kit 0.15 and SDK 0.13 negotiate `settings.2.pausePolling`. **Stop waiting** suspends the selected group's provider reads, including calls through `prefs:reload()`. Other groups continue polling. A paused handle reports `settings_polling_paused` until **Retry** resumes polling. The pause belongs to the current group registration and survives closing the editor and changing worlds.

If your mod prepares data outside the provider on its own timer, check `prefs:isPollingPaused()` before that work. [`prefs:reload` and `prefs:isPollingPaused`](prefs-reload.md)

```lua
local function prepareOnTimer()
    if prefs:isPollingPaused() then return end
    -- Prepare the data that read() returns.
end
```
