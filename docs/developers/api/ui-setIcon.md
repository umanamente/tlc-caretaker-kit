# `mod.ui.setIcon(spec)`

Sets the icon of the whole mod in the Mod Settings list. [API index](../api.md)

Call it after `connect`. Pass a catalog ID, `{file="UI/icon.svg"}` or `nil` to clear. Returns `true` or `nil, reason`, for example `invalid_mod_icon` or `disconnected`.

```lua
assert(mod.ui.setIcon("inventory"))
```

The development archive lists built-in icons and IDs in `SDK/CaretakerKit-IconCatalog.html`. An unset or unknown ID, or a failed image load, produces an outline ring while preserving title alignment.

Place custom icons under the mod directory, for example `Mods/MyMod/UI/settings.svg`.

```lua
assert(mod.ui.setIcon({ file = "UI/settings.svg" }))
```

Use UTF-8 SVG, PNG, WebP or JPEG, up to 8 KiB per file. A square SVG `viewBox` such as `0 0 24 24` works well. For raster icons, 48×48 or 64×64 pixels usually suffice. The SDK sends an image and the UI fits it proportionally into a 22×22 px cell, or 20×20 px on narrow screens. The mod name supplies the accessible button label. [SVG image mode](https://www.w3.org/TR/SVG/latest/conform.html#secure-animated-mode)

Support is negotiated as `ui/1/modIcons`. Older hosts still display pages and actions. When supporting an older embedded SDK, check for `mod.ui.setIcon` before calling it.

Action rows and the F1 wheel have separate appearance options. [`mod.ui.image`](ui-image.md) · [`mod.quickMenu.offer`](quickMenu-offer.md)
