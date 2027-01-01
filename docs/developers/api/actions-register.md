# `mod.actions.register(id, spec)`

Declares a named action that the player can run from a shortcut, the menu or the quick menu. [API index](../api.md)

| `spec` key | Contract |
|---|---|
| `label` | Required name for the action row, shortcuts and quick menu. [Label rules](conventions.md) |
| `buttonLabel` | Optional text for the button in Mod Settings, such as `"Run"` or `L:key("run")`. |
| `readButtonLabel()` | Optional function returning a live caption or `nil`. The SDK samples it about once per second. |
| `buttonHint` | Optional short explanation below the action name. Overrides the automatic change-value hint on available actions. |
| `confirm` | Optional. Set `true` to ask before running, or supply a short, localized question. Omit or set `false` for immediate execution. [Confirmation](#confirmation) |
| `run(event)` | Required handler. Return normally for success. To reject deliberately, return `false, reason`. An exception yields `handler_error`. |
| `context` | `"gameplay"` (the default) or `"any"`. |
| `canRun(event)` | Must return `true` to allow the action. Returning `false, reason` explains a refusal. An exception yields `availability_error`. |
| `readValue()` | Current value of a setting, sampled about once per second. A valid value takes priority over `buttonLabel` and adds a hint about changing the value. |
| `ownsInput()` | Tells the hotkey check when the mod owns cursor input. |
| `tags` | Stable identifiers such as `debug` or `cheat`. Players enable these categories in the global filters. Every tag on a row must be enabled for it to appear. |

Returns the action registration or `nil, "invalid_action"` / `"action_limit"`. Up to 24 actions per mod. [Registration members](registrations.md)

## Button captions

Use a short verb for a command. The player sees the action name on the left and the verb on the button. Only the button in Mod Settings uses this caption. The action ID, shortcuts, wheel appearance and handler stay the same.

| Data available to Kit | Button | Default hint on an available action |
|---|---|---|
| `readValue()` returns a valid label | Current value | Click to change the value. |
| No valid value and a valid `readButtonLabel()` result | Dynamic caption | None |
| Neither of the above and a valid `buttonLabel` | Static caption | None |
| No valid value or caption | Localized **Open** | None |

`buttonLabel` accepts a string, a `{fallback="…"}` table or a [live label](i18n-catalog.md). The resolved caption must follow the [160-byte UTF-8 label rules](conventions.md) and cannot consist only of spaces. An invalid caption at registration returns `nil, "invalid_action"`. If a later translation is invalid, Kit falls back to **Open** when there is no value. Previewing a mod language also previews its live button captions. Reverting restores the saved language.

The same label rules apply to `buttonHint`, a custom confirmation question and the result of `readButtonLabel()`. Use a cheap, side-effect-free function. Returning `nil`, throwing an error or producing invalid text falls back to the static caption. Return an `L:key(...)` reference to support language preview. A preview resolves the most recent reference without polling the mod again. When an action is unavailable, Kit explains its availability instead of showing the hint.

Captions negotiate as `ui.1.buttonLabels` and hints as `ui.1.buttonHints`. Older SDKs ignore them and older hosts keep the previous value or **Open**. To check support after connecting, use `mod:supports("ui", 1, "buttonLabels")`.

Use [`mod.ui.richText`](ui-richText.md) on the row `label`, `buttonHint` or `confirm` question. Button captions and live values stay plain. The menu prompt honors highlights and the native gameplay prompt shows the same words in plain text.

## Confirmation

**Ship the updated client with your mod. Earlier SDKs ignore unknown options, including `confirm`.** Keep the same action ID for buttons, shortcuts and the wheel. Calling your own handler directly bypasses the SDK, so use [`mod.actions.invoke`](actions-invoke.md) for local requests.

- In Mod Settings, Kit displays the action name and optional question. Cancel has focus. When a gameplay action has pending edits, the same dialog lets the player apply and run, discard and run, or stay. Staying keeps the edits and the pause menu open.
- From a shortcut, wheel, quick list or local invocation, the SDK shows a ten-second prompt during active gameplay. Release the selection control, then press and release **Enter** or gamepad **A**. **Esc**, **B**, a timeout or lost gameplay context cancels. A held selection cannot confirm. The player needs no separate Kit installation for a standalone shortcut.
- The menu dialog negotiates as `ui.1.actionConfirmation`. With an older host, the updated client still requires confirmation. If the gameplay prompt cannot open, the action stays blocked. Keep `canRun` side-effect free. The SDK checks it again after accepting a gameplay prompt.

```lua
local count = 0
local reset = assert(mod.actions.register("resetCount", {
    label = "Report counter", buttonLabel = "Reset",
    readButtonLabel = function()
        if count > 0 then return "Reset (" .. count .. ")" end
    end,
    buttonHint = "Existing log entries stay in the file.",
    confirm = "Start the count over at zero?",
    run = function() count = 0 end,
}))
assert(mod.bindings.register(reset, {default = "Ctrl+Shift+F9"}))
assert(mod.quickMenu.offer(reset, {text = "RST", defaultPinned = false}))
```

The [Beacon Log example](../../../demos/BeaconLog/Scripts/main.lua) includes a working counter and bilingual prompts.

## Action events

`event.actionId` has the form `modId/actionId`. `event.source` is `local`, `hotkey`, `menu` or `quickMenu`. A host-routed event also carries `event.session`.

## Contexts

`gameplay` requires a local controller and pawn in gameplay. `any` permits menu and local invocations on the title or pause screen. Even for `any`, a physical hotkey needs suitable gameplay input. A rejected context gives `input_context_unavailable`.

## Example

```lua
-- Run in the connected mod's startup code.
local count = 0
local mark = assert(mod.actions.register("mark", {
    label = "Mark location", buttonLabel = "Mark", context = "gameplay",
    run = function(event)
        count = count + 1
        print(("Mark %d via %s\n"):format(count, event.source))
    end,
}))
```

For a translated command, reuse the mod's existing localization object. [Beacon Log](../../../demos/BeaconLog/Scripts/main.lua) defines both keys in its [catalogs](../../../demos/BeaconLog/Scripts/beacon_log/settings.lua).

```lua
local report = assert(mod.actions.register("report", {
    label = L:key("report"), buttonLabel = L:key("reportButton", "Log"),
    context = "any",
    run = function(event) print("Report requested via " .. event.source .. "\n") end,
}))
```

Action registration negotiates as `actions.1.register`. Without a host, local invoke and default hotkeys can still call the owner. [Single-action implementation](../../../demos/CaretakerKitDemoBeta/Scripts/main.lua)

Related: [`mod.bindings.register`](bindings-register.md) for a shortcut · [`mod.actions.invoke`](actions-invoke.md) · [`mod.ui.registerPage`](ui-registerPage.md) · [`mod.quickMenu.offer`](quickMenu-offer.md)
