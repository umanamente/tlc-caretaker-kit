# Caretaker Kit SDK 1.4.0

Use this SDK to expose a UE4SS mod's actions, shortcuts and settings to Caretaker Kit in *The Last Caretaker*. Players can use your mod with just UE4SS. When Kit is installed, the same declarations can appear in Mod Settings, the shortcut editor and the quick wheel.

For an installable sample, start with the quick start. The snippets below build a smaller standalone Beacon Log variant. Use one variant at a time because they share a mod ID and chord. The packaged Beacon Log also includes a localized range slider and an INI fixture. [Run Demo Beta](../docs/developers/quick-start.md) · [Beacon Log files](../docs/developers/examples.md) · [API index, one article per call](../docs/developers/api.md) · [AI workflow](../docs/developers/ai-integration.md)

## What to ship

Open the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest) and download the `CaretakerKit-SDK-*.zip` asset. Every Kit release includes the current SDK. Copy the Lua client and any required INI helper from its `SDK/` directory into a private module inside your mod. Include the project's MIT license in your mod archive. The SDK changelog records fixes, additions and migration instructions for authors. [SDK changelog](CHANGELOG.md)

For a mod called BeaconLog, the installed layout looks like this.

```text
Mods/BeaconLog/
    enabled.txt
    LICENSE-CaretakerKit
    Scripts/
        main.lua
        beacon_log/vendor/
            CaretakerKitClient.lua
            CaretakerKitIni.lua       (only for INI storage or import)
```

- **CaretakerKitClient.lua** is the client used by every integration. Ship the whole file unchanged. Choose a Lua module name unique to your mod so its `require` always finds the copy you tested.
- **CaretakerKitIni.lua** maps settings to entries in an existing INI file. Include it if your code requires it. The built-in JSON and session stores work with the client alone.

## Connect and register an action

Put this example in `Scripts/main.lua`. Replace the mod ID with your own stable ID and set `modVersion` to your mod's version. Kit uses the mod and action IDs to remember player bindings and wheel assignments across updates.

