"""Exercise the released SDK through its public API in a separate Lua state."""
import unittest

from test_prototype import Engine, CLIENT


class HostShortcutTest(unittest.TestCase):
    sdk = CLIENT

    def setUp(self):
        self.e = Engine()
        self.start_host()
        self.c = self.e.sandbox()
        self.c.globals().client = self.c.execute(self.sdk)
        self.c.execute("""
            Key.OEM_COMMA = 188
            mod = assert(client.connect({modId="boxes", modVersion="1.1.0"}))
            hits = 0
            action = assert(mod.actions.register("deposit", {
                label="Deposit to nearby boxes", context="gameplay",
                canRun=function() return not blocked, "blocked" end,
                run=function(event) hits=hits+1; source=event.source end
            }))
            assert(mod.bindings.register(action, {default="OEM_COMMA"}))
            assert(mod.quickMenu.offer(action, {text="DEP",defaultPinned=true}))
        """)
        self.e.ticks()

    def start_host(self):
        self.h = self.e.host(version="1.3.0", features="actions.1.register,bindings.1.route,"
                            "bindings.1.controllerKeys,quickMenu.1.offer")
        self.h.execute("""
            Key.OEM_COMMA=188; Key.OEM_PERIOD=190; Key.LEFT_ARROW=37
            local input = require("caretakerkit.host_shortcuts")
            local Layout = require("caretakerkit.wheel_layout")
            service.wheelLayout = Layout.new(nil, function() return true end)
            menu = { screens={} }
            pc = FindFirstOf("VoyagePlayerController")
            game = StaticFindObject("GameplayStatics")
            function frame() input.sample(service, menu, pc, game) end
            LoopInGameThreadAfterFrames(1, frame)
            id="boxes/deposit"
            function assign(value) assert(service:assign(id,value)) end
        """)

    def step(self, lua, count=12):
        self.h.execute(lua)
        self.e.ticks(count)

    def test_host_only_release_and_repeat_clear_restore(self):
        self.c.execute("press(188)")
        self.e.ticks()
        self.c.execute("assert(hits==1 and source=='hotkey')")
        self.step("held={Period=true,LeftControl=true}; assign('Ctrl+OEM_PERIOD')")
        self.c.execute("assert(not mod.bindings.get(action).assigned); press(188)")
        self.e.ticks()
        self.c.execute("assert(hits==1)")
        self.step("held={}")
        self.step("held={Period=true,RightControl=true,LeftShift=true}")
        self.step("held.LeftShift=nil")
        self.c.execute("assert(hits==1)")
        self.step("held={}")
        self.step("held={Period=true,RightControl=true}", 40)
        self.c.execute("assert(hits==2 and source=='quickMenu')")
        self.step("held={}")
        self.step("pulses={Period=true,LeftControl=true}")
        self.c.execute("assert(hits==3)")
        self.step("pulses={}; assign('')")
        self.step("held={Period=true,RightControl=true}")
        self.c.execute("press(188)")
        self.e.ticks()
        self.c.execute("assert(hits==3)")
        self.step("assign(nil)")
        self.c.execute("assert(mod.bindings.get(action).chord=='OEM_COMMA'); press(188)")
        self.e.ticks()
        self.c.execute("assert(hits==4 and source=='hotkey' and #keys[188]==1)")

    def test_saved_override_host_restart_and_same_as_default(self):
        self.step("assign('NUM_ONE')")
        self.e.stop_host(self.h)
        self.start_host()
        self.e.ticks()
        self.step("assert(service.actions[id].assigned=='NUM_ONE'); held.NumPadOne=true")
        self.c.execute("assert(hits==1 and source=='quickMenu')")
        self.step("held={}; assign('OEM_COMMA'); assert(#service.hostSamples==0)")
        self.c.execute("press(188)")
        self.step("held.Comma=true")
        self.c.execute("assert(hits==2 and source=='hotkey')")
        self.step("assign('F9'); assert(#service.hostSamples==0)")
        self.c.execute("held.F9=true")
        self.e.ticks()
        self.c.execute("assert(hits==3 and source=='hotkey')")

    def test_registry_refresh_preserves_edge_but_rebinding_drops_it(self):
        self.step("assign('OEM_ONE')")
        self.step("service:_routes(); held.Semicolon=true")
        self.c.execute("assert(hits==1)")
        self.step("service:_routes()")
        self.c.execute("assert(hits==1)")
        self.step("assign('Shift+OEM_ONE'); held.RightShift=true")
        self.c.execute("assert(hits==1)")
        self.step("held.Semicolon=false")
        self.step("held.Semicolon=true")
        self.c.execute("assert(hits==2)")

    def test_gameplay_gates_blocked_actions_and_stale_presses(self):
        self.step("assign('OEM_ONE')")
        for flag in ["paused", "pc.bShowMouseCursor", "service.loading", "menu.captureState", "menu.wheelState"]:
            self.step(f"{flag}=true; held.Semicolon=true")
            self.step(f"{flag}=false")
            self.step("held.Semicolon=false")
        self.c.execute("assert(hits==0); blocked=true")
        self.step("held.Semicolon=true")
        self.c.execute("assert(hits==0); blocked=false")
        self.step("held={}")
        self.step("""
            local stale = service.hostSamples[1]
            assign('OEM_TWO')
            service:hostPress(stale)
            assert(#service.clients.boxes.queue==0)
        """)
        self.step("held.Slash=true")
        self.c.execute("assert(hits==1)")
        self.step("held={}")
        self.step("""
            -- A busy settings/command channel must not defer a physical key.
            local entry = service.clients.boxes
            entry.inflight={time=os.time(),seq=-1}
            held.Slash=true
            frame()
            entry.inflight=nil
        """)
        self.c.execute("assert(hits==1); mod:disconnect()")
        self.e.ticks()
        self.h.execute("assert(#service.hostSamples==0)")

    def test_assignment_validation_conflicts_and_rollbacks(self):
        self.h.execute("""
            assign("Ctrl+OEM_ONE")
            local ok,why=service:assignOpening("Shift+OEM_ONE")
            assert(not ok and why=="binding_conflict")
            ok,why=service:assignOpening("NUM_TWO",{NumPadTwo=true})
            assert(not ok and why=="native_binding_conflict")
            assert(service:assignOpening("NUM_TWO"))
            assert(service:openingChord()=="NUM_TWO")
            ok,why=service:assign(id,"Alt+NUM_TWO")
            assert(not ok and why=="quick_binding_conflict")
            for _,name in ipairs({"OEM_UNKNOWN","Alt++OEM_COMMA","Ctrl+Ctrl+NUM_ONE","NUM_7","ESCAPE"}) do
                ok,why=service:assign(id,name)
                assert(not ok and why=="invalid_chord")
            end
            service.config.saveBindings=function() return false end
            ok,why=service:assign(id,"NUM_ONE")
            assert(not ok and why=="could not save bindings")
            assert(service.overrides[id]=="Ctrl+OEM_ONE" and service.actions[id].assigned=="Ctrl+OEM_ONE")
            service.config.saveBindings=nil
            service.hasInputFrame=false
            assert(not service:assign(id,"OEM_PLUS"))
            service.hasInputFrame=true
            assign("LEFT")
            assert(service.actions[id].assigned=="LEFT" and #service.hostSamples==0)
        """)

    def test_native_names_round_trip_and_host_sampling(self):
        self.h.execute("""
            local KeyInput=require('caretakerkit.key_input')
            local Keys=require('caretakerkit.shortcut_keys')
            local names={
                Comma="OEM_COMMA", Period="OEM_PERIOD", Slash="OEM_TWO", Tilde="OEM_THREE",
                Semicolon="OEM_ONE", Apostrophe="OEM_SEVEN", LeftBracket="OEM_FOUR", RightBracket="OEM_SIX",
                Backslash="OEM_FIVE", Hyphen="OEM_MINUS", Equals="OEM_PLUS", Add="ADD", Subtract="SUBTRACT",
                Multiply="MULTIPLY", Divide="DIVIDE", Decimal="DECIMAL", CapsLock="CAPS_LOCK",
                NumLock="NUM_LOCK", ScrollLock="SCROLL_LOCK"
            }
            for _,n in ipairs({"Zero","One","Two","Three","Four","Five","Six","Seven","Eight","Nine"}) do
                names["NumPad"..n]="NUM_"..n:upper()
            end
            for name,base in pairs(names) do
                local result=KeyInput.read({SelectedKey={Key={KeyName=name},bAlt=true}})
                assert(result.chord=="Alt+"..base)
                assign(result.chord)
                assert(Keys.controller(service.wire,result.chord)==name)
                assert(service.hostSamples[1].keyName==name)
                assert(Keys.label(result.chord)~="Alt+"..base)
            end
        """)

    def test_sdk_default_and_override_cannot_claim_same_key(self):
        self.c.execute("""
            Key.OEM_PERIOD=190
            other=assert(mod.actions.register("other",{label="Other",run=function() end}))
            assert(mod.bindings.register(other,{default="OEM_PERIOD"}))
        """)
        self.e.ticks()
        self.h.execute("""
            local ok,reason=service:assign(id,'OEM_PERIOD')
            assert(not ok and reason=='binding_conflict')
            assert(service:assign('boxes/other',''))
            assign('OEM_PERIOD')
            assert(not service:assign('boxes/other',nil))
        """)
        self.e.ticks()
        self.c.execute("press(190); press(188)")
        self.step("held.Period=true")
        self.c.execute("assert(hits==1 and source=='quickMenu')")
