# Profile and world settings

Groups stored with the Steam profile or inside a world save: `storage = "save"` or `"mirrored"` with `scope = "profile"` or `"world"`. [API index](../api.md) · [Other stores](settings-storage.md)

SDK 0.10.0 and host 0.12.1 support `settings/1/scoped`. Negotiating it means the host supports profile and world storage. Set `save` or `mirrored` and one scope for the whole group. Declare separate groups for account-wide and world-specific values.

```lua
local profile = assert(mod.settings.define("preferences", {
    label = "Profile",
    scope = "profile",
    storage = "mirrored",
    fields = {{ id = "language", label = "Language", type = "string", default = "en" }},
}))

local world = assert(mod.settings.define("construction", {
    label = "World",
    scope = "world",
    storage = "mirrored",
    fields = {{ id = "snap", label = "Snap to grid", type = "boolean", default = true }},
}))

local function updateWorld()
    local snap, status = world:get("snap")
    if status == "ready" then
        -- Apply snap to the current world.
    end
end
assert(world:onChanged(updateWorld))
updateWorld()
```

## What each policy writes

| Group | Behavior |
|---|---|
| Profile, `save` or `mirrored` | Data becomes available after identifying the primary local player. Both policies write edits immediately to a local `.ck` outside `SaveGames` and stage a snapshot in the current world for its next native save. On a fresh install, a native save containing that snapshot can restore the local profile. |
| World, `save` | Uses only the native save. Edits are staged for the next native save. |
| World, `mirrored` | Writes locally first and stages the edit for the next native save. After an unsaved exit, loading the matching world stages it again. A native slot fingerprint identifies a world without a stored ID. Until a new world has such an anchor, the group returns `settings_world_anchor`. |

Restoration runs before the editor opens. Loading a copied native save can restore its embedded settings. Steam Cloud transfer remains unverified.

## Readiness

During world transitions the SDK returns defaults with `settings_loading`. Apply values on `ready`. A scoped group may also report `settings_storage_unavailable` with an older host, or `settings_world_anchor` in an unsaved new world. Choose a local store for settings that must always work standalone.

## Writes, persistence and conflicts

`prefs:apply(changes, nil, callback)` returns `"pending"` when the request is submitted. Acknowledgement means a local write for profile or mirrored data, or an in-memory world write for world-only `save`. On a deferred write, distinguish acceptance, local persistence and confirmation in a native save. [`prefs:apply`](prefs-apply.md) · [`prefs:persistence` and `prefs:resolve`](prefs-persistence.md)

With `mirrored`, local acknowledgement can precede the next native save. Handle replica conflicts explicitly. After a pending edit is confirmed, loading an older slot restores that slot's own snapshot.

## Limits and migration

Group JSON is limited to 8 KiB. Profile and world each have a separate 32 KiB aggregate limit including metadata. Existing `session`, local JSON, `settingsFile` and external adapters retain their behavior. To migrate, read the old source and explicitly submit validated values with `apply` after the new scope becomes available.

[Reusable profile and world module](../examples/scoped_settings.lua)
