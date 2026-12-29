# `mod.ui.registerPage(id, spec)`

Publishes an ordered page of action buttons in Mod Settings. [API index](../api.md)

`spec` is `{label=…, buttons={…}}`. Order the buttons by local action ID, action handle or `{action=ref, image=picture}`. Up to four pages per mod and 24 buttons per page.

Returns a page registration. Possible failures include `invalid_page`, `page_limit`, `unknown_action`, `invalid_row_image` and `page_images_too_large`. The host can also list actions without a page.

Set [`buttonLabel`](actions-register.md#button-captions) on the action when registering it. The page uses that caption wherever the action appears in Mod Settings.

```lua
assert(mod.ui.registerPage("main", {
    label = "My Mod",
    buttons = {
        { action = openCollection, image = picture },
        toggleNames,
    },
}))
```

Here `openCollection` and `toggleNames` are registered actions and `picture` comes from `mod.ui.image`. Only the `openCollection` row receives the image. [`mod.ui.image`](ui-image.md)

Negotiated as `ui.1.registerPage`. Without it, the mod's own interface can call its actions directly. [`mod.actions.register`](actions-register.md) · [Registration members](registrations.md)
