# One-time import with `importFrom`

The `importFrom()` option of [`mod.settings.define`](settings-define.md) seeds the default local JSON store from an older source. [API index](../api.md)

The loader calls it only while both the destination JSON and its backup are missing.

| Return value | Meaning |
|---|---|
| A table of mapped values | The source was read, even if all values equal their defaults. The client validates fields and creates the JSON once. |
| `nil, "missing"` | The old file is absent. The group uses its declared defaults. |
| `nil, reason` | The import failed. |

The original remains available for rollback. An import error or a corrupt destination leaves the source intact. Declaring `importFrom` with any store other than the default local one, or with a value that is not a function, returns `invalid_settings_import`.

This example takes field IDs from an INI mapping. `legacy` is an adapter from [`client.settingsFile`](client-settingsFile.md) with an [`ini.codec`](ini-codec.md).

```lua
importFrom = function()
    local values, revision = legacy.read()
    if not values then return nil, revision end
    if revision == "" then return nil, "missing" end
    return values
end
```

To migrate into a profile or world scope instead, read the old source and explicitly submit validated values with `apply` after the new scope becomes available. [Profile and world settings](settings-scoped.md)

[Complete import module](../examples/import_ini.lua) · [Local store and legacy layouts](settings-storage.md)
