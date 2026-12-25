# Run your first Caretaker Kit mod

Start with **Demo Beta**. Its one action writes a numbered line to the UE4SS log, so you can see exactly who invoked it. The reference environment is The Last Caretaker Steam Update 7, build `27024100`, with UE4SS `527a483b`. Install a compatible UE4SS loader first.

## Install the smallest example

1. Download `CaretakerKit-SDK-1.2.0.zip` under **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). From a source checkout, run `python tools/build.py --sdk` to create the archive in `dist/`. Extract it to a working directory.
2. Close the game. In a test installation with UE4SS and no Kit host enabled, copy **only** `Mods/CaretakerKitDemoBeta` from the extracted archive into `Voyage/Binaries/Win64/ue4ss/Mods/`. The example includes its private SDK and enable marker.
3. From the title menu, choose **Install CaretakerKit** to open the mod page. Return to the game, load a world and press **Ctrl+Shift+F7** once after regaining control of the character. Find the following line in `Voyage/Binaries/Win64/ue4ss/UE4SS.log`. On a fresh run the first counter is 1. [Caretaker Kit on Nexus Mods](https://www.nexusmods.com/thelastcaretaker/mods/491)

```text
[CaretakerKit Demo Beta] invocation=1 source=hotkey route=local
```

4. Close the game. Download the player ZIP from the same release and extract its `Voyage` folder into the game directory. Restart. Open **Mod Settings**, select **Demo Beta** and choose **Ping Beta**. A new log line ends in `source=menu route=host`. In gameplay, press the original shortcut again. Its line ends in `source=hotkey route=host`.
5. Open the quick wheel with its default **F1** shortcut and choose **Ping Beta**. Look for `source=quickMenu route=host`. If you have edited the wheel, assign the offer to a slot first. Trigger each input once and check that each adds exactly one invocation.

The mod directory from the developer archive is ready to install. The source checkout stores the author's Lua under `demos/` and the distributable client under `sdk/`. The builder assembles the following tree. [Complete Demo Beta entry point](../../demos/CaretakerKitDemoBeta/Scripts/main.lua)

```text
ue4ss/Mods/CaretakerKitDemoBeta/
    enabled.txt
    LICENSE-CaretakerKit
    Scripts/
        main.lua
        ck_demo_beta/vendor/CaretakerKitClient.lua
```

## Make it yours

Rename the mod directory and its private Lua module, then change the `require` in `main.lua` to match. Set your own `modId`, `modVersion` and public `modName`. Give the action a stable local ID and replace its `run(event)` callback with your existing behavior. Pick a default chord that works in the target game. Kit remembers player assignments by mod and action ID.

Call `connect`, register the action and its default binding at startup. The SDK routes one shortcut even if the player later installs Kit. Add a host page with `whenAvailable` and disconnect during unload. In Demo Beta the same registration is used for the wheel and the shortcut.

```lua
assert(mod.quickMenu.offer(action, { text = "PING", background = "#5C452B", foreground = "#FFE1A7", direction = "E" }))
assert(mod.bindings.register(action, { default = "Ctrl+Shift+F7", showIn = { framework = true } }))
```

Include the MIT license with the mod. To check a private client against the archive on Windows, run `Get-FileHash .\Mods\CaretakerKitDemoBeta\Scripts\ck_demo_beta\vendor\CaretakerKitClient.lua -Algorithm SHA256` from the extracted archive and compare it with `clientSha256` in the root `BUILDINFO.json`. Updating the standalone SDK replaces the private Lua file in your mod's next release.

## Add a setting you can see working

Install the packaged `Mods/BeaconLog` in the same way. It uses **Ctrl+Shift+F10**. The report initially prints `range=35m` with a fresh example configuration. In **Mod Settings → Beacon Log**, turn off **Show range** and confirm with **OK**. The next report prints `range=hidden`. Restart and check the same result. Turn **Show range** back on, type `40` beside the **Range** slider and confirm. The report prints `range=40m`. The example also supplies English and Russian labels and a numeric slider. [Example files and INI walkthrough](examples.md) · [Integrating an existing mod](migration.md) · [SDK reference](api.md)
