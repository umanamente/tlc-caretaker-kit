# 0020. Separate player, SDK and integration artifacts

Status `Accepted`.

**Context and alternatives.** The prototype bundle installed demos alongside Kit. Distributing the integration bundle to players would also install unrelated mods. Authors need an identifiable SDK copy that they can redistribute independently.

**Decision.** Build a game-root player ZIP containing only Kit. Distribute the standalone versioned client with its SHA-256 and license. Keep the demo and real-mod integration bundles for development and acceptance checks.

**Consequences and verification.** Players install one framework. Authors can verify their embedded copy against the released file. The builder checks versions, reads back archive contents and compares the bundled SDK copies with the source. [Build instructions](../README.md#building)
