# Settings fields: types, domains and controls

How to declare one entry of `fields` in [`mod.settings.define`](settings-define.md). [API index](../api.md)

Each field needs a unique `id`, display `label`, a `type` or `valueType`, and a valid `default`. `schemaVersion` is reserved as a field ID. The declaration order controls the form.

SDK 0.12.0 and Kit 0.13.0 negotiate `settings.2.fields`. The value type, allowed values and control can be chosen independently. `ui.widget` selects the control. An omitted widget uses the standard editor for its domain.

| Value and domain | Controls | Declaration |
|---|---|---|
| `boolean` | Toggle | `valueType="boolean"`. Lua `true` or `false`. |
| `number` / `integer`, free or bounded | Numeric `input`, bounded `slider` | Finite numbers, and integral values for `integer`. Use `domain={kind="range",min=0,max=100,step=5}` or top-level `min`, `max` and `step`. Each constraint is optional for numeric input. Step must be positive and is measured from min or zero. A range slider needs both bounds. |
| Typed choices | Dropdown `select`, buttons `segments`, numeric stepped `slider` | `domain={kind="choices",values=…}` with scalar values or `{value=…,label=…}` entries. String choice values follow the ID rules. Numeric choice values stay numeric in callbacks and storage. |
| Several string choices | `checkboxes` | Set `multiple=true`, use a table of selected IDs for the default and `ui={widget="checkboxes"}`. The SDK getter returns an array in declaration order. Storage adapters receive IDs joined with commas. |
| `string` | Single-line `input`, `textarea`, RGB `color` picker, `quantity` (positive count or “All”) | Single-line UTF-8 up to 192 bytes. `textarea` also accepts tabs and line breaks. `color` expects `#RRGGBB`. `quantity` expects `"all"` or a decimal string from `"1"` through `"2147483647"`. |

`domain.kind="free"` leaves the value unconstrained by a list.

A discrete slider has one position per option. Up to eight options also get captions under the stops. When the captions would touch, Kit gives the slider the whole row, then hides the ones that still do not fit. The current choice is always shown beside the slider. Keep captions short.

```lua
local scan = assert(mod.settings.define("scan", {
    label = "Scan",
    fields = {{
        id = "radius", label = "Scan radius", valueType = "integer", default = 35,
        domain = {kind = "choices", values = {35, 40, 45, 50}},
        ui = {widget = "slider"}, unit = "meter",
    }},
}))
```

## Earlier declaration forms

Existing `type = "enum"` declarations take `options` as `{id, label}` pairs with string IDs. Existing `boolean`, `number`, `string`, `hint`, `unit`, `restart` and `legacyAction` declarations continue to work.

## Limits and older hosts

Catalogs with more than 12 choices are transmitted in pages. Existing group, value and transport byte limits still apply. On earlier hosts, the SDK projects basic controls and validates writes against the full schema.

Related: [Labels, help text, tags and validation](settings-field-options.md) · [Fields that need a restart](settings-restart.md)
