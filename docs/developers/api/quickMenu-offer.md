# `mod.quickMenu.offer(ref, options)`

Offers an existing action for a slot of the quick-action wheel. [API index](../api.md)

For a [guarded action](actions-register.md#confirmation), the wheel or list closes before the SDK asks for a fresh confirmation. Button captions and hints belong to Mod Settings. The slot still uses its own appearance.

`ref` is a local action ID or the current action registration. Returns `true` or `nil, "invalid_offer"` / `"invalid_offer_style"`. All options are optional.

| Option | Contract |
|---|---|
| `text` | Up to four Unicode characters inside the slot. Without explicit text the framework uses initials from the action label. |
| `icon` | A **cooked Unreal object path**, for example `/Game/MyMod/UI/T_Net.T_Net`. Include `text` as a fallback if the texture fails to load. |
| `background`, `foreground` | Separate `#RRGGBB` values. The player can override the background. |
| `direction` | Initial placement: `N`, `NE`, `E`, `SE`, `S`, `SW`, `W` or `NW`. An occupied position falls back to a free slot. Initial placement respects existing player assignments. |
| `defaultPinned` | Defaults to true. Set it false to let the player add the offer from the catalog. |

```lua
assert(mod.quickMenu.offer(action, {
    text = "NET",
    background = "#5C452B",
    foreground = "#FFE1A7",
    direction = "E",
}))
```

The `label` from `actions.register` appears at the end of a callout. Assignments use the stable mod/action ID pair and survive restarts and temporary mod removal.

Inclusion negotiates as `quickMenu/1/offer` and appearance as `quickMenu/1/appearance`. Calls without options remain compatible with early SDK versions. Local bindings are independent of quick-menu offers.

A settings-list icon, a row illustration and a wheel icon use different formats. [`mod.ui.setIcon`](ui-setIcon.md) · [`mod.ui.image`](ui-image.md) · [`mod.actions.register`](actions-register.md)
