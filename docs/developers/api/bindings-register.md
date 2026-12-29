# `mod.bindings.register(ref, spec)`

Gives an action a default keyboard shortcut that the player can rebind in Kit. [API index](../api.md)

Set [`confirm`](actions-register.md#confirmation) on the action to ask before a shortcut runs it, including in standalone mode.

| `spec` key | Contract |
|---|---|
| `default` | Required chord, up to 48 bytes. |
| `showIn` | Optional `{framework=bool, game=bool}`. Kit visibility defaults to true. Native visibility inherits it unless explicitly set. |

`ref` is a local action ID or the current action registration. Register the chord once at startup. Returns a binding registration or `nil, reason`. Examples include `invalid_binding`, `binding_conflict`, `key_unavailable` and `key_registration_failed`.

## Chords

A chord ends with a UE4SS `Key` name in uppercase, optionally preceded by `Ctrl`, `Shift` or `Alt`. Modifier spelling is case-sensitive. The client canonicalizes their order. For example, `Ctrl+Shift+F7` is a valid default.

## Host-managed shortcuts

A host with extended key support can handle punctuation, keypad and lock key overrides for existing clients. It suspends the local binding and invokes the action through the existing `quickMenu` command. Keep the same handler available to both sources. A handler that only accepts `hotkey` will reject this path. The special `ownsInput` exception for closing a cursor-visible window applies only to actual hotkey events.

On SDK 1.1.0 and earlier, `bindings.get` then reports `route="host"` and `assigned=false`, as it does for a cleared shortcut. Use the Kit editor to inspect the host's choice. [`mod.bindings.get`](bindings-get.md)

## Example

```lua
-- `mark` is an action registration. The SDK owns the physical default.
assert(mod.bindings.register(mark, { default = "F8" }))
```

In gameplay, F8 logs one `hotkey` invocation. In **Mod Settings → Shortcuts**, choose Ctrl and Semicolon from the list and confirm. Ctrl and Semicolon now log one `quickMenu` invocation and F8 is inactive. Restore the default to reactivate F8. Older hosts lack the list and can still use F8. A standalone start also uses F8.

Negotiated as `bindings.1.route` and `bindings.1.controllerKeys`. The default SDK shortcut remains usable standalone. [Capabilities](capabilities.md) · [`mod.actions.register`](actions-register.md)
