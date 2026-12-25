# `ini.codec(mapping)`

Builds an INI codec for [`client.settingsFile`](client-settingsFile.md). [API index](../api.md)

INI support ships separately in `SDK/CaretakerKitIni.lua`. Copy it alongside the private SDK when using INI.

Map field IDs to `{section=…, key=…, type=…}`. Defaults are the section before the first header, the field ID itself, and `"string"`. Types are `boolean`, finite `number` and single-line `string`. Returns a codec with `decode` and `encode`, or `nil, "invalid_ini_mapping"`.

```lua
local ini = require("my_mod.vendor.CaretakerKitIni")
local codec = assert(ini.codec({
    enabled = { key = "debug_enabled", type = "boolean" },
    scale = { section = "Display", key = "Scale", type = "number" },
}))
local legacy = assert(client.settingsFile(configPath, codec))
```

The codec edits mapped keys and preserves sections, unrelated lines, comments, BOM and existing line endings. Section and key lookup is case-insensitive. Duplicate mapped keys, invalid values or a bad mapping surface errors and leave the source intact. Supply a custom codec for a different INI dialect.

[Source and expected INI files](../examples.md#read-and-write-an-existing-ini) · [INI codec source](../../../sdk/CaretakerKitIni.lua) · [Working INI group](../../../demos/BeaconLog/Scripts/beacon_log/settings.lua)
