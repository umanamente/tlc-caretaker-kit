# 0008. One settings entry and one missing-host notice

Status `Accepted`.

**Context and alternatives.** Adding a late button next to Exit shifted the native menu. Letting each bundled SDK add an install prompt would stack identical buttons. A host-only warning cannot appear when the host is absent.

**Decision.** Preserve the native catalog entry where available. Use a separate bottom-right settings button in the title or pause menu where needed. Standalone clients elect one notice owner through a shared, expiring record. A live host takes precedence over the install prompt.

**Consequences and verification.** A second client takes over after the first unloads. Starting Kit replaces the notice with Mod Settings. The two-demo checks exercise both transitions, while the native menu keeps its original controls. [Session records](../protocol.md)
