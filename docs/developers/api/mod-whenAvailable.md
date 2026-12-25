# `mod:whenAvailable(namespace, major, feature, fn)`

Subscribes to a capability and runs work each time a session supports it. [API index](../api.md)

Returns `true` when subscribed, including while waiting for a host. Calls `fn(mod[namespace])` on the game thread once per supporting session. The subscription persists across host restarts.

Invalid inputs return `nil, "invalid_subscription"`. A capability unknown to the client gives `nil, "client_unsupported"`.

Register local actions, local settings and default bindings at startup. A mod can stage its UI declarations before the host connects. Reserve `whenAvailable` for work that needs a negotiated feature. Subscribing records feature use in the compatibility report.

```lua
assert(mod:whenAvailable("ui", 1, "rowImages", function(ui)
    -- Runs in every session whose host shows row illustrations.
    -- `ui` is `mod.ui`.
end))
```

Related: [`mod:supports`](mod-supports.md) · [Capability names and fallbacks](capabilities.md)
