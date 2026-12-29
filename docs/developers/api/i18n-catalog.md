# Localization object: `L:key`, `L:text`, `L:resolveCode`, `L:refresh`

Methods of the object returned by [`mod.i18n.define`](i18n-define.md). [API index](../api.md)

| Call | Use |
|---|---|
| `L:key(key[, fallback])` | Returns a live display-text reference. Use it for fields, options, units, action names, [button captions](actions-register.md#button-captions), pages and groups so Kit can refresh them when the language changes. Plain strings also work there. |
| `L:text(key[, fallback])` | Resolves to a string for immediate use by the mod. Search order is preview/current locale, English, source locale, then the explicit fallback or key. |
| `L:resolveCode(preference)` | Returns the supported locale code for an explicit preference or the detected game language. Tries the complete game tag and its parents, aliases, then English or the source locale. |
| `L:refresh()` | Re-evaluates the bound preference or game language and republishes translated data when the language changes. No return value. The SDK calls this when its language preference changes. |

```lua
local scan = assert(mod.settings.define("scan", {
    label = L:key("radius"),
    fields = {{
        id = "radius", valueType = "integer", default = 35,
        domain = {kind = "choices", values = {35, 40, 45, 50}},
        ui = {widget = "slider"}, unit = "meter",
        label = L:key("radius"), shortDescription = L:key("short"),
    }},
}))
print(L:text("radius") .. "\n")
```
