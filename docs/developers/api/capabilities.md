# Capability matrix

Lists every negotiated feature, what the host adds and what happens without it. [API index](../api.md)

Pass a namespace, integer major and feature separately, for example `mod:supports("settings", 2, "fields")`. [`mod:supports`](mod-supports.md) · [`mod:whenAvailable`](mod-whenAvailable.md)

| Negotiated feature | What the host adds | Standalone or older-host behavior |
|---|---|---|
| `actions.1.register` | Discover and dispatch named actions | Local invoke and default hotkeys can still call the owner. |
| `bindings.1.route` / `bindings.1.controllerKeys` | Shared routes and player overrides / controller-key sampling for live rebinds | Default SDK shortcut remains usable standalone. Sampling needs the UE4SS frame loop. |
| `ui.1.registerPage` / `ui.1.providerValues` | Ordered mod pages / dynamic legacy value text | The mod's own interface can call its actions directly. |
| `ui.1.buttonLabels` | [Custom action button captions](actions-register.md#button-captions) in Mod Settings | Older hosts show the current value when supported or **Open**. Standalone invocation is unchanged. |
| `ui.1.buttonHints` | Custom action explanations in Mod Settings | Older hosts keep their default hints. |
| `ui.1.actionConfirmation` | [Confirmation](actions-register.md#confirmation) within Mod Settings and acknowledgement of gameplay prompts | The updated SDK enforces gameplay prompts locally. Older SDKs ignore `confirm`. |
| `ui.1.richText` | [Themed text highlights](ui-richText.md) in Mod Settings | The updated SDK sends plain text to earlier hosts. |
| `ui.1.rowImages` / `ui.1.modIcons` | Row illustrations / icons for the mod list | Older hosts can still show text and actions. |
| `ui.1.modCategories` | Suggested categories in the mod list | Older hosts show a plain list. |
| `quickMenu.1.offer` / `quickMenu.1.appearance` | Wheel or list inclusion / optional appearance and preferred direction | Local bindings are independent of quick-menu offers. |
| `settings.1.define` / `settings.1.async` | Basic settings editor / acknowledgement of deferred writes | Session, local and custom providers can be used by the mod itself. Older editors only expose supported groups. |
| `settings.1.scoped` | Native profile/world data and persistence status | Wait for `ready` before using scoped values. Choose a local store for settings that must always work standalone. |
| `settings.2.fields` / `settings.2.pausePolling` | Rich fields, translated metadata and controls / per-group Stop waiting and Retry | The client still validates the full schema. Older hosts receive the basic projection or lack the pause control. |
| `settings.2.sliderInput` | Range sliders with `ui.stops` and a typed value from `ui.editable` | Older hosts show a number input. The SDK applies the same domain. |

Test the same mod archive with and without Kit installed. For optional features, call `supports` or register `whenAvailable`. Use the client version for diagnostics and negotiated capabilities to decide which calls to make.

When supporting an older embedded SDK, check that a newer function exists before calling it, for example `if mod.ui.setCategory then … end`.
