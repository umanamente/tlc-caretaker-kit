# Settings fields: labels, help text, tags and validation

Optional keys of one entry of `fields` in [`mod.settings.define`](settings-define.md). [API index](../api.md) · [Types and controls](settings-fields.md)

| Field key | Contract |
|---|---|
| `shortDescription` (or `hint`) | Short explanation shown below the label. |
| `description` | Up to 8 KiB of help text that opens on hover, focus or click. Supports paragraphs, list lines starting with `- `, **bold** and inline code. HTML is displayed literally. |
| `unit` | Appears beside the value. |
| `restart=true` | Marks a change needing a restart. [Restart fields](settings-restart.md) |
| `legacyAction` | The previous action ID. The field replaces that action's row in the editor. |
| `tags`, `alwaysVisible` | Filter categories, described below. |
| `validate(value, proposed)` | Extra check of a changed field, run before group validation. Return `true` or `false, message`. |
| `acceptStored(value)` | Admits specific valid historical values when reading a tightened domain. They survive reads and unrelated edits. It does not authorize new edits outside the current domain. |

Labels, descriptions, units and choice labels accept plain strings or `L:key(...)` references. [Live labels](i18n-catalog.md)

Wrap a group or field `label`, `shortDescription`, `hint` or `description` with [`mod.ui.richText`](ui-richText.md) to highlight individual words. Help still supports bold, code and list lines.

The return-arrow icon shows the default on hover and reserves its space when the value is already at its default.

## Validation

For extra checks, return `true` or `false, message` from `field.validate(value, proposed)` or `group.validate(proposed)`. The SDK checks the entire proposed group before calling the storage writer. A localizable message can be an `L:key(...)` reference.

```lua
{ id = "radius", label = "Scan radius", valueType = "integer", default = 35,
  domain = {kind = "range", min = 5, max = 50, step = 5},
  description = "Choose a **distance**.\n- The default is 35 metres.",
  validate = function(value, proposed)
      if value > 40 and not proposed.longRange then return false, "Enable long range first." end
      return true
  end,
  acceptStored = function(value) return value == 52 end }
```

## Tags

A field or action may declare `tags={"debug"}` for development tools or `tags={"cheat"}` for gameplay advantages. Players enable these categories in the global filters. Every tag on a row must be enabled for it to appear. Set `alwaysVisible = true` on a field to keep it visible with its tag icons regardless of these filters. Each hidden field contributes once to each disabled tag that hides it. Additional stable tag IDs get their own filter. For example, a mod can use `experimental` for features being tested.
