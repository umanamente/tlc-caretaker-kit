# Integrate Caretaker Kit as a coding agent

Use this guide in the **consumer mod's** repository. The entry point is its installed `Scripts/main.lua`. The SDK reference and sample modules can be read directly from the developer archive. The framework repository has its own instructions for changes to the SDK. [API reference](api.md) · [Settings reference](settings-api.md) · [Working mod](examples.md)

## A task to give your agent

> Integrate Caretaker Kit SDK 1.0.0 into this UE4SS mod. Expose the existing [action] from [current handler or shortcut]. Keep [current settings file or save scope] readable. Inspect my package layout and unload handler first. Preserve existing behavior with UE4SS alone. Use the public SDK API and the provided examples. Run the mod's tests and check the packaged files in standalone and hosted configurations. Report the versions, results and any in-game checks still needed.

Replace the bracketed items with the mod's actual names. If you only want a shortcut and a wheel offer, say so. If the action needs a player, tell the agent what should happen on the title screen or while paused.

## Working sequence

1. **Trace the mod first.** Find the real Lua path used by the release builder, the code registering the existing key, the action it delegates to, the window or input owner, and the existing unload handler. Trace a setting from its UI to its reader/writer and its consumers. Record mod, action and field IDs already in use.
2. **Choose the minimum integration.** Vendor the tested client under a unique module prefix. Include the MIT license. Include the INI helper only if used. Keep the existing handler and adopt one SDK registration for the key. Extend the existing unload cleanup. Preserve any original guard that checks the current game state. [Before/after migration](migration.md)
3. **Choose one owner for each value.** An existing writer can be wrapped as an adapter. A mapped INI can remain the active store. A one-time import needs a destination and restart test. For game saves, define separate profile and world groups and wait for readiness. Do not treat a default returned alongside a loading status as a saved value.
4. **Check capability and callback boundaries.** Register standalone behavior at mod startup. Use `whenAvailable` for work requiring the host. Direct calls to `actions.invoke` belong on the game thread. A deferred write completes after the new value can be read. Treat a published description or an entry in the compatibility report as distinct from a successful gameplay action.
5. **Verify with the actual package.** Check the installed directory, module name, both SDK headers when applicable and the client SHA-256. Run one recognized input per advertised route. Test old configuration, restart, unload and a host with a missing optional feature. Report observed output. Keep fixture results and live game checks identifiable.

| Report back | Evidence |
|---|---|
| What changed | Entry point, stable IDs, binding owner, storage policy and path relative to the mod or profile. |
| What ran | Test commands and results, mod/SDK/host versions, tested game build and UE4SS revision when applicable. |
| What the user can reproduce | One expected log line or UI change per route, first-run and restart results, and any remaining manual checks. |

If a sample and the consumer's requirements differ, look up the specific method, its result and its capability in the reference before editing. Use the consumer's own action and error handling. [Troubleshooting by symptom](troubleshooting.md)
