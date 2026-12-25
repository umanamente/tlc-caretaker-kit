# `client.prepareUserFile(modId, name, options)`

Prepares an editable user file, such as an INI, and returns its path. [API index](../api.md)

Call it at startup when a mod ships a settings template or previously wrote to an installed INI. It returns a usable path under `%LOCALAPPDATA%/CaretakerKit/mods/<encoded modId>/`, or `nil, reason`. It works before `connect` and without a Kit host. Pass this path to the gameplay reader and to [`client.settingsFile`](client-settingsFile.md). Older embedded SDKs can be identified by checking for the function.

## Where the content comes from

An existing user file wins. If it is missing, the SDK copies the first available file in this order: the user's `.bak`, `options.legacyPath`, its `.bak`, then `options.defaultPath`. Both options are optional paths supplied by the author.

A successful copy preserves the exact bytes, including comments, BOM and line endings. Source files and deployment links stay intact. An empty source is valid. Unreadable or oversized files report an error. If every source is missing, the result is `nil, "missing"`. When a manager removes the old INI during an upgrade, only a surviving copy can supply those settings.

## File name and errors

Use a single filename of 1–64 ASCII ID characters. The file keeps its name. Choose a distinct filename from your local JSON groups. Windows device names, trailing dots and SDK sidecars (`.bak`, `.tmp`, `.import`, `.lock` and `.lock.*`) are reserved. Invalid arguments return `invalid_settings_path`.

File reads are bounded to 32 KiB. Preparation can also return `settings_path_unavailable`, `settings_read_failed`, `settings_invalid_file`, `settings_write_failed` or `settings_conflict`. A caller can retry after a competing writer finishes.

```lua
local configPath, reason = client.prepareUserFile("author.my-mod", "config.ini", {
    legacyPath = oldInstalledIniPath,
    defaultPath = packagedTemplatePath,
})
if not configPath then print("Settings file: " .. tostring(reason) .. "\n") end
```

[Packaged INI example](../examples.md#read-and-write-an-existing-ini) · [`ini.codec`](ini-codec.md)
