"""Real pointer input against the HTML emitted by Lua. Requires Chromium and playwright."""

import re
import unittest
from urllib.parse import unquote

import test_wheel_view as view_fixture

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and view_fixture.chromium_binary(), "requires Chromium and playwright")
class WheelDragPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(executable_path=view_fixture.chromium_binary())
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        fixture = view_fixture.WheelViewTests()
        fixture.setUp()
        self.lua = fixture.lua
        self.lua.globals().scripts_dir = view_fixture.VIEW.parents[1].as_posix()
        self.lua.execute("""
            package.path = scripts_dir .. '/?.lua;' .. package.path
            package.loaded['caretakerkit.wheel_view'] = View
            require('caretakerkit.locale').language = 'ru'
            Settings = require('caretakerkit.wheel_settings')
            Layout = require('caretakerkit.wheel_layout')
            function openSettings(size)
                local previous = {size=size, ['slot.1']='demo/paint', ['slot.2']='demo/net',
                    ['color.1']='#314151', ['color.2']='#634626'}
                saves = 0
                layout = Layout.new(function() return previous end, function(values)
                    saves=saves+1; saved=values; return true
                end)
                service.actions = {
                    ['demo/paint']={quick=true,label='Paint',quickStyle={
                        text='PM',background='#214847',foreground='#B4EEDF'}},
                    ['demo/net']={quick=true,label='Network',quickStyle={text='NET'}}}
                service.actionOrder = {'demo/paint','demo/net'}
                service.wheelLayout = layout
                assert(layout:sync(service.actions,service.actionOrder))
                menu.service = service
                menu._showMods = function() closed = true end
                closed = false
                view = mount({mode='settings',width=932,height=780})
                state = {frameworkView=view,modelRevision=service.modelRevision,layoutRevision=layout.revision}
                view.browser.ExecuteJavascript = function(_,script) scripts[#scripts+1]=script end
                view:pump()
            end
        """)

    def pump(self, page):
        # Deliver browser acknowledgements, then any authoritative model update.
        for _ in range(3):
            self.lua.globals().view.browser.title = page.title()
            self.lua.execute("scripts={}; Settings.pump(menu,state)")
            for script in self.lua.globals().scripts.values():
                page.evaluate(script)

    @staticmethod
    def sector_point(page, index):
        return page.locator(".ck-wheel").evaluate("""(wheel, i) => {
            const bounds=wheel.viewBox.baseVal, count=wheel.querySelectorAll('[data-cell]').length;
            const angle=(i-1)*2*Math.PI/count;
            const pt=new DOMPoint(bounds.width/2+100*Math.sin(angle),bounds.height/2-100*Math.cos(angle))
                .matrixTransform(wheel.getScreenCTM());
            return [pt.x,pt.y];
        }""", index)

    def test_quick_action_editor_uses_selected_game_language(self):
        page = self.browser.new_page(viewport={"width": 932, "height": 780})
        self.addCleanup(page.close)
        for language, heading, add in (("en", "Quick actions", "Add page"), ("ru", "Быстрые действия", "Добавить страницу")):
            with self.subTest(language=language):
                self.lua.eval("require('caretakerkit.locale')").language = language
                self.lua.globals().openSettings(8)
                page.set_content(self.lua.globals().view.browser.html)
                self.assertEqual(language, page.locator("html").get_attribute("lang"))
                self.assertEqual(heading, page.locator("#ck-heading").inner_text())
                self.assertTrue(page.get_by_role("button", name=add, exact=True).is_visible())

    def test_named_set_and_list_render_with_authoritative_paged_slot_order(self):
        self.lua.globals().openSettings(8)
        page = self.browser.new_page(viewport={"width": 932, "height": 780})
        self.addCleanup(page.close)
        page.set_content(self.lua.globals().view.browser.html)
        self.pump(page)
        page.get_by_role("textbox", name="Название набора").fill("Палуба")
        page.get_by_role("button", name="Создать набор").click()
        self.pump(page)
        page.get_by_role("button", name="Добавить страницу").click()
        self.pump(page)
        self.assertEqual(page.get_by_role("combobox", name="Активный набор").input_value(), "2")
        self.assertEqual(page.get_by_role("combobox", name="Страница раскладки").input_value(), "2")
        page.get_by_role("combobox", name="В игре").select_option("list")
        self.pump(page)
        page.locator(".ck-ok").click()
        self.pump(page)
        self.lua.execute("""
            assert(closed and layout.presentation=="list" and layout.activeSet==2)
            layout:choosePage(2)
            layout:assign(3,"demo/net")
            layout:assign(8,"demo/paint")
            hud=mount({width=600,height=308})
            hud:setPage(2)
            hud:pump()
        """)
        hud = self.browser.new_page(viewport={"width": 600, "height": 308})
        self.addCleanup(hud.close)
        hud.set_content(self.lua.globals().hud.browser.html)
        expect(hud).to_have_title(re.compile(r"^CKL\|"))
        self.assertEqual(hud.locator(".ck-pages b").inner_text(), "2 / 2")
        self.assertEqual(hud.locator("[data-list-slot]").evaluate_all(
            "rows=>rows.map(row=>row.dataset.listSlot)"), ["3", "8"])
        self.lua.globals().geometry = hud.title()
        self.lua.execute("""
            assert(hud:_hudGeometry(geometry))
            local row=hud.listRects[8]
            assert(hud:hit((row[1]+row[3])/2-300,(row[2]+row[4])/2-154,"sector")==8)
            hud:setPage(1)
            assert(not hud:_hudGeometry(geometry) and not hud.boardRadius)
        """)

    def test_cancel_and_escape_leave_the_editor_from_any_focus(self):
        def click_cancel(page):
            page.locator(".ck-transaction button").nth(1).click()
        def escape_after_empty_click(page):
            page.mouse.click(4, 400)
            self.assertTrue(page.evaluate("document.activeElement === document.body"))
            page.keyboard.press("Escape")
        def cancel_after_editing(page):
            name = page.get_by_role("textbox", name="Название набора")
            name.fill("")
            name.press_sequentially("a b")
            self.assertEqual(name.input_value(), "a b")
            name.press("Enter")
            page.mouse.click(4, 400)
            page.locator("[data-size='12']").press("Space")
            self.pump(page)
            self.assertEqual(self.lua.globals().view.draft.size, 12)
            click_cancel(page)
        for leave in (click_cancel, escape_after_empty_click, cancel_after_editing):
            for width, height in ((932, 780), (1824, 994), (700, 586)):
                with self.subTest(leave=leave.__name__, width=width):
                    self.lua.globals().openSettings(8)
                    page = self.browser.new_page(viewport={"width": width, "height": height})
                    try:
                        page.set_content(self.lua.globals().view.browser.html)
                        self.pump(page)
                        page.evaluate("""() => { window.leaked = []; for (const type of ["keydown","keyup"])
                            addEventListener(type,e => { if (!e.defaultPrevented && [" ","Enter","Escape"].includes(e.key)) leaked.push(e.key); }); }""")
                        leave(page)
                        self.assertEqual(page.evaluate("leaked"), [])
                        self.pump(page)
                        self.assertTrue(self.lua.globals().closed)
                        self.assertEqual(self.lua.globals().saves, 0)
                    finally:
                        page.close()

    def test_preview_is_reversible_and_only_ok_persists_the_transfer(self):
        for size, width, height in ((4, 699, 585), (8, 932, 780), (12, 1165, 975)):
            with self.subTest(size=size):
                self.lua.globals().openSettings(size)
                page = self.browser.new_page(viewport={"width": width, "height": height})
                try:
                    self.exercise_preview(page, size)
                finally:
                    page.close()

    def test_tray_highlights_only_when_it_can_accept_the_drag(self):
        self.lua.globals().openSettings(8)
        page = self.browser.new_page(viewport={"width": 932, "height": 780})
        self.addCleanup(page.close)
        page.set_content(self.lua.globals().view.browser.html)
        tray = page.locator(".ck-tray")
        tray.wait_for(state="visible")
        self.pump(page)

        ready = page.locator(".ck-tray[data-drop-ready]")
        target = page.locator(".ck-tray[data-drop]")
        hint = tray.locator(".ck-tray-return")
        original_bounds = tray.bounding_box()
        drop_point = (original_bounds["x"] + original_bounds["width"] - 10,
                      original_bounds["y"] + original_bounds["height"] - 10)
        animation = "e=>getComputedStyle(e).animationName"
        border = "e=>getComputedStyle(e).borderTopColor"
        idle_border = tray.evaluate(border)
        source = self.sector_point(page, 1)
        occupied = self.sector_point(page, 2)

        page.mouse.move(*source)
        page.mouse.down()
        self.assertEqual(ready.count(), 0)
        page.mouse.move(*occupied)
        self.assertTrue(hint.is_visible())
        self.assertEqual(ready.count(), 1)
        self.assertEqual(target.count(), 0)
        self.assertEqual(tray.evaluate(animation), "ck-tray-border")
        self.assertEqual(tray.bounding_box(), original_bounds)
        colors = tray.evaluate("""e=>{
            const animation=e.getAnimations()[0];
            animation.pause();
            animation.currentTime=0;
            const first=getComputedStyle(e).borderTopColor;
            animation.currentTime=1250;
            return [first,getComputedStyle(e).borderTopColor];
        }""")
        self.assertNotEqual(colors[0], idle_border)
        self.assertNotEqual(colors[0], colors[1])

        page.mouse.move(*drop_point)
        self.assertEqual(target.count(), 1)
        self.assertEqual(tray.evaluate(animation), "none")
        self.assertFalse(hint.is_visible())
        self.assertEqual(tray.locator(".ck-tray-preview .ck-chip-name").text_content(), "Paint")
        self.assertEqual(self.lua.globals().saves, 0)
        page.mouse.move(*occupied)
        self.assertEqual(target.count(), 0)
        self.assertTrue(hint.is_visible())
        page.keyboard.press("Escape")
        page.mouse.up()
        self.assertEqual(ready.count(), 0)
        self.assertFalse(hint.is_visible())
        self.assertEqual(tray.evaluate(border), idle_border)

        page.emulate_media(reduced_motion="reduce")
        page.mouse.move(*source)
        page.mouse.down()
        page.mouse.move(*drop_point)
        self.assertEqual(target.count(), 1)
        page.mouse.move(*occupied)
        self.assertTrue(hint.is_visible())
        self.assertEqual(tray.evaluate(animation), "none")
        self.assertNotEqual(tray.evaluate(border), idle_border)
        page.mouse.move(*drop_point)
        page.mouse.up()
        self.pump(page)
        self.assertEqual(self.lua.globals().saves, 0)
        self.assertIsNone(self.lua.globals().view.draft.slots[1])
        self.assertEqual(ready.count(), 0)
        self.assertEqual(target.count(), 0)

        card = tray.locator('[data-tray-action="demo/paint"]')
        card.hover()
        page.mouse.down()
        page.mouse.move(*source)
        self.assertTrue(page.locator(".ck-drag-ghost").is_visible())
        self.assertEqual(ready.count(), 0)
        self.assertEqual(tray.evaluate(border), idle_border)
        page.mouse.up()
        self.pump(page)
        self.assertEqual(self.lua.globals().view.draft.slots[1], "demo/paint")
        self.assertEqual(self.lua.globals().saves, 0)

    def exercise_preview(self, page, size):
        page.set_content(self.lua.globals().view.browser.html)
        page.locator(".ck-tray").wait_for(state="visible")
        self.pump(page)
        source = page.locator('[data-cell="1"]')
        occupied = page.locator('[data-cell="2"]')
        last = page.locator(f'[data-cell="{size}"]')
        original = self.lua.globals().layout.revision

        for cancel in (True, False):
            page.mouse.move(*self.sector_point(page, 1))
            page.mouse.down()
            page.mouse.move(*self.sector_point(page, 2), steps=5)
            self.pump(page)
            self.assertAlmostEqual(float(source.evaluate("e=>getComputedStyle(e).fillOpacity")), .32)
            outline = page.locator(".ck-wheel [data-source-outline]")
            self.assertNotEqual(outline.evaluate("e=>getComputedStyle(e).strokeDasharray"), "none")
            badge = page.locator(".ck-drag-ghost")
            self.assertTrue(badge.is_visible())
            self.assertEqual(badge.locator(".ck-chip-mark").text_content(), "PM")
            self.assertEqual(badge.locator(".ck-chip-name").text_content(), "Paint")
            self.assertEqual(occupied.get_attribute("fill").upper(), "#634626")
            self.assertEqual(page.locator('[data-label="2"] text').text_content(), "Paint")
            self.assertEqual(page.locator('[data-mark="2"]').text_content(), "PM")

            page.mouse.move(*self.sector_point(page, size), steps=5)
            self.pump(page)
            self.assertEqual(page.locator('[data-label="2"] text').text_content(), "Network")
            self.assertEqual(last.get_attribute("fill").upper(), "#214847")
            self.assertEqual(page.locator(f'[data-mark="{size}"]').get_attribute("fill").upper(), "#B4EEDF")
            self.assertEqual(page.locator(f'[data-label="{size}"] text').text_content(), "Paint")
            self.assertEqual((self.lua.globals().saves, self.lua.globals().layout.revision), (0, original))
            self.assertEqual([unquote(x) for x in page.title().split("|")[-3:]], ["1", str(size), "demo/paint"])

            if cancel:
                page.keyboard.press("Escape")
            page.mouse.up()
            self.pump(page)
            self.assertFalse(badge.is_visible())
            self.assertEqual(outline.count(), 0)
            if cancel:
                self.assertEqual(self.lua.globals().saves, 0)
                self.assertEqual(page.locator(f'[data-label="{size}"]').count(), 0)
                self.assertEqual(self.lua.globals().layout.slots[1], "demo/paint")
            else:
                self.assertEqual(self.lua.globals().saves, 0)
                self.assertEqual(self.lua.globals().view.draft.slots[size], "demo/paint")
                self.assertIn("назначения", page.locator(".ck-dirty").text_content())
        self.assertEqual(self.lua.globals().saves, 0)
        page.locator(".ck-ok").click()
        self.pump(page)
        self.assertTrue(self.lua.globals().closed)
        self.assertEqual(self.lua.globals().saves, 1)
        self.assertEqual(self.lua.globals().saved[f"set.1.1.slot.{size}"], "demo/paint")
        self.assertIsNone(self.lua.globals().saved["set.1.1.slot.1"])
