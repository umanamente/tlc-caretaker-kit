# 0005. Offline compatibility reports for players and authors

Status `Accepted`.

**Context and alternatives.** A strict SDK version match would reject working clients. A generic upgrade prompt would send players to update a component bundled by the mod author. A live version lookup would also require network access.

**Decision.** Use the installed release manifest for the recommended stable SDK. Report the negotiated protocol, available and missing capabilities per mod. Direct SDK updates to the author and missing host capabilities to the player. Offer a copyable report and one dismissible notice per mod and version pair.

**Consequences and verification.** Older compatible clients keep working and newer clients receive no downgrade prompt. Reports omit private paths, account identifiers and save data. The Update 7 checks covered mixed SDKs, both recommendation types and the system clipboard. [Compatibility checks](../testing.md#sdk-compatibility-diagnostics)
