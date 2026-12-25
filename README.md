# Caretaker Kit 1.5.0

<a href="https://www.nexusmods.com/thelastcaretaker/mods/491"><img src="https://www.google.com/s2/favicons?domain=www.nexusmods.com&amp;sz=32" width="18" height="18" alt=""> Nexus Mods</a>

![Caretaker Kit Mod Framework banner with an offshore platform](docs/assets/readme-banner.png)

Caretaker Kit is an optional framework for The Last Caretaker Lua mods. It gives players one shared settings screen, shortcut editor and quick-action wheel for every compatible mod. Mods that support it keep working without it. This version targets Steam Update 8 (build `27464364`) with UE4SS `527a483b`.

## For players

Install UE4SS, then unpack `CaretakerKit-1.5.0-player.zip` into the game root. [Installation guide](docs/players/installation.md)

| You can | How |
|---|---|
| Change any mod's settings in one place | Open **Mod Settings** in the lower-right corner of the pause menu or on the title screen. [Mod Settings](docs/players/installation.md#mod-settings) |
| Rebind a mod's shortcut | Open the mod's **Shortcuts** tab and click the binding. Press the keys, or pick punctuation and keypad keys from a list. [Shortcuts](docs/players/installation.md#shortcuts) |
| Run mod actions from a wheel | Press **F1** in the game. Arrange slots, pages and colors in the editor. [Quick actions](docs/players/installation.md#quick-actions) |
| Sort the mod list | Drag mods between categories, star favorites and add your own categories. [Organize the mod list](docs/players/installation.md#organize-the-mod-list) |
| See which changes need a restart | Select **Game restart required** above **Mod Settings**. [Changes that need a restart](docs/players/installation.md#changes-that-need-a-restart) |
| Keep settings per Steam profile or per world | [Profile and world settings](docs/players/installation.md#profile-and-world-settings) |
| Report a problem to a mod author | Enable **Debug**, open **Caretaker Kit → Compatibility** and copy the report. [Mod compatibility](docs/players/installation.md#mod-compatibility) |

## For mod authors

You ship one private Lua file, the SDK client, inside your mod. Through it you declare your actions, shortcuts and settings once. With UE4SS alone the mod works as before. When the player also installs Kit, the same declarations appear in its menus.

Download `CaretakerKit-SDK-1.2.0.zip` from **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). It contains the Lua modules, three installable example mods and these guides for offline use. Every release includes the SDK.

| Step | Guide |
|---|---|
| See an example mod run, with and without Kit | [Quick start](docs/developers/quick-start.md) |
| Add Kit to a mod you already have | [Migration guide](docs/developers/migration.md) |
| Copy a working pattern | [Examples](docs/developers/examples.md) |
| Look up one call | [API reference](docs/developers/api.md), one short article per call |
| Find out why something does not work | [Troubleshooting](docs/developers/troubleshooting.md) |

[Developer index](docs/developers/README.md)

## Using an AI coding agent?

Open your mod's project in your coding agent. Copy this prompt into its chat.

```text
Add or update Caretaker Kit support in this mod. Follow this guide:
https://github.com/umanamente/tlc-caretaker-kit/blob/main/docs/developers/ai-integration.md
Find and integrate the mod's existing player settings and quick actions.
Keep saved settings and shortcuts working, including when Kit is absent.
Run the available tests and list any checks I should do in game.
```

The guide tells the agent which single article to open for each call, so it does not load the whole reference.

## Working on Kit itself

See the [maintainer guide](docs/maintainers/README.md) for the build, architecture and in-game checks, and the [repository instructions](AGENTS.md) for coding agents.
