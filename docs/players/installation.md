# Installing Caretaker Kit

Caretaker Kit 1.7.0 targets The Last Caretaker, Steam Update 8 (build `27464364`), with UE4SS revision `527a483b`. Install UE4SS first, then use `CaretakerKit-1.7.0-player.zip`.

1. Close the game and open The Last Caretaker's local files in Steam.
2. Extract the player ZIP into the game directory, merging its `Voyage` folder with the existing one.
3. Check that `enabled.txt` and `Scripts/main.lua` are under `Voyage/Binaries/Win64/ue4ss/Mods/CaretakerKit/`.
4. Start the game and open **Mod Settings** from the title or pause menu. Kit provides quick actions and the layout editor. Installing a compatible mod adds its actions and settings.

Kit follows the game's language. Choose **Caretaker Kit → Interface language** to override the game for Kit menus and messages. **Use game language** follows all 14 game cultures and falls back to English when the language is unavailable. Each mod supplies its own action names and setting labels.

Choose **Caretaker Kit → Interface theme** to try Classic (default), Midnight, Deep Ocean, Industrial or High Contrast. The change is immediate and saved separately from your pending mod edits. The quick-action editor and in-game wheel follow the same theme. Player and mod colors on individual slots are preserved. If Kit cannot save your choice, it restores the previous theme.

**Text highlights** is on by default. The sample below the theme picker shows how a key, a keyword and a warning look. Turn it off to read plain text in mod settings, tooltips and confirmation dialogs. The choice is saved with your theme. Only mods that mark words for emphasis use this feature.

## Mod Settings

Open **Mod Settings** in the lower-right corner of the pause menu. The same button appears on the title screen when the native mod catalog is hidden. Select a mod in the list to see its settings, actions and shortcuts.

Hover over a field’s information icon or click it to read the author’s help. The reset arrow appears beside a value that differs from its default. Hover over the arrow to see the default.

Switches show your selection immediately. **Changed** marks draft edits. **OK** applies them, **Cancel** closes the window and **Revert** discards the pending edits in all sections while keeping the window open. When the value beside a slider has a frame, click it to type an exact number. While a mod saves in the background, the menu displays **Saving…** until the mod confirms.

Mods that supply translations can offer their own language picker. Choosing a language previews the translated form and action buttons while preserving your other edits.

A button such as **Run** or **Deposit** performs the action named on its row. Older mods may show **Open** for the same command. Choosing a gameplay action from the pause menu resumes play. If you have pending edits, you can apply them before running the action, discard them and run it, or stay in settings.

Some mods change the button label as you play and explain the action below its name. When a mod asks for confirmation, check the question before continuing. **Cancel** or **Stay** leaves the action untouched.

During gameplay, a shortcut or a choice from the quick wheel or list can show a ten-second confirmation. Release the selection control, then press and release **Enter** or gamepad **A** to accept. Press **Esc** or **B** to cancel, or let the timer expire. The game keeps running. The prompt also works with a standalone mod that includes the updated client.

While **Mod Settings** opens, its button shows **Loading…** and the gear turns. Clicking the button again has no effect until the window is ready. If this takes a few seconds, a spinner appears. Choose **Stop** to return to the menu. You can open **Mod Settings** again at any time.

## Organize the mod list

Mods appear in the categories their authors chose. **Uncategorized** holds the rest. Your changes are saved as you make them and take effect without **OK**.

- Select a heading to collapse or expand it. The **⋯** button above the list collapses or expands all of them.
- Hover over a mod and select its star to add it to **Favorites** at the top. Select the star again to return the mod to its category.
- Drag a mod to another category or to a new position. Drag a heading to move the whole category. Hold a mod over a collapsed heading to open it. **Esc** cancels a drag.
- Select **＋** to create a category. Right-click a heading, or use its **⋯** button, to rename it, sort it, add a nested category or delete one you created. Deleting a category keeps its mods in the list.
- Right-click a mod to move it from a menu.
- Type in **Search mods** to filter by mod or category name. **Esc** clears the search.

To undo your categories, names and order, open **⋯** above the list and choose **Restore authors’ layout**. Favorites stay. Mods that you disable keep their place for when they return.

## Shortcuts

Open **Options → Keybindings → Mod keybindings**. Under the mod's name, select the key field to the right of the action. Choose **Choose shortcut**, then press the key or chord. **Esc** cancels capture, **Clear** removes the binding, and **Reset** restores the author's default.

In **Mod Settings**, open the same mod's **Shortcuts** tab. Both editors show the same binding. The mod author chooses which editors display it.

1. Click a binding. **Press keys** starts listening immediately. Press one key, optionally with Ctrl, Shift or Alt. Esc cancels. Tab moves focus.
2. If the game misses the key, select **Choose from list**. Pick the key and click the modifier buttons. For example, select **Semicolon** and enable **Ctrl**. Switching tabs keeps the pending choice. You can assign Tab from the list.
3. Compare the current and new shortcuts. Resolve any reported conflict and select **Confirm**. **Cancel** keeps the existing binding. **Clear binding** removes it and **Restore default** uses the mod's configured default after confirmation.

