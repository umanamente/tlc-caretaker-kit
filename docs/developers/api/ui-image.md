# `mod.ui.image(path, alt)`

Loads an illustration for a row of a settings page. [API index](../api.md)

Place a PNG, JPEG or WebP under the mod directory, such as `Mods/MyMod/UI/collection.webp`. Pass a path relative to the installed mod root, with forward slashes, up to 240 bytes. Supply short alt text for an informative image and an empty string (the default) for a decorative one.

Returns an image table usable as `row.image`, or `nil, reason`.

Files may be up to 18 KiB. Encoded images and alt text share a 32 KiB budget per page, including metadata.

```lua
local picture, reason = mod.ui.image("UI/collection.webp", "Paint samples in the collection")
if reason then print("Caretaker Kit image: " .. reason .. "\n") end

assert(mod.ui.registerPage("main", {
    label = "My Mod",
    buttons = {{ action = openCollection, image = picture }},
}))
```

A missing file leaves the button usable. Query support with `mod:supports("ui", 1, "rowImages")`. Older hosts render the page with ordinary buttons.

A settings-list icon, a row illustration and a wheel icon use different formats. [`mod.ui.setIcon`](ui-setIcon.md) · [`mod.quickMenu.offer`](quickMenu-offer.md) · [`mod.ui.registerPage`](ui-registerPage.md)
