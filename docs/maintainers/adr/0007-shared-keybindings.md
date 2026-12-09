# 0007. One binding shared by both shortcut editors

Status `Accepted`.

**Context and alternatives.** A Kit-only editor would hide mod shortcuts from players using the game's controls. Separate assignments in the native and Kit editors could disagree, especially with both screens open.

**Decision.** The native **Options → Keybindings** section and Kit call the same assignment service and persist overrides in `bindings.ck`. Authors control visibility in each editor independently. Clear records an explicit unassigned state. Reset restores the author's default.

**Consequences and verification.** Both open screens see the same value and conflict checks. Update 7 checks covered changes in both directions, clear, reset and persistence after a full restart. [Keybinding checks](../testing.md#0110--shortcuts-in-options--keybindings)
