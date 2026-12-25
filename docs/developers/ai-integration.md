# Integrate Caretaker Kit as a coding agent

Use this guide to integrate Caretaker Kit SDK 1.2.0 into a UE4SS mod. Work in the mod's own repository.

## Read only what you need

This page is the whole workflow. The reference is split so that you load one small article per call, 1–3 KB each. Skip the other guides unless a row below sends you there.

| The mod has | Open |
|---|---|
| Any integration | [`client.connect`](api/client-connect.md) · [`mod:disconnect`](api/mod-disconnect.md) |
| A command or hotkey | [`mod.actions.register`](api/actions-register.md) · [`mod.bindings.register`](api/bindings-register.md) |
| A menu button or wheel entry | [`mod.ui.registerPage`](api/ui-registerPage.md) · [`mod.quickMenu.offer`](api/quickMenu-offer.md) |
| Player options without a file format to keep | [`mod.settings.define`](api/settings-define.md) · [Field types](api/settings-fields.md) · [`prefs:get`](api/prefs-get.md) |
| An INI the player already edits | [`client.prepareUserFile`](api/client-prepareUserFile.md) · [`client.settingsFile`](api/client-settingsFile.md) · [`ini.codec`](api/ini-codec.md) |
| Its own reader and writer | [Custom storage](api/settings-custom-storage.md) |
| Options saved per account or per world | [Profile and world settings](api/settings-scoped.md) |
| Any other call | [API index](api.md), then that call's article |
| A failure status | [Troubleshooting](troubleshooting.md) |
| An older embedded SDK | [SDK changelog](../../sdk/CHANGELOG.md) |

Always call `mod.ui.setCategory` with the built-in category that fits the mod. Use the author's own category only if they ask for one. [Category IDs](api/ui-setCategory.md)

## Discover what to integrate

Start from the release builder or package manifest and locate the `Scripts/main.lua` that players actually install. Follow its imports. Use the mod's menus, documentation and default configuration to find what players can already change or trigger, then confirm each item in the code.

- **Settings.** For each player-facing option, find its label, default, valid values, reader, writer and where the game uses it. Identify whether the value belongs to a profile, a world or the mod's own file. Reuse its storage and existing values.
- **Actions.** Trace each player command, menu button and shortcut to its handler. Record default keys, when the action is allowed and who owns the input. Several routes may call the same handler. Register that action once and keep its guards.
- **Existing Kit support.** Look for an embedded SDK, registrations, stable IDs and unload cleanup. On an upgrade, keep existing IDs and player bindings. On a first integration, choose stable IDs for the settings and actions you found.

Integrate what you can verify. If the mod only has settings or only has actions, integrate those. Ask the author only when the code and documentation leave a player-facing decision unresolved.

## Implement

1. **Use the released SDK.** Get `CaretakerKit-SDK-*.zip` from the assets of the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). Vendor the client unchanged under a module prefix unique to the mod. Include the MIT license. Include the INI helper only if used.
2. **Keep the mod's own behavior.** Keep the existing handler and every guard that checks the game state. Replace the old key registration with one SDK registration. Extend the existing unload cleanup. [Before and after diff](migration.md)
3. **Give each value one owner.** Wrap an existing writer as an adapter, or keep a mapped INI as the active store. A one-time import needs a destination and a restart test. For game saves, define separate profile and world groups. A default returned with a loading status is not a saved value.
4. **Respect capability and thread boundaries.** Register standalone behavior at startup. Use `whenAvailable` for work that requires the host. Call `actions.invoke` on the game thread. Complete a deferred write after the new value can be read.

## Verify and report

Run the mod's tests. Inspect the built archive for the private SDK, the license and the expected module paths. Compare the embedded client with the SDK manifest hash. List the in-game checks you could not run, in this form:

- With UE4SS alone, old settings load and each shortcut fires once.
- With Kit installed, the same action runs from each advertised route, and a setting changed in Mod Settings survives a restart.
- Unload works, and any fallback for a missing host feature works.

A published description or an entry in the compatibility report does not prove that the gameplay action succeeded.

| Report back | Evidence |
|---|---|
| What changed | Entry point, stable IDs, binding owner, storage policy and path relative to the mod or profile. |
| What ran | Test commands and results, mod, SDK and host versions, tested game build and UE4SS revision when applicable. |
| What the user can reproduce | One expected log line or UI change per route, first-run and restart results, and the remaining manual checks. |

## Prompt to copy

Open the mod's project in your coding agent and paste this prompt.

```text
Add or update Caretaker Kit support in this mod. Follow this guide:
https://github.com/umanamente/tlc-caretaker-kit/blob/main/docs/developers/ai-integration.md
Find and integrate the mod's existing player settings and quick actions.
Keep saved settings and shortcuts working, including when Kit is absent.
Run the available tests and list any checks I should do in game.
```
