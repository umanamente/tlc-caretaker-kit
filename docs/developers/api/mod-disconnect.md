# `mod:disconnect()`

Releases the session and the mod's publications. [API index](../api.md)

Returns no value. Safe to call repeatedly. Invoke it from the mod's existing unload handler.

Without a host, SDK consumers share a single **Install CaretakerKit** entry in the game menu. Disconnecting lets another active client own that entry.

```lua
-- Inside the mod's existing unload handler.
mod:disconnect()
```

Related: [`client.connect`](client-connect.md)
