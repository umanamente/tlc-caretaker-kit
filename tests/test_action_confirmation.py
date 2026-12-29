"""Action confirmation across the SDK's gameplay, shortcut and menu dispatch paths."""
import unittest

from test_prototype import CLIENT, Engine

FEATURES = ("actions.1.register,bindings.1.route,ui.1.registerPage,ui.1.buttonLabels,ui.1.buttonHints,"
            "ui.1.actionConfirmation,quickMenu.1.offer")


# Record the native prompt without a running game. The input frame, shared
# variables, host queue, callbacks and dispatch checks use the real Lua code.
HUD = '''
pc=FindFirstOf("VoyagePlayerController")
function pc.Pawn:GetAddress() return 37 end
function pc:GetAddress() return 41 end
FText=function(s) return s end
EObjectFlags={RF_Transient=0}
local widget={}
widget.__index=widget
function widget:IsValid() return true end
function widget:GetFullName() return "Class "..self.path end
function widget:IsA(path) return path=="/Script/CoreUObject.Class" or path=="/Script/UMG.CanvasPanel" end
function widget:AddChild(child) return self end
function widget:AddChildToCanvas(child) return self end
function widget:SetContent(child) child.Slot=self end
function widget:SetText(text) labels[#labels+1]=text end
function widget:GetCurrentLanguage() return {ToString=function() return "ru" end} end
function widget:RegisterInputComponent() blocked=true end
function widget:UnregisterInputComponent() blocked=false end
function widget:AddToViewport(z) assert(z>9801); self.visible=true end
function widget:RemoveFromParent() self.visible=false end
function widget:IsInViewport() return self.visible end
for _,name in ipairs({"Visibility","Padding","Font","VerticalAlignment","Justification","AutoWrapText",
    "ColorAndOpacity","Anchors","Alignment","Position","Size","ZOrder","InputActionPriority","InputActionBlocking"}) do
    widget["Set"..name]=function() end
end
function StaticConstructObject()
    return setmetatable({Font={},Background={OutlineSettings={}}},widget)
end
function widget:Create()
    labels={}
    prompt=StaticConstructObject()
    prompt.WidgetTree=StaticConstructObject()
    prompt.WidgetTree.RootWidget=StaticConstructObject()
    return prompt
end
local original=StaticFindObject
function StaticFindObject(path)
    if path:find("GameplayStatics") then return original(path) end
    return setmetatable({path=path}, widget)
end
'''