The list separates the number row from the numeric keypad. Turn on Num Lock to use keypad digits. Punctuation labels use the US keyboard symbols. The keycap on your layout can differ. A shifted symbol uses Shift and its base key, for example Shift and Equals for a plus sign on a US keyboard. Keypad plus is a separate option.

Kit handles additional punctuation, keypad and lock key overrides during gameplay for mods with older clients. Close menus and return to your character before testing. A mod that filters quick actions or uses a shortcut to close its own window may need an ordinary letter or function key instead. Restore the original binding or choose another key in that case.

## Quick actions

In **Mod Settings → Caretaker Kit** select **Opening shortcut**, enter a key or chord and choose **Confirm**. You can clear the binding or restore F1. Kit checks for conflicts with the game and registered mods. At its default, Kit uses F1 and the game's duplicate NumPad 1 remains available. Rebinding frees F1 for the native macro. If the game later claims your Kit shortcut, choose another one.

In **Quick-action layout**, choose **Wheel** or **List**. Press the opening shortcut once to open and again to close without invoking an action. Releasing the key leaves the menu open. Updates preserve your shortcut, sets, pages and assignments.

On the wheel, point in a direction or use the right stick. Mouse selection can give priority to callout labels. In the list, hover over a row, use the arrows or D-pad, or move the right stick up and down. Arrows and the D-pad also work on the wheel. Click, Enter, A or a right-stick press confirms. Esc, B or a world change cancels. Click the wheel center to cancel. If the menu remains open after switching applications, press Esc.

Change pages with the arrows by the counter, Page Up/Page Down, the mouse wheel or LB/RB. Wheel and list use the same page and slot order. Wheel slots run clockwise from the top.

Enter a name and choose **Create set** for another layout. Use **Rename**, choose 4, 8 or 12 slots per page, or **Add page**. **OK** saves the selected set, pages, assignments and colors. The in-game view opens on its first page. New mod offers go into the original set, adding pages as it fills. To move across pages, select the action in the destination slot editor. Disabled mods keep their slots for when they return.

For example, you can assign colors across eight pages of eight actions, choose **OK**, and find the same colors after a restart. Kit reads existing `wheel.ck` files when you update.

### Arrange the wheel

From the title or pause menu, open **Mod Settings → Caretaker Kit → Open settings**. The editor uses the same **OK**, **Cancel** and **Revert** controls as other settings.

- Drag an action to move it. The source dims and gets a dashed outline, a badge follows the pointer, and the destination previews the icon, label and color. Release to move, or press **Esc** to cancel. Two occupied slots swap.
- The tray below the wheel contains unassigned actions. Drag an action to the wheel to assign it, or back to the highlighted tray to free its slot. Dropping a tray action onto an occupied slot returns the previous action to the tray.
- Click a sector or its label, or choose **Assign slot**, to edit its assignment and color. Empty sectors use a neutral fill and regain their chosen color when reassigned.

Adding a mod preserves existing positions. Empty slots keep their numbers, omit labels and leader lines, and leave the wheel open when clicked. Expanding to 8 or 12 slots preserves the four cardinal directions. From 8 to 12, each diagonal moves 15° clockwise within its quadrant. Shrinking keeps matching directions and returns displaced actions to the tray.

## Changes that need a restart

Select **Game restart required** above **Mod Settings** in the title or pause menu, or select the amber strip inside the window. The number counts saved settings that differ from their values at launch and require a restart. The list groups these settings by mod. Select a row to go to its editor. A filtered row is revealed temporarily without changing the global filters.

The arrow in the list restores that setting's startup value. **Restore startup values** restores the listed settings together. Both prepare edits for review. **OK** saves all your edits, including any other pending changes. **Revert** discards all unsaved edits. The arrow in the regular field editor still selects the mod's default.

The notice clears when the last difference is saved back to its startup value or you restart the game. Kit compares the first available values for the active profile and world separately. A temporarily unavailable group returns to the comparison when it loads. For world settings, check the save status and save your game before exiting.

## Profile and world settings

A **Profile** group applies across worlds on the current Steam account. Edits are written locally immediately. The next game save includes a profile snapshot in the current world's slot.

A **This world** group becomes available after loading. **Saved locally. Waiting for game save** means the edit survives an unsaved exit. Loading the same world stages it for the next native save. **Waiting for game save** alone means the mod stores this group only in the game's save. Leaving now restores the selected slot's previous value on next load.

If the pending copy and the loaded data diverge, choose **Use game data** or **Use local copy**. Save a new world once before editing a mirrored world group so Kit can identify that world.

