# Settings that need a game restart

How `restart = true` on a field behaves. [API index](../api.md) · [Field options](settings-field-options.md)

Mark a persistent field with `restart = true` if the mod reads it once when initializing gameplay. The SDK still writes, rereads and publishes saved values immediately. Keep the value used for the running game in your mod. This example uses a connected `mod` and the local JSON store.

```lua
local startup = assert(mod.settings.define("startup", {
    label = "Startup",
    fields = {
        { id = "extraLights", label = "Extra lights", type = "boolean", default = false, restart = true },
    },
}))
local lightsAtLaunch, status = startup:get("extraLights")
if status == "ready" then
    print("Extra lights for this run = " .. tostring(lightsAtLaunch))
end
```

The host compares the first ready value of each marked field with subsequent published values in the same run. Double-check the initial status for delayed stores. A mod that connects late supplies its first ready snapshot at connection time. A new host instance starts a fresh comparison. Keep group and field IDs stable. Profile and world groups have independent baselines. Session-only storage loses edits on restart and is unsuitable for this flag.

With a fresh store, enable **Extra lights** and choose **OK**. The running value remains false and the shared list shows Off → On. Restoring the startup value and choosing **OK** clears this entry. Older hosts can show the per-field hint without the shared list. The existing field declaration works with either host.
