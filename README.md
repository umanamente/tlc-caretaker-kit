# Caretaker Kit 1.4.0

<a href="https://www.nexusmods.com/thelastcaretaker/mods/491"><img src="https://www.google.com/s2/favicons?domain=www.nexusmods.com&amp;sz=32" width="18" height="18" alt=""> Nexus Mods</a>

![Caretaker Kit Mod Framework banner with an offshore platform](docs/assets/readme-banner.png)

Caretaker Kit is an optional framework for The Last Caretaker Lua mods. Authors can expose existing actions, shortcuts and settings through one private SDK. Players can use a compatible mod standalone and install Kit to get the shared settings screen and quick wheel. This version targets Steam Update 7 (build `27024100`) with UE4SS `527a483b`.

**Players** — unpack `CaretakerKit-1.4.0-player.zip` into the game root. [Installation and controls](docs/players/installation.md)

**Mod authors** — download `CaretakerKit-SDK-1.1.0.zip` from **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest) for the Lua modules, licensed examples and offline guides. Every release includes the SDK. [Quick start](docs/developers/quick-start.md) · [API reference](docs/developers/api.md) · [Working examples](docs/developers/examples.md) · [Developer index](docs/developers/README.md)

For profile and world settings, see [how saving and restoration work](docs/players/installation.md#profile-and-world-settings).

Open **Mod Settings** in the lower-right corner of the pause menu. The same button appears on the title screen when the native mod catalog is hidden. To open a mod window from **Esc → Mod Settings**, select its command and return to your character.

To change a shortcut, open the mod's **Shortcuts** tab and click the binding. Press the keys directly or select **Choose from list** to set punctuation, keypad keys and modifiers with the mouse. [Shortcut controls and compatibility](docs/players/installation.md#shortcuts)

Mods are grouped by category. Drag them to reorder, star your favorites and add categories of your own. [Organize the mod list](docs/players/installation.md#organize-the-mod-list)

Enable **Debug** to see **Caretaker Kit → Compatibility**. This tab shows versions, negotiated features and the reason for any limitation for each detected mod. You can copy the report for its author. [Compatibility guide](docs/players/installation.md#mod-compatibility)

## Using an AI coding agent?

Open your mod's project in your coding agent. Copy this prompt into its chat.

```text
Add or update Caretaker Kit support in this mod. Follow this guide:
https://github.com/umanamente/tlc-caretaker-kit/blob/main/docs/developers/ai-integration.md
Find and integrate the mod's existing player settings and quick actions.
Keep saved settings and shortcuts working, including when Kit is absent.
Run the available tests and list any checks I should do in game.
```

For changes to the framework itself, see the [repository instructions](AGENTS.md).

## Quick actions

In **Mod Settings**, switches show your selection immediately. **Changed** marks draft edits. **OK** applies them, **Cancel** closes the window and **Revert** discards edits while keeping it open. The wheel editor uses the same controls for the layout, colors and mouse selection.

**Game restart required** appears above **Mod Settings** and inside the window when saved changes need a restart. Select the notice to compare [startup and saved values](docs/players/installation.md#changes-that-need-a-restart) across mods, open a field or restore one or all startup values.

For schema-based settings, **Reset** restores a field's default in the draft. Demo Alpha saves its preferences as JSON in the Windows user profile. Beacon Log uses its own INI file. For background writes the menu displays **Saving…** until the mod confirms.

From the title or pause menu, open **Mod Settings → Caretaker Kit → Open settings**. Choose 4, 8 or 12 slots. Dragging dims the source and adds a dashed outline. A badge follows the pointer and the destination previews the icon, label and color. Release to move, or press **Esc** to cancel. Two occupied slots swap.

The tray below the wheel contains unassigned actions. Drag an action to the wheel to assign it, or back to the highlighted tray to free its slot. Dropping a tray action onto an occupied slot returns the previous action to the tray. Empty sectors use a neutral fill and regain their chosen color when reassigned. Click a sector or its label, or choose **Assign slot**, to edit its assignment and color.

Press **F1** in-game to open quick actions. Press **F1** again, press **Esc**, or click the center to close. Click, press **Enter** or press **A** to confirm. The right stick selects a direction.

The HUD fills the screen. The default mouse mode selects by direction from the center, even at the screen edge. With label priority enabled, hovering over a callout selects its slot. Directional selection applies elsewhere.

The wheel starts with eight slots. Adding a mod preserves existing positions. Empty slots keep their numbers, omit labels and leader lines, and leave the wheel open when clicked. Assign them in settings. Expanding to 8 or 12 preserves the four cardinal directions. From 8 to 12, each diagonal moves 15° clockwise within its quadrant. Shrinking keeps matching directions and returns displaced actions to the tray. Layout settings live in `Mods/CaretakerKit/wheel.ck`.

| Bundled example | Default shortcut | Where to observe the result |
|---|---|---|
| Demo Beta | `Ctrl+Shift+F7` | One numbered log entry from the selected route. |
| Demo Alpha | `Ctrl+Shift+F6` | Numbered log entry and a persistent display group in Mod Settings. |
| Beacon Log | `Ctrl+Shift+F10` | A status report reflects the current range preference from the example INI. |

In **Options → Keybindings → Mod keybindings**, select the key field to the right of the action, choose **Choose shortcut** and enter the chord. In **Mod Settings**, open the mod's Shortcuts tab, select the action and confirm its new binding. Both editors use `Mods/CaretakerKit/bindings.ck`. [Player guide](docs/players/installation.md)

## Installing the demo archive

1. Close the game. Copy the required directories from the archive's `Mods` folder to `Voyage/Binaries/Win64/ue4ss/Mods/`. Each `enabled.txt` enables its mod. To try standalone mode, install only the demos. One **Install CaretakerKit** button appears after a few seconds.
2. With Kit installed, open **Mod Settings** from the title screen or native Mods catalog. In a loaded world, open **Esc → Mod Settings**. Click **Ping Alpha** and **Ping Beta**.
3. Return to your character. Press `Ctrl+Shift+F6` for Alpha and `Ctrl+Shift+F7` for Beta. Each press should increase that action's `invocation` count in `ue4ss/UE4SS.log` by one. The `source` and `route` fields identify the trigger and delivery route. Demo actions only write to the log.
4. To uninstall the examples, close the game and remove the installed demo directories. The player guide describes how to keep your layout when removing Kit.

See the [author guide](docs/developers/README.md) for the public API and the [maintainer guide](docs/maintainers/README.md) for the build, architecture and in-game checks.
