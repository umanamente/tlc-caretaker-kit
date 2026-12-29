# Caretaker Kit maintainer guide

- `sdk/CaretakerKitClient.lua` implements the distributable SDK, standalone input and transport. The build copies the same file into the host and the private vendor directory of each demo.
- `src/CaretakerKit/Scripts/main.lua` starts the service and game adapter. `service.lua` manages negotiation, registration and routing. `menu.lua` attaches to the Update 7 widgets.
- `demos/` contains three independent consumers. Demo Alpha and Beta exercise routing. Beacon Log demonstrates an existing INI, a localized form and an action reading the current values. `tools/build.py` builds the developer archive without installing it.
- [Wire protocol](protocol.md) describes host discovery, capability negotiation, requests and acknowledgements.

## Interface language

Write Kit interface text, SDK examples and documentation in English. The SDK reads the game language for its native menu entry and missing-host notice. The host uses the same selection for Lua messages and embedded HTML screens. Kit loads the selected catalog from `caretakerkit/locales/` and supplies the same messages to the browser. Keep message keys and numbered placeholders aligned across all 13 translations. English is the source and fallback.

Translate Kit's controls before inserting mod labels, player-named layouts or saved values. Action IDs, protocol fields and storage keys stay the same across languages.

## Settings, shortcuts and quick actions

A mod owns its action handler. The menu, shortcut and wheel refer to its stable ID. Keep session, owner, generation and sequence checks when routing events between Lua states. Both shortcut editors use the same assignment service. In `bindings.ck`, an empty binding clears the shortcut and removing an override restores the default.

A mod's settings schema declares the fields, storage and scope. Both the mod and Kit must use the same storage owner. Drafts remain in the editor until the player confirms them. A deferred writer acknowledges a change once its storage exposes the new value. [Settings and storage](../developers/api/settings-storage.md)

Players own the sets, pages, positions and colors in `wheel.ck`. An unavailable action keeps its slot. `wheel_layout.lua` manages persistent positions. `wheel.lua` restores game input before invoking the selected action. Cancellation returns input without dispatch.

The wheel editor and HUD share `UI/wheel.html`. The player build also uses the settings template, stylesheet and shortcut capture code in `tools/prototypes/mod-settings/`. Check changes to those files in both the browser prototype and the packaged interface.

The game's browser returns keys that the page leaves unhandled to the game, where Enter, Space or Escape can act on the menu behind the window. `UI/game_keys.js` claims such keys in both settings pages and performs their usual effect on buttons, checkboxes, text and dialogs. Letters typed into text fields and lists still pass, because the browser receives the character as a separate event. A new control that reacts to a key in its own `keydown` handler must call `preventDefault()`, and must let other keys reach the window.

## Building

Run `python tools/build.py --player` to produce the game-root ZIP in `dist/` and print its SHA-256. The instructions, license, host and SDK version metadata, and runtime files go under `Voyage/Binaries/Win64/ue4ss/Mods/CaretakerKit/`.

Run `python tools/build.py --sdk` to build the separately downloadable SDK with its changelog, offline guides and runnable examples. Run `python tools/build.py` for the local prototype bundle, standalone Lua client and SHA-256. The builder checks the versions, archive contents and copies of the client. UE4SS is required to run the mods. [Release procedure](releases.md)

`project.json` specifies a stable `recommendedClient` and optional official `sdkUrl`. The builder validates the stable version and absolute HTTPS URL without credentials, then writes both to `BUILDINFO.json` and `Scripts/caretakerkit/manifest.lua` for offline use. Local builds use `null` for the URL. Supply the official SDK file or release URL when preparing a public release.

The full suite requires Python, `lupa.lua54`, Playwright and an installed Chromium, Chrome or Edge. Run `python -m unittest discover -s tests -v`. The fixture gives each mod its own Lua state, controls the clock and connects states only through a string buffer.

For a fresh Windows checkout, create an environment with `py -m venv .venv`, install the pinned Python packages with `.venv\Scripts\python -m pip install -r requirements-dev.txt`, and run `.venv\Scripts\python -m unittest discover -s tests -v`. The browser tests discover an installed Chrome or Edge, or a Chromium executable on PATH. Building the archives alone uses the Python standard library.

## Listing published integrations

List released mods whose integration source is public in the [developer examples](../developers/examples.md). Link the repository, consumer release or tag, and a permanent source link showing an SDK call. State the consumer and embedded SDK versions and what another author can learn from the example.

## Documentation checks for a release

Run the full suite and all three builds from the checkout. For a focused pass on the SDK ZIP run `python -m unittest discover -s tests -p test_developer_examples.py -v`. Open `docs/developers/quick-start.md` in the extracted archive. Follow the Beta checks with and without Kit, then compare the Beacon Log INI fixtures and verify the restart behavior. Include the game, UE4SS, host and client versions when reporting a failure. Keep the public entry point, SDK/INI comments and examples in sync with the API. [Repository instructions](../../AGENTS.md)

## In-game checks

With Kit absent, load one mod with the original client and Demo Beta with the current client. Repeat with the order reversed. Confirm one install button. Open its mod list and check the source, the other mod and the count. Try the title menu, native mod catalog and pause menu. Check the **×** and **«** controls with a mouse and controller. Only the install action should open a browser. Collapse the button, restart, restore it and add Kit. Check that the entire control disappears when Mod Settings takes over.

From the title menu, open **Mod Settings** and press Enter and Space in a number field, a text field, the mod search and a set name in the wheel editor. The game must stay in the menu, and Space must appear in the text. Press both keys on a focused button and check that it acts once. In the wheel editor, click an empty area and press Escape. The editor must close and the game must stay in the menu.

In Beacon Log, use **Log** and check for one report and the **Log again** caption. Preview Russian, revert, then apply Russian. Confirm that the action name, button, hint and reset question change together and the wheel still says **LOG**. Try [resetting the counter](../developers/examples.md#try-a-guarded-action) with a shortcut, wheel and list. Check a held selection, cancellation, timeout and map travel. Verify that the normal game controls return after the prompt closes.

For the [restart field example](../developers/api/settings-restart.md), save one change from the pause menu. Check the count above **Mod Settings** and open the same list from the amber strip. Navigate to the field, return to the title menu, and verify the notice remains. Try restoring and cancelling, then restore and confirm with **OK**. Verify focus returns to the menu and the notice disappears. Save a new change and restart the game to check the new startup value.

Use an isolated game profile. With UE4SS alone, trigger Demo Beta's shortcut and check for one invocation. With Kit installed, invoke the same action through the menu and wheel. Rebind the shortcut and change a wheel slot, restart the game, then verify both choices and confirm the original key is free. For storage changes, apply a setting in Beacon Log and verify its INI after restart. [Examples and expected results](../developers/examples.md)
