# `client.connect(options)` and `client.CLIENT_VERSION`

Connects one mod to Caretaker Kit and returns its mod handle. [API index](../api.md)

| Option | Contract |
|---|---|
| `modId` | Required. A stable ID. [ID rules](conventions.md) |
| `modVersion` | Required. Your mod's three-part version, up to 48 bytes, optionally with a suffix beginning in `-` or `+`. |
| `modName` | Optional public name for diagnostics, Mod Settings and the standalone install button. The button uses `modId` when the client publishes no name. |

Returns a mod handle, or `nil, "invalid_consumer"`. The same ID and version reuse the handle in one client copy. A different version for an active ID gives `duplicate_mod_id`. Another mod claiming the ID can be detected during negotiation.

An ordinary `connect` starts discovery. Without a host, SDK consumers share a single **Install CaretakerKit** entry in the game menu. Select the name below it to see which mod supplies the button and which other mods use Kit. The highest active SDK version takes over from older clients. Clients through 1.3.0 can show only the original button when running alone. A late host can negotiate with an already running consumer. Disconnect on unload so another active client can own that entry. [`mod:disconnect()`](mod-disconnect.md)

`client.CLIENT_VERSION` is the version string of the private client file, for example `"1.0.0"`. Use it for diagnostics. Use negotiated capabilities to decide which calls to make. [Capabilities](capabilities.md)

```lua
local mod = assert(client.connect({ modId = "author.my-mod", modName = "My Mod", modVersion = "1.0.0" }))
local state = mod:status()
print(string.format("SDK %s, host status %s\n", state.clientVersion, state.status))
```

Related: [`mod:status()`](mod-status.md) · [`client.prepareUserFile`](client-prepareUserFile.md), which works before `connect`.
