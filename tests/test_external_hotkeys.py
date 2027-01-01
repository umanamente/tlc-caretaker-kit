from pathlib import Path
import json
import tempfile
import unittest

from test_prototype import Engine


class ExternalHotkeysTest(unittest.TestCase):
    def setUp(self):
        self.lua = Engine().sandbox()
        self.lua.execute("""
            scan = require("caretakerkit.external_hotkeys")
            function CancelDelayedAction(handle)
                assert(loops[handle])
                loops[handle] = false
                return true
            end
            function runScan()
                for i = 1, 2000 do
                    if not scan.active then return end
                    loops[scan.active.handle]()
                end
                error("scan failed to finish")
            end
        """)

    def test_multiline_constants_dynamic_calls_and_non_code(self):
        inspect = self.lua.eval('require("caretakerkit.hotkey_source").inspect')
        rows = self.lua.table()
        inspect("""
-- RegisterKeyBind(Key.A, cb)
local sample = [==[ RegisterKeyBind(Key.B, cb) ]==]
local key = Key.F9
RegisterKeyBindAsync(
    key, {ModifierKey.SHIFT,ModifierKey.CONTROL}, cb)
pcall(RegisterKeyBind, 0x70, cb)
RegisterKeyBind(Key.X, mods, callback)
local sdk = require("vendor.CaretakerKitClient")
local client, reason = sdk.connect({modId = "different.id"})
if not client then RegisterKeyBind(Key.Y, callback) end
if not unrelated_toolkit then RegisterKeyBind(Key.Z, callback) end
""", "Scripts/main.lua", "Example", rows)
        self.assertEqual([(r.key, r.line) for _, r in rows.items()],
                         [("Ctrl+Shift+F9", 5), ("F1", 7), (None, 8), ("Y", 11), ("Z", 12)])
        self.assertEqual(rows[4].fallbackId, "different.id")
        self.assertIsNone(rows[5].fallbackId)

    def test_long_tokens_comments_and_escapes_survive_checkpoints(self):
        self.lua.execute(r'''
            local inspect = require("caretakerkit.hotkey_source").inspect
            local long = string.rep("x", 20000)
            local data = table.concat({
                "-- " .. long .. " RegisterKeyBind(Key.X,cb)",
                "local " .. long .. " = Key.F7",
                'local s = "' .. long .. '\\"RegisterKeyBind(Key.Z,cb)"',
                "--[=[" .. long .. "\nRegisterKeyBind(Key.Y,cb)]=]",
                string.rep(" ", 20000) .. "RegisterKeyBind(" .. long .. ",cb)"
            }, "\r\n")
            local rows = {}
            local worker = coroutine.create(function()
                inspect(data, "Scripts/test.lua", "Test", rows, {}, coroutine.yield)
            end)
            local steps = 0
            while coroutine.status(worker) ~= "dead" do
                assert(coroutine.resume(worker))
                steps = steps + 1
                assert(steps < 1000)
            end
            assert(steps > 10 and #rows == 1 and rows[1].line == 6 and rows[1].key == "F7")
        ''')

    def test_enabled_nested_and_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mods = root / "Mods"
            names = ["OrganizedCaretaker", "Disabled", "Marker", "CaretakerKit"]
            for name in names:
                scripts = mods / name / "Scripts" / "sub"
                scripts.mkdir(parents=True)
                (scripts / "nested.lua").write_text("RegisterKeyBind(Key.F7,cb)")
                (scripts / "CaretakerKitClient.lua").write_text("RegisterKeyBind(Key.F8,cb)")
            (mods / "Marker" / "enabled.txt").touch()
            (mods / "mods.txt").write_text("OrganizedCaretaker : 1\nDisabled : 0\nCaretakerKit : 1\n")
            ini = mods / "OrganizedCaretaker" / "Config.ini"
            def directory(path):
                items = {p.name: directory(p) for p in path.iterdir() if p.is_dir()}
                items["__absolute_path"] = path.as_posix()
                items["__files"] = self.lua.table_from([
                    self.lua.table_from({"__name": p.name, "__absolute_path": p.as_posix()})
                    for p in path.iterdir() if p.is_file()])
                return self.lua.table_from(items)
            self.lua.globals().tree = self.lua.table_from({
                "Game": {"Binaries": {"Win64": {"ue4ss": directory(root)}}}}, recursive=True)
            self.lua.execute("function IterateGameDirectories() local _,main=coroutine.running(); assert(main); return tree end")
            scan = self.lua.globals().scan
            ini.write_text("[Hotkeys]\nNetwork=Ctrl+F6\n[Controls]\nNetwork=F2\nChestCopy=None\n")
            scan.request(mods.as_posix(), False)
            self.assertIsNone(scan.snapshot)
            self.lua.globals().runScan()
            def read():
                return {g.name: [r.key for _, r in g.rows.items()] for _, g in scan.snapshot.mods.items()}
            self.assertEqual(read(), {"Marker":["F7"], "OrganizedCaretaker":["Ctrl+F6","F7"]})
            ini.write_text("[Hotkeys]\nNetwork=None\n")
            scan.request(mods.as_posix(), False)
            self.assertIsNone(scan.active)
            self.assertIn("Ctrl+F6", read()["OrganizedCaretaker"])
            scan.request(mods.as_posix(), True)
            self.lua.globals().runScan()
            self.assertEqual(read()["OrganizedCaretaker"], ["F7"])
            self.lua.execute("assert(not loops[1] and not loops[2])")

    def test_scan_yields_on_time_or_operation_limit(self):
        self.lua.execute("""
            local function checkTick(clock, expected)
                os.clock = clock
                scan.request("Mods", true)
                local handle = scan.active.handle
                local steps = 0
                scan.active.worker = coroutine.create(function()
                    for i = 1, 481 do
                        steps = i
                        coroutine.yield()
                    end
                end)
                loops[handle]()
                assert(scan.active and steps == expected)
                scan.cancel()
                assert(not loops[handle] and scan.status == "cancelled")
            end
            local times = {0, 0.029, 0.030}
            checkTick(function() return table.remove(times, 1) end, 2)
            checkTick(function() return 0 end, 480)
        """)

    def test_file_slicing_cancellation_and_stale_callback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mods.txt").write_text("Example : 1\n")
            source = root / "test.lua"
            source.write_text("local value = 1\n" * 12000 + "RegisterKeyBind(Key.F5, cb)\n")
            self.lua.globals().root = root.as_posix()
            self.lua.execute("""
                local file = {__name="test.lua", __absolute_path=root.."/test.lua"}
                local scripts = setmetatable({}, {__index=function(_, k)
                    assert(select(2, coroutine.running()) and k=="__files")
                    return {file}
                end})
                local mods = {__absolute_path=root, Example={__absolute_path=root, Scripts=scripts}}
                function IterateGameDirectories()
                    return {Game={Binaries={Win64={ue4ss={__absolute_path=root, Mods=mods}}}}}
                end
                local clock = 0
                -- Simulate two expensive operations per tick to cancel mid-file.
                os.clock = function() clock=clock+.018; return clock end
                local owner = {}
                local previous = {mods={}, warnings={}}
                scan.snapshot = previous
                scan.request(root, true, owner)
                scan.request(root, true, owner)
                assert(#loops==1 and scan.active.total==nil)
                local stale = loops[1]
                for i=1,20 do
                    stale()
                    if scan.active.total then break end
                end
                assert(scan.active.total==1 and scan.active.done==0)
                stale()
                assert(scan.active and scan.snapshot==previous)
                scan.cancel({})
                assert(scan.active)
                scan.cancel(owner)
                assert(not scan.active and not loops[1] and scan.status=="cancelled")
                scan.request(root, true, owner)
                stale()
                assert(scan.active.handle==2 and scan.snapshot==previous)
                for i=1,40 do loops[2]() end
                assert(scan.active.done==0 and scan.snapshot==previous)
                runScan()
                assert(not scan.status and not loops[2])
                local row = scan.snapshot.mods[1].rows[1]
                assert(row.key=="F5" and row.line==12001)
            """)

    def test_game_thread_errors_stop_and_preserve_previous_scan(self):
        self.lua.execute("""
            local previous = {mods={}, warnings={}}
            scan.snapshot = previous
            function IterateGameDirectories() error("unavailable") end
            scan.request("Mods",true)
            runScan()
            assert(not loops[1] and scan.snapshot==previous and scan.status=="failed")
            LoopInGameThreadWithDelay = function() return nil end
            scan.request("Mods",true)
            assert(not scan.active and scan.snapshot==previous and scan.status=="failed")
            CancelDelayedAction = nil
            scan.request("Mods",true)
            assert(not scan.active and scan.status=="failed")
        """)

    def test_view_progress_and_cancellation(self):
        self.lua.execute("""
            local signals = {}
            local view = setmetatable({browser={
                ExecuteJavascript=function(_,js) signals[#signals+1]=js end,
                IsValid=function() return false end
            }},require("caretakerkit.mod_settings"))
            local menu = {service={clients={}, modelRevision=1}}
            local function command(id)
                view:command(menu, {}, 1, "hotkeys", id, "")
            end
            assert(not scan.active)
            command("")
            assert(signals[1]=="window.ckHotkeyProgress(0,null)")
            scan.active.total,scan.active.done = 12,5
            view:sendHotkeys(menu.service)
            view:sendHotkeys(menu.service)
            assert(#signals==3 and signals[3]=="window.ckHotkeyProgress(5,12)")
            command("cancel")
            assert(not scan.active and not loops[1] and signals[4]:find("cancelled"))
            command("refresh")
            command("leave")
            assert(not scan.active and not loops[2] and not view.wantsHotkeys)
            command("")
            view:destroy()
            assert(not scan.active and not loops[3])
        """)

    def test_only_active_client_fallback_is_hidden_and_reappears_after_disconnect(self):
        self.lua.execute('''
            local scan = require("caretakerkit.external_hotkeys")
            scan.snapshot = {mods={{name="DifferentFolder", rows={
                {key="F9", file="Scripts/main.lua", line=4, fallbackId="example.integration"},
                {key="F7", file="Scripts/main.lua", line=5}}}}, warnings={}}
            view = setmetatable({browser={ExecuteJavascript=function(_, js) message=js end}},
                require("caretakerkit.mod_settings"))
            service = {clients={["example.integration"]={}}, modelRevision=1}
            view:sendHotkeys(service)
        ''')
        def keys():
            arguments = self.lua.globals().message.removeprefix("window.ckExternalHotkeys(")[:-1]
            groups, warnings, scanning, count, available = json.loads("[" + arguments + "]")
            self.assertFalse(warnings or scanning)
            self.assertEqual(count, 0)
            self.assertFalse(available)
            return [row[0] for row in groups[0][1]]
        self.assertEqual(keys(), ["F7"])
        self.lua.execute("service.clients={}; service.modelRevision=2; view:sendHotkeys(service)")
        self.assertEqual(keys(), ["F9", "F7"])

    def test_only_exact_chords_with_different_owners_are_reported(self):
        self.lua.execute('''
            local sdk = {id="registered.id", name="Integrated mod"}
            local external = {name="DifferentFolder", clientIds={["registered.id"]=true}, rows={
                {key="F9",scope="global"}, {key="F9",scope="global"}, {key="Shift+E"}, {key="VK 0x04",scope="global"}}}
            local groups = {external, {name="Other", rows={{key="F9", label="Open window",scope="global"}}}}
            local service = {actions={a={client=sdk, assigned="F9", label="Hosted"},
                b={client=sdk, assigned="", label="Disabled"}},
                openingChord=function() return "F1" end}
            Key.MIDDLE_MOUSE_BUTTON = 4
            local find = require("caretakerkit.hotkey_conflicts").index(groups, service, {
                {key="E",mapping="Interact",label="Interact"}, {key="E",mapping="Interact",label="Interact"},
                {key="MiddleMouseButton",mapping="PrimaryAction",label="Pan"}, {key="LeftShift",mapping="Sprint",label="Sprint"}})
            local function matches(owner,chord) return find(owner,{key=chord,scope="global"}) end
            assert(matches("Other","VK 0xA0")[1].labels.Sprint and #matches("Other","VK 0xA1")==0)
            assert(#matches("DifferentFolder", "F9")==1 and matches("DifferentFolder","F9")[1].name=="Other")
            assert(#matches("Other","F9")==1 and matches("Other","F9")[1].labels.Hosted)
            assert(#matches("Other","Ctrl+F9")==0 and #matches("DifferentFolder","Shift+E")==0)
            assert(#matches("Other",nil)==0 and #matches("Other","")==0)
            assert(matches("Other","MMB")[1].name=="DifferentFolder" and matches("Other","MMB")[2].labels.Pan)
            assert(matches("DifferentFolder","E")[1].labels.Interact and matches("Other","F1")[1].name=="Caretaker Kit")
        ''')

    def test_guarded_callbacks_and_uncertain_code(self):
        inspect = self.lua.eval('require("caretakerkit.hotkey_source").inspect')
        rows = self.lua.table()
        inspect("""
local function navigate() if not pane:HasKeyboardFocus() then return end pane:focusNext() end
RegisterKeyBind(Key.TAB, navigate)
RegisterKeyBind(Key.ESCAPE, function() if not w then return end w:RemoveFromParent() end)
RegisterKeyBind(Key.RETURN, function() if not w then return end other:submit() end)
RegisterKeyBind(Key.RETURN, function() if not w then return end w:submit() gameplay() end)
RegisterKeyBind(Key.LEFT_MOUSE_BUTTON, function() pc:ExecuteConsoleCommand("stat fps") end)
RegisterKeyBind(Key.F9, function() if not tool:IsEquipped() then return end pc:ExecuteConsoleCommand("stat fps") end)
RegisterKeyBind(Key.ESCAPE, function() if debug then close() end end)
RegisterKeyBind(Key.LEFT_MOUSE_BUTTON, function() enabled = not enabled end)
RegisterKeyBind(Key.F11, function() ExecuteInGameThread(function() lib:ExecuteConsoleCommand(pc,"t.MaxFPS",pc) end) end)
""", "Scripts/ui.lua", "Example", rows)
        self.assertEqual([(r.scope, r.role) for _,r in rows.items()], [
            ("focused", "navigate"), ("window", "back"), (None, None), (None, None),
            ("global", None), ("tool", None), (None, None), ("global", None), ("global", None)])

    def test_assess_each_action_and_open_windows_separately(self):
        self.lua.execute('''
            local classify = require("caretakerkit.hotkey_conflicts").index
            local a = {key="Escape",scope="modal",role="back"}
            local groups = {{name="A",rows={a}}, {name="B",rows={{key="Escape",scope="modal",role="back"},
                {key="Escape",scope="global",label="Open menu"}, {key="Escape",label="Opaque"}}}}
            local native={{key="Escape", mapping="MenuBack", label="Localized back"},
                {key="Escape",mapping="NewUnknownAction",label="Pause"}}
            local function result(open)
                local peers,key,warn=classify(groups, {}, native, open)("A", a)
                local statuses={}
                for _,p in ipairs(peers) do statuses[(p.name or "game")..":"..p.status]=p.labels end
                assert(warn and statuses["B:warn"]["Open menu"] and statuses["B:unknown"].Opaque)
                assert(statuses["game:window"]["Localized back"] and statuses["game:unknown"].Pause)
                return statuses
            end
            assert(result({a=true})["B:both"])
            assert(not result({a=true,b=true})["B:both"])
            local modified = {key="Ctrl+Enter",scope="modal",role="select"}
            local peers,_,warn = classify({}, {}, {{key="Ctrl+Enter",mapping="MenuSelect",label="Select"}})("A",modified)
            assert(not warn and peers[1].status=="unknown")
        ''')
