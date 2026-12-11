# Connect an existing mod

Start from the installed mod's `Scripts/main.lua`. Find the function which performs the action, the current `RegisterKeyBind` call, any ownership check for the mod's window, the settings reader and writer, and the existing `ModRef.OnUnload`. Record a standalone run before changing them. Keep the mod's package layout, ID choices and license in view. [Installable example](examples.md)

## Transfer ownership of a shortcut

Suppose the existing mod binds `Ctrl+Shift+F10` to `openWindow` and closes its window during unload. Keep those owner functions. Replace the old registration and extend the same unload handler. The example assumes `openWindow`, `windowOwnsInput` and `closeWindow` already exist in the mod.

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

Wire each entry point to the named action once. If the original hotkey toggled a window, keep that toggle in `run`. `ownsInput` allows the shortcut to reach the action while the window has the cursor. A `gameplay` action selected from pause runs when gameplay resumes. Use `context = "any"` for a command that can actually run without a character. Call `mod.actions.invoke(open)` from your own game-thread button handler if it should share the same checks.

## Preserve existing preferences

| Existing source | Integration |
|---|---|
| Existing reader and writer | Supply `storage.read()` and `storage.apply(changes, sourceRevision)`. Return a revision that changes with the underlying data. Make an acknowledged write visible to the reader. Keep both UIs on this path. |
| Existing INI | For a file deployed by a mod manager, call `client.prepareUserFile` with its legacy path and the packaged template. Read the returned path at startup and use `client.settingsFile(path, ini.codec(mapping))` for edits. An existing external user-owned INI can continue to use its original path. [Beacon Log mapping](../../demos/BeaconLog/Scripts/beacon_log/settings.lua) |
| Move from an old store to local JSON | Use `importFrom`. Return `nil, "missing"` for a missing source. Supply a valid table for a successful read. Test first launch, restart and a corrupt destination. [Import module](examples/import_ini.lua) |
| Existing save or account data | Identify the account or world before reading. Surface a temporary status while waiting. For migration into a Kit scope, submit validated values when the new handle is ready and record migration only after confirmed success. [Storage and conflict handling](README.md#steam-profile-and-world-saves) |

Subscribe once with `prefs:onChanged`, then read the initial value explicitly. Write from your own UI through `prefs:set` or `prefs:apply`. When a separate system changes the underlying store, use `prefs:reload()`. Treat boolean `false` as data and check readiness separately. For async writes keep the edited draft until completion and accommodate both synchronous and pending returns.

## Upgrade an embedded SDK

To move from development SDK 0.14.1 to the first public SDK 1.0.0, replace the embedded modules and keep the existing registrations. The public API, stable IDs and saved data carry over. For mods upgrading from 0.14.0, this also fixes a false `settings_conflict` on an unchanged JSON or INI file. Concurrent edits to the underlying file still require a fresh read.

Replace the entire private client with the chosen distribution and update the INI helper from that SDK if the mod ships it. Retain the MIT license. Keep mod, group, field and action IDs stable. Compare your private file with the manifest hash. Check `client.CLIENT_VERSION` for diagnostics and ask `mod:supports(...)` for the actual capability. See the compatibility report for the host, mod and client versions.

## Verify the packaged mod

1. Test the installed mod ZIP with only UE4SS. Exercise the original action, existing UI and preferences. A single recognized press should cause one invocation.
2. Install Kit. Trigger the same action from each advertised surface. Rebind the action, apply, return to gameplay and verify the new key. Make one edit in each settings UI, restart and compare the resulting values.
3. Check unload and subsequent startup, including the owner's original cleanup. If one feature is optional, test with a host lacking it. Record the tested game/UE4SS, Kit and embedded SDK versions alongside the results. [Diagnostic guide](troubleshooting.md)