Use `buttonLabel` for a verb, `readButtonLabel()` for a changing caption and `buttonHint` for an explanation. A current value from `readValue()` takes priority. For translations use live references such as `L:key("reportButton", "Log")`. [Button captions](../docs/developers/api/actions-register.md#button-captions)

Use `mod.ui.richText("Hold [key]RMB[/key] for [accent]BOOST[/accent]")` to highlight words in settings, help, action labels, hints and confirmation questions. Wrap a live translation in the same way. Earlier hosts get plain text. [Roles and examples](../docs/developers/api/ui-richText.md)

Use `confirm = true` or a localized question on the action to require approval from the menu, shortcut, wheel and local SDK calls. Always bundle the updated client for this feature. Older SDKs ignore the field. [Confirmation and compatibility](../docs/developers/api/actions-register.md#confirmation)

```lua
local client = require("beacon_log.vendor.CaretakerKitClient")
local mod = assert(client.connect({
    modId = "example.beacon-log",
    modName = "Beacon Log",
    modVersion = "1.0.0",
}))

local report = assert(mod.actions.register("report", {
    label = "Report beacon status",
    buttonLabel = "Log",
    buttonHint = "Write a report to the UE4SS log.",
    context = "any",
    run = function(event)
        print("[Beacon Log] Report requested via " .. event.source .. "\n")
    end,
}))
assert(mod.bindings.register(report, { default = "Ctrl+Shift+F10" }))
assert(mod.quickMenu.offer(report, { text = "LOG" }))

assert(mod:whenAvailable("ui", 1, "registerPage", function(ui)
    assert(ui.registerPage("main", { label = "Beacon Log", buttons = { report } }))
end))

ModRef.OnUnload = function()
    mod:disconnect()
end
```

The default shortcut works during gameplay with or without Kit. Register it once through the SDK so each press reaches the handler once. Kit calls the page callback once per compatible host session. For an existing mod, add `mod:disconnect()` to its current unload handler alongside its other cleanup.

Without Kit, the shared install button lists **Beacon Log** using the `modName` above. Provide a name players will recognize. Select the name to inspect the participating mods, **×** to collapse the button or **«** to restore it. The newest active client handles these controls without any extra calls. Update your private client file to support this behavior even when the other mods use older versions.

Suggest a category for the mod list in Mod Settings. Kit translates its built-in categories, and players can move the mod. [Built-in categories](../docs/developers/api/ui-setCategory.md)

```lua
assert(mod.ui.setCategory("tools"))
```

## Add settings

Call `mod.settings.define` after connecting. Omitting `storage` gives the group a per-user JSON file under `%LOCALAPPDATA%/CaretakerKit/mods/<modId>/`. For example, the display group below uses `mods/example.beacon-log/display.json`. Choose `"session"` for in-memory values. This example keeps a boolean in sync with a setting the player can edit in Kit.

```lua
local display = assert(mod.settings.define("display", {
    label = "Beacon display",
    fields = {
        { id = "showRange", type = "boolean", label = "Show range", default = true },
    },
}))

local showRange
local function refreshDisplay()
    local value, status = display:get("showRange")
    if status == "ready" then showRange = value end
end
assert(display:onChanged(refreshDisplay))
refreshDisplay()
```

Use `showRange` when drawing your display. Calling `refreshDisplay()` initializes it at startup, and the subscription updates it on subsequent changes. To write through the same storage from your mod, call `display:set("showRange", false)`.

A field can declare `tags = {"debug"}` or `tags = {"cheat"}` so players can hide it with the global filters. Add `alwaysVisible = true` to keep it visible when the player turns those filters off. [Field options](../docs/developers/api/settings-field-options.md)

### Use an existing INI file

To keep the same INI editable in standalone play and in the Kit menu, prepare a user copy at startup. In this example `modRoot` is your installed mod directory. Ship `config.default.ini` in the archive and pass the returned path to your gameplay reader and settings adapter. You can call `prepareUserFile` before `connect`.

```lua
local ini = require("beacon_log.vendor.CaretakerKitIni")
local path = assert(client.prepareUserFile("example.beacon-log", "config.ini", {
    legacyPath = modRoot .. "/config.ini",
    defaultPath = modRoot .. "/config.default.ini",
}))
local codec = assert(ini.codec({
    showRange = { section = "Display", key = "ShowRange", type = "boolean" },
}))
local display = assert(mod.settings.define("display", {
    label = "Beacon display",
    storage = assert(client.settingsFile(path, codec)),
    fields = {
        { id = "showRange", type = "boolean", label = "Show range", default = true },
    },
}))
```

The mapping key `showRange` matches the schema field ID. It reads and writes `ShowRange` under `[Display]`. Omit `section` for a key before the first section header. The codec handles booleans, finite numbers and single-line strings. Edits preserve unrelated keys, comments and existing line endings. Call `display:reload()` to pick up an external edit immediately.

## Check your integration

1. With UE4SS and your packaged mod installed, start gameplay and press **Ctrl+Shift+F10**. Look for one `[Beacon Log]` entry with source `hotkey` in the UE4SS log.
2. With Kit installed as well, open **Mod Settings → Beacon Log** and run **Report beacon status**. The log should show source `menu`. Change **Show range** and confirm that the mod receives the new value. With INI storage, inspect the mapped entry after applying the change.
3. For connection diagnostics, inspect `mod:status()` or open **Mod Settings → Caretaker Kit → Compatibility**. Use `client.CLIENT_VERSION` to identify the embedded SDK. Use `mod:supports(namespace, major, feature)` or `mod:whenAvailable(...)` to check whether the running host offers a feature.

The full guide covers action contexts, icon and image formats, custom storage, asynchronous writes, and profile or world settings. [API index](../docs/developers/api.md) · [Developer guides](../docs/developers/README.md)
