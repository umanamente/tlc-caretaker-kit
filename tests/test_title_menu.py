from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest

from lupa.lua54 import LuaRuntime
from test_prototype import ARCHIVED_HOST, CLIENT, Engine, payload


SCRIPTS = Path(__file__).resolve().parents[1] / "src/CaretakerKit/Scripts"


class TitleMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        directory = Path(temp.name)
        _, files = payload()
        for name, data in files.items():
            if name.startswith("Mods/CaretakerKit/UI/") or name == "Mods/CaretakerKit/Scripts/caretakerkit/mod_settings.lua":
                target = directory / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        cls.packaged_settings = (directory / "Mods/CaretakerKit/Scripts/caretakerkit/mod_settings.lua").as_posix()

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().scripts = SCRIPTS.as_posix()
        self.lua.globals().packagedSettings = self.packaged_settings
        self.lua.execute("""
            package.path = scripts .. '/?.lua;' .. package.path
            package.preload['caretakerkit.CaretakerKitClient'] = assert(loadfile(scripts .. '/../../../sdk/CaretakerKitClient.lua'))
            package.preload["caretakerkit.mod_settings"] = assert(loadfile(packagedSettings))
            local Menu = require('caretakerkit.menu')
            local nextAddress, now = 0, 100
            local objects = {}
            hooks, launches = {}, {}
            local Widget = {}
            Widget.__index = Widget

            local function widget(kind)
                nextAddress = nextAddress + 1
                local w = setmetatable({kind=kind, address=nextAddress, children={}, visibility=0}, Widget)
                if kind == 'Border' then w.Background = {OutlineSettings={}} end
                if kind == 'TextBlock' then w.Font = {Size=12} end
                if kind == 'Button' or kind == 'InputKeySelector' then
                    w.WidgetStyle = {Normal={OutlineSettings={}}, Hovered={OutlineSettings={}},
                                     Pressed={OutlineSettings={}}}
                end
                if kind == 'InputKeySelector' then w.TextStyle = {Font={}} end
                return w
            end
            function Widget:IsValid() return true end
            function Widget:GetAddress() return self.address end
            function Widget:GetParent() return self.parent end
            function Widget:GetFullName() return self.fullName or self.kind end
            function Widget:GetVisibility() return self.visibility end
            function Widget:IsA(path) return path:match('%.([^%.]+)$') == self.kind end
            function Widget:GetOwningPlayer() return self.owner end
            function Widget:GetWorld() return self.world end
            function Widget:IsLocalController() return self.isLocal == true end
            function Widget:GetTitleText() return self.title or '' end
            function Widget:LoadString(document, url)
                assert(document:find('CKM:loading',1,true) and url=='https://caretaker-kit.invalid/mod-settings')
                self.requests=(self.requests or 0)+1
                self.title='CKM:loading'
            end
            function Widget:LoadURL(url) self.url=url end
            function Widget:ExecuteJavascript(js)
                if js:find('window.ckModsUpdate(',1,true) then self.lastModel=js end
            end
            function Widget:IsInViewport() return self.viewportZ ~= nil end
            function Widget:RemoveFromParent()
                self.viewportZ = nil
                if self.parent then
                    for i, child in ipairs(self.parent.children) do
                        if self == child then table.remove(self.parent.children, i); break end
                    end
                    self.parent, self.Slot = nil, nil
                end
            end
            function Widget:AddChild(child)
                child:RemoveFromParent()
                child.parent, child.Slot = self, widget(self.kind .. 'Slot')
                table.insert(self.children, child)
                return child.Slot
            end
            function Widget:AddChildToCanvas(child)
                assert(self.kind == 'CanvasPanel', 'CanvasPanel expected')
                return self:AddChild(child)
            end
            function Widget:ClearChildren()
                while self.children[1] do self.children[1]:RemoveFromParent() end
            end
            function Widget:SetContent(child) self:ClearChildren(); self:AddChild(child) end
            function Widget:SetUserFocus(owner)
                assert(owner == pc)
                focused, focusChanges = self, focusChanges + 1
            end
            function Widget:HasUserFocus(owner) return owner == pc and focused == self end
            for _, key in ipairs({'Anchors','Alignment','Position','Size','ZOrder','Padding','BrushColor',
                                  'Text','ToolTipText','TextOverflowPolicy','Clipping','AutoWrapText',
                                  'Font','ColorAndOpacity','BackgroundColor',
                                  'WidthOverride','HeightOverride','HorizontalAlignment','VerticalAlignment',
                                  'RenderTransformAngle','Offsets','MinDesiredHeight','Justification'}) do
                Widget['Set' .. key] = function(self, value) self[key] = value end
            end
            function Widget:SetVisibility(value) self.visibility = value end

            local function menuButton()
                local button = widget('MenuButtonWidget')
                button.Button, button.ButtonText = widget('Button'), widget('TextBlock')
                button.Button:SetContent(button.ButtonText)
                return button
            end
            local library = widget('WidgetBlueprintLibrary')
            function library:Create(owner, class)
                assert(owner == pc)
                if class.fullName:find('BP_VoyageIngameEmpty', 1, true) then
                    local host = widget('UserWidget')
                    host.WidgetTree = widget('WidgetTree')
                    host.WidgetTree.RootWidget = widget('CanvasPanel')
                    function host:AddToViewport(z) self.viewportZ = z end
                    objects.BP_VoyageIngameEmpty_C = objects.BP_VoyageIngameEmpty_C or {}
                    table.insert(objects.BP_VoyageIngameEmpty_C, host)
                    return host
                end
                return menuButton()
            end
            pc = widget('TitlePlayerController')
            pc.world, pc.isLocal = widget('World'), true
            local previousPC = widget('VoyagePlayerController')
            previousPC.world, previousPC.isLocal = widget('World'), true
            objects.VoyagePlayerController = {previousPC}
            local gameplay = widget('GameplayStatics')
            local i18n = widget('KismetInternationalizationLibrary')
            local system = widget('KismetSystemLibrary')
            function system:LaunchURL(url) table.insert(launches, url) end
            language = 'ru-RU'
            function i18n:GetCurrentLanguage() return {ToString=function() return language end} end
            paused = true
            function gameplay:IsGamePaused() return paused end
            function gameplay:GetPlayerController(context, index)
                assert(index == 0)
                return context:GetWorld().firstPlayer
            end
            FName, FText = function(s) return s end, function(s) return s end
            EObjectFlags = {RF_Transient=0}
            function StaticFindObject(path)
                if path == '/Script/UMG.Default__WidgetBlueprintLibrary' then return library end
                if path == '/Script/Engine.Default__GameplayStatics' then return gameplay end
                if path == '/Script/Engine.Default__KismetInternationalizationLibrary' then return i18n end
                if path == '/Script/Engine.Default__KismetSystemLibrary' then return system end
                local class = widget('Class')
                class.fullName, class.widgetKind = 'Class ' .. path, path:match('%.([^%.]+)$')
                return class
            end
            function StaticConstructObject(class, outer, name)
                local instance = widget(class.widgetKind)
                instance.fullName = class.widgetKind .. ' Transient.WidgetTree.' .. name
                objects[class.widgetKind] = objects[class.widgetKind] or {}
                table.insert(objects[class.widgetKind], instance)
                return instance
            end
            function FindAllOf(name) return objects[name] end
            function FindFirstOf(name) return (objects[name] or {})[1] end
            function RegisterHook(path, callback)
                assert(path:find('BP_VoyageCheat_MenuButton_Widget_C:BndEvt__', 1, true))
                assert(path:match('OnButtonClickedEvent__DelegateSignature$'))
                onClick = callback
                nextAddress = nextAddress + 2
                hooks[nextAddress - 1] = callback
                return nextAddress - 1, nextAddress
            end
            function UnregisterHook(_, pre) hooks[pre] = nil end
            function NotifyOnNewObject(path, callback)
                if path == '/Game/UI/Menu/BP_VoyageMainMenu.BP_VoyageMainMenu_C' then
                    onNewTitle = callback
                else
                    assert(path == '/Game/UI/Menu/BP_VoyageInGameMenu.BP_VoyageInGameMenu_C')
                    onNewPause = callback
                end
            end
            os.time = function() return now end
            menu = Menu.new({actions={},clients={},config={},wire={words=function() return {} end},actionOrder={}, modelRevision=0}, function(message)
                assert(not message:match('^menu attach:') and not message:match('^menu click:'), message)
            end)
            focusChanges = 0
            function tick() now = now + 1; menu:pump() end
            function advanceClock() now = now + 1 end
            function browserReady(state)
                local browser = state.modsView.browser
                assert(browser.InitialURL:find('CKM:browser',1,true))
                browser.title='CKM:browser'; tick()
                assert(browser.requests==1)
                browser.title='CKM|ready'; tick()
                assert(state.modsView.ready and focused==browser)
                return browser
            end
            function closeBrowser(state)
                state.modsView.browser.title='CKM|1|close||'; tick()
            end
            function click(button)
                onClick({get=function() return button end})
                tick()
                menu:pump() -- The browser starts one pass after the entry shows its loading state.
            end
            function stockScreen(kind, nativeVisibility)
                local screen = widget(kind)
                screen.world, screen.owner = pc.world, pc
                screen.viewportZ = 0
                local root = widget(kind == 'BP_VoyageInGameMenu_C' and 'InvalidationBox' or 'CanvasPanel')
                local nav = widget('VerticalBox')
                screen.WidgetTree, screen.NavigationContainerRootPanel = widget('WidgetTree'), nav
                screen.WidgetTree.RootWidget = root
                root:AddChild(nav)
                nav.Slot:SetSize({X=400,Y=300})
                for _, title in ipairs({'Continue', 'Load Game', 'Mods', 'Quit'}) do
                    local button = menuButton()
                    button.ButtonText:SetText(title)
                    local slot = nav:AddChild(button)
                    slot:SetSize({SizeRule=1,Value=1})
                    slot:SetPadding({Top=2,Bottom=2})
                    if title == 'Mods' then screen.ModsBtn = button; button.visibility = nativeVisibility end
                end
                objects[kind] = {screen}
                return screen, root, nav
            end
        """)

    def notice_sandbox(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.lua.globals().testRoot = root.as_posix()
        self.lua.globals().sdkSource = CLIENT
        self.lua.globals().legacySource = (ARCHIVED_HOST / "CaretakerKitClient.lua").read_text("utf-8")
        self.lua.execute("""
            shared = {}
            os.getenv = function(key) if key == 'LOCALAPPDATA' then return testRoot end end
            function startMod(name, sdkPath, source, displayName)
                local env = setmetatable({ timers = {}, Key = { F6=117, F7=118 },
                    ModifierKey = { CONTROL=1, SHIFT=2 }, RegisterKeyBind = function() end,
                    package = setmetatable({ loadlib = function() return function() return true end end },
                        { __index = package }), ModRef = {
                    GetSharedVariable = function(_, key) return shared[key] end,
                    SetSharedVariable = function(_, key, value) shared[key] = value end,
                } }, { __index = _G })
                env.LoopInGameThreadWithDelay = function(_, fn) table.insert(env.timers, fn); return #env.timers end
                env.LoopInGameThreadAfterFrames = env.LoopInGameThreadWithDelay
                local modPath = testRoot .. '/Mods/' .. name .. '/Scripts/'
                if source then
                    env.sdk = assert(load(source, '@' .. modPath .. sdkPath, 't', env))()
                    env.mod = assert(env.sdk.connect({modId=name, modName=displayName, modVersion='1.0.0'}))
                    return env
                end
                env.sdk = assert(loadfile(modPath .. sdkPath, 't', env))()
                env.require = function(module)
                    if module:match('CaretakerKitClient$') then return env.sdk end
                    return require(module)
                end
                assert(loadfile(modPath .. 'main.lua', 't', env))()
                return env
            end
            function client(name, version, displayName)
                local source = version == 'legacy' and legacySource or sdkSource
                if version and version ~= 'legacy' then
                    source = source:gsub('local CLIENT_VERSION = "[^"]+"', 'local CLIENT_VERSION = "' .. version .. '"', 1)
                end
                return startMod(name, 'vendor/CaretakerKitClient.lua', source, displayName)
            end
            function step(...)
                advanceClock()
                for _, env in ipairs({...}) do
                    for _, timer in ipairs(env.timers) do timer() end
                end
            end
            function countHooks()
                local count = 0
                for _ in pairs(hooks) do count = count + 1 end
                return count
            end
            function dispatchClick(button)
                for _, hook in pairs(hooks) do hook({get=function() return button end}) end
            end
            local screen
            screen, root = stockScreen('BP_VoyageMainMenu_C', 2)
        """)
        return root

    def test_packaged_demos_share_notice_and_yield_to_late_host(self):
        root = self.notice_sandbox()
        _, files = payload()
        for name, content in files.items():
            if name.startswith(("Mods/CaretakerKitDemo", "Mods/CaretakerKit/")):
                target = root / name.replace("Mods/CaretakerKit/", "Staged/CaretakerKit/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        self.lua.execute("""
            alpha = startMod('CaretakerKitDemoAlpha', 'ck_demo_alpha/vendor/CaretakerKitClient.lua')
            beta = startMod('CaretakerKitDemoBeta', 'ck_demo_beta/vendor/CaretakerKitClient.lua')
            for _ = 1, 5 do step(alpha, beta); assert(#root.children == 1) end
            step(alpha, beta)
            assert(#root.children == 2 and countHooks() == 1)
            local marker = root.children[2]
            local first, toggle, summary, details = table.unpack(marker.children)
            assert(summary.ButtonText.Text == 'Demo Alpha')
            assert(summary.Button.children[1].children[2].Text == '+1' and details.visibility == 1)
            dispatchClick(summary)
            step(alpha, beta)
            assert(details.visibility == 0 and #launches == 0)
            local rows = details.children[1].children
            assert(rows[2].Text == 'Demo Alpha' and rows[4].Text == 'Demo Beta')
            assert(first.children[1].Text == 'Установить CaretakerKit')
            local triangle = first.children[1].Button.children[1].children[1].children[1]
            assert(#triangle.children == 5)
            assert(triangle.children[1].RenderTransformAngle < 0 and triangle.children[2].RenderTransformAngle > 0)
            assert(#first.children > 10)
            for index = 2, #first.children do
                local dash = first.children[index]
                assert(dash.kind == 'Border' and dash.visibility == 3 and dash.Slot.ZOrder > first.children[1].Slot.ZOrder)
            end
            dispatchClick(first.children[1])
            dispatchClick(first.children[1])
            step(alpha, beta)
            assert(#launches == 1 and launches[1] == 'https://www.nexusmods.com/thelastcaretaker/mods/491')
            dispatchClick(toggle)
            step(alpha, beta)
            assert(first.visibility == 1 and #launches == 1)
            alpha.ModRef.OnUnload()
            assert(root.children[2] == marker)
            -- UE4SS removes the old Lua hooks while uninstalling the mod.
            for id in pairs(hooks) do hooks[id] = nil end
            step(beta)
            assert(#root.children == 2 and root.children[2] ~= marker and countHooks() == 1)
            assert(root.children[2].children[1].visibility == 1)
            assert(root.children[2].children[1].children[1].Text == 'Установить CaretakerKit')
            assert(root.children[2].children[3].Text == 'Demo Beta')
        """)
        (root / "Staged/CaretakerKit").rename(root / "Mods/CaretakerKit")
        self.lua.execute("""
            local staleClick = root.children[2].children[1].children[1]
            local staleToggle = root.children[2].children[2]
            host = startMod('CaretakerKit', 'caretakerkit/CaretakerKitClient.lua')
            step(host)
            assert(#root.children == 2 and root.children[2].Text == 'Настройки модов')
            dispatchClick(staleClick)
            dispatchClick(staleToggle)
            step(beta, host)
            assert(#root.children == 2 and countHooks() == 1 and #launches == 1)
            assert(root.children[2].Text == 'Настройки модов')
        """)

    def test_notice_toggle_keeps_its_position_and_remembers_the_windows_profile(self):
        directory = self.notice_sandbox()
        preference = directory / "CaretakerKit/host/install-notice.json"
        self.lua.execute("""
            a = client('alpha')
            for _ = 1, 6 do step(a) end
            marker = root.children[2]
            body, toggle = table.unpack(marker.children)
            install = body.children[1]
            cross, arrows = table.unpack(toggle.Button.children[1].children)
            assert(cross.visibility == 3 and arrows.visibility == 1)
            assert(#cross.children == 2 and #arrows.children == 4)
            assert(toggle.Button.ToolTipText == 'Свернуть кнопку установки')
            assert(toggle.Slot.Size.X == 32 and toggle.Slot.Size.Y == 32)
            assert(toggle.Slot.Anchors.Minimum.X == 1 and toggle.Slot.Alignment.X == 1)
            assert(marker.Slot.Size.X == body.Slot.Size.X + 8 + toggle.Slot.Size.X)
            assert(960 + marker.Slot.Position.X - marker.Slot.Size.X > 960/2 + 128)
            install.Button:SetUserFocus(pc)
        """)
        self.assertFalse(preference.exists())
        self.lua.execute("""
            dispatchClick(toggle)
            step(a)
            assert(body.visibility == 1 and marker.Slot.Size.X == 32 and focused == toggle.Button)
            assert(cross.visibility == 1 and arrows.visibility == 3 and #launches == 0)
            language = 'en-US'
            dispatchClick(install)
            step(a)
            assert(#launches == 0 and toggle.Button.ToolTipText == 'Show install button')
            assert(install.ButtonText.Text == 'Install CaretakerKit')
            IsInGameThread = function() return true end
            a.mod:disconnect()
            assert(#root.children == 1 and countHooks() == 0)
        """)
        self.assertEqual(json.loads(preference.read_text()), {"schemaVersion": 1, "collapsed": True})
        self.lua.execute("""
            shared = {} -- A new process has no shared preference or owner.
            b = client('beta')
            for _ = 1, 6 do step(b) end
            local fresh = root.children[2]
            local panel, restore = table.unpack(fresh.children)
            assert(panel.visibility == 1 and fresh.Slot.Size.X == 32)
            dispatchClick(restore)
            step(b)
            assert(fresh.Slot.Size.X == 318 and panel.visibility == 4 and #launches == 0)
            assert(restore.Button.ToolTipText == 'Hide install button')
            dispatchClick(panel.children[1])
            step(b)
            assert(#launches == 1)
        """)
        self.assertIs(json.loads(preference.read_text())["collapsed"], False)

    def test_notice_replaces_a_legacy_button_and_returns_control_on_unload(self):
        self.notice_sandbox()
        self.lua.execute("""
            old = client('legacy', 'legacy')
            for _ = 1, 6 do step(old) end
            local original = root.children[2]
            assert(original.children[1].Text == 'Установить CaretakerKit')
            dispatchClick(original.children[1])
            local new = client('modern')
            step(new, old)
            local marker = root.children[2]
            assert(not original:GetParent() and #root.children == 2 and countHooks() == 1)
            assert(marker.children[2].Button and #launches == 0)
            dispatchClick(marker.children[2])
            for _ = 1, 8 do step(old, new) end
            assert(root.children[2] == marker and marker.children[1].visibility == 1)
            IsInGameThread = function() return true end
            new.mod:disconnect()
            step(old)
            assert(#root.children == 2 and root.children[2].children[1].Text == 'Установить CaretakerKit')
            local newer = client('modern2')
            step(old, newer)
            step(newer, old)
            assert(#root.children == 2 and root.children[2].children[1].visibility == 1)
            assert(countHooks() == 1 and #launches == 0)
        """)

    def test_notice_lists_live_peers_and_preserves_control_positions(self):
        directory = self.notice_sandbox()
        self.lua.execute("""
            language = 'en'
            local _, catalog = stockScreen('BP_VoyageModsMenu_C', 0)
            local a = client('first', '1.9.0', 'Paint Manager')
            local b = client('next', '1.10.0', 'Ship Net Automation')
            local c = client('other', '1.8.0', 'Paint Manager')
            local d = client('legacy.id', 'legacy')
            for _ = 1, 8 do step(a, b, c, d) end
            local marker = root.children[2]
            local body, toggle, summary, details = table.unpack(marker.children)
            local counter, arrow = summary.Button.children[1].children[2], summary.Button.children[1].children[3]
            local function baseline()
                return marker.Slot.Position.Y - marker.Slot.Size.Y + summary.Slot.Position.Y
            end
            local base = baseline()
            assert(summary.Text == 'Ship Net Automation' and counter.Text == '+3')
            assert(arrow.RenderTransformAngle == 0 and summary.ButtonText.TextOverflowPolicy == 1)
            dispatchClick(summary)
            step(b, a, c, d)
            local scroll = details.children[1]
            local rows = scroll.children
            assert(details.visibility == 0 and scroll.kind == 'ScrollBox' and #launches == 0)
            assert(arrow.RenderTransformAngle == 180 and baseline() == base)
            assert(rows[1].Text == 'Button provided by' and rows[2].Text == 'Ship Net Automation')
            assert(rows[3].Text == 'Also using Kit')
            assert(rows[4].Text == 'legacy.id\\nPaint Manager (first)\\nPaint Manager (other)')
            dispatchClick(catalog.children[2].children[3])
            step(b, a, c, d)
            local info = catalog.children[2].children[4]
            assert(info.visibility == 0 and info.Slot.Position.Y > 78)
            c.mod:disconnect()
            language = 'ru'
            for _ = 1, 6 do step(a, b) end -- legacy stops refreshing without disconnecting
            assert(counter.Text == '+1' and rows[4].Text == 'Paint Manager')
            assert(rows[1].Text == 'Источник кнопки' and rows[3].Text == 'Также используют Kit')
            assert(details.visibility == 0 and baseline() == base)
            a.mod:disconnect()
            step(b)
            assert(rows[3].visibility == 1 and rows[4].visibility == 1 and counter.Text == '')
            dispatchClick(summary)
            step(b)
            assert(details.visibility == 1 and info.visibility == 0)
            dispatchClick(toggle)
            step(b)
            assert(info.visibility == 1 and summary.visibility == 1 and marker.Slot.Size.Y == 32)
            dispatchClick(summary)
            step(b)
            assert(details.visibility == 1 and #launches == 0)
            dispatchClick(toggle)
            step(b)
            assert(summary.visibility == 0 and details.visibility == 1 and info.visibility == 1)
            assert(baseline() == base and #launches == 0)
        """)
        self.assertIs(json.loads((directory / "CaretakerKit/host/install-notice.json").read_text())["collapsed"], False)

    def test_notice_bounds_long_lists_and_ignores_stale_registrations(self):
        self.notice_sandbox()
        self.lua.execute("""
            local a = client('winner', nil, string.rep('Ж', 80))
            for _ = 1, 6 do step(a) end
            local wire = a.sdk._wire
            local ids = wire.read('roster')
            for i = 1, 47 do
                local id = 'mod.' .. i
                ids[id] = tostring(i)
                wire.write('client/' .. id, {owner=i, time=os.time(), modName='Mod ' .. i})
            end
            ids.mismatch = '17'
            wire.write('client/mismatch', {owner=18, time=os.time(), modName='Ghost'})
            wire.write('roster', ids)
            step(a)
            local _, _, summary, details = table.unpack(root.children[2].children)
            dispatchClick(summary)
            step(a)
            assert(summary.Button.children[1].children[2].Text == '+47')
            assert(details.Slot.Size.Y == 210 and #launches == 0)
            local rows = details.children[1].children
            assert(rows[2].Text == string.rep('Ж', 80) and rows[2].AutoWrapText)
            assert(not rows[4].Text:find('Ghost') and rows[4].Text:find('Mod 47'))
        """)

    def test_notice_highest_numeric_sdk_version_wins_ties_and_timeouts(self):
        self.notice_sandbox()
        self.lua.execute("""
            local function owner() return latest.sdk._wire.read('missing-host-owner') end
            local earlier = client('earlier', '1.9.99')
            for _ = 1, 6 do step(earlier) end
            latest = client('latest', '1.10.2')
            step(latest, earlier)
            local winner = owner().owner
            assert(owner().clientVersion == '1.10.2')
            local original = root.children[2]
            local equal = client('equal', '1.10.2')
            local lesser = client('lesser', '1.10.1')
            local legacy = client('legacy', 'legacy')
            for _ = 1, 8 do step(legacy, lesser, equal, earlier, latest) end
            assert(owner().owner == winner and root.children[2] == original and countHooks() == 1)
            local patch = client('patch', '1.10.12')
            step(patch, latest, lesser)
            assert(owner().clientVersion == '1.10.12')
            local major = client('major', '2.0.0')
            step(earlier, major, patch)
            assert(owner().clientVersion == '2.0.0')
            for _ = 1, 5 do step(patch) end
            assert(owner().clientVersion == '2.0.0')
            step(patch)
            assert(owner().clientVersion == '1.10.12' and #root.children == 2)
            step(major, patch)
            assert(owner().clientVersion == '2.0.0' and countHooks() == 1 and #root.children == 2)
        """)

    def test_notice_shares_session_choice_between_menus_when_storage_is_unavailable(self):
        directory = self.notice_sandbox()
        self.lua.execute("""
            os.getenv = function() return nil end
            local pause = stockScreen('BP_VoyageInGameMenu_C', 2)
            local _, catalog = stockScreen('BP_VoyageModsMenu_C', 2)
            local a, b = client('alpha'), client('beta')
            for _ = 1, 6 do step(a, b) end
            local overlay = FindFirstOf('BP_VoyageIngameEmpty_C')
            local pauseMarker = overlay.WidgetTree.RootWidget.children[1]
            local catalogMarker = catalog.children[2]
            assert(overlay:IsInViewport() and catalogMarker.Slot.Size.X == 280)
            dispatchClick(pauseMarker.children[2])
            step(a, b)
            assert(catalogMarker.children[1].visibility == 1 and root.children[2].children[1].visibility == 1)
            paused = false
            dispatchClick(pauseMarker.children[2])
            step(a, b)
            assert(not overlay:IsInViewport() and catalogMarker.children[1].visibility == 1)
            IsInGameThread = function() return true end
            a.mod:disconnect()
            step(b)
            assert(root.children[2].children[1].visibility == 1)
            dispatchClick(catalog.children[2].children[2])
            step(b)
            assert(root.children[2].children[1].visibility == 4 and #launches == 0)
        """)
        self.assertFalse((directory / "CaretakerKit").exists())

    def test_compatibility_report_follows_saved_debug_visibility(self):
        engine = Engine()
        host = engine.host()
        engine.demo("Alpha")
        engine.ticks()
        host.execute('''
            local Settings = require("caretakerkit.mod_settings")
            local browser = {ExecuteJavascript=function(_, script) sent=script end}
            local view = setmetatable({browser=browser},Settings)
            local menu,screen = {service=service},{name="title"}
            service.clients["caretakerkit.demo.alpha"].clientVersion="0.9.0"
            service.config.recommendedClient="1.0.0"
            function refresh() view:update(menu,screen) end
        ''')

        def reports():
            host.globals().refresh()
            return json.loads(host.globals().sent.removeprefix("window.ckModsUpdate(")[:-1])["compatibility"]

        self.assertEqual(reports(), [])
        host.execute('service.config.visibility=nil; service.config.loadVisibility=function() return {debug="1"} end')
        self.assertTrue(reports()[0]["outdated"])
        self.assertIn("Client update available", " ".join(reports()[0]["reasons"]))
        host.execute('service.clients["caretakerkit.demo.alpha"].clientVersion="1.0.0"')
        self.assertFalse(reports()[0]["outdated"])
        self.assertNotIn("Client update available", " ".join(reports()[0]["reasons"]))
        host.execute('service.config.visibility={cheat="1"}')
        self.assertEqual(reports(), [])

    def test_late_title_entry_keeps_native_layout_and_focus_then_opens_and_returns(self):
        self.lua.execute("""
            local screen, canvas, nav = stockScreen('BP_VoyageMainMenu_C', 1)
            -- The native layout is already on screen when its owning player becomes available.
            screen.owner = nil
            local native = {}
            for i, child in ipairs(nav.children) do
                native[i] = {child=child, slot=child.Slot}
            end
            native[1].child.Button:SetUserFocus(pc)
            local function assertStockLayout()
                assert(nav:GetParent() == canvas and nav.Slot.Size.X == 400 and nav.Slot.Size.Y == 300)
                assert(#nav.children == #native, 'the framework changed the native navigation rows')
                for i, row in ipairs(native) do
                    assert(nav.children[i] == row.child and row.child.Slot == row.slot)
                    assert(row.slot.Size.SizeRule == 1 and row.slot.Size.Value == 1)
                    assert(row.slot.Padding.Top == 2 and row.slot.Padding.Bottom == 2)
                end
            end
            tick()
            assert(not menu.screens[screen:GetAddress()] and #canvas.children == 1)
            assertStockLayout()
            screen.owner = pc
            tick()
            local state = assert(menu.screens[screen:GetAddress()])
            local entry = state.entry
            assertStockLayout()
            assert(entry:GetParent() == canvas and entry.ButtonText.Text == 'Настройки модов')
            local slot = entry.Slot
            assert(slot.Anchors.Minimum.X == 1 and slot.Anchors.Maximum.X == 1)
            assert(slot.Anchors.Minimum.Y == 1 and slot.Anchors.Maximum.Y == 1)
            assert(slot.Alignment.X == 1 and slot.Alignment.Y == 1)
            assert(slot.Position.X == -32 and slot.Position.Y == -28 and slot.Size.X == 278 and slot.Size.Y == 60)
            for _, viewport in ipairs({{960,540}, {1280,720}, {1920,1080}, {3440,1440}}) do
                local w,h = table.unpack(viewport)
                local right,bottom = w+slot.Position.X,h+slot.Position.Y
                -- The title's cooked controller hints occupy 256 units, centered at the bottom.
                assert(right-slot.Size.X > w/2+128 and bottom-slot.Size.Y > h/2)
                assert(right < w and bottom < h)
            end
            assert(#canvas.children == 2 and focusChanges == 1 and focused == native[1].child.Button)
            for _ = 1, 3 do tick() end
            assert(menu.screens[screen:GetAddress()].entry == entry and #canvas.children == 2)
            assert(focusChanges == 1)
            click(entry)
            assert(state.panel and state.panel:GetParent() == canvas)
            browserReady(state)
            closeBrowser(state)
            assert(not state.panel and focused == entry.Button and #canvas.children == 2)
            assertStockLayout()
        """)

    def test_restart_notice_tracks_count_language_focus_and_one_shot_navigation(self):
        self.lua.execute("""
            local title, canvas = stockScreen('BP_VoyageMainMenu_C', 1)
            local pause = stockScreen('BP_VoyageInGameMenu_C', 1)
            local catalog = stockScreen('BP_VoyageModsMenu_C', 0)
            tick()
            local state = menu.screens[title:GetAddress()]
            assert(not state.restartEntry)
            menu.service.restartCount = 3
            tick()
            for _,screen in ipairs({title,pause,catalog}) do
                local s = assert(menu.screens[screen:GetAddress()])
                local notice = assert(s.restartEntry)
                assert(notice:GetParent() == s.entry:GetParent())
                assert(notice.Slot.Position.Y < s.entry.Slot.Position.Y - s.entry.Slot.Size.Y)
                assert(notice.ButtonText.Text == 'Требуется перезапуск игры' and s.restartNumber.Text == '3')
                assert(notice.ButtonText.Font.Size < 18 and notice.visibility == 0)
            end
            local notice = state.restartEntry
            assert(#canvas.children == 3)
            click(notice)
            local browser = browserReady(state)
            assert(browser.lastModel:find('"showRestarts":true',1,true))
            closeBrowser(state)
            click(state.entry)
            browser = browserReady(state)
            assert(browser.lastModel:find('"showRestarts":false',1,true))
            closeBrowser(state)
            language = 'en'
            menu.service.restartCount = 1
            tick()
            assert(state.restartEntry == notice and state.restartNumber.Text == '1')
            assert(notice.ButtonText.Text == 'Game restart required')
            notice.Button:SetUserFocus(pc)
            menu.service.restartCount = 0
            tick()
            assert(notice.visibility == 1 and focused == state.entry.Button)
            click(notice)
            assert(not state.panel)
            menu.service.restartCount = 2
            tick()
            assert(notice.visibility == 0 and #canvas.children == 3)
            menu:stop()
            assert(#canvas.children == 1 and not next(menu.callbacks))
        """)

    def test_title_content_and_interaction_states_follow_native_button(self):
        self.lua.execute("""
            local screen = stockScreen('BP_VoyageMainMenu_C', 2)
            tick()
            local entry = menu.screens[screen:GetAddress()].entry
            local button, label = entry.Button, entry.ButtonText
            local row = button.children[1]
            local icon, gear = row.children[1], row.children[1].children[1]
            assert(row.kind == 'HorizontalBox' and row.visibility == 3 and row.children[2] == label)
            assert(icon.WidthOverride == 32 and icon.HeightOverride == 32 and gear.visibility == 3)
            assert(row.Slot.Padding.Left >= 12 and label.Slot.Padding.Left >= 10)
            assert(label.Font.Size == 18 and not label.AutoWrapText)
            assert(#gear.children == 6)
            for i=1,4 do
                local tooth = gear.children[i]
                assert(tooth.Slot.Size.X == 30 and tooth.Slot.Size.Y == 6)
                assert(tooth.RenderTransformAngle == (i-1)*45)
            end
            local hub, hole = gear.children[5], gear.children[6]
            assert(hub.Slot.Size.X == hub.Slot.Size.Y and hole.Slot.Size.X < hub.Slot.Size.X)
            assert(hole.Background.TintColor.SpecifiedColor.R < hub.Background.TintColor.SpecifiedColor.R)
            local normal, hover, pressed = button.WidgetStyle.Normal, button.WidgetStyle.Hovered, button.WidgetStyle.Pressed
            assert(hover.TintColor.SpecifiedColor.G > normal.TintColor.SpecifiedColor.G)
            assert(hover.OutlineSettings.Width > normal.OutlineSettings.Width and pressed.DrawAs == 4)
            local plainText = label.ColorAndOpacity.SpecifiedColor
            local function luminance(c) return .2126*c.R+.7152*c.G+.0722*c.B end
            for _, brush in ipairs({normal,hover,pressed}) do
                assert((luminance(plainText)+.05)/(luminance(brush.TintColor.SpecifiedColor)+.05) >= 4.5)
            end
            button:SetUserFocus(pc)
            tick()
            assert(label.ColorAndOpacity.SpecifiedColor.B < plainText.B and focusChanges == 1)
            language = 'en-US'
            tick()
            assert(entry.ButtonText.Text == 'Mod Settings' and focused == button and focusChanges == 1)
            language = 'ru'
            tick()
            assert(entry.ButtonText.Text == 'Настройки модов')
        """)

    def test_title_notification_wakes_next_pump_in_same_second_using_title_world(self):
        self.lua.execute("""
            menu:pump()
            local screen, canvas = stockScreen('BP_VoyageMainMenu_C', 2)
            screen.owner = nil
            screen.world.firstPlayer = pc
            assert(FindAllOf('VoyagePlayerController')[1]:GetWorld() ~= screen:GetWorld())
            onNewTitle(screen)
            assert(not menu.screens[screen:GetAddress()] and #canvas.children == 1)
            -- The clock has not advanced since the previous scan.
            menu:pump()
            local state = assert(menu.screens[screen:GetAddress()])
            assert(state.pc == pc and state.entry:GetParent() == canvas)
            onNewTitle(screen)
            menu:pump()
            assert(menu.screens[screen:GetAddress()].entry == state.entry and #canvas.children == 2)
        """)

    def test_native_title_mods_button_takes_priority_including_after_attachment(self):
        self.lua.execute("""
            local screen, canvas, nav = stockScreen('BP_VoyageMainMenu_C', 0)
            tick()
            assert(not menu.screens[screen:GetAddress()] and #canvas.children == 1)
            screen.ModsBtn.visibility = 2
            tick()
            local state = assert(menu.screens[screen:GetAddress()])
            local oldEntry = state.entry
            click(oldEntry)
            assert(state.panel)
            -- A queued click from the framework button can arrive as the native button reappears.
            onClick({get=function() return oldEntry end})
            screen.ModsBtn.visibility = 0
            tick()
            assert(not menu.screens[screen:GetAddress()] and not oldEntry:GetParent() and not state.panel)
            assert(not menu.callbacks[oldEntry:GetAddress()] and #canvas.children == 1)
            assert(#nav.children == 4 and screen.ModsBtn:GetParent() == nav)
            tick()
            assert(not menu.screens[screen:GetAddress()])
        """)

    def test_slow_page_loads_once_and_replaces_cancel_with_the_editor(self):
        self.lua.execute("""
            local screen=stockScreen('BP_VoyageMainMenu_C',2)
            tick()
            local state=menu.screens[screen:GetAddress()]
            click(state.entry)
            local view=state.modsView
            local browser=view.browser
            assert(not view.overlay and not browser.requests)
            tick(); tick()
            assert(not view.overlay)
            tick()
            local overlay=assert(view.overlay)
            local stop=state.buttons[1].widget
            local body=stop:GetParent()
            assert(body.children[1].kind=='CircularThrobber')
            assert(body.children[2].Text=='Загрузка настроек модов…')
            assert(stop.ButtonText.Text=='Остановить' and focused==stop.Button)
            assert(overlay.Slot.ZOrder>browser.Slot.ZOrder)
            browser.title='CKM:browser'; tick()
            for _=1,18 do tick() end
            assert(browser.requests==1 and view.overlay==overlay and state.modsView==view)
            browser.title='CKM|ready'; tick()
            assert(view.ready and not view.overlay and not overlay:GetParent() and focused==browser)
            click(stop)
            assert(state.modsView==view and #state.buttons==0)
        """)

    def test_entry_shows_loading_and_ignores_repeated_clicks_until_ready(self):
        self.lua.execute("""
            local clock=10
            os.clock=function() return clock end
            local kinds={'BP_VoyageMainMenu_C','BP_VoyageInGameMenu_C','BP_VoyageModsMenu_C'}
            for index,kind in ipairs(kinds) do
                language='ru'
                local screen=stockScreen(kind,index==3 and 0 or 2)
                tick()
                local state=menu.screens[screen:GetAddress()]
                local entry,label,gear=state.entry,state.entry.ButtonText,state.gear
                assert((gear~=nil)==(index~=3))
                local function press() onClick({get=function() return entry end}) end
                -- Both clicks of a double click arrive in the same pass.
                press(); press(); menu:pump()
                local view=assert(state.modsView)
                assert(state.panel and not view.browser and label.Text=='Загрузка…')
                menu:pump()
                local browser=assert(view.browser)
                if gear then
                    clock=clock+.25; menu:animate()
                    assert(gear.RenderTransformAngle==45)
                    clock=clock+2; menu:animate()
                    assert(gear.RenderTransformAngle==45)
                end
                press(); tick()
                assert(state.modsView==view and view.browser==browser)
                language='en'; tick()
                assert(label.Text=='Loading…' and entry.Text=='Mod Settings')
                browser.title='CKM:browser'; tick()
                press(); browser.title='CKM|ready'; tick()
                assert(state.modsView==view and view.ready and label.Text=='Mod Settings')
                if gear then
                    clock=clock+.1; menu:animate()
                    assert(gear.RenderTransformAngle==0)
                end
                closeBrowser(state)
                assert(not state.panel and focused==entry.Button)
                -- Stopping or failing also restores the entry.
                click(entry); tick(); tick(); tick()
                assert(label.Text=='Loading…')
                click(state.buttons[1].widget)
                assert(not state.panel and label.Text=='Mod Settings')
                click(entry)
                state.modsView.browser.title='CKM:error'; tick()
                assert(state.modsView.failed and label.Text=='Mod Settings' and not state.loadingSince)
                click(entry)
                assert(not state.panel)
            end
        """)

    def test_stop_discards_an_inflight_browser_and_allows_a_clean_retry(self):
        self.lua.execute("""
            local screen=stockScreen('BP_VoyageInGameMenu_C',0)
            tick()
            local state=menu.screens[screen:GetAddress()]
            click(state.entry)
            local view=state.modsView
            local host,browser=state.host,view.browser
            browser.title='CKM:browser'; tick(); tick(); tick()
            local stop=state.buttons[1].widget
            browser.title='CKM|ready'
            click(stop)
            assert(not state.panel and not state.modsView and not host:IsInViewport())
            assert(browser.url=='about:blank' and not browser:GetParent() and focused==state.entry.Button)
            click(state.entry)
            local reopened=state.modsView
            assert(reopened and reopened~=view and not reopened.ready and reopened.browser~=browser)
            click(stop)
            assert(state.modsView==reopened)
            local fresh=browserReady(state)
            assert(fresh.requests==1 and browser.requests==1)
        """)

    def test_closed_pause_menu_cleans_up_loading_dialog_and_callback(self):
        self.lua.execute("""
            local screen=stockScreen('BP_VoyageInGameMenu_C',0)
            tick()
            local state=menu.screens[screen:GetAddress()]
            click(state.entry)
            tick(); tick(); tick()
            local stop,browser=state.buttons[1].widget,state.modsView.browser
            paused=false; tick()
            assert(not state.panel and not state.host and not state.modsView)
            assert(not menu.callbacks[stop:GetAddress()] and not browser:GetParent())
        """)

    def test_browser_creation_and_script_errors_offer_a_close_button(self):
        self.lua.execute("""
            language='en-US'
            local screen=stockScreen('BP_VoyageMainMenu_C',2)
            tick()
            local state=menu.screens[screen:GetAddress()]
            local find=StaticFindObject
            StaticFindObject=function(path)
                if path~='/Script/WebBrowserWidget.WebBrowser' then return find(path) end
            end
            click(state.entry)
            local function dismiss()
                local close=state.buttons[1].widget
                assert(state.modsView.failed and close.ButtonText.Text=='Close' and focused==close.Button)
                assert(close:GetParent().children[1].Text:find('try again',1,true))
                click(close)
                assert(not state.modsView and focused==state.entry.Button)
            end
            dismiss()
            StaticFindObject=find
            click(state.entry)
            local browser=state.modsView.browser
            browser.title='CKM:browser'; tick(); tick(); tick()
            local loadingButton=state.buttons[1].widget
            browser.title='CKM:error'; tick()
            assert(not menu.callbacks[loadingButton:GetAddress()] and #state.buttons==1)
            dismiss()
        """)

    def test_pause_action_clicks_continue_once_and_waits_for_gameplay(self):
        self.lua.execute("""
            local pause, _, nav = stockScreen('BP_VoyageInGameMenu_C', 0)
            onNewPause(pause); menu:pump()
            local state = assert(menu.screens[pause:GetAddress()])
            local action = {fullId='test/open',gen='1',client={owner='3'}}
            menu.service.actions = {['test/open']=action}
            local calls, clicks = 0, 0
            function menu.service:invoke(id) assert(id == 'test/open'); calls=calls+1 end
            local originalFind = FindFirstOf
            FindFirstOf = function(name)
                if name == 'VoyagePlayerController' then return pc end
                return originalFind(name)
            end
            pc.Pawn, pc.bShowMouseCursor = nav, true
            assert(not menu:openFromPause(state,action))
            local continue = nav.children[1]
            pause.ContinueBtn=continue
            continue.IsA=function(_,path) return path=='/Script/Voyage.VoyageFocusableButtonWidget' end
            continue.GetIsEnabled=function() return true end
            continue.Click=function() clicks=clicks+1; return true end
            assert(menu:openFromPause(state,action))
            assert(not menu:openFromPause(state,action))
            menu:resume(); assert(calls==0 and clicks==1)
            paused=false; menu:resume(); assert(calls==0)
            pc.bShowMouseCursor=false; menu:resume(); menu:resume()
            assert(calls==1 and not menu.onResume)
            paused=true; assert(menu:openFromPause(state,action))
            action.gen='2'; paused=false; menu:resume()
            assert(calls==1 and not menu.onResume)
            paused=true; action.confirm='3.2'
            assert(not menu:openFromPause(state,action))
            assert(not menu:openFromPause(state,action,'3.1'))
            assert(menu:openFromPause(state,action,'3.2'))
            function menu.service:invoke(id,done,source,token)
                assert(id=='test/open' and source=='menu' and token=='3.2')
                calls=calls+1
            end
            paused=false; menu:resume(); menu:resume()
            assert(calls==2 and not menu.onResume)
        """)

    def test_pause_uses_same_corner_button_without_changing_stock_navigation(self):
        self.lua.execute("""
            local title = stockScreen('BP_VoyageMainMenu_C', 2)
            tick()
            local pause, _, nav = stockScreen('BP_VoyageInGameMenu_C', 0)
            local stockRows = #nav.children
            onNewPause(pause)
            menu:pump()
            local state = assert(menu.screens[pause:GetAddress()])
            local titleEntry = assert(menu.screens[title:GetAddress()]).entry
            local host, entry = state.entryHost, state.entry
            assert(host:IsInViewport() and host.viewportZ == 9799 and host.visibility == 4)
            assert(entry:GetParent() == host.WidgetTree.RootWidget and entry:GetParent().visibility == 4)
            assert(#nav.children == stockRows and focusChanges == 0)
            local slot, titleSlot = entry.Slot, titleEntry.Slot
            for _, property in ipairs({'Alignment','Size','Position'}) do
                assert(slot[property].X == titleSlot[property].X and slot[property].Y == titleSlot[property].Y)
            end
            assert(slot.Anchors.Minimum.X == 1 and slot.Anchors.Minimum.Y == 1)
            assert(slot.Anchors.Maximum.X == 1 and slot.Anchors.Maximum.Y == 1)
            assert(entry.ButtonText.Text == titleEntry.ButtonText.Text)
            assert(entry.Button.children[1].children[1].WidthOverride == 32)
            language = 'en-US'; tick()
            assert(entry.ButtonText.Text == 'Mod Settings')
            click(entry)
            assert(state.panel and state.host ~= host and state.host.viewportZ > host.viewportZ)
            browserReady(state)
            closeBrowser(state)
            assert(not state.panel and focused == entry.Button and host:IsInViewport())

            click(entry)
            paused = false
            tick()
            assert(not host:IsInViewport() and not state.panel and not state.host)
            onClick({get=function() return entry end}); tick()
            assert(not state.panel)
            paused = true
            tick()
            assert(menu.screens[pause:GetAddress()].entry == entry and host:IsInViewport())
            pause.visibility = 2; tick()
            assert(not host:IsInViewport())
            pause.visibility = 0; tick()
            assert(host:IsInViewport())
            pause:RemoveFromParent(); tick()
            assert(not host:IsInViewport())
            pause.viewportZ = 0; tick()
            assert(host:IsInViewport())
            menu:clear()
            assert(not host:IsInViewport() and not entry:GetParent())
            assert(#nav.children == stockRows)
        """)

    def test_native_mod_catalog_entry_still_opens_and_closes(self):
        self.lua.execute("""
            local catalog, canvas = stockScreen('BP_VoyageModsMenu_C', 0)
            tick()
            local state = assert(menu.screens[catalog:GetAddress()])
            local entry = state.entry
            assert(entry:GetParent() == canvas and entry.ButtonText.Text == 'Настройки модов')
            click(entry)
            browserReady(state)
            closeBrowser(state)
            assert(not state.panel and focused == entry.Button)
        """)

    def open_game_keybindings(self):
        self.lua.execute("""
            language = 'en-US'
            function chord(key, ctrl, shift, alt)
                return {
                    Key = { KeyName = { ToString = function() return key end } },
                    bCtrl = ctrl == true, bShift = shift == true, bAlt = alt == true, bCmd = false,
                }
            end
            held = {}
            local input = {IsValid = function() return true end}
            function input:GetModifierKeysState() return held end
            for _, name in ipairs({'Control', 'Shift', 'Alt', 'Command'}) do
                input['ModifierKeysState_Is' .. name .. 'Down'] =
                    function(_, snapshot) return snapshot[name] == true end
            end
            local find = StaticFindObject
            function StaticFindObject(path)
                if path == '/Script/Engine.Default__KismetInputLibrary' then return input end
                return find(path)
            end
            local construct = StaticConstructObject
            function StaticConstructObject(class, ...)
                local object = construct(class, ...)
                if class.widgetKind == 'ScrollBox' then
                    function object:ScrollWidgetIntoView(target) self.lastScrollTarget = target end
                elseif class.widgetKind == 'InputKeySelector' then
                    object.SelectedKey = chord('None')
                    function object:GetIsSelectingKey() return self.selecting == true end
                    for _, name in ipairs({'AllowModifierKeys', 'AllowGamepadKeys', 'EscapeKeys',
                                            'KeySelectionText', 'NoKeySpecifiedText'}) do
                        object['Set' .. name] = function(self, value) self[name] = value end
                    end
                end
                return object
            end
            local id = 'test/scan'
            action = {
                fullId = id, label = 'Scan', default = 'F6', assigned = 'F7', show = '1',
                context = 'any', client = {id = 'test', clientVersion = '0.1.0'},
            }
            local service = menu.service
            service.actions, service.actionOrder = {[id] = action}, {id}
            writes = {}
            function service:assign(fullId, value)
                assert(fullId == id)
                if value == 'Ctrl+F8' then return nil, 'binding_conflict' end
                writes[#writes+1] = {value = value}
                action.assigned = value or action.default
                self.modelRevision = self.modelRevision + 1
                return true
            end
            screen = stockScreen('BP_VoyageMainMenu_C', 2)
            tick()
            kit = menu.screens[screen:GetAddress()]
            local dialog = stockScreen('BP_Options_Dialog_C', 2)
            scroll = StaticConstructObject(StaticFindObject('/Script/UMG.ScrollBox'), dialog.WidgetTree, 'InputKeyRoot')
            dialog.WidgetTree.RootWidget:AddChild(scroll)
            dialog.Character = dialog.NavigationContainerRootPanel
            scroll:AddChild(dialog.Character)
            stock = dialog.Character
            action.showGame = '1'
            tick()
            native = assert(menu.controls[dialog:GetAddress()])
            assert(#scroll.children == 2 and scroll.children[1] == stock and scroll.children[2] == native.panel)
            state = native
            function rowButton(prefix)
                for _, record in ipairs(state.buttons) do
                    local text = record.widget.ButtonText.Text
                    if text:sub(1, #prefix) == prefix then return record.widget end
                end
                error('Missing button: ' .. prefix)
            end
            function capture(selected)
                local selector = assert(state.keySelector)
                selector.selecting = true
                menu:sampleShortcut()
                selector.SelectedKey, selector.selecting = selected, false
                menu:sampleShortcut()
                -- Input is sampled per frame; the menu refresh may run after key release.
                held = {}
                tick()
            end
            menu.hasInputFrame = true
        """)

    def open_shortcut_editor(self):
        self.open_game_keybindings()
        self.lua.execute("""
            click(state.shortcutButtons[action.fullId])
            assert(state.editing == action.fullId and state.keySelector and focused == state.keySelector)
            assert(state.keySelector.AllowModifierKeys and not state.keySelector.AllowGamepadKeys)
            assert(state.keySelector.EscapeKeys[1].KeyName == 'Escape')
            assert(state.scroll.lastScrollTarget == state.keySelector)
            assert(#writes == 0 and action.assigned == 'F7')
        """)

    def test_native_shortcut_keeps_modifiers_and_returns_focus_to_updated_row(self):
        self.open_shortcut_editor()
        self.lua.execute("""
            -- The control reports only Ctrl, while Slate still sees all held modifiers.
            held = { Control = true, Shift = true, Alt = true }
            capture(chord('F10', true))
            assert(#writes == 1 and writes[1].value == 'Ctrl+Shift+Alt+F10')
            assert(not state.editing and focused == rowButton('Ctrl+Shift+Alt+F10').Button)
            assert(state.scroll.lastScrollTarget == rowButton('Ctrl+Shift+Alt+F10'))
            tick()
            assert(#writes == 1)
        """)

    def test_game_binding_groups_have_one_field_and_end_the_guide_at_the_last_visible_action(self):
        self.open_game_keybindings()
        self.lua.execute("""
            local service = menu.service
            local function add(id, client, title, key, visible)
                service.actions[id] = {fullId=id, client=client, label=title, default=key,
                    assigned=key, showGame=visible and '1' or '0'}
                table.insert(service.actionOrder, id)
            end
            action.client.name = 'Scanner'
            add('test/zoom', action.client, 'Zoom', 'F10', true)
            add('test/hidden', action.client, 'Hidden', 'F11', false)
            add('tool/open', {id='tool', name='Tools', clientVersion='0.1.0'}, 'Open', 'F12', true)
            service.modelRevision = service.modelRevision + 1
            tick()
            local rows = native.rows.children
            assert(#rows == 5 and #native.buttons == 3)
            local function title(i) return rows[i].children[1].children[2] end
            assert(title(1).Text == 'Scanner' and title(4).Text == 'Tools')
            assert(title(1).Font.TypefaceFontName == 'Bold')
            local function checkRow(i, name, key, last)
                local line = rows[i].children[1].children[1]
                local label, keyArea = line.children[1], line.children[2]
                local field = keyArea.children[1]
                local guide = label.children[1].children[1].children
                assert(label.children[2].Text == name and label.children[2].Font.TypefaceFontName == 'Regular')
                assert(#guide == (last and 2 or 1) and guide[1].Slot.Anchors.Maximum.Y == (last and .5 or 1))
                assert(#field.children == 1 and field.children[1].children[1].ButtonText.Text == key)
                assert(#line.children == 2 and keyArea.WidthOverride == 392)
                assert(rows[i].MinDesiredHeight == 48)
            end
            checkRow(2, 'Scan', 'F7', false)
            checkRow(3, 'Zoom', 'F10', true)
            checkRow(5, 'Open', 'F12', true)
        """)

    def test_game_and_kit_editors_refresh_each_other_once_and_keep_stock_controls(self):
        self.open_game_keybindings()
        self.lua.execute("""
            state = native
            click(rowButton('F7'))
            held = {Control=true, Shift=true}
            capture(chord('F10', true))
            assert(#writes == 1 and writes[1].value == 'Ctrl+Shift+F10')
            click(kit.entry)
            local browser=browserReady(kit)
            assert(browser.lastModel:find('Ctrl+Shift+F10',1,true))
            browser.title='CKM|1|shortcut|test%2Fscan|F9'
            tick(); tick()
            assert(browser.lastModel:find('F9',1,true))
            assert(#writes == 2 and rowButton('F9') == native.shortcutButtons[action.fullId])
            assert(#scroll.children == 2 and scroll.children[1] == stock)
            menu:clear()
            assert(#scroll.children == 1 and scroll.children[1] == stock and not next(menu.controls))
        """)

    def test_game_rows_follow_visibility_and_drop_stale_clicks(self):
        self.open_game_keybindings()
        self.lua.execute("""
            state = native
            click(rowButton('F7'))
            local stale = rowButton('Clear')
            action.showGame = '0'
            menu.service.modelRevision = menu.service.modelRevision + 1
            tick()
            click(stale)
            assert(#writes == 0 and not menu.captureState and not state.editing)
            assert(state.panel:GetVisibility() == 1 and #state.rows.children == 0)
            action.showGame = '1'
            menu.service.modelRevision = menu.service.modelRevision + 1
            tick()
            assert(state.panel:GetVisibility() == 0 and rowButton('F7'))
            assert(#scroll.children == 2 and scroll.children[1] == stock)
        """)

    def test_closing_native_dialog_during_capture_discards_pending_input(self):
        self.open_game_keybindings()
        self.lua.execute("""
            state = native
            click(rowButton('F7'))
            state.keyResult = {chord = 'F9'}
            state.screen:RemoveFromParent()
            tick()
            assert(#writes == 0 and not menu.captureState and not next(menu.controls))
            assert(#scroll.children == 1 and scroll.children[1] == stock)
        """)

    def test_external_rebind_supersedes_open_capture_and_queued_click(self):
        self.open_game_keybindings()
        self.lua.execute("""
            state = native
            click(rowButton('F7'))
            local selector = assert(state.keySelector)
            menu.service.modelRevision = menu.service.modelRevision + 1
            tick()
            assert(state.keySelector == selector)
            local staleClear = rowButton('Clear')
            onClick({get = function() return staleClear end})
            state.keyResult = {chord = 'F10'}
            assert(menu.service:assign(action.fullId, 'F9'))
            tick()
            assert(#writes == 1 and not state.editing and not menu.captureState)
            assert(rowButton('F9') == native.shortcutButtons[action.fullId])
            assert(state.status.Text == 'Mod shortcuts updated.')
        """)

    def test_native_shortcut_cancel_clear_and_reset_reach_distinct_service_operations(self):
        self.open_shortcut_editor()
        self.lua.execute("""
            -- Esc exits selection without emitting a chord.
            capture(chord('None'))
            assert(#writes == 0 and action.assigned == 'F7')
            assert(not state.editing and focused == rowButton('F7').Button)

            click(state.shortcutButtons[action.fullId])
            click(rowButton('Clear'))
            assert(#writes == 1 and writes[1].value == '')
            assert(focused == rowButton('Unassigned').Button)

            click(state.shortcutButtons[action.fullId])
            click(rowButton('Reset'))
            assert(#writes == 2 and writes[2].value == nil)
            assert(focused == rowButton('F6').Button)
        """)

    def test_conflicting_shortcut_keeps_original_and_allows_a_new_capture(self):
        self.open_shortcut_editor()
        self.lua.execute("""
            capture(chord('F8', true))
            assert(#writes == 0 and action.assigned == 'F7' and state.editing == action.fullId)
            -- The next selection must not inherit Ctrl from the rejected one.
            capture(chord('G'))
            assert(#writes == 1 and writes[1].value == 'G')
            assert(focused == rowButton('G').Button)
        """)

    def test_native_selection_event_samples_held_modifiers_and_removes_its_observer(self):
        self.lua.execute("""
            local setter = '/Script/UMG.InputKeySelector:SetSelectedKey'
            local register = RegisterHook
            function RegisterHook(path, pre, post)
                if path ~= setter then return register(path, pre, post) end
                assert(not setterPost)
                setterPost = post
                return 81, 82
            end
            function UnregisterHook(path, preId, postId)
                assert(path == setter and preId == 81 and postId == 82)
                setterPost = nil
            end
            local construct = StaticConstructObject
            function StaticConstructObject(class, ...)
                local object = construct(class, ...)
                if class.widgetKind == 'InputKeySelector' then
                    object.OnKeySelected = {}
                    function object.OnKeySelected:Add(target, method)
                        assert(not self.target and method == 'SetSelectedKey')
                        self.target = target
                    end
                    function object.OnKeySelected:Remove(target, method)
                        assert(target == self.target and method == 'SetSelectedKey')
                        self.target = nil
                    end
                    function object:SetSelectedKey(value)
                        self.SelectedKey = value
                        if setterPost then setterPost({get = function() return self end}) end
                    end
                end
                return object
            end
        """)
        self.open_shortcut_editor()
        self.lua.execute("""
            local selector = state.keySelector
            local binding = selector.OnKeySelected
            local relay = assert(binding.target)
            assert(relay ~= selector and relay:GetParent() == selector:GetParent() and relay:GetVisibility() == 1)
            -- A setter on another selector also goes through the global hook.
            selector:SetSelectedKey(chord('H'))
            assert(not state.keyResult)

            held = {Control = true, Shift = true}
            local raw = chord('F10', true)
            selector.SelectedKey = raw
            local oldCallback = setterPost
            relay:SetSelectedKey(raw)
            held = {}
            menu:sampleShortcut()
            tick()
            assert(#writes == 1 and writes[1].value == 'Ctrl+Shift+F10')
            assert(not binding.target and not setterPost)

            click(state.shortcutButtons[action.fullId])
            local newBinding = state.keySelector.OnKeySelected
            assert(newBinding.target and setterPost)
            oldCallback({get = function() return relay end})
            assert(not state.keyResult)
            state.screen:RemoveFromParent(); tick()
            assert(not newBinding.target and not setterPost and #writes == 1)
        """)
