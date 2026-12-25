# Choosing where a settings group is stored

The `storage` and `scope` options of [`mod.settings.define`](settings-define.md). [API index](../api.md)

| Policy | Lifetime and acknowledgement |
|---|---|
| `storage = "session"` | Values last for this registration in this run. Works with just the mod. |
| Omitted or `"local"` | One JSON per group under `%LOCALAPPDATA%/CaretakerKit/mods/<modId>/<groupId>.json`. Described below. |
| Custom `{read, apply}` table or `client.settingsFile` | The mod chooses lifetime, path and format. Local declarations and writes work standalone. [Custom storage](settings-custom-storage.md) · [`client.settingsFile`](client-settingsFile.md) |
| `"save"` or `"mirrored"` with `scope = "profile"` or `"world"` | Values travel with the Steam profile or a world save. Needs a host. [Profile and world settings](settings-scoped.md) |

## Local JSON store

The default per-mod, per-group file is `%LOCALAPPDATA%/CaretakerKit/mods/<modId>/<groupId>.json`. IDs are encoded as Windows path components. Uppercase ID characters are encoded to distinguish Windows filenames.

Format v1 contains `schemaVersion` and scalar fields. Writes preserve unknown scalar keys. The store uses a backup for a missing primary. A malformed primary surfaces an error. Invalid documents and unknown versions produce errors.

Multiple installations and Vortex profiles under one Windows user share these groups. To seed the store from an older file once, use `importFrom`. [One-time import](settings-import.md)

## Moving existing local settings

Each embedded SDK migrates its own registered groups. On first access the adapter moves a valid legacy primary and backup from the Local AppData root, preserving the original bytes. It prefers an existing new store, including a recoverable backup, and preserves a conflicting legacy document for inspection. The mod-provided importer runs when neither layout has saved data. A fresh group uses its declared defaults until a save or an import.

Before downgrading a consumer, close the game and copy the current JSON and its available backup to the old SDK’s flat filenames. Keep a copy of both layouts when resolving conflicts. Custom adapters still use the path the author provides. An INI shipped in a mod archive can serve as the source for a one-time import into local storage. Read gameplay settings from the same group handle afterward.
