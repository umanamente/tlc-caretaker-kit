# Integrate Caretaker Kit as a coding agent

Use this guide to integrate Caretaker Kit SDK 1.2.0 into a UE4SS mod. Work in the mod's own repository. The SDK archive includes the [API index](api.md), one short article per call under `api/`, and [working examples](examples.md). Open the index first, then read only the articles for the calls you use.

## Discover what to integrate

Start from the release builder or package manifest and locate the `Scripts/main.lua` that players actually install. Follow its imports. Use the mod's menus, documentation and default configuration to identify what players can already change or trigger, then confirm each item in the code.

- **Settings.** For each player-facing option, find its label, default, valid values, reader, writer and where the game uses it. Identify whether the value belongs to a profile, a world or the mod's own file. Reuse its storage and existing values.
- **Actions.** Trace each player command, menu button and shortcut to its handler. Record default keys, when the action is allowed and who owns the input. Several routes may call the same handler. Register that action once and keep its guards.
- **Existing Kit support.** Look for an embedded SDK, registrations, stable IDs and unload cleanup. On an upgrade, compare them with the [SDK changelog](../../sdk/CHANGELOG.md) and keep existing IDs and player bindings. On a first integration, choose stable IDs for the settings and actions you found.

Use what you can verify in the project. If the mod only has settings or only has actions, integrate those. Ask the author about an item only when the code and documentation leave a player-facing decision unresolved.

## Implement and verify

1. **Use the released SDK.** Get `CaretakerKit-SDK-*.zip` from the assets of the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). Follow the guides and examples shipped with that version.
2. **Choose the minimum integration.** Vendor the tested client under a unique module prefix. Include the MIT license. Include the INI helper only if used. Keep the existing handler and adopt one SDK registration for the key. Extend the existing unload cleanup. Preserve any original guard that checks the current game state. [Before/after migration](migration.md)
   Call `mod.ui.setCategory` with the built-in category that fits the mod. Use the author's own category only if they ask for one. [Built-in categories](api/ui-setCategory.md)
3. **Choose one owner for each value.** An existing writer can be wrapped as an adapter. A mapped INI can remain the active store. A one-time import needs a destination and restart test. For game saves, define separate profile and world groups and wait for readiness. Do not treat a default returned alongside a loading status as a saved value.
4. **Check capability and callback boundaries.** Register standalone behavior at mod startup. Use `whenAvailable` for work requiring the host. Direct calls to `actions.invoke` belong on the game thread. A deferred write completes after the new value can be read. Treat a published description or an entry in the compatibility report as distinct from a successful gameplay action.
5. **Verify the packaged mod.** Run its available tests and inspect the archive for the private SDK, license and expected module paths. Compare the embedded client with the SDK manifest hash. With UE4SS alone, check that old settings load and each shortcut fires once. With Kit installed, trigger the same action from its advertised routes and confirm that a setting changed in Mod Settings survives a restart. Check unload and any fallback for a missing host feature. Report which checks ran and list the in-game steps that still need a player.

| Report back | Evidence |
|---|---|
| What changed | Entry point, stable IDs, binding owner, storage policy and path relative to the mod or profile. |
| What ran | Test commands and results, mod/SDK/host versions, tested game build and UE4SS revision when applicable. |
| What the user can reproduce | One expected log line or UI change per route, first-run and restart results, and any remaining manual checks. |

If a sample and the consumer's requirements differ, look up the specific method, its result and its capability in the reference before editing. Use the consumer's own action and error handling. [Troubleshooting by symptom](troubleshooting.md)

## Prompt to copy

Open the mod's project in your coding agent and paste this prompt.

```text
Add or update Caretaker Kit support in this mod. Follow this guide:
https://github.com/umanamente/tlc-caretaker-kit/blob/main/docs/developers/ai-integration.md
Find and integrate the mod's existing player settings and quick actions.
Keep saved settings and shortcuts working, including when Kit is absent.
Run the available tests and list any checks I should do in game.
```
