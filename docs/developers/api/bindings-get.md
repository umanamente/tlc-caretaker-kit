# `mod.bindings.get(ref)`

Reads the current shortcut of an action. [API index](../api.md)

Returns `{default, assigned, chord, route, status}` or `nil, "binding_missing"`.

| Field | Meaning |
|---|---|
| `default` | The chord declared in `mod.bindings.register`. |
| `assigned`, `chord` | A cleared binding has `assigned=false` and no chord. |
| `route` | `local` or `host`. |
| `status` | Optional host status, `ok` or `conflict`. |

Query it after a rebind or clear. On SDK 1.1.0 and earlier, a host-managed punctuation, keypad or lock key override also reports `route="host"` and `assigned=false`. Use the Kit editor to inspect the host's choice. [Host-managed shortcuts](bindings-register.md)

```lua
local binding = assert(mod.bindings.get("mark"))
print(binding.assigned and binding.chord or "no shortcut")
```
