# 0004. Settings ownership and persistence policies

Status `Accepted`.

**Context and alternatives.** A single machine-wide file fits local preferences but cannot isolate worlds. Keeping everything in a save would tie ordinary preferences to loading and saving a world. Some existing mods already own authoritative settings stores.

**Decision.** The author declares a group and its policy. Session values live in memory, local values use the SDK's JSON or an author-supplied adapter, and `save` or `mirrored` groups declare a profile or world scope. The host resolves the active scope and the SDK exposes load and persistence status separately from the value.

**Consequences and verification.** Local and session groups work standalone. Consumers wait for `ready` before applying scoped values and can distinguish a local write, a staged world change and a confirmed game save. [Scoped settings](../../developers/README.md#steam-profile-and-world-saves)
