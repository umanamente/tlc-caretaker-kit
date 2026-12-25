# Lua SDK API reference

This reference covers the author-facing API of SDK **1.2.0**. The SDK is a Lua module embedded privately in each consumer. An optional Kit host negotiates capabilities with it. Read this page for lifecycle, actions, input, UI and translations. The settings reference covers schema, handles, file/INI codecs and storage callbacks. [Settings API](settings-api.md) · [Runnable examples](examples.md) · [Client source](../../sdk/CaretakerKitClient.lua)

## Calling conventions

Use a dot on namespace functions (`mod.actions.register`, `mod.ui.image`) and a colon on object methods (`mod:disconnect()`, `group:get("enabled")`). An action reference is a local action ID string or its **current action registration**. A binding handle and an action handle serve different purposes. Use the same private client to create and invoke them.

IDs are 1–64 ASCII letters, digits, underscores, periods or hyphens, starting with a letter or digit. Public labels are nonempty, control-free UTF-8 up to 160 bytes. Use a literal string, a `{fallback="…"}` table or a live label from `L:key(...)`. Keep identifiers stable across versions. The optional host and each mod run in separate Lua states. Handlers run in the owning mod. Make Unreal calls on its game thread.

## Client and mod lifecycle

An ordinary `connect` starts discovery. Without a host, SDK consumers share a single **Install CaretakerKit** entry in the game menu. Disconnect on unload so another active client can own that entry. A late host can negotiate with an already running consumer.

