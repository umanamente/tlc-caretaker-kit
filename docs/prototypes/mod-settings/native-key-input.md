# Native shortcut capture in Caretaker Kit

Prototype investigation, December 3, 2026. A standalone native `/Script/UMG.InputKeySelector` exposes `OnKeySelected(FInputChord)`. Kit's service already validates and persists assignments. The HTML prototype models the interaction in a browser. At this stage delivery from Unreal and return of focus still needed in-game checks. [Unreal 5.8 UInputKeySelector](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/UMG/UInputKeySelector?application_version=5.8)

## Game widgets

The Steam manifest `steamapps/appmanifest_1783560.acf` and installed assets for build **27024100** identified this chain.

| Object | Asset evidence |
| --- | --- |
| `/Game/UI/Game/Options/BP_Options_Dialog.BP_Options_Dialog_C` | Actions, Character, Forklift, Gyro, Menu and Vehicle contain remap containers with their own `InputContextAsset`. |
| `/Game/UI/Game/HUD/BP_VoyageInputRemapContainerWidget.BP_VoyageInputRemapContainerWidget_C` | The default object's `KeyInputWidgetClass` points to `BP_FocusableKeyInput_C`. |
| `/Game/UI/Focusable/BP_FocusableKeyInput.BP_FocusableKeyInput_C` | Rows contain `PrimaryInputKeySelector`, `SecondaryInputKeySelector` and `ResetBtn`. Both selectors use `/Script/UMG.InputKeySelector` with explicit `bAllowModifierKeys = false`. `EscapeKeys` lists `Escape` and `Gamepad_Special_Right`. Neither instance explicitly sets `bAllowGamepadKeys`. |

Both selectors in `/Game/UI/Focusable/BP_FocusableKeyInputReadOnly.BP_FocusableKeyInputReadOnly_C` also set `bIsEnabled = false`.

To reproduce the inspection, use `Voyage/Content/Paks/pakchunk0-Windows.utoc` and `global.utoc` with their UCAS files. Select both containers, version `UE5_8` and the package names above in `retoc to-legacy`. Inspect `Exports` and `Imports` in `UAssetGUI tojson`. The property map came from beta build 26971318. The installed assets' name and import tables confirmed class and package names.

## Reuse in Kit

The complete native row is a candidate for Enhanced Input actions. Parent `/Script/Voyage.VoyageFocusableKeyInputWidget` exposes `SetInputContextAndAction` for a `VoyageInputContextAsset` and `UInputAction`. `MapKey(FInputChord, KeySlot, bApplyAndSave)` and `ResetKeyMap(bApplyAndSave)` operate on game assignments. Signatures came from the November 17, 2026 UE4SS map `Voyage/Binaries/Win64/ue4ss/Voyage-5.8.2-0+UE5-527a483b.jmap`. Invoking those methods on build 27024100 required an in-game check.

A Kit action has an ID and one chord. At the time, `Menu:_shortcut` used an `EditableTextBox`. The proposed standalone `InputKeySelector` uses `SetAllowModifierKeys(true)` and `SetAllowGamepadKeys(false)` for the keyboard SDK. The adapter converts the physical key and Ctrl, Shift and Alt flags into SDK format, validates the key and calls `Service:assign(fullId, chord)`. In `bindings.ck`, an empty string clears the shortcut and `nil` restores the author's binding. [Menu](../../../src/CaretakerKit/Scripts/caretakerkit/menu.lua) · [Keys and modifiers](../../../sdk/CaretakerKitClient.lua) · [Assignment service](../../../src/CaretakerKit/Scripts/caretakerkit/service.lua) · [Binding store](../../../src/CaretakerKit/Scripts/caretakerkit/binding_store.lua)

## In-game checks proposed for the prototype

1. Assign `Ctrl+Alt+F10`, then `Ctrl+Shift+Alt+K`, varying modifier order. Check the `FInputChord` flags, final string and a single invocation after closing the menu. Capture should suppress the action.
2. Start capture and press Esc. Check that the previous assignment survives and focus returns to the row. Repeat in the title and pause menus.
3. Try an existing Kit shortcut, F1 and Ctrl+F1. At this stage the service reserved only plain F1, while the wheel polled physical F1 regardless of modifiers. The HTML prototype also flagged modified F1 chords. The integration needed to reconcile those rules. [Wheel input](../../../src/CaretakerKit/Scripts/caretakerkit/wheel.lua)
4. Restart after assigning, clearing and restoring the default. Check invocation, the value in the menu and the contents of `bindings.ck`.
