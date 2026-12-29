# Run your first Caretaker Kit mod

In about ten minutes you will install a tiny example mod, press its shortcut and see the result in a log file. Then you will add Kit and watch the same action arrive from the menu and from the quick wheel.

The example is **Demo Beta**. It has one action, which writes a numbered line to the UE4SS log. The line says where the request came from, so you can see exactly what happened.

## Before you start

- The Last Caretaker with a compatible UE4SS loader installed. The reference environment is Steam Update 8, build `27464364`, with UE4SS `527a483b`.
- `CaretakerKit-SDK-1.4.0.zip` from **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest), extracted to a working folder. From a source checkout, `python tools/build.py --sdk` creates the same archive in `dist/`.
- A test installation of the game where Kit is not installed yet.

## Step 1. Run the mod without Kit

1. Close the game.
2. Copy **only** `Mods/CaretakerKitDemoBeta` from the extracted archive into `Voyage/Binaries/Win64/ue4ss/Mods/`. The folder already contains its own copy of the SDK and the `enabled.txt` marker.
3. Start the game and load a world. When you control the character, press **Ctrl+Shift+F7** once.
4. Open `Voyage/Binaries/Win64/ue4ss/UE4SS.log` and find this line. On a fresh run the counter is 1.

```text
[CaretakerKit Demo Beta] invocation=1 source=hotkey route=local
```

`route=local` means the mod handled its own shortcut. Kit was not involved.

Return to the title menu. On a fresh profile, **Demo Beta** appears below **Install CaretakerKit**. Select the name to check the list of active Kit mods. Select **×**, restart the game and confirm that only **«** remains. Select **«** to restore the button. Only **Install CaretakerKit** opens the [mod page on Nexus Mods](https://www.nexusmods.com/thelastcaretaker/mods/491).

## Step 2. Add Kit and run the same action

1. Close the game. Download the player ZIP from the same release and extract its `Voyage` folder into the game directory. Start the game.
2. Open **Mod Settings**, select **Demo Beta** and choose **Ping Beta**. The new log line ends in `source=menu route=host`.
3. In gameplay, press **Ctrl+Shift+F7** again. The line ends in `source=hotkey route=host`.
4. Press **F1** to open the quick wheel and choose **Ping Beta**. The line ends in `source=quickMenu route=host`. If you have edited the wheel before, assign the action to a slot first.

Each input must add exactly one line. `route=host` means Kit delivered the request to the mod.

## What is inside the example

The mod folder from the archive is ready to install. In the source checkout, the example's Lua is under `demos/` and the SDK client is under `sdk/`. The builder assembles this tree. [Complete Demo Beta entry point](../../demos/CaretakerKitDemoBeta/Scripts/main.lua)

```text
ue4ss/Mods/CaretakerKitDemoBeta/
    enabled.txt
    LICENSE-CaretakerKit
    Scripts/
        main.lua
        ck_demo_beta/vendor/CaretakerKitClient.lua
```

`main.lua` does four things at startup:

1. Connects with `client.connect`.
2. Registers the action and its default shortcut. The SDK routes that one shortcut even if the player installs Kit later.
3. Adds a page for the Kit menu inside `whenAvailable`, which runs only when a host is present.
4. Disconnects when the mod unloads.

The same action is offered to the wheel and bound to the shortcut:

```lua
assert(mod.quickMenu.offer(action, { text = "PING", background = "#5C452B", foreground = "#FFE1A7", direction = "E" }))
assert(mod.bindings.register(action, { default = "Ctrl+Shift+F7", showIn = { framework = true } }))
```

## Step 3. Make it yours

1. Rename the mod folder and its private Lua module. Change the `require` in `main.lua` to match.
2. Set your own `modId`, `modVersion` and public `modName`.
3. Give the action a stable local ID and replace its `run(event)` callback with your own behavior. Kit remembers player assignments by mod ID and action ID, so do not change them later.
4. Pick a default shortcut that works in the game.
5. Include the MIT license with your mod.

To update the SDK later, replace the private Lua file in your mod's next release.

To check that your copy of the client matches the archive, run this on Windows from the extracted archive. Compare the result with `clientSha256` in the root `BUILDINFO.json`.

```text
Get-FileHash .\Mods\CaretakerKitDemoBeta\Scripts\ck_demo_beta\vendor\CaretakerKitClient.lua -Algorithm SHA256
```

## Step 4. See a setting work

Install the packaged `Mods/BeaconLog` in the same way. Its shortcut is **Ctrl+Shift+F10**.

1. Press the shortcut. With a fresh example configuration the report prints `range=35m`.
2. In **Mod Settings → Beacon Log**, turn off **Show range** and confirm with **OK**.
3. Press the shortcut again. The report prints `range=hidden`.
4. Restart the game and check that the result is the same.
5. Turn **Show range** back on, type `40` beside the **Range** slider and confirm. The report prints `range=40m`.

On the **Report beacon status** row, **Log** writes the same report as the shortcut. After the first report the button reads **Log again**. Preview Russian to see **Записать ещё раз**. Choose **Revert** to return to the previous language. [Custom button captions](api/actions-register.md#button-captions)

## Where to go next

[Example files and INI walkthrough](examples.md) · [Add Kit to an existing mod](migration.md) · [API reference](api.md)
