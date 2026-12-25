import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_prototype import CLIENT, ROOT, Engine, payload
from test_wheel_view import chromium_binary

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
<rect x="3" y="3" width="18" height="18" rx="4" fill="#50e0c1"/>
<script>window.parent.ckSvgExecuted = true; alert("SVG script")</script>
<image href="https://example.invalid/embedded.png" width="5" height="5"/>
</svg>"""
INVALID_SVG = '<svg xmlns="http://www.w3.org/2000/svg"><g'
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a6p0AAAAASUVORK5CYII="
)
FEATURES = "actions.1.register,ui.1.registerPage,ui.1.modIcons"
HOST_PREFIX = "Mods/CaretakerKit/"


class ModIconFixture:
    def setUp(self):
        self.engine = Engine()
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)

    def consumer(self, id):
        root = self.root / id
        sdk = root / "Scripts" / "CaretakerKitClient.lua"
        sdk.parent.mkdir(parents=True)
        sdk.write_text(CLIENT, encoding="utf-8")
        lua = self.engine.sandbox()
        lua.globals().sdk_path = sdk.as_posix()
        lua.globals().mod_id = id
        lua.execute('''
            local sdk = dofile(sdk_path)
            mod = assert(sdk.connect({modId=mod_id, modVersion="1.0.0"}))
            local action = assert(mod.actions.register("open", {label="Open", run=function() end}))
            assert(mod.ui.registerPage("main", {label=mod_id, buttons={action}}))
        ''')
        return lua, root


class ModIconTest(ModIconFixture, unittest.TestCase):
    def test_preset_local_images_and_older_host(self):
        old_host = self.engine.host(features="actions.1.register,ui.1.registerPage")
        lua, root = self.consumer("test.icon")
        (root / "icon.svg").write_text("<?xml version=\"1.0\"?>\n<!-- local icon -->\n" + SVG, encoding="utf-8")
        (root / "icon.png").write_bytes(PNG)
        (root / "large.svg").write_text(SVG + " " * 8192, encoding="utf-8")
        (root / "wrong.svg").write_text("<html></html>", encoding="utf-8")
        lua.execute('assert(mod.ui.setIcon("navigation"))')
        self.engine.ticks()
        self.assertIsNone(old_host.eval('service.clients["test.icon"].icon'))
        self.assertIsNotNone(old_host.eval('service.actions["test.icon/open"]'))
        self.engine.stop_host(old_host)

        host = self.engine.host(features=FEATURES)
        self.engine.ticks()
        self.assertEqual(host.eval('service.clients["test.icon"].icon.preset'), "navigation")
        key = "CaretakerKit/1/mod-icon/test.icon"
        self.assertNotIn(key, self.engine.shared)

        lua.execute('assert(mod.ui.setIcon({file="icon.svg"}))')
        self.engine.ticks()
        icon = host.eval('service.clients["test.icon"].icon.src')
        self.assertTrue(icon.startswith("data:image/svg+xml;base64,"))
        self.assertEqual(base64.b64decode(icon.split(",", 1)[1]), (root / "icon.svg").read_bytes())
        self.assertNotIn(icon, self.engine.shared["CaretakerKit/1/client/test.icon"])

        for file, reason in (("../outside.svg", "invalid_image_path"), ("missing.svg", "image_file_unavailable"),
                             ("large.svg", "invalid_image_size"), ("wrong.svg", "invalid_mod_icon"),
                             ("https://example.invalid/icon.svg", "invalid_image_path")):
            lua.globals().bad_file = file
            self.assertEqual(lua.eval('function() return mod.ui.setIcon({file=bad_file}) end')(), (None, reason))
        self.engine.ticks()
        self.assertEqual(host.eval('service.clients["test.icon"].icon.src'), icon)

        lua.execute('assert(mod.ui.setIcon({file="icon.png"}))')
        self.engine.ticks()
        self.assertTrue(host.eval('service.clients["test.icon"].icon.src').startswith("data:image/png;"))
        lua.execute("assert(mod.ui.setIcon(nil))")
        self.engine.ticks()
        self.assertIsNone(host.eval('service.clients["test.icon"].icon'))
        self.assertEqual(self.engine.shared[key], "")

    def test_payload_catalog_uses_the_same_icons_as_the_preview(self):
        _, files = payload()
        source = json.loads(files[HOST_PREFIX + "UI/mod_icons.json"])
        preview = files["SDK/CaretakerKit-IconCatalog.html"].decode("utf-8")
        for id, icon in source.items():
            self.assertIn(f"<code>{id}</code>", preview)
            self.assertIn(f'd="{icon["path"]}"', preview)


@unittest.skipUnless(sync_playwright and chromium_binary(), "requires Chromium and Playwright")
class ModIconBrowserTest(ModIconFixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(executable_path=chromium_binary())
        cls.addClassCleanup(cls.browser.close)

    def test_settings_html_renders_icons_and_uses_ring_fallback(self):
        host = self.engine.host(features=FEATURES)
        catalogue, _ = self.consumer("catalogue")
        catalogue.execute('assert(mod.ui.setIcon("inventory"))')
        custom, custom_root = self.consumer("custom")
        wide_svg = SVG.replace('width="24" height="24" viewBox="0 0 24 24"',
                               'width="320" height="24" viewBox="0 0 320 24"')
        (custom_root / "icon.svg").write_text(wide_svg, encoding="utf-8")
        custom.execute('assert(mod.ui.setIcon({file="icon.svg"}))')
        broken, broken_root = self.consumer("broken")
        (broken_root / "icon.svg").write_text(INVALID_SVG, encoding="utf-8")
        broken.execute('assert(mod.ui.setIcon({file="icon.svg"}))')
        raster, raster_root = self.consumer("raster")
        (raster_root / "icon.png").write_bytes(PNG)
        raster.execute('assert(mod.ui.setIcon({file="icon.png"}))')
        self.consumer("plain")
        unknown, _ = self.consumer("unknown")
        unknown.execute('assert(mod.ui.setIcon("not_in_catalogue"))')
        self.engine.ticks()

        _, files = payload()
        for name, contents in files.items():
            if name.startswith(HOST_PREFIX):
                output = self.root / name
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(contents)
        host.globals().view_path = str(self.root / HOST_PREFIX / "Scripts/caretakerkit/mod_settings.lua")
        host.execute('''
            local View = dofile(view_path)
            local noop = function() end
            local browser = {
                IsValid=function() return true end,
                GetTitleText=function(self) return self.title end,
                SetVisibility=noop, SetUserFocus=noop,
                LoadString=function(self,html) document=html; self.title="CKM|ready" end,
                ExecuteJavascript=function(_,script) update=script end,
            }
            StaticConstructObject=function() return browser end
            EObjectFlags={RF_Transient=0}
            local canvas={SetVisibility=noop,AddChildToCanvas=function()
                return {SetAnchors=noop,SetOffsets=noop,SetZOrder=noop}
            end}
            local menu, screen = {serial=0,service=service,_object=function() return canvas end,log=noop}, {name="title"}
            function openSettings(language)
                require("caretakerkit.locale").language = language
                View.open(menu,screen,canvas)
                browser.title="CKM:browser"
                screen.modsView:pump(menu,screen) -- The first pass only lets the menu show progress.
                screen.modsView:pump(menu,screen)
                startupUrl=browser.InitialURL
                screen.modsView:pump(menu,screen)
                assert(screen.modsView.ready)
            end
        ''')
        for language, preview in (("en", "wheel-preview"), ("ru", "wheel-preview-ru"), ("en", "wheel-preview")):
            host.globals().openSettings(language)
            document = host.globals().document
            expected = base64.b64encode((ROOT / "src/CaretakerKit/UI" / f"{preview}.webp").read_bytes()).decode("ascii")
            self.assertIn(f'<html lang="{language}">', document)
            self.assertIn(f'window.ckWheelPreview="data:image/webp;base64,{expected}"', document)
        page = self.browser.new_page(viewport={"width": 1180, "height": 740})
        self.addCleanup(page.close)
        requests, dialogs = [], []
        page.on("request", lambda request: requests.append(request.url))
        page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
        page.goto(host.globals().startupUrl)
        self.assertEqual(page.title(), "CKM:browser")
        page.goto("about:blank")
        page.set_content(host.globals().document)
        self.assertEqual(page.title(), "CKM|ready")
        page.evaluate(host.globals().update)
        catalogue_row = page.get_by_role("button", name="catalogue", exact=True)
        plain_row = page.get_by_role("button", name="plain", exact=True)
        self.assertEqual(catalogue_row.locator("svg.mod-icon path").count(), 1)
        page.wait_for_function('''() => {
            const img = document.querySelector("#mod-custom img");
            return img?.naturalWidth === 320 && img.naturalHeight === 24;
        }''')
        page.wait_for_function('document.querySelector("#mod-raster img")?.naturalWidth === 1')
        page.locator("#mod-broken .mod-icon").wait_for(state="detached")
        self.assertFalse(any("example.invalid" in url for url in requests))
        self.assertFalse(dialogs)
        self.assertIsNone(page.evaluate("window.ckSvgExecuted"))
        for width, icon_size in ((1180, 22), (700, 20)):
            page.set_viewport_size({"width": width, "height": 740})
            label_insets, label_positions = [], []
            for name in ("plain", "unknown", "broken", "custom", "catalogue", "raster", "Caretaker Kit"):
                row = page.get_by_role("button", name=name, exact=True)
                marker = row.locator(".mod-icon")
                fallback = name in ("plain", "unknown", "broken")
                self.assertEqual(marker.count(), 0 if fallback else 1)
                slot_node = row.locator(".mod-icon-slot")
                slot = slot_node.bounding_box()
                self.assertAlmostEqual(slot["width"], icon_size)
                self.assertAlmostEqual(slot["height"], icon_size)
                ring = slot_node.evaluate('''slot => {
                    const {content, width, height, borderTopWidth, borderTopStyle, borderTopLeftRadius} =
                        getComputedStyle(slot, "::before");
                    return [content, width, height, borderTopWidth, borderTopStyle, borderTopLeftRadius];
                }''')
                if fallback:
                    self.assertEqual(ring, ['""', "8px", "8px", "1px", "solid", "50%"])
                else:
                    self.assertEqual(ring[0], "none")
                    image_box = marker.bounding_box()
                    self.assertLessEqual(image_box["width"], icon_size)
                    self.assertLessEqual(image_box["height"], icon_size)
                    if name in ("custom", "raster"):
                        self.assertEqual(marker.evaluate("img => getComputedStyle(img).objectFit"), "contain")
                box = row.bounding_box()
                label = row.locator(".mod-label").bounding_box()
                label_insets.append(label["x"] - box["x"])
                label_positions.append(label["x"])
                self.assertLess(abs(box["y"] + box["height"] / 2 - label["y"] - label["height"] / 2), 1)
            self.assertLess(max(label_insets) - min(label_insets), 1)
            if width == 1180:
                self.assertLess(max(label_positions) - min(label_positions), 1)
        plain_row.click()
        self.assertEqual(page.locator("#mod-title").inner_text(), "plain")
        self.assertTrue(plain_row.locator(".mod-icon-slot").evaluate('''slot =>
            getComputedStyle(slot, "::before").color === getComputedStyle(slot).color
        '''))
