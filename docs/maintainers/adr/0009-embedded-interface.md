# 0009. Local HTML screens inside Unreal

Status `Accepted`.

**Context and alternatives.** A native widget tree can implement the controls, but duplicating the reviewed HTML layout in UMG would give the editor and HUD separate renderers. The game already ships a Chromium-backed `UWebBrowser`.

**Decision.** Load packaged HTML, CSS and JavaScript into the game's browser widget. The wheel editor and HUD share the wheel template. Lua owns the game objects and exchanges commands and snapshots with the browser. Native widgets remain available for integration with game controls.

**Consequences and verification.** The screens run offline. The browser preview exercises the shared layout, while in-game checks cover focus, key capture and input delivery in the embedded Chromium version. [Native key input](../../prototypes/mod-settings/native-key-input.md)
