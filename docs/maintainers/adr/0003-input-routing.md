# 0003. One input route per physical shortcut

Status `Accepted`.

**Context and alternatives.** A client and a host binding watching the same key edge could both dispatch it. The target UE4SS Lua API provides no handle for removing an individual registered shortcut.

**Decision.** The client queues the physical event. Standalone input invokes the owner's handler locally. On a negotiated route, the host checks the binding, generation and request before the client invokes that same handler once. The client retains the last confirmed assignment, including an explicit clear, if the host disappears.

**Consequences and verification.** Rebinding deactivates the old route. The host arbitrates conflicts among registered actions. Unrelated mods that register their own callbacks remain outside that arbitration. Tests cover repeat registration, late host startup and hot reload. [Input checks](../testing.md)
