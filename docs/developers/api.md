# Lua SDK API reference

This index covers the author-facing API of SDK **1.4.0**. Every call has its own short article under `api/`. Find the call in the tables below and open only that article. Each article gives the signature, return values, failure reasons, limits, the negotiated capability and a working example.

The SDK is a Lua module embedded privately in each consumer. An optional Kit host negotiates capabilities with it. In the examples, `client` is the required SDK module, `mod` is the handle from `client.connect`, `prefs` is a settings group handle and `L` is the localization object.

Read [calling conventions, IDs and labels](api/conventions.md) once before the first call.

## Connection and capabilities

| Call | Article | Use it to |
|---|---|---|
| `client.connect(options)`, `client.CLIENT_VERSION` | [client-connect.md](api/client-connect.md) | Connect the mod and get its handle |
| `mod:status()` | [mod-status.md](api/mod-status.md) | Read the connection state |
| `mod:supports(namespace, major, feature)` | [mod-supports.md](api/mod-supports.md) | Ask whether a host feature is available now |
| `mod:whenAvailable(namespace, major, feature, fn)` | [mod-whenAvailable.md](api/mod-whenAvailable.md) | Run work when a host feature appears |
| `mod:disconnect()` | [mod-disconnect.md](api/mod-disconnect.md) | Release everything on unload |
| `registration.id`, `:invalidate()`, `:unregister()` | [registrations.md](api/registrations.md) | Refresh or remove an action, binding, page or group |
| Capability matrix | [capabilities.md](api/capabilities.md) | Look up a feature name and the behavior without it |

## Actions and shortcuts

| Call | Article | Use it to |
|---|---|---|
| `mod.actions.register(id, spec)` | [actions-register.md](api/actions-register.md) | Declare an action, its handler, context and event |
| `mod.actions.invoke(ref)` | [actions-invoke.md](api/actions-invoke.md) | Run an action from the mod's own code |
| `mod.bindings.register(ref, spec)` | [bindings-register.md](api/bindings-register.md) | Give an action a default shortcut, chord syntax |
| `mod.bindings.get(ref)` | [bindings-get.md](api/bindings-get.md) | Read the current shortcut |

## Mod list, pages and quick menu

| Call | Article | Use it to |
|---|---|---|
| `mod.ui.registerPage(id, spec)` | [ui-registerPage.md](api/ui-registerPage.md) | Publish a page of action buttons |
| `mod.ui.image(path, alt)` | [ui-image.md](api/ui-image.md) | Add an illustration to a page row |
| `mod.ui.richText(value)` | [ui-richText.md](api/ui-richText.md) | Highlight words in settings, help and actions |
| `mod.ui.setIcon(spec)` | [ui-setIcon.md](api/ui-setIcon.md) | Set the mod's icon in the list |
| `mod.ui.setCategory(category, nested)` | [ui-setCategory.md](api/ui-setCategory.md) | Place the mod in a category, built-in category IDs |
| `mod.quickMenu.offer(ref, options)` | [quickMenu-offer.md](api/quickMenu-offer.md) | Offer an action for the quick-action wheel |

## Translations

| Call | Article | Use it to |
|---|---|---|
| `mod.i18n.define(config)` | [i18n-define.md](api/i18n-define.md) | Declare catalogs and the language picker |
| `L:key`, `L:text`, `L:resolveCode`, `L:refresh` | [i18n-catalog.md](api/i18n-catalog.md) | Produce live labels and resolved strings |

## Declaring settings

| Call or topic | Article | Use it to |
|---|---|---|
| `mod.settings.define(id, spec)` | [settings-define.md](api/settings-define.md) | Declare a group, group options and errors |
| Field `type`, `valueType`, `domain`, `ui.widget` | [settings-fields.md](api/settings-fields.md) | Choose a value type, allowed values and a control |
| Field `description`, `unit`, `tags`, `validate`, `acceptStored` | [settings-field-options.md](api/settings-field-options.md) | Add help text, filters and extra checks |
| Field `restart = true` | [settings-restart.md](api/settings-restart.md) | Mark a setting that applies after a restart |

## Reading and writing settings

| Call | Article | Use it to |
|---|---|---|
| `prefs:get(fieldId)` | [prefs-get.md](api/prefs-get.md) | Read a value and its load status |
| `prefs:set(fieldId, value)`, `prefs:apply(changes, …)` | [prefs-apply.md](api/prefs-apply.md) | Write values, including deferred writes |
| `prefs:onChanged(fn)` | [prefs-onChanged.md](api/prefs-onChanged.md) | React to changes |
| `prefs:reload()`, `prefs:isPollingPaused()` | [prefs-reload.md](api/prefs-reload.md) | Reread the store, respect Stop waiting |
| `prefs:persistence()`, `prefs:resolve(choice, …)` | [prefs-persistence.md](api/prefs-persistence.md) | Check save progress, settle a replica conflict |

## Settings storage

| Call or topic | Article | Use it to |
|---|---|---|
| `storage` and `scope` policies, local JSON | [settings-storage.md](api/settings-storage.md) | Choose a store, local file layout and its migration |
| `scope = "profile"` or `"world"` | [settings-scoped.md](api/settings-scoped.md) | Keep values with the Steam profile or a world save |
| `storage.read()`, `storage.apply()`, `async` | [settings-custom-storage.md](api/settings-custom-storage.md) | Wrap the mod's own store, deferred writes |
| Unavailable reasons, Retry, Stop waiting | [settings-unavailable.md](api/settings-unavailable.md) | Report a group that cannot be read yet |
| `importFrom()` | [settings-import.md](api/settings-import.md) | Import an older file once |
| `client.prepareUserFile(modId, name, options)` | [client-prepareUserFile.md](api/client-prepareUserFile.md) | Get a user file path, seed it from a template |
| `client.settingsFile(path, codec)`, `codec.decode`, `codec.encode` | [client-settingsFile.md](api/client-settingsFile.md) | Use an existing file as the store |
| `ini.codec(mapping)` | [ini-codec.md](api/ini-codec.md) | Map fields to INI sections and keys |

## Beyond the reference

[Runnable examples](examples.md) · [Diagnostic statuses](troubleshooting.md) · [Migrating an existing mod](migration.md) · [Client source](../../sdk/CaretakerKitClient.lua)
