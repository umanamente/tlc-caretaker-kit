# 0002. Negotiation and messaging across Lua states

Status `Accepted`.

**Context and alternatives.** Lua states cannot share handler tables. UE4SS provides shared strings through `ModRef`, so messages can travel in-process. A network service or a file mailbox would introduce another dependency and lifecycle.

**Decision.** Publish bounded snapshots and acknowledgements through `ModRef`. Negotiate the working protocol and capabilities independently of host and SDK release numbers. Validate owner, session and sequence before dispatch. Each direction allows one unacknowledged message per client.

**Consequences and verification.** A new session invalidates the old route. A timeout leaves an unknown outcome, so the host stops instead of retrying an action that may already have run. Tests cover paused delivery, incompatible versions and additional fields. [Protocol](../protocol.md)
