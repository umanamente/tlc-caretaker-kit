# Connect an existing mod

This guide adds Caretaker Kit to a mod that already works. You keep your own functions. You only change who registers the shortcut and who reads and writes the settings. [Installable example](examples.md)

## Before you change anything

Open the installed mod's `Scripts/main.lua` and find these five things:

1. The function that performs the action.
2. The current `RegisterKeyBind` call.
3. Any check that tells whether the mod's window owns the input.
4. The code that reads and writes settings.
5. The existing `ModRef.OnUnload`.

Run the mod once without Kit and note how it behaves. You will compare against this later. Keep the mod's package layout, IDs and license as they are.

## Move the shortcut to the SDK

Suppose the mod binds `Ctrl+Shift+F10` to `openWindow` and closes its window during unload. Keep those functions. Replace the old key registration and extend the same unload handler. The example assumes `openWindow`, `windowOwnsInput` and `closeWindow` already exist in the mod.

```diff
-RegisterKeyBind(Key.F10, { ModifierKey.CONTROL, ModifierKey.SHIFT }, openWindow)
+local client = require("my_mod.vendor.CaretakerKitClient")
+local mod = assert(client.connect({
+    modId = "author.my-mod", modVersion = "1.0.0", modName = "My Mod",
+}))
+local open = assert(mod.actions.register("open", {
+    label = "Open My Mod", context = "gameplay",
+    ownsInput = windowOwnsInput, run = function() openWindow() end,
+}))
+assert(mod.bindings.register(open, { default = "Ctrl+Shift+F10" }))
+assert(mod.quickMenu.offer(open, { text = "OPEN" }))
 ModRef.OnUnload = function()
+    mod:disconnect()
     closeWindow()
 end
```

What to keep in mind:

- Register each action once and point every entry point at it.
- If the old hotkey toggled a window, keep that toggle inside `run`.
- `ownsInput` lets the shortcut reach the action while your window has the cursor.
- A `gameplay` action chosen from the pause menu runs when gameplay resumes. Use `context = "any"` only for a command that can really run without a character.
- If your own button should go through the same checks, call `mod.actions.invoke(open)` from its handler on the game thread.

[`mod.actions.register`](api/actions-register.md) · [`mod.bindings.register`](api/bindings-register.md)

## Give a command its own button caption

If you used `readValue` only to change **Open** to a verb, replace it in the action registration. Keep the action ID and handler. The change-value hint disappears. A genuine setting can keep its `readValue` callback and its hint.

```diff
-    readValue = function() return "Run" end,
+    buttonLabel = "Run",
```

For a translated verb, use `buttonLabel = L:key("run", "Run")`. Update the embedded SDK and the player's Kit to see the caption. Existing versions still run the command and show **Open** when no value is supplied. [Caption priority and compatibility](api/actions-register.md#button-captions)

Use `readButtonLabel` if the verb depends on the current state. You can keep `buttonLabel` as its fallback and supply an independent `buttonHint`. Before relying on [confirmation](api/actions-register.md#confirmation), replace the client inside the mod. Installing only a new host leaves an old client free to ignore `confirm`.

## Keep the existing settings

Pick the row that matches how your mod stores settings today.

| Your mod has | What to do |
|---|---|
| Its own reader and writer | Pass `storage.read()` and `storage.apply(changes, sourceRevision)`. Return a revision that changes when the data changes. After a successful write, the reader must return the new values. Make your own UI use this path too. [Custom storage](api/settings-custom-storage.md) |
| An INI file | If a mod manager deploys the file, call `client.prepareUserFile` with its old path and the packaged template. Read the returned path at startup and use `client.settingsFile(path, ini.codec(mapping))` for edits. An INI that the user already owns outside the mod can keep its original path. [`client.prepareUserFile`](api/client-prepareUserFile.md) · [Beacon Log mapping](../../demos/BeaconLog/Scripts/beacon_log/settings.lua) |
| An old store that you want to replace with Kit's JSON | Use `importFrom`. Return `nil, "missing"` when the old file is absent and a table of values when it was read. Test the first launch, a restart and a corrupt destination. [One-time import](api/settings-import.md) · [Import module](examples/import_ini.lua) |
| Data in the game save or tied to the account | Identify the account or world before reading. Show a temporary status while waiting. To move into a Kit scope, submit validated values when the new handle is ready, and mark the migration done only after the write is confirmed. [Profile and world settings](api/settings-scoped.md) |

Then follow these rules in your code:

- Subscribe once with `prefs:onChanged`, then read the first value yourself.
- Write from your own UI through `prefs:set` or `prefs:apply`.
- When something else changes the stored data, call `prefs:reload()`.
- `false` is a real value. Check the status separately to know whether the group is ready.
- For asynchronous writes, keep the edited draft until the write completes. Handle both an immediate result and `"pending"`.

## Upgrade an embedded SDK

To add [text highlights](api/ui-richText.md), update the embedded client before calling `mod.ui.richText`. Pass existing labels unchanged until you opt in. When shipping a shared source file with older SDKs, guard the new call and supply a plain fallback.

```lua
local title = mod.ui.richText and mod.ui.richText("[accent]BOOST[/accent] mode") or "BOOST mode"
```

1. Replace the whole private client file with the new one. If the mod ships the INI helper, update it from the same SDK.
2. Keep the MIT license and keep all mod, group, field and action IDs.
3. Compare your private file with the hash in the SDK manifest.

Use `client.CLIENT_VERSION` for diagnostics and `mod:supports(...)` to learn what actually works. The compatibility report shows the host, mod and client versions.

Moving from development SDK 0.14.1 to the first public SDK 1.0.0 needs only these steps. The public API, stable IDs and saved data carry over. For mods on 0.14.0, the upgrade also fixes a false `settings_conflict` on an unchanged JSON or INI file. Concurrent edits to the file itself still require a fresh read.

## Check the packaged mod

1. **Without Kit.** Install the built mod ZIP with only UE4SS. Try the original action, the existing UI and the settings. One press must cause one invocation.
2. **With Kit.** Trigger the same action from every place it is offered. Rebind it, apply, return to gameplay and check the new key. Change one setting in each settings UI, restart and compare the values.
3. **Unload and restart.** Check unload and the next startup, including your own cleanup. If a feature is optional, test with a host that lacks it.

Write down the game, UE4SS, Kit and embedded SDK versions next to the results. [Troubleshooting](troubleshooting.md)
