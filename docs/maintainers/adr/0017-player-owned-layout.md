# 0017. Player-owned quick-action layouts

Status `Accepted`.

**Context and alternatives.** Packing available actions into a fresh circle after every registration moved commands players had learned by direction. A layout owned by each mod could not preserve the player's order across mods.

**Decision.** Mods offer stable action IDs and optional initial placement. The player owns named sets, pages, 4/8/12 fixed slots and color overrides in `wheel.ck`. The wheel and list read the same order. Temporarily unavailable actions retain their positions.

**Consequences and verification.** Installing a mod preserves existing assignments. Restoring a disabled mod restores its original slot and color. Empty sectors remain editable and cannot be invoked from the HUD. [Player controls](../../players/installation.md#quick-actions)

The disk codec keeps the original length-prefixed field format. It allows up to 10,000 fields and 2 MiB for 12 sets of 32 pages with 12 colored slots per page, plus names and unassigned actions. Shared messages keep their 128-field and 32 KiB limits. File tests cover reading an older layout, applying a 64-action color edit, reloading every supported slot, and recovering the previous layout from its backup.
