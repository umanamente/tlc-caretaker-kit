# `client.settingsFile(path, codec)`

Wraps an existing settings file as a storage adapter for [`mod.settings.define`](settings-define.md). [API index](../api.md)

Use it when your mod has a file but lacks read/write methods. It creates a synchronous adapter in an existing writable directory. Returns an adapter or `nil, "invalid_settings_codec"`. Pass the adapter as `storage`.

The client limits files to 32 KiB, checks the original revision, validates an encoded round trip, reads back new values and publishes the prepared file through a temporary file and a backup.

## Codec contract

| Call | Contract |
|---|---|
| `codec.decode(bytes)` | Return `values, document` or `nil, reason`. An absent file may call `decode("")`, which can return an empty document. A document can retain formatting, comments and unmapped data. |
| `codec.encode(changes, document, values)` | Return the new bytes or `nil, reason`. The adapter passes back the document from decoding unchanged, and the current source values. Include untouched data when encoding. |

For INI files, use the ready codec. [`ini.codec`](ini-codec.md)

```lua
local ini = require("my_mod.vendor.CaretakerKitIni")
local legacy = assert(client.settingsFile(configPath, assert(ini.codec({
    enabled = { key = "debug_enabled", type = "boolean" },
    scale = { section = "Display", key = "Scale", type = "number" },
}))))

local prefs = assert(mod.settings.define("display", {
    label = "Display",
    storage = legacy,
    fields = {
        { id = "enabled", label = "Enabled", type = "boolean", default = true },
        { id = "scale", label = "Scale", type = "number", default = 1 },
    },
}))
```

The adapter has `read()` and `apply(changes, sourceRevision)`. For a direct read, capture `values, revision = legacy.read()` and pass that exact revision to `legacy.apply(delta, revision)`. Group consumers normally let `prefs:apply` perform this sequence. [Adapter contract](settings-custom-storage.md)

Related: [`client.prepareUserFile`](client-prepareUserFile.md) for the path · [One-time import into JSON](settings-import.md) · [Source and expected INI files](../examples.md#read-and-write-an-existing-ini)
