# `mod.ui.richText(value)`

Highlight individual words in Mod Settings. [API index](../api.md) · [Live labels](i18n-catalog.md)

Pass a string or a live `L:key(...)` reference. Returns a reference for a group or field `label`, field `shortDescription` (or `hint`), field `description`, action `label`, `buttonHint` or `confirm` question. Unwrapped strings stay literal.

```lua
local rich = mod.ui.richText
local tools = assert(mod.settings.define("tools", {
  label = "Dismantling", storage = "session",
  fields = {{
    id = "boost", label = rich("[accent]BOOST[/accent] mode"),
    type = "boolean", default = true,
    shortDescription = rich("Hold [key]RMB[/key] to dismantle faster."),
    description = rich("Uses [warning]50% more power[/warning].\n- Release [key]RMB[/key] to stop.")
  }}
}))
```

Use `rich(L:key("boost.help"))` for a translation. Put the tags inside each translated sentence so the language preview can move or omit emphasis.

| Tag | Purpose |
|---|---|
| `[accent]BOOST[/accent]` | A feature name or keyword |
| `[key]RMB[/key]` | A framed input name |
| `[info]Normal speed[/info]` | Information |
| `[success]Ready[/success]` | Positive state |
| `[warning]Low power[/warning]` | Caution |
| `[danger]Delete[/danger]` | Risk or destructive operation |
| `[muted]Optional[/muted]` | Secondary text |
| `[color=#FF8844]Copper[/color]` | Custom RGB color. Kit lightens dark colors for readability. |

Use flat, matching lowercase tags around nonempty text on one line, without square brackets inside. Unsupported tags and HTML display literally. In help, combine styling with existing markup such as `**[success]Ready[/success]**`. Keep warnings understandable without color.

The call returns `nil, "invalid_rich_text"` for an unsupported input type or `nil, "disconnected"` after disconnecting. The receiving declaration validates resolved text. Source text must be valid UTF-8 up to 16 KiB. Plain labels, hints and questions retain their 160-byte limit. Help retains its 8 KiB limit. Only the first 64 matching spans per string get color. If a shared record would overflow, Kit drops optional styling first.

The client negotiates `ui.1.richText` automatically. The player can turn off **Text highlights**. Older hosts, quick menus and native gameplay prompts receive plain text without recognized tags. Update the embedded SDK before using the function. [Migration](../migration.md#upgrade-an-embedded-sdk)
