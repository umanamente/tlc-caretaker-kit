# `mod.actions.register(id, spec)`

Declares a named action that the player can run from a shortcut, the menu or the quick menu. [API index](../api.md)

| `spec` key | Contract |
|---|---|
| `label` | Required display text. [Label rules](conventions.md) |
| `run(event)` | Required handler. Return normally for success. To reject deliberately, return `false, reason`. An exception yields `handler_error`. |
| `context` | `"gameplay"` (the default) or `"any"`. |
| `canRun(event)` | Must return `true` to allow the action. Returning `false, reason` explains a refusal. An exception yields `availability_error`. |
| `readValue()` | Short display text for an action row, sampled by the client. |
| `ownsInput()` | Tells the hotkey check when the mod owns cursor input. |
| `tags` | Stable identifiers such as `debug` or `cheat`. Players enable these categories in the global filters. Every tag on a row must be enabled for it to appear. |

Returns the action registration or `nil, "invalid_action"` / `"action_limit"`. Up to 24 actions per mod. [Registration members](registrations.md)

## Action events

`event.actionId` has the form `modId/actionId`. `event.source` is `local`, `hotkey`, `menu` or `quickMenu`. A host-routed event also carries `event.session`.

## Contexts

`gameplay` requires a local controller and pawn in gameplay. `any` permits menu and local invocations on the title or pause screen. Even for `any`, a physical hotkey needs suitable gameplay input. A rejected context gives `input_context_unavailable`.

## Example

```lua
-- Run in the connected mod's startup code.
local count = 0
local mark = assert(mod.actions.register("mark", {
    label = "Mark location", context = "gameplay",
    run = function(event)
        count = count + 1
        print(("Mark %d via %s\n"):format(count, event.source))
    end,
}))
```

Negotiated as `actions.1.register`. Without a host, local invoke and default hotkeys can still call the owner. [Single-action implementation](../../../demos/CaretakerKitDemoBeta/Scripts/main.lua)

Related: [`mod.bindings.register`](bindings-register.md) for a shortcut · [`mod.actions.invoke`](actions-invoke.md) · [`mod.ui.registerPage`](ui-registerPage.md) · [`mod.quickMenu.offer`](quickMenu-offer.md)
