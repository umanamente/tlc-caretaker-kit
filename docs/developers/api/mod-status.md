# `mod:status()`

Reports the connection state of a mod handle. [API index](../api.md)

Returns `{status, session, clientVersion}`. `session` is available after negotiation.

| Situation | Status sequence |
|---|---|
| A host is installed | `starting → negotiating → connected` |
| No host | `host_unavailable` after polling |
| The required UE4SS loop could not start | `game_thread_unavailable` |

The diagnostic guide lists the other statuses. [Troubleshooting](../troubleshooting.md)

```lua
local state = mod:status()
print(string.format("SDK %s, host status %s\n", state.clientVersion, state.status))
```

To decide whether a feature can be used, call [`mod:supports`](mod-supports.md) instead of comparing statuses.
