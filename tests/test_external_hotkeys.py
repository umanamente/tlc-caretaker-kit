from pathlib import Path
import json
import tempfile
import unittest

from test_prototype import Engine


class ExternalHotkeysTest(unittest.TestCase):
    def setUp(self):
        self.lua = Engine().sandbox()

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
            self.lua.execute("function LoopAsync(delay,fn) while not fn() do end end")
            scan = self.lua.eval('require("caretakerkit.external_hotkeys")')[0]
            ini.write_text("[Hotkeys]\nNetwork=Ctrl+F6\n[Controls]\nNetwork=F2\nChestCopy=None\n")
            scan.request(mods.as_posix(), False)
            def read():
                return {g.name: [r.key for _, r in g.rows.items()] for _, g in scan.snapshot.mods.items()}
            self.assertEqual(read(), {"Marker":["F7"], "OrganizedCaretaker":["Ctrl+F6","F7"]})
            ini.write_text("[Hotkeys]\nNetwork=None\n")
            scan.request(mods.as_posix(), False)
            self.assertIn("Ctrl+F6", read()["OrganizedCaretaker"])
            scan.request(mods.as_posix(), True)
            self.assertEqual(read()["OrganizedCaretaker"], ["F7"])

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