class ActionConfirmationTests(unittest.TestCase):
    def prepare(self, features=FEATURES, hud=True):
        self.engine = Engine()
        self.host = self.engine.host(features=features) if features else None
        self.lua = self.engine.sandbox()
        if hud:
            self.lua.execute(HUD)
        self.lua.globals().sdk = self.lua.execute(CLIENT)
        self.lua.execute('''
            mod=assert(sdk.connect({modId="sample",modVersion="1.0.0"}))
            calls,allowed=0,true
            spec={label="Deposit items",buttonHint="Move to storage",buttonLabel="Deposit",
                confirm="Deposit everything?",canRun=function() return allowed end,
                run=function(event) calls=calls+1; last=event.source end}
            action=assert(mod.actions.register("go",spec))
            assert(mod.bindings.register(action,{default="F9"}))
            assert(mod.quickMenu.offer(action))
        ''')
        self.engine.ticks()

    def key(self, name, held):
        self.lua.globals().held[name] = held
        self.engine.ticks(3)

    def test_hotkey_requires_fresh_press_and_release_hosted_and_standalone(self):
        for features in (None, FEATURES, "actions.1.register,bindings.1.route"):
            with self.subTest(features=features):
                self.prepare(features)
                self.lua.execute("held.Enter=true; press(Key.F9)")
                self.engine.ticks()
                self.lua.execute('''
                    assert(blocked and prompt.visible and calls==0)
                    assert(labels[1]=="Deposit items" and labels[2]=="Deposit everything?")
                    assert(labels[3]:find("Подтвердить"))
                    press(Key.F9)
                ''')
                self.key("Enter", False)
                self.key("Enter", True)
                self.lua.execute("assert(calls==0)")
                self.key("Enter", False)
                self.engine.ticks()
                self.lua.execute('assert(not blocked and not prompt.visible and calls==1 and last=="hotkey")')

    def test_quick_menu_does_not_treat_selection_as_confirmation(self):
        self.prepare()
        self.lua.execute("held.Gamepad_FaceButton_Bottom=true")
        self.host.execute('assert(service:invoke("sample/go",function(r) result=r end,"quickMenu"))')
        self.engine.ticks()
        self.key("Gamepad_FaceButton_Bottom",False)
        self.engine.now += 4
        self.engine.ticks()
        self.host.execute('assert(result==nil and service.clients.sample.inflight.confirming)')
        self.lua.execute("assert(blocked and calls==0)")
        self.key("Gamepad_FaceButton_Bottom",True)
        self.key("Gamepad_FaceButton_Bottom",False)
        self.engine.ticks()
        self.host.execute('assert(result=="ok")')
        self.lua.execute('assert(calls==1 and last=="quickMenu" and not blocked)')

    def test_cancel_timeout_travel_stale_registration_and_lost_context(self):
        for stop in ("held.Escape=true", "held.Gamepad_FaceButton_Right=true", "timeout",
                     "world.pre(); world.post()", "paused=true", "pc.bShowMouseCursor=true",
                     "mod.actions.register('go',spec)", "mod:disconnect()", "prompt.visible=false",
                     "allowed=false", "pc.Pawn=nil"):
            with self.subTest(stop=stop):
                self.prepare()
                self.lua.execute('''
                    local ok,status=mod.actions.invoke(action)
                    assert(ok and status=="confirmation_pending" and calls==0 and prompt.visible)
                    local again,reason=mod.actions.invoke(action)
                    assert(not again and reason=="confirmation_busy")
                ''')
                self.engine.ticks()
                if stop == "timeout":
                    self.engine.now += 10
                else:
                    self.lua.execute(stop)
                self.key("Enter", True)
                self.key("Enter", False)
                self.lua.execute("assert(calls==0 and not prompt.visible and not blocked)")

    def test_two_sdk_copies_cannot_overlap_prompts_or_queue_another_shortcut(self):
        self.prepare()
        peer = self.engine.sandbox()
        peer.execute(HUD)
        peer.globals().sdk = peer.execute(CLIENT)
        peer.execute('''
            mod=assert(sdk.connect({modId="second",modVersion="1.0.0"}))
            action=assert(mod.actions.register("go",{label="Another",confirm=true,run=function() called=true end}))
            assert(mod.bindings.register(action,{default="F7"}))
        ''')
        self.engine.ticks()
        self.lua.execute('assert(mod.actions.invoke(action))')
        peer.execute('''
            local ok,reason=mod.actions.invoke(action)
            assert(not ok and reason=="confirmation_busy")
            press(Key.F7)
        ''')
        self.engine.ticks()
        self.host.execute('assert(not service:invoke("second/go",nil,"quickMenu"))')
        self.key("Escape", True)
        self.engine.ticks()
        peer.execute('assert(not prompt and not called); press(Key.F7)')
        self.engine.ticks()
        peer.execute('assert(prompt.visible and not called)')
        self.lua.execute('assert(not mod.actions.invoke(action))')
        peer.execute('held.Escape=true')
        self.engine.ticks()
        peer.execute('assert(not prompt.visible and not called)')

    def test_wheel_cancellation_releases_queue_and_cannot_be_replayed(self):
        self.prepare()
        self.host.execute('assert(service:invoke("sample/go",function(r) result=r end,"quickMenu"))')
        self.engine.ticks()
        self.key("Escape",True)
        self.key("Escape",False)
        self.key("Enter",True)
        self.key("Enter",False)
        self.host.execute('assert(result=="cancelled" and not service.clients.sample.inflight)')
        self.lua.execute('assert(calls==0 and not blocked)')

    def test_host_cancellation_before_confirm_release_never_runs_the_handler(self):
        self.prepare()
        self.host.execute('assert(service:invoke("sample/go",function(r) result=r end,"quickMenu"))')
        self.engine.ticks()
        self.key("Enter",True)
        self.host.execute('service:cancel(); assert(result=="cancelled")')
        self.key("Enter",False)
        self.lua.execute("assert(not prompt.visible and not blocked and calls==0)")

    def test_unavailable_prompt_cannot_run_action(self):
        self.prepare(None, hud=False)
        self.lua.execute('''
            local ok,status=mod.actions.invoke(action)
            assert(not ok and status=="confirmation_unavailable" and calls==0)
            press(Key.F9)
        ''')
        self.engine.ticks()
        self.lua.execute("assert(calls==0)")

    def test_menu_requires_current_owner_and_generation_and_runs_only_once(self):
        self.prepare()
        self.host.execute('''
            local a=service.actions["sample/go"]
            assert(a.confirmText=="Deposit everything?" and a.buttonHint=="Move to storage")
            assert(a.confirm==a.client.owner.."."..a.gen)
            assert(not service:invoke(a.fullId))
            assert(not service:invoke(a.fullId,nil,"menu","0.0"))
            assert(service:invoke(a.fullId,nil,"menu",a.confirm))
        ''')
        self.engine.ticks()
        self.lua.execute('assert(calls==1 and last=="menu" and not prompt)')

    def test_dynamic_label_fallback_no_value_hint_and_invalid_specs(self):
        self.prepare()
        self.lua.execute('''
            spec.confirm=true
            spec.readButtonLabel=function()
                if fail then error("unavailable") end
                return current
            end
            current="Unload"
            assert(mod.actions.register("go",spec))
            for k,v in pairs({readButtonLabel="Text",buttonHint=" ",confirm=42}) do
                local a,err=mod.actions.register("bad",{label="Bad",run=spec.run,[k]=v})
                assert(not a and err=="invalid_action")
            end
        ''')
        for change, label in (("", "Unload"), ("current=nil","Deposit"), ("current='   '","Deposit"),
                              ("current='Send'","Send"), ("fail=true","Deposit")):
            self.lua.execute(change)
            self.engine.now += 1
            self.engine.ticks()
            action = self.host.globals().service.actions["sample/go"]
            self.assertEqual((action.buttonLabel, action.buttonHint, action.value), (label, "Move to storage", None))
            self.assertTrue(action.confirm)
            self.assertIsNone(action.confirmText)
