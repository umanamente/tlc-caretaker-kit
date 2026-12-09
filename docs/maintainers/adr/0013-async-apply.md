# 0013. Explicit completion for asynchronous writes

Status `Accepted`.

**Context and alternatives.** A synchronous return works for direct file writes. PaintManager queues work, so reporting success on enqueue could acknowledge a write that later fails.

**Decision.** An adapter that negotiates `settings/1/async` can return `pending` and complete the request on the game thread after its source exposes the committed result. Block parallel edits to the same group until completion.

**Consequences and verification.** The editor shows progress. A host timeout reports an unknown outcome and never resubmits the write automatically. Synchronous adapters continue to use the original contract. [Asynchronous writes](../../developers/README.md#asynchronous-writes)
