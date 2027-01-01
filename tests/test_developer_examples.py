"""Run the author examples from the assembled developer archive."""
import json
from pathlib import Path
import posixpath
import re
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from lupa.lua54 import LuaRuntime

from test_prototype import Engine, ROOT, payload
from build import build_sdk


class DeveloperExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        archive = build_sdk(cls.root)
        with ZipFile(archive) as package:
            cls.names = set(package.namelist())
            package.extractall(cls.root)
        cls.examples = cls.root / "docs/developers/examples"

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = Path(temporary.name)
        self.engine = Engine()

    def sandbox(self, mod):
        lua = self.engine.sandbox()
        lua.globals().profile = self.profile.as_posix()
        lua.globals().scripts = (self.root / "Mods" / mod / "Scripts").as_posix()
        lua.execute("""
            package.path = scripts .. "/?.lua;" .. package.path
            local getenv = os.getenv
            os.getenv = function(name)
                if name == "LOCALAPPDATA" then return profile end
                return getenv(name)
            end
        """)
        return lua

    def test_quick_start_log_and_snippet(self):
        beta = self.sandbox("CaretakerKitDemoBeta")
        beta.execute('dofile(scripts .. "/main.lua")')
        self.engine.ticks()
        beta.execute("press(Key.F7)")
        self.engine.ticks()
        self.assertEqual(self.engine.events("Beta"), ["1 source=hotkey route=local"])
        host = self.engine.host(features="actions.1.register,bindings.1.route,ui.1.registerPage,quickMenu.1.offer")
        self.engine.ticks()
        for source in ("menu", "quickMenu"):
            host.execute(f'assert(service:invoke("caretakerkit.demo.beta/ping", nil, "{source}"))')
            self.engine.ticks()
        self.assertEqual(self.engine.events("Beta"), [
            "1 source=hotkey route=local", "2 source=menu route=host", "3 source=quickMenu route=host",
        ])
        quick_start = (self.root / "docs/developers/quick-start.md").read_text(encoding="utf-8")
        sample = (self.root / "Mods/CaretakerKitDemoBeta/Scripts/main.lua").read_text(encoding="utf-8")
        snippet, = re.findall(r"```lua\n(.+?)\n```", quick_start, re.DOTALL)
        self.assertIn(snippet, sample)

    def test_text_highlights_in_packaged_guide_and_bilingual_beacon(self):
        guide = (self.root / "docs/developers/api/ui-richText.md").read_text(encoding="utf-8")
        snippet, = re.findall(r"```lua\n(.+?)\n```",guide,re.DOTALL)
        example = self.sandbox("BeaconLog")
        example.execute("""
            local sdk = require("beacon_log.vendor.CaretakerKitClient")
            mod = assert(sdk.connect({modId="guide", modVersion="1.0.0"}))
        """)
        example.execute(snippet)
        beacon = self.sandbox("BeaconLog")
        beacon.execute('dofile(scripts .. "/main.lua")')
        host = self.engine.host(features="actions.1.register,ui.1.registerPage,settings.1.define,settings.2.fields,"
                                         "ui.1.richText,ui.1.buttonHints,ui.1.actionConfirmation")
        self.engine.ticks()
        host.execute("""
            local tools = service.clients.guide.settings.tools
            assert(tools.fields[1].label=="BOOST mode" and tools.styles["l.boost"]=="0:5:accent")
            assert(tools.styles["h.boost"]=="5:3:key" and tools.styles["d.boost"]:find("warning"))
            local client = service.clients["example.beacon-log"]
            assert(client.actions.report.label=="Report beacon status" and client.styles["a.report"]=="7:13:accent")
            assert(client.styles["c.resetCount"]:find("warning"))
            assert(client.settings.display.styles["d.showRange"]:find("success"))
            local group=client.settings.localization
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                {language="ru"}, function(status) receipt=status end))
        """)
        self.engine.ticks()
        self.assertEqual(host.globals().receipt, "ok")
        client = host.eval('service.clients["example.beacon-log"]')
        self.assertEqual(client.actions.report.label,"Показать состояние маяка")
        self.assertEqual(client.styles["a.report"],"9:15:accent")
        self.assertEqual(client.actions.resetCount.confirmText,"Начать отсчёт с нуля?")
        self.assertIn("сохранится",client.settings.display.fields[1].description)
        self.assertIn("info",client.settings.display.styles["h.showRange"])

    def test_beacon_ini_host_edit_restart_and_unload(self):
        legacy = self.profile / "CaretakerKit-BeaconLog-example.ini"
        previous = (self.examples / "before.ini").read_bytes()
        legacy.write_bytes(previous)
        ini = self.profile / "CaretakerKit/mods/example.beacon-log/config.ini"
        beacon = self.sandbox("BeaconLog")
        beacon.execute('dofile(scripts .. "/main.lua")')
        self.engine.ticks()
        beacon.execute("press(Key.F10)")
        self.engine.ticks()
        host = self.engine.host(features="actions.1.register,bindings.1.route,ui.1.registerPage,ui.1.modCategories,ui.1.buttonLabels,"
                                         "settings.1.define,settings.2.fields,ui.1.buttonHints,ui.1.actionConfirmation")
        self.engine.now += 1
        self.engine.ticks()
        report = host.eval('service.actions["example.beacon-log/report"]')
        self.assertEqual((report.label, report.buttonLabel, report.value), ("Report beacon status", "Log again", None))
        self.assertIn("UE4SS", report.buttonHint)
        reset = host.eval('service.actions["example.beacon-log/resetCount"]')
        self.assertTrue(reset.confirm)
        self.assertEqual(reset.confirmText, "Start the count over at zero?")
        category = host.eval('service.clients["example.beacon-log"].category')
        self.assertEqual((category.id, category.nested.id, category.nested.label), ("tools", "example.logs", "Logs"))
        host.execute("""
            local client = service.clients["example.beacon-log"]
            local group = client.settings.display
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                {showRange="false", radius="50"}, function(status) receipt=status end))
        """)
        self.engine.ticks()
        self.assertEqual(host.globals().receipt, "ok")
        self.assertEqual(ini.read_bytes(), (self.examples / "after.ini").read_bytes())
        self.assertEqual(legacy.read_bytes(), previous)
        # An actual external edit between presentation and dispatch must still win.
        host.execute("""
            local client = service.clients["example.beacon-log"]
            local group = client.settings.display
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                {radius="35"}, function(status) receipt=status end))
        """)
        external = ini.read_bytes().replace(b"Radius = 50", b"Radius = 25")
        ini.write_bytes(external)
        self.engine.ticks()
        self.assertEqual(host.globals().receipt, "settings_conflict")
        self.assertEqual(ini.read_bytes(), external)
        host.execute('assert(service:invoke("example.beacon-log/report"))')
        self.engine.ticks()
        messages = [s.strip() for s in self.engine.messages if s.startswith("[Beacon Log]")]
        self.assertEqual(messages, [
            "[Beacon Log] invocation=1 source=hotkey range=35m", "[Beacon Log] invocation=2 source=menu range=hidden",
        ])
        host.execute('''
            local a=service.actions["example.beacon-log/resetCount"]
            assert(not service:invoke(a.fullId))
            assert(service:invoke(a.fullId,nil,"menu",a.confirm))
        ''')
        self.engine.ticks()
        self.engine.now += 1
        self.engine.ticks()
        self.assertEqual(host.eval('service.actions["example.beacon-log/report"].buttonLabel'), "Log")
        beacon.execute("""
            local sdk = require("beacon_log.vendor.CaretakerKitClient")
            local mod = assert(sdk.connect({modId="example.beacon-log", modVersion="1.0.0"}))
            ModRef.OnUnload()
            assert(mod:status().status == "disconnected")
        """)
        self.engine = Engine()
        fresh = self.sandbox("BeaconLog")
        fresh.execute('dofile(scripts .. "/main.lua")')
        self.engine.ticks()
        fresh.execute("press(Key.F10)")
        self.engine.ticks()
        self.assertIn("[Beacon Log] invocation=1 source=hotkey range=hidden\n", self.engine.messages)

    def standalone_files(self):
        """Load only the shipped Lua client, with no host, connection or UE4SS globals."""
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().profile = self.profile.as_posix()
        lua.execute('os.getenv = function(k) if k == "LOCALAPPDATA" then return profile end end')
        lua.globals().sdk = lua.execute((self.root / "SDK/CaretakerKitClient.lua").read_text(encoding="utf-8"))
        return lua

    def test_prepare_user_ini_preserves_vortex_hardlink_without_host(self):
        source = self.profile / "game/config.ini"
        source.parent.mkdir()
        staged = self.profile / "staged.ini"
        before = b"\xef\xbb\xbf; comment\r\n[Display]\r\nShowRange=Yes\r\nUnknown=keep\r\n"
        staged.write_bytes(before)
        source.hardlink_to(staged)
        template = self.root / "Mods/BeaconLog/config.default.ini"
        lua = self.standalone_files()
        lua.globals().options = lua.table(legacyPath=str(source), defaultPath=str(template))
        value = lua.eval('sdk.prepareUserFile("example.beacon-log", "config.ini", options)')
        user = self.profile / "CaretakerKit/mods/example.beacon-log/config.ini"
        self.assertEqual(Path(value), user)
        self.assertEqual(user.read_bytes(), before)
        self.assertFalse(user.samefile(staged))

        lua.globals().userPath = value
        lua.globals().ini = lua.execute((self.root / "SDK/CaretakerKitIni.lua").read_text(encoding="utf-8"))
        lua.execute("""
            local codec = assert(ini.codec({visible={section="Display", key="ShowRange", type="boolean"}}))
            local store = assert(sdk.settingsFile(userPath, codec))
            local values, revision = store.read()
            assert(values.visible and store.apply({visible=false}, revision))
        """)
        edited = before.replace(b"=Yes", b"=No")
        self.assertEqual(user.read_bytes(), edited)
        self.assertTrue(source.samefile(staged))
        self.assertEqual(staged.read_bytes(), before)
        restarted = self.standalone_files()
        self.assertEqual(Path(restarted.eval('sdk.prepareUserFile("example.beacon-log", "config.ini")')), user)
        self.assertEqual(user.read_bytes(), edited)

    def test_prepare_user_file_fresh_install_and_recovery_precedence(self):
        lua = self.standalone_files()
        template = self.root / "Mods/BeaconLog/config.default.ini"
        legacy = self.profile / "legacy.ini"
        options = lua.table(defaultPath=str(template), legacyPath=str(legacy))
        prepare = lua.eval('function(o) return sdk.prepareUserFile("example.beacon-log", "config.ini", o) end')
        user = Path(prepare(options))
        self.assertEqual(user.read_bytes(), template.read_bytes())
        user.unlink()
        legacy.with_suffix(".ini.bak").write_bytes(b"; previously saved\r\n")
        self.assertEqual(Path(prepare(options)), user)
        self.assertEqual(user.read_bytes(), b"; previously saved\r\n")
        user.unlink()
        backup = user.with_suffix(".ini.bak")
        backup.write_bytes(b"")
        legacy.write_bytes(b"; old installation")
        self.assertEqual(Path(prepare(options)), user)
        self.assertEqual(user.read_bytes(), b"")
        self.assertEqual(backup.read_bytes(), b"")

    def test_prepare_user_file_rejects_bad_paths_and_retries_failed_seed(self):
        lua = self.standalone_files()
        prepare = lua.globals().sdk.prepareUserFile
        for mod, name in (("../outside", "config.ini"), ("safe", "../config.ini"), ("safe", "CON.ini"),
                          ("safe", "config.ini.bak"), ("safe", "config.ini.")):
            with self.subTest(mod=mod, name=name):
                self.assertEqual(prepare(mod, name), (None, "invalid_settings_path"))
        self.assertFalse((self.profile / "CaretakerKit").exists())
        source = self.profile / "legacy.ini"
        template = self.root / "Mods/BeaconLog/config.default.ini"
        options = lua.table(legacyPath=str(source), defaultPath=str(template))
        user = self.profile / "CaretakerKit/mods/safe/config.ini"
        self.assertEqual(prepare("safe", "config.ini"), (None, "missing"))
        source.write_bytes(b"x" * 32769)
        self.assertEqual(prepare("safe", "config.ini", options), (None, "settings_invalid_file"))
        self.assertFalse(user.exists())
        source.write_bytes(b"original")
        temporary = user.with_suffix(".ini.import")
        temporary.mkdir()
        self.assertEqual(prepare("safe", "config.ini", options), (None, "settings_write_failed"))
        self.assertFalse(user.exists())
        self.assertEqual(source.read_bytes(), b"original")
        temporary.rmdir()
        self.assertEqual(Path(prepare("safe", "config.ini", options)), user)
        self.assertEqual(user.read_bytes(), b"original")

    def test_recipe_modules_with_pending_and_missing_features(self):
        lua = self.sandbox("BeaconLog")
        lua.globals().recipes = self.examples.as_posix()
        lua.execute("""
            local sdk = require("beacon_log.vendor.CaretakerKitClient")
            mod = assert(sdk.connect({modId="test.recipes", modVersion="1.0.0"}))
            local deferred = assert(dofile(recipes .. "/deferred_settings.lua")(mod, function(fn) queued=fn end))
            local result = deferred:apply({enabled=false}, nil, function(ok) finished=ok end)
            assert(result == "pending" and finished == nil and deferred:get("enabled") == true)
            local ok, reason = deferred:set("enabled", true)
            assert(not ok and reason == "settings_busy")
            queued()
            assert(finished == true and deferred:get("enabled") == false)

            local defineImported = dofile(recipes .. "/import_ini.lua")
            local reads = 0
            local legacy = {read=function() reads=reads+1 return {showRange=false,radius=50}, "v1" end}
            local imported = assert(defineImported(mod, legacy))
            assert(imported:get("radius") == 50 and imported:get("showRange") == false)
            assert(imported:set("radius", 25))
            assert(defineImported(mod, legacy):get("radius") == 25 and reads == 1)

            called = false
            profileGroup, world = dofile(recipes .. "/scoped_settings.lua")(mod, function() called=true end)
            local _, status = world:get("enabled")
            assert(status == "settings_loading" and not called)
        """)
        self.engine.host(features="settings.1.define")
        self.engine.ticks()
        lua.execute("""
            local _, status = world:get("enabled")
            local supported, why = mod:supports("settings", 1, "scoped")
            assert(not supported and why == "host_unsupported")
            assert(status == "settings_storage_unavailable" and not called)
        """)

    def test_sdk_readme_examples_can_apply_repeated_edits_from_the_host(self):
        readme = (self.root / "SDK/README.md").read_text(encoding="utf-8")
        setup, category, json_group, ini_group = re.findall(r"```lua\n(.+?)\n```", readme, re.DOTALL)
        for name, group in (("json", json_group), ("ini", ini_group)):
            with self.subTest(storage=name):
                self.engine = Engine()
                lua = self.sandbox("BeaconLog")
                lua.globals().modRoot = (self.root / "Mods/BeaconLog").as_posix()
                lua.execute("\n".join((setup, category, group)))
                self.engine.ticks()
                lua.execute("press(Key.F10)")
                self.engine.ticks()
                self.assertIn("[Beacon Log] Report requested via hotkey\n", self.engine.messages)
                host = self.engine.host(features="actions.1.register,settings.1.define,ui.1.registerPage")
                self.engine.ticks()
                for value in ("false", "true"):
                    host.globals().desired = value
                    host.execute("""
                        local client = service.clients["example.beacon-log"]
                        local group = client.settings.display
                        receipt = nil
                        assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                            {showRange=desired}, function(status) receipt=status end))
                    """)
                    self.engine.ticks()
                    self.assertEqual(host.globals().receipt, "ok")
                if name == "json":
                    stored = self.profile / "CaretakerKit/mods/example.beacon-log/display.json"
                    self.assertIs(json.loads(stored.read_text(encoding="utf-8"))["showRange"], True)
                else:
                    self.assertIn("ShowRange=true", (self.profile / "CaretakerKit/mods/example.beacon-log/config.ini").read_text())
                lua.execute("ModRef.OnUnload()")

    def test_restart_field_example_keeps_running_snapshot(self):
        doc = (self.root / "docs/developers/api/settings-restart.md").read_text(encoding="utf-8")
        snippet, = re.findall(r"```lua\n(.+?)\n```", doc, re.DOTALL)
        lua = self.sandbox("BeaconLog")
        lua.execute('''
            local sdk = require("beacon_log.vendor.CaretakerKitClient")
            mod = assert(sdk.connect({modId="example.startup",modVersion="1.0.0"}))
        ''')
        lua.execute(snippet + "\nfunction running() return lightsAtLaunch end; prefs=startup")
        self.assertIs(lua.eval("running()"), False)
        host = self.engine.host(features="settings.1.define")
        self.engine.ticks()
        lua.execute('assert(prefs:set("extraLights",true))')
        self.engine.ticks()
        self.assertIs(lua.eval("running()"), False)
        self.assertEqual(host.eval("service.restartCount"), 1)
        lua.execute('assert(prefs:set("extraLights",false))')
        self.engine.ticks()
        self.assertEqual(host.eval("service.restartCount"), 0)

    def test_author_links_resolve_in_both_layouts(self):
        guides = [path.relative_to(ROOT).as_posix() for path in (ROOT / "docs/developers").rglob("*.md")]
        guides += ["README.md", "AGENTS.md", "docs/maintainers/README.md", "sdk/README.md"]
        self.assertFalse(any(n.startswith(("Mods/CaretakerKit/", "Voyage/", "docs/maintainers/")) for n in self.names))
        self.assertIn("SDK/CHANGELOG.md", self.names)
        self.assertIn("LICENSE", self.names)
        _, prototype = payload()
        for source in guides:
            for layout in ("source", "prototype", "sdk"):
                packaged = layout != "source"
                layout_root = self.root if packaged else ROOT
                name = source.replace("sdk/", "SDK/", 1) if packaged and source.startswith("sdk/") else source
                if layout == "sdk" and name in {"AGENTS.md", "docs/maintainers/README.md"}:
                    continue
                def read(path):
                    if layout == "prototype":
                        return prototype[path].decode("utf-8")
                    return (layout_root / path).read_text(encoding="utf-8")
                content = read(name)
                for link in re.findall(r"\]\(([^) ]+)\)", content):
                    if "://" in link:
                        continue
                    path, _, fragment = link.partition("#")
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
                    with self.subTest(name=name, link=link, layout=layout):
                        if layout == "prototype":
                            self.assertIn(target, prototype)
                        elif layout == "sdk":
                            self.assertIn(target, self.names)
                        else:
                            self.assertTrue((layout_root / target).is_file(), target)
                        if fragment:
                            linked = read(target)
                            headings = re.findall(r"^#+ (.+)$", linked, re.M)
                            slugs = [re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in headings]
                            self.assertIn(fragment, slugs)

    def test_developer_guides_identify_the_packaged_sdk(self):
        manifest = json.loads((self.root / "BUILDINFO.json").read_text(encoding="utf-8"))
        sdk = manifest["clientVersion"]
        for name in ("SDK/README.md", "docs/developers/README.md", "docs/developers/api.md",
                     "docs/developers/ai-integration.md"):
            text = (self.root / name).read_text(encoding="utf-8").replace("**", "")
            self.assertIn(f"SDK {sdk}", text, name)
        quick_start = (self.root / "docs/developers/quick-start.md").read_text(encoding="utf-8")
        self.assertIn(f"CaretakerKit-SDK-{sdk}.zip", quick_start)
