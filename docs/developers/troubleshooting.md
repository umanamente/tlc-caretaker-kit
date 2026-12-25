# Diagnose an integration

## Collect the facts first

1. Note the exact installed mod, its embedded SDK version and the Kit version.
2. In an English UI, enable **Debug** under **Mod Settings**, open **Caretaker Kit → Compatibility** and choose **Copy for author**.
3. In the mod's log, print `client.CLIENT_VERSION` and `mod:status().status`.
4. For a settings problem, read both results of `group:get(fieldId)`. The second one is the status.

Then find your symptom below. [Capability matrix](api/capabilities.md)

## The mod does not connect

| Symptom or status | What to check |
|---|---|
| Lua reports “module not found” | Check the installed ZIP, not just the source tree. For `require("my_mod.vendor.CaretakerKitClient")`, the file must be at `Scripts/my_mod/vendor/CaretakerKitClient.lua` under the running mod. Check `enabled.txt`, the letter case of the path and the INI helper if you use it. |
| `host_unavailable`, `negotiating`, `handshake_timeout` | `host_unavailable` is the normal status without Kit. If Kit should be running, check that its folder is enabled and read the UE4SS log. Wait for the game-thread polling loop. If the timeout stays, compare both versions and the compatibility report. |
| `no_common_protocol`, `invalid_welcome`, `client_unsupported`, `host_unsupported` | Record both versions. If the client does not know a capability, ship a newer SDK with the mod. If the host lacks a feature, keep the local path working and tell the player which host feature is required. Check a capability only after negotiation. |
| `duplicate_mod_id`, `invalid_consumer`, `roster_full` | Look for duplicate folders or two active copies of the mod. Check that the ID and version are valid and stable. `roster_full` means the host cannot accept another mod. A copy of a demo under a different folder still needs a new mod ID and a new private module prefix. |

## Actions, shortcuts and pages

| Symptom or status | What to check |
|---|---|
| A key does nothing, or fires twice | Check the Kit editor and `mod.bindings.get(action)`. For host-managed punctuation and keypad overrides, an older client reports an unassigned local chord. Allow the `quickMenu` source in the action. Return to gameplay and test one press. Remove duplicate private registrations. `key_unavailable` can mean that UE4SS lacks the named key or modifier. [Shortcuts and host-managed keys](api/bindings-register.md) |
| The page is missing or the action is refused | Check the result of `registerPage` and whether the host offers `ui.1.registerPage`. Look at `canRun` and `run` in the mod's log. On `stale_action` or `stale_registration`, use the current registration. Registering again makes the old handle invalid. |
| An icon or illustration is missing | Use a path relative to the installed mod folder. Check for `invalid_image_path`, `image_file_unavailable`, `invalid_image_format`, `invalid_image_size` or the page image budget. A wheel texture needs a cooked object path. [`mod.ui.image`](api/ui-image.md) |

## Settings

| Symptom or status | What to check |
|---|---|
| The value looks like the default, or the menu shows “waiting” | Read the second result of `get`. Load the intended world, wait for the account, or show the provider's reason. On `settings_polling_paused`, choose **Retry**. `settings_world_anchor` means the world needs one native save first. [Unavailable groups](api/settings-unavailable.md) |
| `settings_invalid_file`, `settings_schema_version`, `settings_invalid_value` | Look at a copy of the file and its backup. Check the BOM and format, duplicate INI keys, the schema version, value types and the declared domain. Use `acceptStored` only for old values that your mod can really use. |
| `settings_conflict`, `settings_busy`, `result_unknown` | Read the current values again before retrying. A conflict means the source or the expected revision changed. Busy means a write is still running. On an unknown outcome, check whether the requested value already took effect. |
| `settings_replica_conflict` | Ask which copy should win. Call `group:resolve("save", callback)` or `group:resolve("local", callback)` on a mirrored group, then check readiness and persistence. [`prefs:resolve`](api/prefs-persistence.md) |
| `settings_path_unavailable` | The Windows CRT could not represent the profile path, and Windows supplied no usable ASCII short name. Existing files are preserved. Local storage works for a Windows profile whose path the current system code page supports. |
| `settings_storage_unavailable`, `settings_read_failed`, `settings_write_failed` | Check the group's storage policy, the negotiated scope capability, that the parent folder exists and that the file is accessible. A custom provider must return the saved values on its next read. [Storage contracts](api/settings-custom-storage.md) |

## Report a problem

A small reproduction names six things: the input that triggered it, the current menu or world, the action or group ID, both versions, the first failing status and the value you expected.

The numbered log line of Demo Beta tells a missing input from a double dispatch. [Run Demo Beta](quick-start.md)
