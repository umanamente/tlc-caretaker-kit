from pathlib import Path
import unittest

from lupa.lua54 import LuaRuntime


SCRIPTS = Path(__file__).resolve().parents[1] / "src/CaretakerKit/Scripts"


class WheelInputTest(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime()
        self.lua.globals().scripts = SCRIPTS.as_posix()
        self.lua.execute("""
            package.path = scripts .. "/?.lua;" .. package.path
            held, pulse, released, analog = {}, {}, {}, {}
            function tick()
                wheel:pump()
                pulse, released = {}, {}
            end
            function ignore() end
            local serial = 0
            function object(methods)
                serial = serial + 1
                local id = serial
                methods = methods or {}
                methods.IsValid = function() return true end
                methods.GetAddress = function() return id end
                return methods
            end
            EFindName = { FNAME_Find = 0 }
            EObjectFlags = { RF_Transient = 0 }
            FName = function(name) return name end
            StaticConstructObject = function(cls)
                if cls.mappingClass then return object({ MapKey = function(_, _, k) mappedKeys[k.KeyName] = true end }) end
                return object()
            end
            mappedKeys = {}
            subsystem = object({
                AddMappingContext = function(_, ctx, priority, opt)
                    assert(priority == 2147483647 and opt.bForceImmediately and not opt.bNotifyUserSettings)
                    assert(not contextActive and mappedKeys.LeftMouseButton and mappedKeys.Gamepad_FaceButton_Bottom)
                    contextActive = ctx
                end,
                RemoveMappingContext = function(_, ctx) assert(ctx == contextActive); contextActive = nil end })
            mouse = { X = 0, Y = 0 }
            layout = object({
                GetViewportSize = function() return { X = 2000, Y = 1000 } end,
                GetViewportScale = function() return 2 end,
                GetMousePositionOnViewport = function() return mouse end,
            })
            pc = object({
                Pawn = object(), PlayerInput = object(), IsLocalController = function() return true end,
                IsInputKeyDown = function(_, k) return held[k.KeyName] end,
                WasInputKeyJustPressed = function(_, k) return pulse[k.KeyName] end,
                WasInputKeyJustReleased = function(_, k) return released[k.KeyName] end,
                GetInputAnalogKeyState = function(_, k) return analog[k.KeyName] or 0 end,
                SetMouseLocation = function(_, x, y) mouse = { X = x / 2, Y = y / 2 } end,
                SetIgnoreMoveInput = function(_, flag) move = flag end,
                SetIgnoreLookInput = function(_, flag) look = flag end,
                bShowMouseCursor = false, bEnableClickEvents = true,
            })
            game = object({ IsGamePaused = function() return paused == true end })
            FindFirstOf = function() return pc end
            focus = object({ SetClickMethod = ignore, SetPressMethod = ignore,
                IsPressed = function() return surfaceDown == true end,
                SetUserFocus = function() focused = true end, HasUserFocus = function() return focused end })
            local slot = object({ SetAnchors = ignore, SetOffsets = ignore, SetZOrder = ignore })
            local canvas = object({ AddChildToCanvas = function() return slot end })
            function newHost()
                return object({ WidgetTree = { RootWidget = canvas }, SetRenderOpacity = ignore,
                    SetVisibility = ignore, AddToViewport = ignore, IsInViewport = function() return true end,
                    SetInputActionPriority = ignore, SetInputActionBlocking = ignore,
                    RegisterInputComponent = function() blocked = true end,
                    UnregisterInputComponent = function() blocked = false end,
                    InputComponent = object(), RemoveFromParent = function() removed = true end })
            end
            StaticFindObject = function(path)
                if path:find("SubsystemBlueprintLibrary") then
                    return object({ GetLocalPlayerSubSystemFromPlayerController = function() return subsystem end })
                end
                if path:find("InputMappingContext") then return object({mappingClass=true}) end
                if path:find("WidgetLayoutLibrary") then return layout end
                if path:find("GameplayStatics") then return game end
                return object()
            end
            menu = { events = {}, _hook = ignore, _clear = ignore, library = {
                Create = function() return newHost() end,
                SetInputMode_GameAndUIEx = function() error("must retain gameplay focus") end,
                SetInputMode_GameOnly = function() error("must not flush held keys") end },
                _button = function() return { Button = focus, SetRenderOpacity = ignore } end }
            service = { actions = { north = { quick = true }, east = { quick = true } },
                wheelLayout = { revision = 1, size = 4, slots = { "north", "east" } },
                invoke = function(_, id, _, source)
                    assert(source == "quickMenu" and not move and not blocked and not pc.bShowMouseCursor and not contextActive and pc.bEnableClickEvents)
                    calls[#calls+1] = id
                    return true
                end }
            calls = {}
            local View = require("caretakerkit.wheel_view")
            View.new = function()
                return setmetatable({ page = 1, mode = "hud", boardRadius = ready ~= false and 140 or nil,
                    service = service, radius = 140, inner = 50, scale = 1, logicalWidth=1000, logicalHeight=500,
                    root=object({SetRenderOpacity=function(_, v) surfaceOpacity = v end}),
                    pump = function(v) if ready then v.boardRadius = 140 end end, destroy = ignore }, View)
            end
            wheel = require("caretakerkit.wheel").new(menu, service, ignore)
            function open()
                held.F1 = true
                wheel:signal("open")
                tick()
                assert(menu.wheelState and move and look and blocked and pc.bShowMouseCursor)
            end
            function aimEast() mouse = { X = 600, Y = 250 }; tick() end
            function release() held.F1 = nil; released.F1 = true; tick() end
            function upFrames() tick(); tick() end
        """)

    def test_remapped_toggle_uses_one_edge_per_press(self):
        self.lua.execute("""
            service.openingChord = function() return "Ctrl+F9" end
            service.wire = { controllerChord = function() return "F9", { Ctrl=true } end }
            pulse.F1=true; held.F1=true; tick(); assert(not menu.wheelState)
            held.F1=nil; held.F9=true; pulse.F9=true; tick(); assert(not menu.wheelState)
            held.F9=nil; tick()
            pulse.LeftControl=true; pulse.F9=true; released.F9=true; tick()
            assert(menu.wheelState and move and look)
            pulse.F9=true; pulse.LeftControl=true; tick()
            assert(menu.wheelState and #calls==0)
            tick()
            held.RightControl=true; held.F9=true; pulse.F9=true; tick()
            assert(not menu.wheelState and #calls==0)
            pulse.F9=true; tick(); assert(not menu.wheelState)
            held.F9=nil; tick()
            held.F9=true; pulse.F9=true; tick(); assert(menu.wheelState)
            held.F9=nil; tick()
            pulse.Down=true; tick(); assert(menu.wheelState.selected==1 and #calls==0)
        """)

    def test_paged_list_keyboard_gamepad_and_mouse_share_the_same_slots(self):
        self.lua.execute("""
            local layout=service.wheelLayout
            local second={ [3]="east" }
            layout.presentation="list"
            layout.pageCount=function() return 2 end
            layout.pageSlots=function(_,page) return page==1 and layout.slots or second, {} end
            ready=true
            open(); release(); assert(menu.wheelState)
            pulse.Gamepad_RightShoulder=true; tick()
            local state=assert(menu.wheelState)
            assert(state.page==2)
            state.view.listRects={[3]={650,110,750,140}}
            pulse.Gamepad_DPad_Down=true; tick()
            assert(state.selected==3)
            pulse.Gamepad_FaceButton_Bottom=true; held.Gamepad_FaceButton_Bottom=true; tick()
            assert(#calls==0 and state.pending.id=="east")
            held.Gamepad_FaceButton_Bottom=nil; upFrames()
            assert(not menu.wheelState and #calls==1 and calls[1]=="east")

            open(); release()
            pulse.PageDown=true; tick()
            state=assert(menu.wheelState)
            state.view.listRects={[3]={650,110,750,140}}
            mouse={X=700,Y=125}; tick(); assert(state.selected==3)
            pulse.LeftMouseButton=true; tick(); upFrames()
            assert(not menu.wheelState and #calls==2 and calls[2]=="east")
        """)

    def test_list_stick_steps_once_until_recenter_and_gamepad_cancel_drains(self):
        self.lua.execute("""
            service.wheelLayout.presentation="list"
            open(); release()
            local state=assert(menu.wheelState)
            analog.Gamepad_RightY=-.8; tick(); assert(state.selected==1)
            tick(); tick(); assert(state.selected==1)
            analog.Gamepad_RightY=0; tick(); assert(state.selected==1)
            analog.Gamepad_RightY=-.7; tick(); assert(state.selected==2)
            held.Gamepad_FaceButton_Right=true; pulse.Gamepad_FaceButton_Right=true; tick()
            assert(contextActive and state.pending)
            held.Gamepad_FaceButton_Right=nil; upFrames()
            assert(not menu.wheelState and #calls==0 and not contextActive)
        """)

    def test_escape_drains_native_pause_key_before_returning_control(self):
        self.lua.execute("""
            open(); release()
            held.Escape=true; pulse.Escape=true; tick()
            assert(menu.wheelState.pending.reason=="Escape" and contextActive and surfaceOpacity==0)
            held.Escape=nil; tick(); assert(contextActive)
            tick(); assert(not contextActive and not menu.wheelState and #calls==0)
        """)

    def test_list_does_not_select_the_row_under_the_centered_cursor_until_input(self):
        self.lua.execute("""
            service.wheelLayout.presentation="list"
            open()
            menu.wheelState.view.listRects={[1]={450,225,550,275}}
            tick()
            assert(menu.wheelState.selected==0)
            pulse.Enter=true; tick(); upFrames()
            assert(not menu.wheelState and #calls==0)
        """)

    def test_default_toggle_keeps_menu_open_on_release_and_reuses_wheel(self):
        self.lua.execute("""
            open(); aimEast(); release()
            local cached = wheel.cache
            assert(menu.wheelState and #calls == 0 and move and look)
            held.F1=true; pulse.F1=true; tick()
            assert(not menu.wheelState and #calls == 0 and not pc.bShowMouseCursor and not move and not look)
            release(); open(); assert(wheel.cache == cached)
            aimEast(); pulse.Enter=true; tick(); upFrames()
            assert(#calls == 1 and calls[1] == "east")
        """)

    def test_cold_engine_edge_and_held_key_keep_viewport_focus(self):
        self.lua.execute("""
            tick(); assert(not wheel.cache and not menu.wheelState)
            held.F1 = true; pulse.F1 = true; tick()
            assert(menu.wheelState)
            for i = 1, 20 do focused = false; tick(); assert(menu.wheelState) end
            released.F1 = true; tick(); assert(menu.wheelState) -- an earlier edge while still held
            aimEast()
            held.F1 = nil; tick()
            assert(menu.wheelState and #calls == 0)
        """)

    def test_alt_already_held_does_not_cancel_f1_but_fresh_alt_or_tab_does(self):
        self.lua.execute("""
            for _, name in ipairs({"LeftAlt", "RightAlt"}) do
                held[name] = true -- Unreal may retain this state when the window regains focus.
                open(); aimEast(); release()
                for _ = 1, 20 do tick(); assert(menu.wheelState) end
                pulse.Tab = true; tick()
                assert(not menu.wheelState)
                held[name] = nil

                open(); aimEast(); release()
                held[name] = true; tick()
                assert(not menu.wheelState)
                held[name] = nil
            end
            open(); aimEast()
            service.wheelLayout.revision = service.wheelLayout.revision + 1
            release()
            assert(not menu.wheelState and #calls == 0)
        """)

    def test_click_confirms_once_and_opening_key_does_not_repeat_while_held(self):
        self.lua.execute("""
            open(); aimEast()
            for _ = 1, 4 do
                pulse.F1=true; tick()
                assert(menu.wheelState and #calls == 0)
            end
            wheel:signal("mousePress"); tick(); upFrames()
            wheel:signal("open"); tick(); assert(not menu.wheelState)
            release(); tick()
            assert(#calls == 1 and calls[1] == "east")
        """)

    def test_outside_center_and_stale_claim_cancel(self):
        self.lua.execute("""
            for _, target in ipairs({ {500,250}, {1005,250} }) do
                open(); mouse = {X = target[1], Y = target[2]}
                wheel:signal("mousePress"); tick(); upFrames(); assert(not menu.wheelState)
                release()
            end
            open(); aimEast(); service.actions.east.quick = false
            wheel:signal("mousePress"); tick(); upFrames()
            assert(menu.wheelState and #calls == 0)
        """)

    def test_empty_mouse_press_remains_visible_and_consumes_the_drag_release(self):
        self.lua.execute("""
            open(); release()
            mouse = {X=500,Y=350}; tick()
            local state = menu.wheelState
            assert(state.selected == nil and state.view.selected == nil)
            surfaceDown = true; tick()
            assert(surfaceOpacity == 1 and contextActive and blocked and not pc.bEnableClickEvents)
            aimEast()
            surfaceDown = false; upFrames()
            table.insert(menu.events, {state=state}); tick(); upFrames() -- delayed Slate OnClicked
            assert(menu.wheelState == state and #calls == 0 and surfaceOpacity == 1)
            wheel:signal("mousePress"); tick(); upFrames()
            assert(not menu.wheelState and not contextActive and #calls == 1 and calls[1] == "east")
        """)

    def test_second_press_or_escape_during_an_unfinished_empty_drag_cancels(self):
        self.lua.execute("""
            for _, stop in ipairs({"F1", "Escape"}) do
                open(); release()
                mouse = {X=500,Y=350}; surfaceDown = true; tick()
                aimEast()
                if stop == "F1" then held.F1=true; pulse.F1=true
                else wheel:signal("cancel") end
                tick()
                assert(surfaceOpacity == 0 and contextActive and #calls == 0)
                surfaceDown = false; upFrames()
                assert(not menu.wheelState and not contextActive and #calls == 0)
                release()
            end
        """)

    def test_new_slate_only_click_works_after_an_empty_raw_press_without_an_echo(self):
        self.lua.execute("""
            open(); mouse = {X=500,Y=350}
            sensedBefore = menu.wheelState
            held.LeftMouseButton = true; wheel:signal("mousePress"); tick()
            held.LeftMouseButton = nil
            for _ = 1, 7 do tick() end
            assert(menu.wheelState == sensedBefore and not menu.wheelState.pending)
            aimEast(); table.insert(menu.events, {state=menu.wheelState}); tick(); upFrames()
            assert(not menu.wheelState and #calls == 1 and calls[1] == "east")
        """)

    def test_empty_then_assigned_click_and_unavailable_slots(self):
        self.lua.execute("""
            open(); release()
            service.wheelLayout.slots[3] = "offline"
            mouse = {X=500,Y=350}; wheel:signal("mousePress"); tick(); upFrames()
            assert(menu.wheelState and menu.wheelState.selected == nil)
            aimEast(); wheel:signal("mousePress"); tick(); upFrames()
            assert(not menu.wheelState and #calls == 1 and calls[1] == "east")

            open(); release()
            aimEast(); held.LeftMouseButton=true; wheel:signal("mousePress"); tick()
            service.actions.east.quick=false; tick()
            assert(surfaceOpacity == 1 and menu.wheelState.selected == nil)
            held.LeftMouseButton=nil; upFrames()
            assert(menu.wheelState and #calls == 1)
            wheel:signal("cancel"); tick(); assert(not menu.wheelState)
        """)

    def test_empty_stick_direction_and_neutral_center_have_distinct_behavior(self):
        self.lua.execute("""
            open()
            analog.Gamepad_RightX = -1; tick()
            assert(menu.wheelState.selected == nil and menu.wheelState.view.selected == nil)
            pulse.Gamepad_FaceButton_Bottom = true; tick(); upFrames()
            assert(menu.wheelState and #calls == 0 and contextActive)
            analog.Gamepad_RightX = 1; tick()
            pulse.Gamepad_FaceButton_Bottom = true; tick(); upFrames(); release()
            assert(not menu.wheelState and #calls == 1 and calls[1] == "east")
            open(); analog.Gamepad_RightX = -1; tick(); analog.Gamepad_RightX = 0; tick()
            assert(menu.wheelState.selected == 0)
            pulse.Gamepad_FaceButton_Bottom = true; tick(); upFrames()
            assert(not menu.wheelState and #calls == 1)
        """)

    def test_far_pointer_angle_and_label_override_reach_the_action_owner(self):
        self.lua.execute("""
            for _, mode in ipairs({"sector", "labels"}) do
                service.wheelLayout.pointerMode = mode
                open()
                menu.wheelState.view.labelRects = {{800,200,960,300}}
                mouse = {X=900,Y=250}; tick(); release()
                wheel:signal("mousePress"); tick(); upFrames()
            end
            assert(#calls == 2 and calls[1] == "east" and calls[2] == "north")
        """)

    def test_escape_alt_tab_and_map_reset_win_over_pending_confirmation(self):
        self.lua.execute("""
            open(); aimEast(); wheel:signal("mousePress"); wheel:signal("cancel"); release()
            tick(); open(); aimEast(); held.LeftAlt = true; release(); held.LeftAlt = nil
            tick(); open(); aimEast()
            wheel:signal("mousePress")
            wheel:reset(); assert(#menu.events == 0 and removed and not blocked and not move)
            tick(); assert(not menu.wheelState and #calls == 0)
        """)

    def test_stick_selection_and_gameplay_gamepad_click(self):
        self.lua.execute("""
            open()
            analog.Gamepad_RightY = 1; tick()
            assert(menu.wheelState.selected == 1)
            pulse.Gamepad_FaceButton_Bottom = true; tick(); upFrames()
            assert(#calls == 1 and calls[1] == "north" and #menu.events == 0)
            release(); open()
            analog.Gamepad_RightY = 1; tick(); analog.Gamepad_RightY = .05; release()
            assert(#calls == 1 and menu.wheelState)
        """)

    def test_replaced_action_cannot_take_over_a_pending_wheel_click(self):
        self.lua.execute("""
            service.actions.east = {quick=true,gen="1",client={owner="3"},confirm="3.1"}
            open(); aimEast(); surfaceDown=true; tick()
            service.actions.east = {quick=true,gen="2",client={owner="3"}}
            surfaceDown=false; upFrames(); tick()
            assert(#calls==0)
        """)

    def test_mouse_down_and_up_are_consumed_before_the_pinned_action_runs(self):
        self.lua.execute("""
            open(); aimEast()
            assert(contextActive and blocked and not pc.bEnableClickEvents and focus.IsFocusable == false)
            -- Slate captures the pointer even when the gameplay controller never sees LMB.
            surfaceDown = true; tick()
            assert(surfaceOpacity == 0 and #calls == 0 and contextActive)
            mouse = { X = 500, Y = 150 }; release()
            for _ = 1, 8 do tick(); assert(contextActive and blocked and #calls == 0) end
            surfaceDown = false; table.insert(menu.events, { state = menu.wheelState }); tick()
            assert(contextActive and not pc.bEnableClickEvents and #calls == 0)
            tick(); assert(not contextActive and not blocked and pc.bEnableClickEvents)
            assert(#calls == 1 and calls[1] == "east")
            tick(); assert(#calls == 1)
        """)

    def test_viewport_captured_click_fallback_and_cancel_while_held(self):
        self.lua.execute("""
            open(); aimEast()
            held.LeftMouseButton = true; pulse.LeftMouseButton = true; tick()
            wheel:signal("cancel"); tick(); assert(contextActive and #calls == 0)
            held.LeftMouseButton = nil; upFrames()
            assert(not contextActive and not menu.wheelState and #calls == 0)
            release(); open(); aimEast()
            held.Gamepad_RightThumbstick = true; pulse.Gamepad_RightThumbstick = true; tick()
            for _ = 1, 3 do tick(); assert(contextActive and #calls == 0) end
            held.Gamepad_RightThumbstick = false; upFrames()
            assert(not contextActive and calls[1] == "east")
        """)

    def test_unavailable_mapping_api_still_consumes_pointer_with_slate(self):
        self.lua.execute("""
            subsystem = nil; open(); aimEast(); assert(blocked and not contextActive)
            surfaceDown = true; tick(); assert(#calls == 0 and blocked and not pc.bEnableClickEvents)
            surfaceDown = false; upFrames()
            assert(#calls == 1 and pc.bEnableClickEvents and not blocked)
        """)

    def test_cold_browser_and_taps_never_dispatch_invisible_action(self):
        self.lua.execute("""
            held.F1 = false; wheel:signal("open"); tick(); assert(not menu.wheelState)
            ready = false; pulse.F1 = true; tick()
            assert(menu.wheelState and #calls == 0)
            aimEast(); wheel:signal("mousePress"); tick()
            ready = true; tick(); tick()
            assert(#calls == 0 and menu.wheelState and #menu.events == 0)
            wheel:signal("mousePress"); tick(); upFrames(); assert(#calls == 1)
        """)

    def test_loading_and_idle_never_attach_a_wheel_before_f1(self):
        self.lua.execute("""
            local refresh, frame, beforeMap, afterMap
            local created, attached, visibility, opacity = 0, 0, nil, nil
            local previousCreate = menu.library.Create
            menu.library.Create = function(...)
                created = created + 1
                local host = previousCreate(...)
                host.SetRenderOpacity = function(_, v) opacity = v end
                host.SetVisibility = function(_, v) visibility = v end
                host.AddToViewport = function() assert(opacity == 0); attached = attached + 1 end
                return host
            end
            menu.pump, menu.stop = ignore, ignore
            local samples = 0
            function menu:sampleShortcut() samples = samples + 1 end
            function menu:animate() end
            service.pump, service.cancel, service.stop = ignore, ignore, ignore
            package.loaded["caretakerkit.CaretakerKitClient"] = {_wire={read=ignore, localProfile=ignore}, _menuEntry={locales={{"en","English"}}, gameLanguage=ignore, resolveLanguage=function() return "en" end}}
            local function mockStore() return function() return {} end, ignore end
            package.loaded["caretakerkit.binding_store"] = {new=mockStore, wheel=mockStore, modListCodec=ignore}
            package.loaded["caretakerkit.wheel_layout"] = {new=function() return service.wheelLayout end}
            package.loaded["caretakerkit.menu"] = {new=function() return menu end}
            package.loaded["caretakerkit.service"] = {new=function() return service end}
            package.loaded["caretakerkit.wheel"] = {new=function() return wheel end}
            LoopInGameThreadWithDelay = function(_, fn) refresh=fn;return 1 end
            LoopInGameThreadAfterFrames = function(_, fn) frame=fn;return 2 end
            RegisterLoadMapPreHook = function(fn) beforeMap=fn end
            RegisterLoadMapPostHook = function(fn) afterMap=fn end
            ModRef={}
            assert(loadfile(scripts.."/main.lua"))()
            for _=1,5 do refresh();frame() end
            assert(samples == 5)
            beforeMap();refresh();frame();assert(samples == 5);afterMap()
            for _=1,5 do refresh();frame() end
            assert(samples==10 and created==0 and attached==0 and not wheel.cache)

            ready=false;open();assert(created==1 and attached==1 and opacity==0)
            tick();assert(opacity==0)
            ready=true;tick();assert(opacity==1 and menu.wheelState)
            release();assert(menu.wheelState)
            wheel:signal("cancel");tick();assert(visibility==2 and not menu.wheelState)
            open();assert(created==1 and attached==1 and opacity==1)

            release();beforeMap();afterMap()
            for _=1,5 do refresh();frame() end
            assert(created==1 and attached==1 and not wheel.cache)
        """)
