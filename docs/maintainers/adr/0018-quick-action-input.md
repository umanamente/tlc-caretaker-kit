# 0018. Quick actions own input until selection finishes

Status `Accepted`.

**Context and alternatives.** Allowing normal input through the wheel made one click select an action and fire the equipped weapon. Pausing was considered. Native equipment and macro wheels have their own gameplay semantics.

**Decision.** Use a dedicated fullscreen quick-action view while gameplay continues. Suppress conflicting input while it is open, consume confirmation through release, then restore input before dispatching the chosen action. Cancellation releases input without dispatch.

**Consequences and verification.** The next mod window receives control in the expected state. Verify one invocation per confirmation, cancellation without invocation and coexistence with the native wheels. [Quick-action checks](../testing.md#quick-actions-before-the-first-public-release)
