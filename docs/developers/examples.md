# Example files

The developer ZIP contains three installable UE4SS mods under `Mods/`. Each includes `enabled.txt`, its own licensed SDK copy and a real `Scripts/main.lua`. Copy the selected directory into the game's `ue4ss/Mods/` while the game is closed. You can build these directories from source with `python tools/build.py`. [First run and expected log](quick-start.md)

| Example | What to inspect | What to try |
|---|---|---|
| Demo Beta | The action handler prints the source and route. The same handle drives a key, wheel and page. [main.lua](../../demos/CaretakerKitDemoBeta/Scripts/main.lua) | Press Ctrl+Shift+F7 once, then use the menu. Check the counter. |
| Demo Alpha | The `display` group uses the built-in local JSON store. The same mod publishes a catalog icon and a built-in category. [main.lua](../../demos/CaretakerKitDemoAlpha/Scripts/main.lua) | Press Ctrl+Shift+F6 for a numbered log entry. In Mod Settings, edit **Scale**, apply and restart. Reopen the field. |
| Beacon Log | A complete mod reads and reacts to preferences, offers a shortcut and a wheel action, places itself in a nested category, and disconnects on unload. [Entry point](../../demos/BeaconLog/Scripts/main.lua) · [INI adapter and language catalogs](../../demos/BeaconLog/Scripts/beacon_log/settings.lua) | Press Ctrl+Shift+F10. Edit the range, apply and issue the report again. Switch the mod language to Russian, then back to English. The **Logs** category in the mod list follows it. |

## Compare text highlights

Open **Caretaker Kit → Interface theme**. Try Classic, Midnight, Deep Ocean, Industrial and High Contrast. The sample shows a key, an accent and a warning. Open **Beacon Log**, inspect **Show range** and focus its information button. The tooltip highlights **hidden** and **unchanged**. The report row highlights **beacon status** and **UE4SS**. Choose **Reset** to see **zero** emphasized in the question, then cancel.

Preview Russian. The highlights move with the translated words. Turn off **Text highlights** in Caretaker Kit and return to Beacon Log. The text should read naturally without tags. The [SDK example](api/ui-richText.md) also shows how to mark a key such as **RMB**.

## Try a guarded action

In Beacon Log, **Log** becomes **Log again** after the first report. Its hint explains where the report goes. Select **Reset** on the report counter row. Cancel once, then confirm. The caption returns to **Log** and earlier log entries stay in the file.

In gameplay, try **Ctrl+Shift+F9** with or without Kit. With Kit, add **RST** to a spare quick slot and try the wheel and list. Each route asks for confirmation. Release the selection control, then press and release Enter or A to reset the counter. Press Esc or B to keep it. The next report shows whether the count restarted. [Confirmation behavior](api/actions-register.md#confirmation)

## Read and write an existing INI

Beacon Log uses `%LOCALAPPDATA%/CaretakerKit/mods/example.beacon-log/config.ini`. On first start it copies the legacy `%LOCALAPPDATA%/CaretakerKit-BeaconLog-example.ini` when available, otherwise it seeds the file from the packaged `config.default.ini`. Its language picker uses the SDK's separate default local store. The public field `showRange` maps to `[Display] ShowRange`. The setter and the Kit editor share one adapter. The report reads the value cached by the `onChanged` callback.

1. In a fresh test profile, copy **before.ini** to the legacy path and run Beacon Log with just UE4SS. Verify that the new user INI matches that file byte for byte. [Initial file](examples/before.ini)
2. Start the game. Choose **Log** beside **Report beacon status**. The log shows `range=35m`. In the English form set **Range** to 50, turn off **Show range**, then press **OK**.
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
