# 0019. Press-to-toggle quick actions without a native DLL

Status `Accepted`.

**Context and alternatives.** The hold-to-open prototype used release to confirm and `foreground.dll` to detect the active Windows process. A widget losing focus does not reliably mean the game window lost focus. UE4SS did not expose that process check to Lua in the tested build.

**Decision.** Ship press-to-toggle in `master`. One press opens, another closes and selection requires explicit confirmation. Keep hold-to-open, release confirmation and the native focus guard together on `feature/quick-menu-hold-focus`.

**Consequences and verification.** The first player ZIP requires no Kit DLL. Releasing the opening key leaves the menu open. After switching windows, the player can cancel with Esc. [Player controls](../../players/installation.md#quick-actions)
