# Example files

The developer ZIP contains three installable UE4SS mods under `Mods/`. Each includes `enabled.txt`, its own licensed SDK copy and a real `Scripts/main.lua`. Copy the selected directory into the game's `ue4ss/Mods/` while the game is closed. You can build these directories from source with `python tools/build.py`. [First run and expected log](quick-start.md)

| Example | What to inspect | What to try |
|---|---|---|
| Demo Beta | The action handler prints the source and route. The same handle drives a key, wheel and page. [main.lua](../../demos/CaretakerKitDemoBeta/Scripts/main.lua) | Press Ctrl+Shift+F7 once, then use the menu. Check the counter. |
| Demo Alpha | The `display` group uses the built-in local JSON store. The same mod publishes a catalog icon. [main.lua](../../demos/CaretakerKitDemoAlpha/Scripts/main.lua) | In Mod Settings, edit **Scale**, apply and restart. Reopen the field. |
| Beacon Log | A complete mod reads and reacts to preferences, offers a shortcut and a wheel action, and disconnects on unload. [Entry point](../../demos/BeaconLog/Scripts/main.lua) · [INI adapter and language catalogs](../../demos/BeaconLog/Scripts/beacon_log/settings.lua) | Press Ctrl+Shift+F10. Edit the range, apply and issue the report again. Switch the mod language to Russian, then back to English. |

## Read and write an existing INI

Beacon Log uses `%LOCALAPPDATA%/CaretakerKit-BeaconLog-example.ini` as its example configuration. Its language picker uses the SDK's separate default local store. The mapping binds the public field `showRange` to the existing key `[Display] ShowRange`. The setter and the Kit editor both use the same adapter. The report reads the value cached by the `onChanged` callback.

1. In a fresh test profile, copy the supplied **before.ini** to the example configuration path above. If you already use the example, keep a copy of its current file before trying the fixture. [Initial file](examples/before.ini)
2. Start the game. Run **Report beacon status**. The log shows `range=35m`. In the English form set **Range** to 50, turn off **Show range**, then press **OK**.
3. Compare the saved INI with the expected file. `Yes` becomes `No`, `Radius` becomes `50`, and the inline comment and the unrelated `Units` entry survive. Restart, enable **Show range** and run the report. It now shows `range=50m`. [Expected file after step 2](examples/after.ini)

## Reuse a storage recipe

Each file below is a complete Lua module returning a function. Place the chosen file under your private module directory and `require` that module from your entry point. Supply the connected mod handle as the first argument.

| File | Arguments and behavior |
|---|---|
| [One-time INI import](examples/import_ini.lua) | `defineImported(mod, legacy)` takes a `client.settingsFile` adapter with the Beacon Log mapping. Returns a settings handle or `nil, reason`. With no destination JSON or backup it imports valid mapped values. Later edits go to the JSON group. Check the legacy file and restart to verify the import occurred only once. |
| [Deferred write](examples/deferred_settings.lua) | `defineDeferred(mod, enqueue)` takes a scheduler for the mod's game thread. It returns a group whose `apply` can return `"pending"`. The queued task updates the readable snapshot and then confirms. An unchanged edit can finish synchronously. A production adapter should confirm after its real backing store accepts the change. |
| [Profile and world groups](examples/scoped_settings.lua) | `defineScoped(mod, updateWorld)` returns a mirrored profile handle and a world-save handle. The callback receives a boolean only when world data becomes ready. During a world transition, gate gameplay on the current readiness of the world group. |

For example, with `deferred_settings.lua` installed in `Scripts/beacon_log/`, use the following in a mod that provides `enqueueOnGameThread(fn)`. The completion callback runs only for a deferred result.

```lua
local defineDeferred = require("beacon_log.deferred_settings")
local group = assert(defineDeferred(mod, enqueueOnGameThread))
local function finished(ok, reason)
    if not ok then print("[Beacon Log] " .. tostring(reason) .. "\n") end
end
local result, reason = group:apply({ enabled = false }, nil, finished)
if result ~= "pending" then finished(result, reason) end
```

## Published mod integrations

The bundled examples above are available with the first framework release. This section will link to the public repositories and versioned source files of released mods that use the SDK.
