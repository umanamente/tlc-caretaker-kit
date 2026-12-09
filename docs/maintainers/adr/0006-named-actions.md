# 0006. One named action across input surfaces

Status `Accepted`.

**Context and alternatives.** Independent callbacks for a settings button, shortcut and wheel sector would duplicate gameplay checks and could diverge. Exposing a mod's functions directly would also cross isolated Lua states.

**Decision.** Register one action under a stable mod ID and action ID. Its owner supplies the handler, input context and optional availability check. Pages, bindings and quick actions refer to that registration.

**Consequences and verification.** A relabelled action keeps its identity. PaintManager can enforce its ship-access check regardless of the entry point. Test invocations from the menu, shortcut and wheel against the same owner. [Integration checks](../integration-testing.md)