| Operation | Arguments, return values and behavior |
|---|---|
| `client.CLIENT_VERSION` | Version string for the private client file, for example `"1.0.0"`. |
| `client.prepareUserFile(modId, name, options)` | Prepare an editable user file before connecting. Pass optional `legacyPath` and `defaultPath` source paths. Returns a path or `nil, reason`. [File initialization and recovery](settings-api.md#custom-adapters-files-and-ini) |
| `client.connect(options)` | Required `modId` and `modVersion`. Supply your mod's three-part version (up to 48 bytes, optionally with a suffix beginning in `-` or `+`). Optional `modName` is public diagnostic text. Returns a mod handle, or `nil, "invalid_consumer"`. The same ID/version reuses the handle in one client copy. A different version for an active ID gives `duplicate_mod_id`. Another mod claiming the ID can be detected during negotiation. |
| `mod:status()` | Returns `{status, session, clientVersion}`. `session` is available after negotiation. Usual sequence with a host is `starting → negotiating → connected`. Without a host, expect `host_unavailable` after polling. `game_thread_unavailable` indicates the required UE4SS loop could not start. See other statuses in the diagnostic guide. |
| `mod:supports(namespace, major, feature)` | Returns `true` for a capability negotiated in the current session, otherwise `false, reason`. Reasons include `invalid_capability`, `client_unsupported`, the current connection status and `host_unsupported`. This query does not subscribe. |
| `mod:whenAvailable(namespace, major, feature, fn)` | Returns `true` when subscribed, including while waiting for a host. Calls `fn(mod[namespace])` on the game thread once per supporting session. Subscription persists across host restarts. Invalid inputs return `nil, "invalid_subscription"` and an unknown client capability gives `nil, "client_unsupported"`. |
| `mod:disconnect()` | Releases the session and the mod's publications. Returns no value. Safe to call repeatedly. Invoke from the mod's existing unload handler. |
| `registration.id`, `registration:invalidate()`, `registration:unregister()` | Actions, bindings, pages and settings groups return registrations. `id` is local. Invalidate requests a refreshed description. Unregister removes the current registration. Both methods return `true` or `nil, "stale_registration"`. Re-registering an ID in the same collection replaces its handle. Removing an action also removes its binding. |

```lua
local mod = assert(client.connect({ modId = "author.my-mod", modName = "My Mod", modVersion = "1.0.0" }))
local state = mod:status()
print(string.format("SDK %s, host status %s\n", state.clientVersion, state.status))
```

## Actions and input

| Operation | Contract |
|---|---|
| `mod.actions.register(id, spec)` | Required `label` and `run(event)`. Optional `context` (`"gameplay"`, the default, or `"any"`), `canRun(event)`, `readValue()`, `ownsInput()`, `tags`. Returns the action registration or `nil, "invalid_action"` / `"action_limit"`. Up to 24 actions per mod. |
| `mod.actions.invoke(ref)` | Synchronous local call on the caller's game thread. Returns `true` or `nil, reason`. Its event has `source="local"`. A missing/replaced action or map transition can yield `stale_action`. |
| `mod.bindings.register(ref, spec)` | Required `default` chord (up to 48 bytes), optional `showIn={framework=bool,game=bool}`. Kit visibility defaults to true and native visibility inherits it unless explicitly set. Register the chord once at startup. Returns a binding registration or `nil, reason`. Examples include `invalid_binding`, `binding_conflict`, `key_unavailable` and `key_registration_failed`. |
| `mod.bindings.get(ref)` | Returns `{default, assigned, chord, route, status}` or `nil, "binding_missing"`. `route` is `local` or `host`. A cleared binding has `assigned=false` and no chord. Optional host status can indicate `ok` or `conflict`. |

**Action events.** `event.actionId` has the form `modId/actionId`. `event.source` is `local`, `hotkey`, `menu` or `quickMenu`. A host-routed event also carries `event.session`. Return normally for success. To reject deliberately, return `false, reason`. A handler exception yields `handler_error`. `canRun` must return `true` to allow the action. Returning `false, reason` explains a refusal, and an exception yields `availability_error`. `readValue()` provides short display text for an action row, sampled by the client. `ownsInput()` tells the hotkey check when the mod owns cursor input. Tags use stable identifiers such as `debug` or `cheat`.

**Contexts and chords.** `gameplay` requires a local controller and pawn in gameplay. `any` permits menu/local invocations on the title or pause screen. Even for `any`, a physical hotkey needs suitable gameplay input. A rejected context gives `input_context_unavailable`. A chord ends with a UE4SS `Key` name in uppercase, optionally preceded by `Ctrl`, `Shift` or `Alt`. Modifier spelling is case-sensitive. The client canonicalizes their order. For example, `Ctrl+Shift+F7` is a valid default. Query `bindings.get` after a rebind or clear. [Single-action implementation](../../demos/CaretakerKitDemoBeta/Scripts/main.lua)

**Host-managed shortcuts.** A host with extended key support can handle punctuation, keypad and lock key overrides for existing clients. It suspends the local binding and invokes the action through the existing `quickMenu` command. On SDK 1.1.0 and earlier, `bindings.get` then reports `route="host"` and `assigned=false`, as it does for a cleared shortcut. Use the Kit editor to inspect the host's choice. Keep the same handler available to both sources. A handler that only accepts `hotkey` will reject this path. The special `ownsInput` exception for closing a cursor-visible window applies only to actual hotkey events.

```lua
-- Run in the connected mod's startup code. The SDK owns the physical default.
local count = 0
local mark = assert(mod.actions.register("mark", {
    label = "Mark location", context = "gameplay",
    run = function(event)
        count = count + 1
        print(("Mark %d via %s\n"):format(count, event.source))
    end,
}))
assert(mod.bindings.register(mark, { default = "F8" }))
```

In gameplay, F8 logs one `hotkey` invocation. In **Mod Settings → Shortcuts**, choose Ctrl and Semicolon from the list and confirm. Ctrl and Semicolon now log one `quickMenu` invocation and F8 is inactive. Restore the default to reactivate F8. Older hosts lack the list and can still use F8. A standalone start also uses F8.

## Pages, images and the quick menu

| Operation | Contract |
|---|---|
| `mod.ui.registerPage(id, {label=…, buttons={…}})` | Returns a page registration. Order the buttons by local action ID, action handle or `{action=ref,image=picture}`. Up to four pages per mod and 24 buttons per page. Possible failures include `invalid_page`, `page_limit`, `unknown_action`, `invalid_row_image` and `page_images_too_large`. The host can also list actions without a page. |
| `mod.ui.image(path, alt)` | Loads a PNG, JPEG or WebP relative to the installed mod root. Give useful alt text or an empty string for decorative artwork (the default). Returns an image table usable as `row.image` or `nil, reason`. Maximum 18 KiB per source image and 32 KiB per encoded page image record, including metadata. |
| `mod.ui.setIcon(spec)` | Pass a catalog ID, `{file="UI/icon.svg"}` or `nil` to clear. The settings-list icon accepts UTF-8 SVG, PNG, JPEG or WebP up to 8 KiB. An unknown catalog ID displays the fallback ring. Returns `true` or `nil, reason`, for example `invalid_mod_icon` or `disconnected`. The developer ZIP contains `SDK/CaretakerKit-IconCatalog.html`. |
| `mod.ui.setCategory(category, nested)` | Suggest a place in the settings list. Pass a built-in category ID or your own `{id="author.mods",label="Author's Mods"}`. The optional `nested` table has the same form and adds one nested level. Pass `nil` to clear. Labels accept text or a `mod.i18n` key. Returns `true` or `nil, reason`, for example `invalid_category` or `disconnected`. Players can move the mod. [Built-in IDs](README.md#mod-categories-in-the-settings-list) |
| `mod.quickMenu.offer(ref, options)` | Offers an existing action. Returns `true` or `nil, "invalid_offer"` / `"invalid_offer_style"`. All options are optional. `defaultPinned` defaults to true. Set it false for a catalog offer. `direction` can be `N`, `NE`, `E`, `SE`, `S`, `SW`, `W` or `NW`. Initial placement respects existing player assignments. |

Use forward slashes for mod-relative image paths (up to 240 bytes). A valid quick-menu `icon` is a **cooked Unreal object path**, such as `/Game/MyMod/UI/T_Beacon.T_Beacon`. Use `text` for a fallback of one to four Unicode characters. `background` and `foreground` take `#RRGGBB` values. A settings icon, an illustration on a row and a wheel icon use different formats. [Illustrated row and wheel recipes](README.md#images-in-settings-rows)

```lua
assert(mod.ui.setIcon("tools"))
assert(mod.ui.setCategory("tools"))
local picture, reason = mod.ui.image("UI/beacon.webp", "Beacon status")
if not picture then print("Beacon illustration: " .. tostring(reason) .. "\n") end
assert(mod.ui.registerPage("main", { label = "Beacon", buttons = {{ action = report, image = picture }} }))
assert(mod.quickMenu.offer(report, { text = "LOG", direction = "E", defaultPinned = false }))
```

This snippet assumes `report` is a registered action and `UI/beacon.webp` is your own optional asset. A missing file leaves the button usable.

## Localization

| Call | Use |
|---|---|
| `mod.i18n.define(config)` | Declare one localization catalog configuration per mod. Required `sourceLocale` and `catalogs`. Each locale maps to a dictionary or `function(key) → string or nil`. Locale IDs are case-insensitively unique and `auto` is reserved. Returns the localization object or `nil, reason` such as `invalid_locale_catalog` or `invalid_language_binding`. |
| `L:key(key[, fallback])` | Returns a live display-text reference. Use it for a field, choice, action or page label so Kit can refresh it when the language changes. |
| `L:text(key[, fallback])` | Resolves to a string for immediate use by the mod. Search order is preview/current locale, English, source locale, then the explicit fallback or key. |
| `L:resolveCode(preference)` | Returns the supported locale code for an explicit preference or the detected game language. Tries the complete game tag and its parents, aliases, then English or the source locale. |
| `L:refresh()` | Re-evaluates the bound preference or game language and republishes translated data when the language changes. No return value. The SDK calls this when its language preference changes. |

Optional `names` supplies display names, `aliases` maps normalized lower-case tags to catalog codes and `gameLanguage()` supplies a culture tag. With multiple catalogs the default `picker` creates `localization.language`. Use `picker=false` to follow the game, or configure `picker={widget="segments",bind="display.language"}` **before** defining your own bound group. Picker options include `label`, `autoLabel`, `autoKey` and `widget` (`select` or `segments`). The bound field uses `"auto"` as default. Keep stored IDs and numbers independent of translated labels. The schema decoration performed inside the SDK is internal. [Complete bilingual catalog](../../demos/BeaconLog/Scripts/beacon_log/settings.lua)

## Capability matrix

Pass a namespace, integer major and feature separately, for example `mod:supports("settings", 2, "fields")`. Register local actions, local settings and default bindings at startup. A mod can stage its UI declarations before the host connects. Reserve `whenAvailable` for work that needs a negotiated feature.

| Negotiated feature | What the host adds | Standalone or older-host behavior |
|---|---|---|
| `actions.1.register` | Discover and dispatch named actions | Local invoke and default hotkeys can still call the owner. |
| `bindings.1.route` / `bindings.1.controllerKeys` | Shared routes and player overrides / controller-key sampling for live rebinds | Default SDK shortcut remains usable standalone. Sampling needs the UE4SS frame loop. |
| `ui.1.registerPage` / `ui.1.providerValues` | Ordered mod pages / dynamic legacy value text | The mod's own interface can call its actions directly. |
| `ui.1.rowImages` / `ui.1.modIcons` | Row illustrations / icons for the mod list | Older hosts can still show text and actions. |
| `ui.1.modCategories` | Suggested categories in the mod list | Older hosts show a plain list. |
| `quickMenu.1.offer` / `quickMenu.1.appearance` | Wheel or list inclusion / optional appearance and preferred direction | Local bindings are independent of quick-menu offers. |
| `settings.1.define` / `settings.1.async` | Basic settings editor / acknowledgement of deferred writes | Session, local and custom providers can be used by the mod itself. Older editors only expose supported groups. |
| `settings.1.scoped` | Native profile/world data and persistence status | Wait for `ready` before using scoped values. Choose a local store for settings that must always work standalone. |
| `settings.2.fields` / `settings.2.pausePolling` | Rich fields, translated metadata and controls / per-group Stop waiting and Retry | The client still validates the full schema. Older hosts receive the basic projection or lack the pause control. |
| `settings.2.sliderInput` | Range sliders with `ui.stops` and a typed value from `ui.editable` | Older hosts show a number input. The SDK applies the same domain. |

See [settings and storage calls](settings-api.md) and [diagnostic statuses](troubleshooting.md).
