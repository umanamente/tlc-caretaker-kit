# 0016. Keep pending mirrored edits across an unsaved exit

Status `Accepted`.

**Context and alternatives.** Updating the mirror only after a successful save lost edits on an unsaved exit. Replaying the latest local value into every loaded slot could modify the wrong world or overwrite an older snapshot.

**Decision.** Persist profile edits locally. For a mirrored world group, stage the edit locally against its world identity and base revision, then prepare it again when the matching world loads. Clear the pending state after the game confirms the corresponding save. Expose an explicit replica choice on conflict.

**Consequences and verification.** A new world needs a native save anchor before it can accept a mirrored edit. World groups using `save` alone follow the loaded slot. Tests cover an unsaved exit, a different slot, recovery before opening the editor, and manual and automatic saves. [Replica protocol](../protocol.md#save-backed-settings)
