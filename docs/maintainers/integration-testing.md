# In-game integration checks for 0.2.0

December 3, 2026, Steam Update 7 (`27024100`), UE4SS `527a483b`. The local bundle included PaintManager 0.3.0, SharkLure 0.1.0-dev.2 and Ship Net Automation 0.2.2. Onboard checks used a copied save with `-UserDir`.

| Scenario | Result |
|---|---|
| F1 wheel | Opened SharkLure, winch settings and PaintManager. Within signal range PaintManager opened its Settings tab. Outside range it showed its signal-loss screen. All three labels fit after the width adjustment. |
| PaintManager shortcut | F7 opened the window after restart. The former `Ctrl+Alt+F10` binding no longer invoked it. Rebinding F7 to F6 in-game took effect immediately after unpausing. |
| SharkLure | `Ctrl+Shift+F5` closed the window opened from the wheel. In Mods, the target switched to the character and threat increased from `+10` to `+100`. The check used only the settings window. |
| Test fields | Mods changed the PaintManager name toggle. A change in PaintManager's own tab appeared in Mods and the collection subsequently showed names. The Ship Net Automation toggle enabled the mod's own developer mode. |
| Restoration | Restored the three original mod directories and native winch packages. Verified SHA-256 for the restored files and the original saves. |

In the first run, using a rebound F7 crashed inside UE4SS after dynamic `RegisterKeyBind` registration. The low-level cause remained unknown. The SDK still registers default shortcuts on load. For new combinations it reads keyboard state through the game's `PlayerController`. This path passed the saved-F7 restart and live F6 reassignment checks.

UE4SS hot reload, other input devices, holding shortcuts across focus changes and live shark actions were outside this run. The fixture covers clear, reset, conflicts and holding a new key when its route activates.
