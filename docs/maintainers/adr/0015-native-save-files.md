# 0015. Use the game's existing save files

Status `Accepted`.

**Context and alternatives.** An early implementation created `CaretakerKit.Profile.sav`. The game is still in development and its slot discovery and handling of third-party files could change. Directly rewriting game files would also bypass the game's save lifecycle.

**Decision.** Stage the world settings and a profile snapshot under two Kit keys in the world's `PersistentHUDData`. The game serializes them with its own manual saves and autosaves. Local Kit files use `.ck` outside `SaveGames`.

**Consequences and verification.** An ordinary slot can restore its world and profile snapshot in a clean directory. Update 7 checks cover that local transfer. Actual Steam Cloud transfer remains unverified and is outside first-release acceptance. [Save checks](../testing.md#0121--local-edits-and-native-saves)
