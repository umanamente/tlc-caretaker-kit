"""Run the author examples from the assembled developer archive."""
import json
from pathlib import Path
import posixpath
import re
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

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

    def test_beacon_ini_host_edit_restart_and_unload(self):
        ini = self.profile / "CaretakerKit-BeaconLog-example.ini"
        ini.write_bytes((self.examples / "before.ini").read_bytes())
        beacon = self.sandbox("BeaconLog")
        beacon.execute('dofile(scripts .. "/main.lua")')
        self.engine.ticks()
        beacon.execute("press(Key.F10)")
        self.engine.ticks()
        host = self.engine.host(features="actions.1.register,bindings.1.route,ui.1.registerPage,settings.1.define,settings.2.fields")
        self.engine.ticks()
        host.execute("""
            local client = service.clients["example.beacon-log"]
            local group = client.settings.display
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                {showRange="false", radius="50"}, function(status) receipt=status end))
        """)
        self.engine.ticks()
        self.assertEqual(host.globals().receipt, "ok")
        self.assertEqual(ini.read_bytes(), (self.examples / "after.ini").read_bytes())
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
        setup, json_group, ini_group = re.findall(r"```lua\n(.+?)\n```", readme, re.DOTALL)
        for name, group in (("json", json_group), ("ini", ini_group)):
            with self.subTest(storage=name):
                self.engine = Engine()
                lua = self.sandbox("BeaconLog")
                lua.execute(setup + "\n" + group)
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
                    self.assertIn("ShowRange=true", (self.profile / "BeaconLog.ini").read_text())
                lua.execute("ModRef.OnUnload()")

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
