# Develop a mod with Caretaker Kit

The Kit host adds shared mod settings, shortcuts and quick actions. SDK **1.3.0** is the private Lua client you ship with your mod. One consumer package serves players with UE4SS alone and players who also install the host.

Download `CaretakerKit-SDK-*.zip` under **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). Every host release includes the current SDK, including releases that only update the player interface.

## How it fits together

- **The SDK client** is one Lua file that you copy into your mod. Your mod talks only to this file.
- **The Kit host** is a separate mod that the player may or may not install. It draws the shared Mod Settings screen, the shortcut editor and the quick-action wheel.
- **You declare things once.** You register an action, give it a default shortcut and describe your settings. Without the host, the shortcut and your settings still work. With the host, the same declarations appear in its menus.
- **Capabilities** tell you what the installed host can do. Each newer feature has a name, and your mod asks for it before relying on it. Older hosts simply show less.

## Guides

| I want to… | Start here |
|---|---|
| Run a mod from the ZIP and check one input | [Quick start with Demo Beta](quick-start.md) |
| Copy a finished mod, edit an INI or reuse a storage adapter | [Example files and expected results](examples.md) |
| Connect an existing shortcut, window and settings store | [Migration guide](migration.md) |
| Look up a method, feature or return value | [API index](api.md), then the one article for that call |
| Give an AI agent an integration task | [Agent workflow and ready-to-use prompt](ai-integration.md). It is written for agents and sends them to one small article per call. |
| Diagnose a missing action or failed write | [Troubleshooting](troubleshooting.md) |

[SDK distribution and license instructions](../../sdk/README.md)

## API by task

The reference is split into one short article per call. The [API index](api.md) lists all of them. These are the usual entry points.

| Task | Articles |
|---|---|
| Connect and clean up | [`client.connect`](api/client-connect.md) · [`mod:disconnect`](api/mod-disconnect.md) · [Capabilities](api/capabilities.md) |
| Add an action with a shortcut | [`mod.actions.register`](api/actions-register.md) · [`mod.bindings.register`](api/bindings-register.md) |
| Show actions in Mod Settings and on the wheel | [`mod.ui.registerPage`](api/ui-registerPage.md) · [`mod.ui.image`](api/ui-image.md) · [`mod.quickMenu.offer`](api/quickMenu-offer.md) |
| Give the mod an icon and a category | [`mod.ui.setIcon`](api/ui-setIcon.md) · [`mod.ui.setCategory`](api/ui-setCategory.md) |
| Add settings | [`mod.settings.define`](api/settings-define.md) · [Field types and controls](api/settings-fields.md) · [`prefs:get`](api/prefs-get.md) |
| Choose where settings live | [Stores](api/settings-storage.md) · [Profile and world saves](api/settings-scoped.md) · [Custom storage](api/settings-custom-storage.md) |
| Keep an existing INI or import it once | [`client.prepareUserFile`](api/client-prepareUserFile.md) · [`client.settingsFile`](api/client-settingsFile.md) · [`ini.codec`](api/ini-codec.md) · [`importFrom`](api/settings-import.md) |
| Translate the mod | [`mod.i18n.define`](api/i18n-define.md) · [`L:key` and `L:text`](api/i18n-catalog.md) |

## Compatibility report

Players can enable **Debug** in Mod Settings and copy a report from **Caretaker Kit → Compatibility**. Since SDK 0.11.0, the client sends public `modName` and feature requests. If the name is absent, Kit uses a page heading or mod ID. Declaring an action, setting or UI element, or subscribing through `whenAvailable`, records feature use. Calling `supports` alone only queries availability.

A recommendation to the author means Kit offers a requested feature that the embedded SDK lacks. Replace the whole private `CaretakerKitClient.lua` and test with Kit installed and in standalone mode. A player recommendation means the SDK requests a feature missing from their host. The recommended SDK version is informational. The negotiated protocol and capabilities determine the working route.
