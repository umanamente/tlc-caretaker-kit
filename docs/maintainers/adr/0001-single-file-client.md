# 0001. A private, single-file SDK

Status `Accepted`.

**Context and alternatives.** UE4SS runs consumers in separate Lua states. A shared module would make each mod depend on the installed host. Copyable snippets would leave each author to implement compatibility checks and standalone input.

**Decision.** Each consumer ships an unchanged copy of `CaretakerKitClient.lua` under its own module path. The file owns the local handlers, fallback bindings and transport. The host uses the same codec. The MIT license permits redistribution with the copyright and license notice.

**Consequences and verification.** Authors update their copies independently. The build checks the version and hash against the distributed file. Tests load the SDK on its own and run two independent Lua states.
