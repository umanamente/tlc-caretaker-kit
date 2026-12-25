# `mod.i18n.define(config)`

Declares the mod's translations and returns its localization object `L`. [API index](../api.md)

Declare one localization catalog configuration per mod. Returns the localization object or `nil, reason` such as `invalid_locale_catalog` or `invalid_language_binding`. [Methods of `L`](i18n-catalog.md)

| `config` key | Contract |
|---|---|
| `sourceLocale` | Required. The author's source locale. |
| `catalogs` | Required. One dictionary or `function(key) → string or nil` per locale. Locale IDs are case-insensitively unique and `auto` is reserved. |
| `names` | Optional display names of the locales. |
| `aliases` | Optional map of additional normalized lower-case tags to catalog codes. |
| `gameLanguage()` | Optional function that supplies a culture tag. |
| `picker` | Optional language selector, described below. |

The game-language detector tries the regional tag, then its parent tags. Missing translations fall back to English and then the source locale.

## Language picker

With several catalogs the SDK adds a language preference automatically, bound to `localization.language`. The default preference follows the game. A language edit previews the translated form before OK. Revert restores the saved language and clears the form's drafts.

| `picker` value | Effect |
|---|---|
| `{widget="select"}` or `{widget="segments"}` | A dropdown or buttons. Other keys are `label`, `autoLabel` and `autoKey`. |
| `false` | Follow the game without a selector. |
| `{bind="display.uiLanguage", widget="segments", autoKey="my.auto"}` | Reuse an existing preference. Configure it **before** declaring the bound `display` group. The bound field uses `"auto"` as default. |

The automatic language group counts toward the limit of eight settings groups per mod. Keep stored IDs and numbers independent of translated labels. The schema decoration performed inside the SDK is internal.

## Example

```lua
local L = assert(mod.i18n.define({
    sourceLocale = "en",
    catalogs = {
        en = {radius = "Scan radius", short = "Distance from the ship.",
              language = "Language", ["language.auto"] = "Follow game language"},
        ru = {radius = "Радиус поиска", short = "Расстояние от корабля.",
              language = "Язык", ["language.auto"] = "Как в игре"},
    },
    names = {en = "English", ru = "Русский"},
    picker = {widget = "segments"},
}))
```

Translated field metadata needs `settings.2.fields`. [Complete bilingual catalog](../../../demos/BeaconLog/Scripts/beacon_log/settings.lua) · [Field labels and help text](settings-field-options.md)
