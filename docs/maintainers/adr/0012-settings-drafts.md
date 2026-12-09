# 0012. Draft edits and revision checks

Status `Accepted`.

**Context and alternatives.** Writing on every toggle made controls lag and prevented cancellation. Blindly applying an old form could overwrite a change made through another editor.

**Decision.** Keep edits in a local draft and mark changed fields. OK submits changes, Cancel discards and closes, and Revert discards while keeping the window open. On apply, check the source revision and submit only changed fields to their owning group.

**Consequences and verification.** The form responds immediately. After a conflict the player can review the current value and confirm or amend the affected field while keeping other draft edits. [Settings protocol](../protocol.md)
