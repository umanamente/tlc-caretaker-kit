# Caretaker Kit maintainer guide

- `sdk/CaretakerKitClient.lua` implements the distributable SDK, standalone input and transport. The build copies the same file into the host and the private vendor directory of each demo.
- `src/CaretakerKit/Scripts/main.lua` starts the service and game adapter. `service.lua` manages negotiation, registration and routing. `menu.lua` attaches to the Update 7 widgets.
- `demos/` contains three independent consumers. Demo Alpha and Beta exercise routing. Beacon Log demonstrates an existing INI, a localized form and an action reading the current values. `tools/build.py` builds the developer archive without installing it.
- [Wire protocol](protocol.md), [test records](testing.md) and [architectural decisions](adr/README.md).

## Interface language

Write Kit interface text, SDK examples and documentation in English. The SDK reads the game language for its native menu entry and missing-host notice. The host uses the same selection for Lua messages and embedded HTML screens. Kit loads the selected catalog from `caretakerkit/locales/` and supplies the same messages to the browser. Keep message keys and numbered placeholders aligned across all 13 translations. English is the source and fallback.

Translate Kit's controls before inserting mod labels, player-named layouts or saved values. Action IDs, protocol fields and storage keys stay the same across languages.

## SDK 0.7.0 size

With LF endings the core grew from 73,090 to 78,124 bytes and from 1,618 to 1,717 lines. A basic schema still needs one file and one `settings.define` call. Common file handling, validated import and asynchronous acknowledgements use the existing transport. Only INI users load the separate 7,814-byte codec. Other text formats plug into `settingsFile(path, codec)`.

## Building

Run `python tools/build.py --player` to produce the game-root ZIP in `dist/` and print its SHA-256. The instructions, license, host and SDK version metadata, and runtime files go under `Voyage/Binaries/Win64/ue4ss/Mods/CaretakerKit/`.

Run `python tools/build.py --sdk` to build the separately downloadable SDK with its changelog, offline guides and runnable examples. Run `python tools/build.py` for the local prototype bundle, standalone Lua client and SHA-256. The builder checks the versions, archive contents and copies of the client. UE4SS is required to run the mods. [Release procedure](releases.md)

`project.json` specifies a stable `recommendedClient` and optional official `sdkUrl`. The builder validates the stable version and absolute HTTPS URL without credentials, then writes both to `BUILDINFO.json` and `Scripts/caretakerkit/manifest.lua` for offline use. Local builds use `null` for the URL. Supply the official SDK file or release URL when preparing a public release.

The full suite requires Python, `lupa.lua54`, Playwright and an installed Chromium, Chrome or Edge. Run `python -m unittest discover -s tests -v`. The fixture gives each mod its own Lua state, controls the clock and connects states only through a string buffer.

For a fresh Windows checkout, create an environment with `py -m venv .venv`, install the Python packages with `.venv\Scripts\python -m pip install lupa playwright`, and run `.venv\Scripts\python -m unittest discover -s tests -v`. The browser tests discover an installed Chrome or Edge, or a Chromium executable on PATH. Building the archives alone uses the Python standard library.

## Listing published integrations

Publish the framework and its own examples first. After the PaintManager update is released, confirm the released source contains the integration and add the first entry to the [published integrations section](../developers/examples.md#published-mod-integrations). Link to the GitHub repository, the consumer release or tag, and a permanent `blob/<commit>/…` link showing a real SDK call. Give the consumer and embedded SDK versions, describe what the reader can learn, and link a settings adapter or test when available. Apply the same procedure to later mods with published source. Local integration bundles and historical acceptance records can help prepare a walkthrough.

## Documentation checks for a release

Run the full suite and all three builds from the checkout. For a focused pass on the SDK ZIP run `python -m unittest discover -s tests -p test_developer_examples.py -v`. Open `docs/developers/quick-start.md` in the extracted archive. Follow the Beta checks with and without Kit, then compare the Beacon Log INI fixtures and verify the restart behavior. Record live observations with the exact game, UE4SS, host and client versions. Keep the public entry point, SDK/INI comments and examples in sync with the API. [Repository instructions](../../AGENTS.md)

## Before the first public release

Review on December 6, 2026. Version 0.10.2 included the single-file SDK, standalone input, shortcut editor, typed settings, storage adapters and a 4/8/12-slot wheel with player assignments, colors and mouse selection. The mod list offers 42 icons and an outline ring as its fallback.

Version 0.11.0 exposed mod shortcuts on the native Keybindings tab. Both editors share an assignment, and the mod author chooses where it appears. [Update 7 checks](testing.md)

Version 0.12.0 with SDK 0.10.0 added profile and world groups, `save` and `mirrored` policies, load-time restoration and persistence statuses. [Storage protocol](protocol.md)

Version 0.12.1 moved profile snapshots into native saves. Pending mirrored edits survive an unsaved exit through local files outside `SaveGames`. [Storage protocol](protocol.md)

| Area | Readiness and remaining checks |
|---|---|
| Quick actions | Rebindable opening key, press-to-toggle, wheel/list views, sets and pages are implemented. The Lua fixture covers controller navigation and confirmation. A physical controller check remains open. [Test record](testing.md#quick-actions-before-the-first-public-release) |
| SDK compatibility | SDK 0.11.0 and local Kit 0.12.1 added the compatibility screen, offline recommendations and copyable reports. Holding a shortcut across a standalone-to-host handoff was tested in Lua. Set the official `sdkUrl` before release. [Test record](testing.md#sdk-compatibility-diagnostics) |
| Documentation and acceptance | Review the player guide, API examples, integration instructions, architecture and release procedure against the final package. The [ADR index](adr/README.md) covers storage and compatibility. Test installation and end-to-end scenarios from the final ZIP. Record the SDK version, SHA-256 and changes for mod authors. |

Steam Cloud transfer remains unverified. Testing it is outside the first-release work plan and acceptance criteria. Local game checks cover save and restore. [Test record](testing.md)

Since 0.3, the editor and HUD use `UI/wheel.html` for SVG geometry, typography and styles. `wheel_settings.js` adds assignment editing, `wheel_view.lua` loads the local UI, `wheel_layout.lua` owns persistent positions and `wheel.lua` returns input to the game before invoking the action. To bundle the three local integrations, run `python tools/build_integrations.py`. It reads the existing local mod packages and writes to `dist/`. [Unreal UWebBrowser](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/WebBrowserWidget/UWebBrowser?application_version=5.8)
