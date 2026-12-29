from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from lupa.lua54 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build import build_player, compatibility_manifest, payload

CLIENT = (ROOT / "sdk/CaretakerKitClient.lua").read_text(encoding="utf-8")
HOST = (ROOT / "src/CaretakerKit/Scripts/caretakerkit/service.lua").read_text(encoding="utf-8")
ALPHA = "caretakerkit.demo.alpha"
BETA = "caretakerkit.demo.beta"
# Frozen host 0.7.6 and SDK 0.5.1 from development revision bd5b46d.
ARCHIVED_HOST = ROOT / "tests/fixtures/host-0.7.6"


class Engine:
    def __init__(self):
        self.shared = {}
        self.states = []
        self.now = 100
        self.messages = []

    def sandbox(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().scripts_path = (ROOT / "src/CaretakerKit/Scripts").as_posix()
        lua.globals().read_shared = self.shared.get
        lua.globals().write_shared = self.shared.__setitem__
        lua.globals().clock = lambda: self.now
        lua.globals().print = self.messages.append
        lua.execute('''
            package.path = scripts_path .. '/?.lua;' .. package.path
            os.time = function() return clock() end
            ModRef = {
                GetSharedVariable = function(_, key) return read_shared(key) end,
                SetSharedVariable = function(_, key, value) write_shared(key, value) end,
            }
            Key = { F9 = 120, F6 = 117, F7 = 118, F10 = 121 }
            ModifierKey = { CONTROL = 1, SHIFT = 2, ALT = 3 }
            EFindName = { FNAME_Find = 0 }
            FName = function(name) return name end
            keys, loops, world = {}, {}, {}
            held, pulses = {}, {}
            function RegisterKeyBind(key, modifiers, fn)
                keys[key] = keys[key] or {}
                keys[key][#keys[key]+1] = { modifiers = modifiers, fn = fn }
            end
            function LoopInGameThreadWithDelay(_, fn) table.insert(loops, fn); return #loops end
            LoopInGameThreadAfterFrames = LoopInGameThreadWithDelay
            function RegisterLoadMapPreHook(fn) world.pre = fn end
            function RegisterLoadMapPostHook(fn) world.post = fn end
            paused = false
            local pc = { IsValid = function() return true end, IsLocalController = function() return true end,
                Pawn = { IsValid = function() return true end }, PlayerInput = { IsValid = function() return true end },
                IsInputKeyDown = function(_, key) return held[key.KeyName] == true end,
                WasInputKeyJustPressed = function(_, key) return pulses[key.KeyName] == true end,
                bShowMouseCursor = false }
            FindFirstOf = function() return pc end
            StaticFindObject = function() return { IsValid = function() return true end,
                IsGamePaused = function() return paused end } end
            function tick() for _, fn in ipairs(loops) do fn() end end
            function press(key) for _, bind in ipairs(keys[key] or {}) do bind.fn() end end
        ''')
        self.states.append(lua)
        return lua

    def host(self, protocols="1", features="actions.1.register,bindings.1.route,bindings.1.controllerKeys,ui.1.registerPage",
             version="0.1.0", source=HOST, sdk=CLIENT):
        lua = self.sandbox()
        wire = lua.execute(sdk)["_wire"]
        service = lua.execute(source)["new"](wire, lua.table_from({
            "protocols": protocols, "features": features, "version": version,
            "recommendedClient": "0.1.0", "log": lua.eval("function(s) print(s) end"),
        }))
        lua.globals().service = service
        lua.execute("LoopInGameThreadWithDelay(50, function() service:pump() end)")
        return lua

    def demo(self, name, client=CLIENT):
        lua = self.sandbox()
        sdk = lua.execute(client)
        lua.globals().sdk = sdk
        module = "ck_demo_" + name.lower()
        lua.execute(f'''package.preload["{module}.vendor.CaretakerKitClient"] = function() return sdk end''')
        lua.execute((ROOT / f"demos/CaretakerKitDemo{name}/Scripts/main.lua").read_text(encoding="utf-8"))
        lua.execute(f'''demo = assert(sdk.connect({{modId="caretakerkit.demo.{name.lower()}", modVersion="0.1.0"}}))''')
        return lua

    def ticks(self, count=12):
        for _ in range(count):
            for lua in self.states.copy():
                lua.globals().tick()

    def stop_host(self, lua):
        lua.execute("service:stop()")
        self.states.remove(lua)

    def events(self, name):
        return [line.strip().split("invocation=")[1] for line in self.messages
                if line.startswith(f"[CaretakerKit Demo {name}] invocation=")]


class PrototypeTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()

    def test_sdk_uses_game_language_with_english_fallback(self):
        lua = LuaRuntime()
        russian = lua.execute(CLIENT)["_menuEntry"]["russian"]
        self.assertFalse(russian())  # No Unreal API during early startup.
        lua.execute("StaticFindObject = function() return {GetCurrentLanguage=function() return tag end} end")
        for tag, expected in [("ru", True), ("RU-ru", True), ("ru_RU", True), ("en-US", False),
                              ("fr", False), ("russian", False), ("", False), (None, False)]:
            with self.subTest(tag=tag):
                lua.globals().tag = tag
                self.assertEqual(expected, russian())

    def test_package_and_one_file(self):
        manifest, files = payload()
        sdk = LuaRuntime().execute(CLIENT)
        self.assertEqual(manifest["clientVersion"], sdk["CLIENT_VERSION"])
        for name, content in files.items():
            if name.endswith(".lua"):
                LuaRuntime().compile(content.decode("utf-8"), name=name)
        for path, content in files.items():
            if path.endswith("/CaretakerKitClient.lua"):
                self.assertEqual(CLIENT, content.decode("utf-8"))

    def test_player_zip_installs_only_the_complete_host_at_the_game_root(self):
        manifest, prototype = payload()
        mod = "Voyage/Binaries/Win64/ue4ss/Mods/CaretakerKit/"
        expected = {key.removeprefix("Mods/CaretakerKit/"): value for key, value in prototype.items()
                    if key.startswith("Mods/CaretakerKit/")}
        expected.update({"BUILDINFO.json": prototype["BUILDINFO.json"], "LICENSE": prototype["LICENSE"],
                         "installation.md": (ROOT / "docs/players/installation.md").read_bytes()})
        with TemporaryDirectory() as folder:
            archive = build_player(Path(folder))
            with ZipFile(archive) as package:
                self.assertEqual(sorted(mod + name for name in expected), package.namelist())
                for name, content in expected.items():
                    self.assertEqual(content, package.read(mod + name), name)
                for name in ("enabled.txt", "Scripts/main.lua", "UI/mods.html", "UI/wheel.html"):
                    self.assertIn(mod + name, package.namelist())
                self.assertFalse(any(name.lower().endswith(".dll") for name in package.namelist()))
                info = json.loads(package.read(mod + "BUILDINFO.json"))
                self.assertEqual(manifest["hostVersion"], info["hostVersion"])
                sdk = package.read(mod + "Scripts/caretakerkit/CaretakerKitClient.lua")
                self.assertEqual(info["clientSha256"], sha256(sdk).hexdigest())
            first_build = archive.read_bytes()
            self.assertEqual(first_build, build_player(Path(folder)).read_bytes())

    def test_sdk_url_and_recommendation_are_bundled_from_the_manifest(self):
        fixture = "https://sdk.example.invalid/releases/client.lua"
        manifest = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
        self.assertIsNone(LuaRuntime().execute(compatibility_manifest(dict(manifest, sdkUrl=None)))["sdkUrl"])
        manifest.update(sdkUrl=fixture, recommendedClient="0.10.2")
        with TemporaryDirectory() as folder, ZipFile(build_player(Path(folder), manifest)) as package:
            packaged = next(name for name in package.namelist() if name.endswith("/manifest.lua"))
            lua_manifest = LuaRuntime().execute(package.read(packaged))
            self.assertEqual(fixture, lua_manifest["sdkUrl"])
            self.assertEqual("0.10.2", lua_manifest["recommendedClient"])
        for url in ("http://example.invalid/sdk", "https://user@example.invalid/sdk", "https:///sdk", "https://a..invalid/sdk",
                    "https://example.invalid/\\sdk", "https://example.invalid/a\nb", "https://example.invalid:bad/",
                    "https://example.invalid:/sdk", "https://example.invalid/sdk%20v%"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                compatibility_manifest(dict(manifest, sdkUrl=url))
        with self.assertRaises(ValueError):
            compatibility_manifest(dict(manifest, recommendedClient="0.11.0-rc.1"))

    def test_optional_page_image_is_loaded_and_published_with_its_row(self):
        for supports_images in (True, False):
            with self.subTest(supports_images=supports_images), TemporaryDirectory() as folder:
                engine = Engine()
                features = "actions.1.register,ui.1.registerPage"
                if supports_images:
                    features += ",ui.1.rowImages"
                host = engine.host(features=features)
                client = engine.sandbox()
                root = Path(folder)
                path = root / "Scripts/CaretakerKitClient.lua"
                path.parent.mkdir()
                path.write_text(CLIENT, encoding="utf-8")
                preview = ROOT / "src/CaretakerKit/UI/wheel-preview.webp"
                (root / "preview.webp").write_bytes(preview.read_bytes())
                client.globals().sdk_path = path.as_posix()
                client.execute('''
                    local sdk = dofile(sdk_path)
                    mod = assert(sdk.connect({modId="test.pictures", modVersion="1.0.0"}))
                    first = assert(mod.actions.register("owner", {label="With image", run=function() end}))
                    second = assert(mod.actions.register("plain", {label="Plain", run=function() end}))
                    image = assert(mod.ui.image("preview.webp", "Quick wheel"))
                    local invalid, error = mod.ui.image("UI/../preview.webp", "Traversal")
                    assert(not invalid and error == "invalid_image_path")
                    local remote, reason = mod.ui.registerPage("remote", {
                        label="Invalid", buttons={{action=first, image={src="https://example.invalid/", alt=""}}},
                    })
                    assert(not remote and reason == "invalid_row_image")
                    page = assert(mod.ui.registerPage("main", {label="Pictures", buttons={
                        { action=first, image=image }, second,
                    }}))
                ''')
                engine.ticks()
                self.assertEqual(supports_images, client.eval('mod:supports("ui",1,"rowImages") and true or false'))
                first = host.eval('service.actions["test.pictures/owner"]')
                self.assertEqual("Pictures", first["page"])
                if supports_images:
                    self.assertEqual("Quick wheel", first["image"]["alt"])
                    self.assertEqual(client.globals().image["src"], first["image"]["src"])
                else:
                    self.assertIsNone(first["image"])
                self.assertIsNone(host.eval('service.actions["test.pictures/plain"].image'))
                client.execute('assert(page:unregister())')
                engine.ticks()
                self.assertIsNone(host.eval('service.actions["test.pictures/owner"].image'))
                self.assertFalse(engine.shared["CaretakerKit/1/page-images/test.pictures/main"])

    def test_full_page_preserves_all_long_action_ids_and_their_images(self):
        host = self.engine.host(features="actions.1.register,ui.1.registerPage,ui.1.rowImages")
        lua = self.engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute('''
            local mod = assert(sdk.connect({modId="large.page", modVersion="1.0.0"}))
            local rows = {}
            for i = 1, 24 do
                local id = string.rep("a", 62) .. string.format("%02d", i)
                local action = assert(mod.actions.register(id, {label=id, run=function() end}))
                rows[i] = action
                if i == 24 then
                    rows[i] = {action=action, image={src="data:image/png;base64,iVBORw0KGgo=", alt="Last row"}}
                end
            end
            assert(mod.ui.registerPage("main", {label="Full page", buttons=rows}))
        ''')
        self.engine.ticks()
        self.assertEqual(24, host.eval("#service.actionOrder"))
        for index in range(1, 25):
            action = host.globals().service.actions["large.page/" + "a" * 62 + f"{index:02d}"]
            self.assertEqual("Full page", action.page)
            if index == 24:
                self.assertEqual("Last row", action.image.alt)

    def test_action_button_label_works_with_both_generations_of_host_and_client(self):
        old_sdk = (ARCHIVED_HOST / "CaretakerKitClient.lua").read_text(encoding="utf-8")
        old_host = (ARCHIVED_HOST / "service.lua").read_text(encoding="utf-8")
        for sdk, service in ((CLIENT, old_host), (old_sdk, HOST), (CLIENT, HOST)):
            with self.subTest(current_sdk=sdk == CLIENT, current_host=service == HOST):
                engine = Engine()
                lua = engine.sandbox()
                lua.globals().sdk = lua.execute(sdk)
                lua.execute('''
                    mod = assert(sdk.connect({modId="sample", modVersion="1.0.0"}))
                    calls = 0
                    handle = assert(mod.actions.register("run", {
                        label="Run loadout", buttonLabel="Run", context="any",
                        run=function(event) calls=calls+1; last=event.source end
                    }))
                    assert(mod.ui.registerPage("main", {label="Sample", buttons={handle}}))
                    assert(mod.actions.invoke(handle))
                    assert(calls==1 and last=="local")
                ''')
                engine.ticks()
                host = engine.host(source=service, sdk=old_sdk if service == old_host else CLIENT,
                                   features="actions.1.register,ui.1.registerPage" +
                                   (",ui.1.buttonLabels" if service == HOST else ""))
                engine.ticks()
                supported = sdk == CLIENT and service == HOST
                self.assertEqual(lua.eval('(mod:supports("ui",1,"buttonLabels"))'), supported)
                action = host.eval('service.actions["sample/run"]')
                self.assertEqual(action.buttonLabel, "Run" if supported else None)
                self.assertEqual((action.label, action.value, action.page), ("Run loadout", None, "Sample"))
                host.execute('assert(service:invoke("sample/run",function(result) receipt=result end,"menu"))')
                engine.ticks()
                self.assertEqual(host.globals().receipt, "ok")
                lua.execute('assert(calls==2 and last=="menu")')

    def test_button_label_validation_and_read_value_are_independent(self):
        host = self.engine.host(features="actions.1.register,ui.1.buttonLabels,ui.1.providerValues,"
                                         "quickMenu.1.offer,quickMenu.1.appearance")
        lua = self.engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute(r'''
            mod = assert(sdk.connect({modId="sample",modVersion="1.0.0"}))
            local function declare(caption)
                return mod.actions.register("cycle", {label="Next preset", buttonLabel=caption,
                    readValue=function() return value end, run=function() end})
            end
            local action = assert(declare({fallback=string.rep("Я",80)}))
            for _,bad in ipairs({false,123,{},"","   ","\255","a\nb",string.rep("Я",81),function() end,
                                 {resolve=function() error("bad translation") end}}) do
                local handle, reason = declare(bad)
                assert(not handle and reason=="invalid_action")
            end
            assert(mod.quickMenu.offer(action,{text="NEXT"}))
            value="Preset 2"
        ''')
        self.engine.ticks()
        host.execute('''
            local action = service.actions["sample/cycle"]
            assert(action.client.requested["ui.1.buttonLabels"] and action.client.requested["ui.1.providerValues"])
            assert(action.buttonLabel==string.rep("Я",80) and action.value=="Preset 2")
            assert(action.label=="Next preset" and action.quickStyle.text=="NEXT")
        ''')
        lua.execute('value=""')
        self.engine.now += 1
        self.engine.ticks()
        host.execute('local a=service.actions["sample/cycle"]; assert(not a.value and a.buttonLabel==string.rep("Я",80))')
        lua.execute('assert(mod.actions.register("cycle",{label="Next preset",run=function() end}))')
        self.engine.ticks()
        host.execute('assert(not service.actions["sample/cycle"].buttonLabel)')

    def test_optional_captions_cannot_displace_actions_at_the_shared_record_limit(self):
        host = self.engine.host(features="actions.1.register,ui.1.buttonLabels,ui.1.buttonHints,ui.1.actionConfirmation")
        lua = self.engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute('''
            mod = assert(sdk.connect({modId="large",modVersion="1.0.0"}))
            local tags = {}
            for i=1,18 do tags[i]=string.rep("t",62)..i end
            for i=1,24 do
                assert(mod.actions.register("a"..i,{label="Task "..i,tags=tags,
                    buttonLabel=string.rep("R",160),buttonHint=string.rep("H",160),
                    confirm=string.rep("Q",160),run=function() end}))
            end
        ''')
        self.engine.ticks()
        host.execute('''
            assert(#service.actionOrder==24)
            for _,id in ipairs(service.actionOrder) do
                local action = service.actions[id]
                assert(not action.buttonLabel and not action.buttonHint and not action.confirmText)
                assert(action.confirm)
                local ok, reason = service:invoke(id, nil, "menu")
                assert(not ok and reason == "confirmation_required")
            end
        ''')

    def test_quick_menu_and_external_value_share_the_owners_action(self):
        host = self.engine.host(features="actions.1.register,ui.1.registerPage,ui.1.providerValues,quickMenu.1.offer")
        lua = self.engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute('''current = false
            mod = assert(sdk.connect({ modId = "settings.provider", modVersion = "0.2.0" }))
            handle = assert(mod.actions.register("toggle", { label = "Paint names", context = "any",
                readValue = function() return current and "On" or "Off" end,
                run = function(event) assert(event.source == "quickMenu"); current = not current end }))
            assert(mod.quickMenu.offer(handle))''')
        self.engine.ticks()
        host.execute('''assert(service.actions["settings.provider/toggle"].quick)
            assert(service.actions["settings.provider/toggle"].value == "Off")
            assert(service:invoke("settings.provider/toggle", function(result) final = result end, "quickMenu"))''')
        self.engine.ticks()
        self.assertEqual("ok", host.globals().final)
        self.assertTrue(lua.globals().current)
        self.engine.now += 1
        self.engine.ticks()
        self.assertEqual("On", host.eval('service.actions["settings.provider/toggle"].value'))

    def test_binding_file_preserves_empty_assignment_and_recovers_backup(self):
        with TemporaryDirectory() as folder:
            lua = self.engine.sandbox()
            store = lua.execute((ROOT / "src/CaretakerKit/Scripts/caretakerkit/binding_store.lua").read_text(encoding="utf-8"))
            load, save = store["new"](lua.execute(CLIENT)["_wire"], (Path(folder) / "bindings.ck").as_posix())
            self.assertTrue(save(lua.table_from({"mod/action": ""})))
            self.assertEqual("", load()["mod/action"])
            self.assertTrue(save(lua.table_from({"mod/action": "Ctrl+F7"})))
            self.assertEqual("Ctrl+F7", load()["mod/action"])
            (Path(folder) / "bindings.ck").write_text("invalid", encoding="ascii")
            self.assertEqual("", load()["mod/action"])

    def test_absent_late_host_route_and_demos(self):
        alpha = self.engine.demo("Alpha")
        beta = self.engine.demo("Beta")
        self.engine.ticks()
        alpha.execute("assert(#keys[117] == 1 and #keys[117][1].modifiers == 2); press(117)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=local"], self.engine.events("Alpha"))
        host = self.engine.host()
        alpha.execute("press(117)")
        self.engine.ticks()
        self.assertEqual(2, len(self.engine.events("Alpha")))
        alpha.execute("assert(demo.bindings.get('ping').route == 'host'); press(117); press(117)")
        beta.execute("assert(demo.bindings.get('ping').route == 'host'); press(118)")
        self.engine.ticks()
        self.assertEqual(["3 source=hotkey route=host", "4 source=hotkey route=host"], self.engine.events("Alpha")[-2:])
        self.assertEqual(["1 source=hotkey route=host"], self.engine.events("Beta"))
        host.execute(f"assert(#service.actionOrder == 2 and service.actions['{ALPHA}/ping'].page == 'Demo Alpha')")
        alpha.execute("assert(#keys[117] == 1)")

    def test_held_key_is_not_replayed_when_late_host_takes_over(self):
        beta = self.engine.demo("Beta")
        self.engine.ticks()
        beta.execute("held = {LeftControl=true, LeftShift=true, F7=true}; press(118)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=local"], self.engine.events("Beta"))
        self.engine.host()
        self.engine.ticks()
        beta.execute("assert(demo.bindings.get('ping').route == 'host'); held = {}")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=local"], self.engine.events("Beta"))
        beta.execute("held = {LeftControl=true, LeftShift=true, F7=true}; press(118)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=local", "2 source=hotkey route=host"], self.engine.events("Beta"))

    def test_menu_dispatch_while_paused_and_mailbox_ack(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        alpha.globals().paused = True
        self.engine.ticks()
        host.execute(f'''results = {{}}
            for _ = 1, 2 do assert(service:invoke("{ALPHA}/ping", function(result) table.insert(results, result) end)) end''')
        self.engine.ticks()
        host.execute("assert(#results == 2 and results[1] == 'ok' and results[2] == 'ok')")
        self.assertEqual(["1 source=menu route=host", "2 source=menu route=host"], self.engine.events("Alpha"))
        alpha.execute("press(117)")
        self.engine.ticks()
        self.assertEqual(2, len(self.engine.events("Alpha")))

    def test_clear_reassign_conflict_and_session_restart(self):
        alpha = self.engine.demo("Alpha")
        self.engine.demo("Beta")
        host = self.engine.host()
        self.engine.ticks()
        alpha.execute("assert(demo:supports('bindings', 1, 'controllerKeys'))")
        host.execute(f'''local ok, reason = service:assign("{ALPHA}/ping", "Ctrl+Shift+F7")
            assert(not ok and reason == "binding_conflict")
            assert(service:assign("{ALPHA}/ping", ""))''')
        self.engine.ticks()
        alpha.execute("assert(not demo.bindings.get('ping').assigned); press(117)")
        self.engine.stop_host(host)
        self.engine.ticks()
        alpha.execute("assert(not demo.bindings.get('ping').assigned); press(117)")
        self.engine.ticks()
        self.assertEqual([], self.engine.events("Alpha"))
        host = self.engine.host()
        self.engine.ticks()
        alpha.execute("assert(not demo.bindings.get('ping').assigned)")
        alpha.execute("held = {LeftControl=true, RightShift=true, F9=true}")
        host.execute(f'''assert(service:assign("{ALPHA}/ping", "Shift+Ctrl+F9"))''')
        self.engine.ticks()
        self.assertEqual([], self.engine.events("Alpha"))
        alpha.execute("held = {}")
        self.engine.ticks(1)
        alpha.execute("assert(keys[120] == nil); press(117); held = {LeftControl=true, RightShift=true, F9=true}")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=host"], self.engine.events("Alpha"))
        host.execute(f'''assert(service:assign("{ALPHA}/ping", nil))''')
        self.engine.ticks()
        alpha.execute("assert(#keys[117] == 1); held = {}; press(117)")
        self.engine.ticks()
        self.assertEqual(2, len(self.engine.events("Alpha")))

    def test_sampled_shortcut_becoming_default_invokes_once_per_press(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        self.engine.ticks()
        host.execute(f'assert(service:assign("{ALPHA}/ping", "F9"))')
        self.engine.ticks()
        alpha.execute('assert(demo.bindings.register("ping", {default="F9"}))')
        for expected in (1, 2):
            alpha.execute("held.F9 = true; press(Key.F9)")
            self.engine.ticks()
            alpha.execute("held.F9 = false")
            self.engine.ticks()
            self.assertEqual(expected, len(self.engine.events("Alpha")))
            self.assertEqual(f"{expected} source=hotkey route=host", self.engine.events("Alpha")[-1])

    def test_quick_wheel_reserves_f1_with_modifiers_but_not_f10(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        host.execute("Key.F1 = 112")
        alpha.execute("""
            Key.F1 = 112
            assert(demo.bindings.register('ping', { default = 'Ctrl+Shift+F1' }))
        """)
        self.engine.ticks()
        host.execute(f'''local id = "{ALPHA}/ping"
            assert(service.actions[id].routeStatus == "conflict" and service.actions[id].assigned == "")
            assert(service:assign(id, "Ctrl+F10"))
            for _, blocked in ipairs({{"F1", "Ctrl+F1", "Shift+Alt+F1"}}) do
                local ok, reason = service:assign(id, blocked)
                assert(not ok and reason == "F1 opens the quick menu")
                assert(service.actions[id].assigned == "Ctrl+F10")
            end
            local ok, reason = service:assign(id, nil)
            assert(not ok and reason == "F1 opens the quick menu")
            assert(service.actions[id].assigned == "Ctrl+F10")''')

    def test_opening_binding_moves_reservation_without_overwriting_mod_or_native_keys(self):
        host = self.engine.host()
        self.engine.demo("Alpha")
        host.globals().layoutSource = (ROOT / "src/CaretakerKit/Scripts/caretakerkit/wheel_layout.lua").read_text(encoding="utf-8")
        host.execute("""
            local Layout=assert(load(layoutSource))()
            service.wheelLayout=Layout.new(nil, function() return not readOnly end)
            Key.F1=112
        """)
        self.engine.ticks()
        host.execute(f"""
            local id="{ALPHA}/ping"
            assert(service:openingChord()=="F1" and service:reservedForWheel("Ctrl+F1"))
            local ok,reason=service:assignOpening("Ctrl+F6")
            assert(not ok and reason=="binding_conflict")
            ok,reason=service:assignOpening("F9",{{F9=true}})
            assert(not ok and reason=="native_binding_conflict")
            readOnly=true
            assert(not service:assignOpening("F9") and service:openingChord()=="F1")
            readOnly=false
            assert(service:assignOpening("Shift+Ctrl+F9") and service:openingChord()=="Ctrl+Shift+F9")
            assert(not service:assign(id,"F9"))
            assert(service:assign(id,"F1") and service.actions[id].assigned=="F1")
            assert(not service:assignOpening(nil) and service:openingChord()=="Ctrl+Shift+F9")
            assert(service:assignOpening("") and not service:reservedForWheel("F9"))
        """)

    def test_reset_to_occupied_default_preserves_both_bindings(self):
        host = self.engine.host()
        self.engine.demo("Alpha")
        self.engine.demo("Beta")
        self.engine.ticks()
        host.execute(f'''local alpha, beta = "{ALPHA}/ping", "{BETA}/ping"
            local original = service.actions[alpha].default
            assert(service:assign(alpha, "Ctrl+F10"))
            assert(service:assign(beta, original))
            local ok, reason = service:assign(alpha, nil)
            assert(not ok and reason == "binding_conflict")
            assert(service.actions[alpha].assigned == "Ctrl+F10" and service.actions[beta].assigned == original)
            local saved = service.wire.read("overrides")
            assert(saved[alpha] == "Ctrl+F10" and saved[beta] == original)
            assert(service:assign(beta, nil) and service:assign(alpha, nil))
            assert(service.actions[alpha].assigned == original)''')

    def test_binding_visibility_reaches_each_editor_without_changing_the_route(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        self.engine.ticks()
        for flags, framework, game in (
            ("{}", "1", "1"), ("{framework=false}", "0", "0"),
            ("{game=false}", "1", "0"), ("{framework=false,game=true}", "0", "1"),
        ):
            with self.subTest(flags=flags):
                alpha.execute(f'assert(demo.bindings.register("ping", {{default="F6", showIn={flags}}}))')
                self.engine.ticks()
                host.execute(f'''local a = service.actions["{ALPHA}/ping"]
                    assert(a.show == "{framework}" and a.showGame == "{game}" and a.assigned == "F6")''')

    def test_legacy_announcements_inherit_framework_visibility_in_game(self):
        host = self.engine.host()
        self.engine.demo("Alpha")
        self.engine.ticks()
        host.execute(f'''local wire = service.wire
            local key = "client/{ALPHA}"
            local packet = wire.read(key)
            local action = wire.decode(packet["a.ping"])
            action.showGame = nil
            for _, visibility in ipairs({{"0", "1"}}) do
                action.show = visibility
                packet["a.ping"] = wire.encode(action)
                packet.revision = tonumber(packet.revision) + 1
                assert(wire.write(key, packet))
                service:pump()
                assert(service.actions["{ALPHA}/ping"].showGame == visibility)
            end''')

    def test_compatibility_both_directions_and_future_field(self):
        old_host = self.engine.host(features="actions.1.register,bindings.1.route", version="0.0.9")
        alpha = self.engine.demo("Alpha")
        beta = self.engine.demo("Beta", CLIENT.replace('0.1.0', '0.2.0', 2).replace('PROTOCOLS = "1"', 'PROTOCOLS = "1,2"'))
        self.engine.ticks()
        beta.execute("local ok, err = demo:supports('ui', 1, 'registerPage'); assert(not ok and err == 'host_unsupported')")
        alpha.execute("assert(demo:supports('bindings', 1, 'route'))")
        self.engine.stop_host(old_host)
        host = self.engine.host(protocols="1,2", version="0.2.0",
                                features="actions.1.register,bindings.1.route,ui.1.registerPage,extras.2.new")
        self.engine.ticks()
        host.execute(f'''assert(service.clients["{ALPHA}"].protocol == "1")
            assert(service.clients["{BETA}"].protocol == "2")''')
        alpha.execute("local ok, err = demo:supports('extras', 2, 'new'); assert(not ok and err == 'client_unsupported')")
        beta.execute("assert(demo:supports('ui', 1, 'registerPage'))")
        key = "CaretakerKit/1/client/" + ALPHA
        self.engine.shared[key] += "future=4:okay"
        self.engine.ticks()
        self.assertEqual("connected", alpha.eval("demo:status().status"))

    def test_archived_sdk_and_current_sdk_share_routes_with_both_host_generations(self):
        older = (ARCHIVED_HOST / "CaretakerKitClient.lua").read_text(encoding="utf-8")
        service = (ARCHIVED_HOST / "service.lua").read_text(encoding="utf-8")
        archive_host = self.engine.host(sdk=older, source=service,
                                        version="0.7.6", features="actions.1.register,bindings.1.route,ui.1.registerPage")
        alpha = self.engine.demo("Alpha", older)
        beta = self.engine.demo("Beta")
        beta.execute('''assert(demo:whenAvailable("settings", 1, "scoped", function() acquired = true end))''')
        self.engine.ticks()
        beta.execute('''assert(demo:status().status == 'connected' and not acquired)
            local ok, reason = demo:supports('settings', 1, 'scoped')
            assert(not ok and reason == 'host_unsupported')''')
        alpha.execute("press(117)")
        beta.execute("press(118)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=host"], self.engine.events("Alpha"))
        self.assertEqual(["1 source=hotkey route=host"], self.engine.events("Beta"))
        self.engine.stop_host(archive_host)
        host = self.engine.host(version="0.12.1")
        host.execute('''service.config.recommendedClient = "0.11.0"
            service.config.sdkUrl = "https://sdk.example.invalid/releases/client.lua"
            service.config.features = service.config.features .. ",settings.1.define,extra.1.author"
            compat = require('caretakerkit.compatibility')''')
        # A probe is informational. A subscription to an unavailable feature is a request.
        beta.execute('''assert(not demo:supports("extra", 1, "probe"))
            local ok, reason = demo:whenAvailable("extra", 1, "author", function() end)
            assert(not ok and reason == "client_unsupported")''')
        self.engine.ticks()
        host.globals().current_sdk = json.loads((ROOT / "project.json").read_text())["clientVersion"]
        host.execute('''local rows = compat.rows(service)
            assert(#rows == 2)
            assert(rows[1].name == "Demo Alpha" and rows[1].clientVersion == "0.5.1" and rows[1].outdated)
            assert(rows[2].clientVersion == current_sdk and not rows[2].outdated)
            assert(rows[1].protocol == "1" and rows[2].protocol == "1")
            local report = rows[2].report
            assert(report:find("settings.1.scoped — Player", 1, true))
            assert(report:find("extra.1.author — Mod author", 1, true))
            assert(not report:find("extra.1.probe", 1, true))
            assert(report:find(service.config.sdkUrl, 1, true))''')
        alpha.execute("press(117)")
        beta.execute("press(118)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=host", "2 source=hotkey route=host"], self.engine.events("Alpha"))
        self.assertEqual(["1 source=hotkey route=host", "2 source=hotkey route=host"], self.engine.events("Beta"))

    def test_sdk_recommendation_precedence_and_report_privacy(self):
        host = self.engine.host()
        self.engine.demo("Alpha")
        self.engine.ticks()
        host.execute(f'''local compat = require('caretakerkit.compatibility')
            local entry = service.clients['{ALPHA}']
            service.config.recommendedClient = '1.10.0'
            entry.name = [[C:\\Users\\demo\\76561198000000000\\SaveGames]]
            for version, outdated in pairs({{
                ['1.9.50'] = true, ['1.10.0-rc.2+ci'] = true, ['1.10.0'] = false,
                ['1.10.0+local'] = false, ['1.10.1'] = false, ['1.20.0-rc.1'] = false,
            }}) do
                entry.clientVersion = version
                local row = compat.rows(service)[1]
                assert(row.outdated == outdated, version)
                assert(row.report:find('{ALPHA}', 1, true))
                assert(not row.report:find('SaveGames', 1, true))
                assert(not row.report:find('76561198000000000', 1, true))
                assert(not row.report:find('Official SDK', 1, true))
            end
            assert(compat.older('1.0.0-rc.2', '1.0.0-rc.10'))
            assert(compat.older('1.0.0-2', '1.0.0-alpha'))
            assert(not compat.older('1.0.0-rc.10', '1.0.0-rc.2'))
            entry.clientVersion = '1.10.1'
            assert(not compat.rows(service)[1].report:find('recommended', 1, true))''')

    def test_incompatible_host_and_duplicate_owner(self):
        host = self.engine.host(protocols="99")
        alpha = self.engine.demo("Alpha")
        duplicate = self.engine.demo("Alpha")
        self.engine.ticks()
        self.assertEqual("no_common_protocol", alpha.eval("demo:status().status"))
        self.assertEqual("duplicate_mod_id", duplicate.eval("demo:status().status"))
        alpha.execute("press(117)")
        duplicate.execute("press(117)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=local"], self.engine.events("Alpha"))
        host.execute('''assert(#service.actionOrder == 0)
            local rows = require('caretakerkit.compatibility').rows(service)
            assert(#rows == 1 and not rows[1].protocol and rows[1].features == '')
            assert(rows[1].report:find('No common protocol', 1, true))''')

    def test_invalid_welcome_and_timeout_leave_the_local_route_available(self):
        alpha = self.engine.demo("Alpha")
        alpha.execute('''wire = sdk._wire
            assert(wire.write("host", {session = "99", time = os.time(), hostVersion = "0.1.0", protocols = "1"}))
            tick()
            local consumer = wire.read("client/caretakerkit.demo.alpha")
            assert(wire.write("welcome/caretakerkit.demo.alpha", {
                session = "99", owner = consumer.owner, revision = consumer.revision, status = "ok", protocol = "bad",
            }))''')
        self.engine.ticks()
        self.assertEqual("invalid_welcome", alpha.eval("demo:status().status"))
        alpha.execute("wire.write('welcome/caretakerkit.demo.alpha'); press(117)")
        self.engine.now += 3
        self.engine.ticks()
        self.assertEqual("handshake_timeout", alpha.eval("demo:status().status"))
        self.assertEqual(["1 source=hotkey route=local"], self.engine.events("Alpha"))

    def test_consumer_disconnect_finishes_waiting_menu_request(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        self.engine.ticks()
        host.execute(f'''service:invoke("{ALPHA}/ping", function(result) outcome = result end); service:pump()''')
        alpha.execute("ModRef.OnUnload()")
        self.engine.ticks()
        self.assertEqual("consumer_disconnected", host.globals().outcome)
        self.assertEqual([], self.engine.events("Alpha"))

    def test_stale_session_and_reload_do_not_replay(self):
        host = self.engine.host()
        alpha = self.engine.demo("Alpha")
        self.engine.ticks()
        host.execute(f'''service:invoke("{ALPHA}/ping"); service:pump()''')
        old_command = self.engine.shared["CaretakerKit/1/command/" + ALPHA]
        self.engine.stop_host(host)
        host = self.engine.host()
        self.engine.ticks()
        self.engine.shared["CaretakerKit/1/command/" + ALPHA] = old_command
        self.engine.ticks()
        self.assertEqual([], self.engine.events("Alpha"))
        alpha.execute("ModRef.OnUnload()")
        new_alpha = self.engine.demo("Alpha")
        self.engine.ticks()
        alpha.execute("press(117)")
        new_alpha.execute("press(117)")
        self.engine.ticks()
        self.assertEqual(["1 source=hotkey route=host"], self.engine.events("Alpha"))

    def test_timeout_does_not_rerun_a_possibly_executed_action(self):
        alpha = self.engine.demo("Alpha")
        host = self.engine.host()
        self.engine.ticks()
        host.execute(f'''service:invoke("{ALPHA}/ping", function(result) outcome = result end); service:pump()''')
        alpha.execute("tick()")
        self.engine.shared.pop("CaretakerKit/1/result/" + ALPHA)
        self.engine.now += 3
        self.engine.ticks()
        self.assertEqual("result_unknown", host.globals().outcome)
        self.assertEqual(["1 source=menu route=host"], self.engine.events("Alpha"))


if __name__ == "__main__":
    unittest.main()