Kit includes world data and a profile snapshot in normal game saves. Its local `.ck` files live in `Voyage/Saved`, outside `SaveGames`. On a fresh installation, loading a world containing a profile snapshot makes that snapshot available. Steam Cloud transfer remains unverified.

## Unavailable settings

In **Mod Settings**, a world-only group asks you to load a save. While a group is waiting, **Stop waiting** pauses its background reads until you select **Retry**, even if you close and reopen the menu. This button is available for mods using SDK 0.13 or later. Other groups continue updating. After seven seconds you can retry or expand **Details for the mod author**. A read error offers these actions immediately. **Copy for author** copies the short report so you can send it yourself.

Other settings remain editable. **OK** applies available edits and keeps the window open if some edits are still waiting for their group. If the group has a new revision when it returns, review the current value and choose **Keep my value** to confirm your edit. **Revert** discards pending edits.

## Debug and Cheat filters

Enable **Debug** to see development tools or **Cheat** to see settings that grant a gameplay advantage. Both filters apply to all mods, and Kit remembers them the next time you open the game. Hiding a field preserves its saved value.

The symbols beside the global Debug and Cheats filters also identify tagged fields. The bottom of a mod’s settings lists hidden fields by the filters that hide them. Authors can keep a tagged field visible with either filter off.

## Mod compatibility

In **Mod Settings**, enable the **Debug** filter and open **Caretaker Kit → Compatibility**. Each detected SDK mod lists its version, embedded SDK version, Kit version, negotiated protocol and available features. A mod with no common protocol stays in standalone mode.

**Client update available** means the mod author can update the embedded SDK. If Kit lacks a requested feature, the report asks the player to update Kit. SDK update notices appear only in this debug tab.

Choose **Copy for author** and paste the report into a message. If the game browser cannot write to the clipboard, it selects the report so you can press **Ctrl+C** or use **Copy** from the context menu. The report includes mod details, versions, capabilities and the official SDK link when the build manifest supplies one.

## Other mods’ hotkeys

The first visit to this tab starts the scan. The progress bar shows when Kit is finding files, then displays the number checked, the total and the percentage. Choose **Cancel scan**, switch tabs or close Mod Settings to stop. The last completed list stays available during a refresh and after cancellation. If you cancel the first scan, choose **Refresh** or reopen the tab to start again.

Open **Caretaker Kit → Other mods’ hotkeys** for a read-only list of shortcuts found in enabled Lua mods. Expand an entry to see the source file and line. For example, a direct `RegisterKeyBind(Key.F9, ...)` appears as F9. A computed key means the script chooses the key at runtime. For OrganizedCaretaker, the list also includes explicit shortcuts from its Config.ini. Choose **Refresh** after changing a mod or its configuration. A source entry can be conditional on a game or menu state.

The ⚒ icon marks this tab as a diagnostic tool. It is available with Debug on or off. Amber keys and the count indicate likely conflicts between actions that can receive the same shortcut. Each combination counts once. For example, two global F9 menu shortcuts warn on both rows. Escape to close a mod window, Enter to submit, and left click inside a window stay in the list. Choose **Show all matches** to see expected overlaps and possible matches with an explanation. Two raw Escape handlers may both fire if their windows are open. Open the tab or choose **Refresh** to check the current window state for supported mods. A mod with an unrecognized handler has an unknown context. Modified shortcuts are checked separately, and game action names and keys come from the player's current control profile.

## Local settings

Open the Windows folder %LOCALAPPDATA%/CaretakerKit to back up your local settings. The mods folder contains one directory per mod, with one JSON per group. The host folder contains language.ck, theme.ck, visibility.ck and modlist.ck, which holds your mod list layout. Updated mods migrate their own legacy files when first used. Mods with an older embedded SDK may still keep files at the root of Local AppData. Shortcuts and wheel layouts stay with each Kit installation.

## Update and uninstall

To update, close the game and extract the new player ZIP over the previous installation. Your shortcuts and wheel layout are kept.

To uninstall, close the game and remove the CaretakerKit folder from Mods. That folder stores shortcuts in `bindings.ck` and the wheel layout in `wheel.ck`. Keep copies of these two files if you want to restore those settings later.

### Why does Install CaretakerKit appear after uninstalling?

Other mods can include a small Kit client. If the game cannot find Kit, these clients share one **Install CaretakerKit** button. You can keep playing with standalone mods. There is no need to reinstall the game.

The name below the button identifies the mod showing it. Select that row to see all active Kit mods. **+2** means two more mods are using Kit. Select the row again to close the list. Only **Install CaretakerKit** opens Nexus Mods.

Choose **×** to hide the button and list. Choose **«** to bring them back. The client remembers your choice across menus and restarts in `%LOCALAPPDATA%/CaretakerKit/host/install-notice.json`. If Windows prevents saving, the choice lasts for this game session. If you see only the original button, check for updates to the mods that include the Kit client. One active mod with an updated client is enough.
