"""Browser form regression tests. Requires Chromium and Playwright."""
import json
import unittest
from urllib.parse import unquote

from test_prototype import CLIENT, ROOT, Engine, payload
from test_wheel_view import chromium_binary

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and chromium_binary(), "requires Chromium and Playwright")
class PreferencesBrowserTest(unittest.TestCase):
    def test_theme_switch_is_live_and_failure_reverts_without_losing_edits(self):
        page = self.open_page()
        page.set_default_timeout(3000)
        for file in ("mods.css", "game_input.css", "mod_list.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + file].decode())
        group = dict(id="demo/a",mod="demo",label="Demo",status="ready",version="1.1.1",
                     fields=[dict(id="demo/a/toggle",label="Power",type="boolean",value=False,defaultValue=False)])
        model = dict(actions=[],preferences=[group],initialMod="demo",visibility={})
        page.evaluate("m=>ckModsUpdate(m)",model)
        page.get_by_role("switch",name="Power").click()
        page.locator("#mod-_caretakerkit").click()
        self.assertEqual(page.locator("html").get_attribute("data-theme"),"classic")
        self.assertEqual(page.locator(".theme-choice").count(),5)
        page.evaluate("window.picker=document.getElementById('kit-language')")
        for seq, (id_,ink) in enumerate([("midnight","#f2f2f6"),("ocean","#e6f5ff"),("industrial","#fff0dd"),
                                           ("contrast","#fff"),("classic","#f3efdf"),("ocean","#e6f5ff")],1):
            page.locator("#theme-"+id_).click()
            self.assertEqual(page.title(),f"CKM|{seq}|theme||{id_}")
            self.assertEqual(page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--ink').trim()"),ink)
            self.assertTrue(page.evaluate("picker===document.getElementById('kit-language')"))
            page.evaluate("n=>ckModsResult(n,n!==6,'')",seq)
        self.assertEqual(page.locator("html").get_attribute("data-theme"),"classic")
        self.assertEqual(page.locator("#theme-classic").get_attribute("aria-pressed"),"true")
        preview = page.locator(".row:has(#kit-highlights) .word")
        self.assertEqual(preview.all_text_contents(),["RMB","BOOST","+50%"])
        for seq in (7,8):
            page.locator("#kit-highlights").click()
            self.assertEqual(page.title(),f"CKM|{seq}|highlights||0")
            self.assertEqual(preview.count(),0)
            page.evaluate("n=>ckModsResult(n,n===8,'')",seq)
            self.assertEqual(preview.count(),3 if seq==7 else 0)
        page.locator("#mod-demo").click()
        self.assertTrue(page.get_by_role("switch",name="Power").is_checked())

    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(executable_path=chromium_binary())
        cls.addClassCleanup(cls.browser.close)
        _, cls.package = payload()

    def open_page(self, language="ru"):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        prefix = "Mods/CaretakerKit/UI/"
        page.set_content(self.package[prefix + "mods.html"].decode())
        page.evaluate("language => document.documentElement.lang = language", language)
        host = Engine().sandbox()
        locale = host.eval('require("caretakerkit.locale")')[0]
        locale.language = language
        page.add_script_tag(content=locale.browserScript() + self.package[prefix + "localization.js"].decode())
        page.evaluate("categories => { window.ckModCategories = categories }", json.loads(self.package[prefix + "mod_categories.json"]))
        page.add_script_tag(content=self.package[prefix + "game_keys.js"].decode())
        page.add_script_tag(content=self.package[prefix + "shortcut.js"].decode())
        page.add_script_tag(content=self.package[prefix + "mod_list.js"].decode())
        page.add_script_tag(content=self.package[prefix + "mods.js"].decode())
        return page

    def test_restart_review_preserves_drafts_and_restores_multiple_mods_on_ok(self):
        page = self.open_page()
        page.set_default_timeout(2500)
        page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/mods.css"].decode())
        page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/game_input.css"].decode())
        group = dict(id="demo/a",mod="demo",label="Display",modName="Demo",status="ready",version="1.2.3",
                     fields=[dict(id="demo/a/night",label="Night",type="boolean",value=True,defaultValue=True,
                                  restart=True,restartFrom="false",tags="debug"),
                             dict(id="demo/a/mode",label="Mode",type="enum",value="low",defaultValue="low",
                                  restart=True,restartFrom="high",options=[dict(id="low",label="Low"),dict(id="high",label="High")]),
                             dict(id="demo/a/live",label="Live",type="boolean",value=False,defaultValue=False)])
        second = dict(id="other/b",mod="other",label="More",status="ready",version="4.5.6",
                      fields=[dict(id="other/b/name",label="<Name>",type="string",value="abc",defaultValue="abc",
                                   restart=True,restartFrom="")])
        model = dict(actions=[],preferences=[group,second],initialMod="demo",visibility={})
        page.evaluate("m => ckModsUpdate(m)",model)
        notice = page.locator("#restart-notice")
        self.assertEqual(notice.locator(".restart-count").inner_text(),"3")
        self.assertFalse(page.get_by_role("switch",name="Night").count())
        page.get_by_role("switch",name="Live").click()
        notice.click()
        self.assertEqual(page.locator(".restart-before").all_text_contents(),["Выкл.","High",'""'])
        self.assertEqual(page.locator(".restart-after").all_text_contents(),["Вкл.","Low","abc"])
        self.assertEqual(page.locator(".restart-group").all_text_contents(),["Demo · Display", "More"])
        page.locator(".restart-jump").first.click()
        self.assertTrue(page.get_by_role("switch",name="Night").evaluate("n=>n===document.activeElement"))
        self.assertTrue(page.get_by_role("switch",name="Live").is_checked())
        self.assertFalse(page.locator(".field-filters input").first.is_checked())
        notice.click()
        page.locator(".restart-one").first.click()
        self.assertTrue(page.locator(".restart-one").first.is_disabled())
        self.assertEqual(notice.locator(".restart-count").inner_text(),"3")
        page.keyboard.press("Escape")
        self.assertFalse(page.locator(".restart-jump").count())
        self.assertEqual(page.title(),"CKM|ready")
        notice.click()
        page.locator("#restore-startup").click()
        self.assertTrue(page.locator("#restore-startup").is_disabled())
        page.locator("#defaults").click()
        self.assertTrue(page.locator("#restore-startup").is_enabled())
        self.assertEqual(notice.locator(".restart-count").inner_text(),"3")
        page.locator("#mod-demo").click()
        page.get_by_role("switch",name="Live").click()
        notice.click()
        page.locator("#restore-startup").click()
        page.locator("#apply").click()
        self.assertEqual(set(unquote(page.title().split("|")[-1]).split(",")),{
            "demo/a/night:1.2.3:false","demo/a/mode:1.2.3:high","other/b/name:4.5.6:","demo/a/live:1.2.3:true"})
        self.assertTrue(notice.is_disabled())
        page.evaluate('ckModsResult(1,false,"Failed")')
        self.assertEqual(notice.locator(".restart-count").inner_text(),"3")
        self.assertTrue(page.locator("#apply").is_enabled())
        for field in group["fields"][:2]:
            field["value"] = False if field["type"] == "boolean" else "high"
            field["restartFrom"] = None
        page.evaluate("m => ckModsUpdate(m)",model)
        self.assertEqual(notice.locator(".restart-count").inner_text(),"1")
        second["fields"][0].update(value="",restartFrom=None)
        page.evaluate("m => ckModsUpdate(m)",model)
        self.assertTrue(notice.is_hidden())
        self.assertTrue(page.get_by_role("switch",name="Live").is_checked())

    def test_restart_entry_to_browser_to_sdk_and_back(self):
        engine = Engine()
        host = engine.host(features="settings.1.define,settings.2.fields")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute("""
            mod=assert(sdk.connect({modId="test",modName="Test",modVersion="1.0.0"}))
            saved={radius=35}
            prefs=assert(mod.settings.define("group",{label="Range",storage={
                read=function() return saved end,
                apply=function(delta) saved.radius=delta.radius;return true end
            },fields={{id="radius",type="number",unit="meter",default=50,label="Radius",restart=true}}}))
        """)
        engine.ticks()
        host.execute("""
            local Settings=require("caretakerkit.mod_settings")
            menu={service=service,_close=function() closed=true end}
            screen={name="title",showRestarts=true}
            view=setmetatable({browser={ExecuteJavascript=function(_,js) last=js end}},Settings)
            function update() view:update(menu,screen); return last end
        """)
        lua.execute('assert(prefs:set("radius",50))')
        engine.ticks()
        page = self.open_page("en")
        page.set_default_timeout(2500)
        page.evaluate(host.globals().update())
        self.assertEqual(page.locator("#mod-title").inner_text(),"After restart")
        self.assertEqual(page.locator(".restart-before").inner_text(),"35 m")
        self.assertEqual(page.locator(".restart-after").inner_text(),"50 m")
        page.locator("#restore-startup").click()
        self.assertEqual(lua.eval('prefs:get("radius")'),(50,"ready"))
        page.locator("#apply").click()
        _,seq,cmd,_,payload_text = page.title().split("|")
        self.assertEqual(cmd,"apply")
        host.globals().value = unquote(payload_text)
        host.execute(f'view:command(menu,screen,{int(seq)},"apply","",value); view:applyNext(menu,screen)')
        engine.ticks()
        host.execute("view:applyNext(menu,screen); view:applyNext(menu,screen)")
        self.assertTrue(host.globals().closed)
        self.assertEqual(lua.eval('prefs:get("radius")'),(35,"ready"))
        self.assertEqual(host.eval("service.restartCount"),0)
        page.evaluate(host.globals().update())
        self.assertTrue(page.locator("#restart-notice").is_hidden())

    def test_typed_slider_value_travels_from_the_browser_to_the_sdk(self):
        engine = Engine()
        host = engine.host(features="settings.1.define,settings.2.fields,settings.2.sliderInput")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute("""
            mod=assert(sdk.connect({modId="test",modName="Test",modVersion="1.0.0"}))
            prefs=assert(mod.settings.define("group",{label="Cabinet",storage="session",fields={{
                id="capacity",label="Capacity",unit="kg",valueType="integer",default=300,
                domain={kind="range",min=50,max=3000},
                ui={widget="slider",stops={50,100,200,300,500,1000,1500,3000},editable=true}}}}))
        """)
        engine.ticks()
        host.execute("""
            local Settings=require("caretakerkit.mod_settings")
            menu={service=service,_close=function() closed=true end}
            screen={name="title"}
            view=setmetatable({browser={ExecuteJavascript=function(_,js) last=js end}},Settings)
            function update() view:update(menu,screen); return last end
        """)
        page = self.open_page("en")
        page.set_default_timeout(2500)
        page.evaluate(host.globals().update())
        page.locator("#mod-test").click()
        self.assertEqual(page.locator(".field-tick").all_text_contents(),
                         ["50", "100", "200", "300", "500", "1000", "1500", "3000"])
        page.get_by_role("spinbutton", name="Capacity").fill("750")
        page.locator("#apply").click()
        _, seq, cmd, _, payload_text = page.title().split("|")
        self.assertEqual(cmd, "apply")
        host.globals().value = unquote(payload_text)
        host.execute(f'view:command(menu,screen,{int(seq)},"apply","",value); view:applyNext(menu,screen)')
        engine.ticks()
        self.assertEqual(lua.eval('prefs:get("capacity")'), (750, "ready"))

    def test_filter_icons_always_visible_and_counts_by_category(self):
        page = self.open_page("ru")
        def group(mod, specs):
            return dict(id=mod+"/config", mod=mod, label="Config", status="ready", version="1.1.1",
                        fields=[dict(id=mod+"/config/"+name, label=name, tags=tags, alwaysVisible=always,
                                     type="boolean", value=False, defaultValue=False) for name,tags,always in specs])
        groups = [group("sample", [("Pinned","debug",True),("Trace","debug,debug",False),
                                   ("Mixed","debug,cheat",False),("Cheat","cheat",False)]),
                  group("other",[("Other debug","debug",False)])]
        model = dict(actions=[], preferences=groups, compatibility=[], initialMod="sample", visibility={})
        def render(visibility):
            page.evaluate("m => ckModsUpdate(m)", dict(model,visibility=visibility))
        render({})
        self.assertTrue(page.get_by_role("switch",name="Pinned").is_visible())
        counters = page.locator(".hidden-count")
        self.assertEqual(counters.all_text_contents(), ["⚒Отладка 2","ϟЧиты 2"])
        self.assertEqual(page.locator(".hidden-settings > .hint").inner_text(),"Скрыто параметров")
        self.assertEqual(page.locator(".field-filters .field-tag").first.text_content(),
                         page.locator(".preference-row .field-tag").first.text_content())
        render({"debug":True})
        self.assertEqual(counters.all_text_contents(),["ϟЧиты 2"])
        render({"debug":True,"cheat":True})
        self.assertEqual(page.locator(".hidden-settings").count(),0)
        render({})
        page.locator("#mod-other").click()
        self.assertEqual(counters.all_text_contents(),["⚒Отладка 1"])

    def test_hotkeys_scan_progress_cancel_and_leave(self):
        page = self.open_page("ru")
        page.set_default_timeout(2500)
        for name in ("mods.css", "game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + name].decode())
        page.evaluate("ckModsUpdate({actions:[],preferences:[],visibility:{}})")
        bar = page.get_by_role("progressbar")
        self.assertEqual(page.title(), "CKM|ready")
        self.assertEqual(bar.count(), 0)
        page.locator("#section-external").click()
        self.assertEqual(page.title(), "CKM|1|hotkeys||")
        self.assertTrue(bar.is_visible())
        self.assertIsNone(bar.get_attribute("aria-valuenow"))
        page.evaluate("ckHotkeyProgress(0,null); ckModsResult(1,true,'')")
        cancel = page.locator("#cancel-hotkeys")
        cancel.focus()
        page.evaluate("ckHotkeyProgress(3,12)")
        self.assertEqual(bar.get_attribute("aria-valuenow"), "25")
        self.assertEqual(page.locator("#hotkey-progress-label").inner_text(), "Проверено файлов: 3 из 12 · 25%")
        self.assertTrue(cancel.evaluate("n=>n===document.activeElement"))
        cancel.click()
        self.assertEqual(page.title(), "CKM|2|hotkeys|cancel|")
        page.evaluate("ckExternalHotkeys([],[],false,0,true,'cancelled'); ckModsResult(2,true,'')")
        self.assertEqual(bar.count(), 0)
        self.assertTrue(page.get_by_text("Проверка отменена.").is_visible())
        self.assertFalse(page.get_by_text("Клавиши других модов не найдены.").count())
        page.locator("#refresh-hotkeys").click()
        self.assertEqual(page.title(), "CKM|3|hotkeys|refresh|")
        page.evaluate("ckHotkeyProgress(1,10); ckModsResult(3,true,'')")
        page.locator("#section-settings").click()
        self.assertEqual(page.title(), "CKM|4|hotkeys|leave|")
        self.assertEqual(bar.count(), 0)
        page.evaluate("ckModsResult(4,true,'')")
        page.locator("#section-external").click()
        page.evaluate("ckExternalHotkeys([['Mod',[['F9',null,'main.lua',1,[]]]]],[],false,0,true); ckModsResult(5,true,'')")
        page.locator("#section-settings").click()
        page.evaluate("ckModsResult(6,true,'')")
        page.locator("#section-external").click()
        self.assertEqual(bar.count(), 0)
        page.evaluate("ckModsResult(7,true,'')")
        page.locator("#refresh-hotkeys").click()
        page.evaluate("ckHotkeyProgress(1,7); ckModsResult(8,true,'')")
        self.assertTrue(bar.is_visible())
        self.assertTrue(page.get_by_text("F9", exact=True).is_visible())
        page.evaluate("ckExternalHotkeys([],[],false,0,true,'failed')")
        self.assertTrue(page.get_by_text("Не удалось проверить файлы.", exact=False).is_visible())
        self.assertTrue(page.locator("#refresh-hotkeys").is_enabled())

    def test_external_conflict_labels_visible_with_debug_off_and_on(self):
        page = self.open_page("ru")
        model = dict(actions=[], preferences=[], compatibility=[], visibility={})
        page.evaluate("m => ckModsUpdate(m)", model)
        tab = page.locator("#section-external")
        self.assertEqual(tab.locator(".field-tag").get_attribute("aria-label"), "Отладка")
        tab.click()
        groups = [["HumanBuilder", [["F9", "Open window", "Scripts/main.lua", 399,
                                    [["OrganizedCaretaker", ["Открыть меню мода"], "warn"]]]]],
                  ["OrganizedCaretaker", [["E", None, "Config.ini", 5, [[None, ["Interact"], "warn"]]],
                                          ["Escape", None, "Scripts/ui.lua", 8, [[None, ["Back"], "window"],
                                           ["HumanBuilder", [], "both"], ["Other", [], "unknown"]]],
                                          ["Shift+E", None, "Config.ini", 15, []]]]]
        page.evaluate("g => { ckExternalHotkeys(g, [], false, 2, true); ckModsResult(1, true, '') }", groups)
        self.assertEqual(page.locator(".hotkey-conflict kbd").all_text_contents(), ["F9", "E"])
        self.assertEqual(page.locator(".hotkey-peer").all_inner_texts(),
                         ["Конфликт с OrganizedCaretaker — Открыть меню мода", "Конфликт с игрой — Interact"])
        self.assertEqual(page.locator(".hotkey-toolbar [role=status]").inner_text(), "Сочетаний с конфликтами — 2")
        toggle = page.get_by_label("Показать все совпадения")
        toggle.check()
        self.assertEqual(page.locator(".hotkey-note").count(), 3)
        self.assertIn("если открыты оба окна", page.locator(".hotkey-note").nth(1).inner_text())
        self.assertEqual(page.locator(".hotkey-conflict kbd").all_text_contents(), ["F9", "E"])
        page.evaluate("g => ckExternalHotkeys(g, [], false, 2, true)", groups)
        self.assertTrue(toggle.is_checked())
        toggle.uncheck()
        self.assertEqual(page.locator(".hotkey-note").count(), 0)
        page.locator(".hotkey-conflict summary").first.click()
        page.evaluate("m => ckModsUpdate(m)", dict(model, visibility={"debug": True}))
        self.assertTrue(tab.is_visible())
        self.assertEqual(page.locator(".external-hotkey[open] code").inner_text(), "Scripts/main.lua:399")
        page.evaluate("() => ckExternalHotkeys([], [], false, 0, false)")
        self.assertTrue(page.get_by_text("Привязки игры недоступны.", exact=False).is_visible())

    def test_reset_slot_slider_stops_and_language_preview_keep_drafts(self):
        page = self.open_page("en")
        for name in ("mods.css", "game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + name].decode())
        def field(id, **values):
            return dict(id="sample/view/" + id, **values)
        fields = [
            field("switch", label="Names", type="boolean", value=False, defaultValue=False,
                  description="**Bold** and `code` <b>literal</b>"),
            field("radius", label="Radius", type="number", widget="slider", value=37.25, defaultValue=35,
                  integer=True, unit="meter", options=[dict(id=str(n), label=str(n)) for n in (35,40,45,50)]),
            field("lang", label="Language", type="string", widget="segments", value="auto", defaultValue="auto",
                  language=True, options=[dict(id="auto", label="Automatic"),dict(id="fr",label="Français")]),
            field("debug", label="Diagnostics", type="boolean", tags="debug", value=False, defaultValue=False),
        ]
        group = dict(id="sample/view",mod="sample",label="Sample",status="ready",version="1.2.3",fields=fields)
        model = dict(initialMod="sample", preferences=[group], actions=[], visibility={})
        page.evaluate("model => ckModsUpdate(model)",model)
        toggle = page.get_by_role("switch",name="Names")
        coords = toggle.bounding_box()
        switch_row = page.locator(".preference-row").first
        reset = switch_row.locator(".field-reset")
        self.assertTrue(reset.is_hidden())
        toggle.click()
        self.assertEqual(coords,toggle.bounding_box())
        self.assertTrue(reset.is_visible())
        self.assertIn("Off",reset.get_attribute("title"))
        reset.click()
        self.assertEqual(coords,toggle.bounding_box())
        self.assertFalse(toggle.is_checked())
        switch_row.locator(".field-symbol").hover()
        self.assertEqual(switch_row.locator("[role=tooltip] strong").inner_text(),"Bold")
        self.assertEqual(switch_row.locator("[role=tooltip] b").count(),0)
        page.keyboard.press("Escape")
        self.assertTrue(switch_row.locator("[role=tooltip]").is_hidden())
        self.assertEqual(page.locator(".field-tick").count(),4)
        self.assertEqual(page.locator(".field-reading").inner_text(),"37.25")
        page.get_by_role("button",name="45",exact=True).click()
        self.assertEqual(page.locator(".field-reading").inner_text(),"45")
        self.assertTrue(page.get_by_text("Diagnostics",exact=True).is_hidden())
        page.get_by_role("button",name="Français").click()
        self.assertIn("previewLanguage|sample/view/lang|1.2.3/fr",unquote(page.title()))
        translated = dict(group,fields=[dict(f,label="Noms") if f["label"]=="Names" else f for f in fields])
        page.evaluate("g => { ckModsPreview('sample/view/lang','fr',[g],{}); ckModsResult(1,true,''); }",translated)
        self.assertTrue(page.get_by_role("switch",name="Noms").is_visible())
        self.assertEqual(page.locator(".field-reading").inner_text(),"45")
        page.locator("#defaults").click()
        self.assertTrue(toggle.is_visible())
        self.assertEqual(page.locator(".field-reading").inner_text(),"37.25")
        page.get_by_role("checkbox", name="Debug", exact=True).check()
        self.assertIn("|visibility|debug|1",page.title())
        model["visibility"]["debug"] = True
        page.evaluate("m => {ckModsUpdate(m); ckModsResult(2,true,'')}",model)
        self.assertTrue(page.get_by_role("switch",name="Diagnostics").is_visible())

    def test_range_tracks_fill_and_align_stops_with_the_thumb_and_labels(self):
        page = self.open_page("en")
        for name in ("mods.css", "game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + name].decode())
        def slider(id, **spec):
            return dict(id=f"paintmanager/display/{id}",label=id,type="number",widget="slider",**spec)
        options = [dict(id=str(n),label=str(n)) for n in (35,40,45,50)]
        fields = [slider("Radius",value=35,defaultValue=35,options=options),
                  slider("Fraction",value=0.5,defaultValue=0.25,min=0.25,max=1.1,step=0.25),
                  slider("Continuous",value=2,defaultValue=2,min=0,max=10),
                  slider("Dense",value=0,defaultValue=0,min=0,max=1000,step=1)]
        group = dict(id="paintmanager/display",mod="paintmanager",label="PaintManager",status="ready",version="1.2.3",fields=fields)
        page.evaluate("g => ckModsUpdate({initialMod:g.mod,actions:[],preferences:[g]})",group)
        scales = page.locator(".field-scale")
        first = scales.nth(0)
        track = first.locator(".field-track")
        marks = track.locator(".field-stop")
        self.assertEqual(marks.count(),4)
        self.assertEqual(track.evaluate("t=>getComputedStyle(t).getPropertyValue('--fill')"),"0%")
        self.assertIn("linear-gradient",track.evaluate("t=>getComputedStyle(t).backgroundImage"))
        def center(node):
            box = node.bounding_box()
            return box["x"] + box["width"]/2
        for width in (1280,760):
            page.set_viewport_size(dict(width=width,height=900))
            rect = track.bounding_box()
            self.assertGreater(rect["height"],0)
            for i in range(4):
                mark = marks.nth(i)
                self.assertAlmostEqual(center(mark), rect["x"] + rect["width"]*i/3,delta=1)
                self.assertAlmostEqual(center(mark),center(first.locator(".field-tick").nth(i)),delta=1)
        first.get_by_role("button",name="45").click()
        self.assertAlmostEqual(float(track.evaluate("t=>t.style.getPropertyValue('--fill')")[:-1]),200/3)
        first.get_by_role("slider").press("ArrowRight")
        self.assertEqual(track.evaluate("t=>t.style.getPropertyValue('--fill')"),"100%")
        self.assertEqual(first.get_by_role("slider").get_attribute("aria-valuetext"),"50")
        self.assertEqual(scales.nth(1).locator(".field-stop").count(),4)
        self.assertAlmostEqual(float(scales.nth(1).locator(".field-stop").last.evaluate("m=>m.style.left")[:-1]), 0.75/0.85*100,places=3)
        self.assertEqual(scales.nth(2).locator(".field-stop").count(),0)
        self.assertEqual(scales.nth(3).get_by_role("slider").get_attribute("step"),"1")
        self.assertLessEqual(scales.nth(3).locator(".field-stop").count(),17)

    def open_slider(self, **spec):
        page = self.open_page("en")
        for name in ("mods.css", "game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + name].decode())
        field = dict(id="cargo/cabinet/capacity", label="Capacity", type="number", widget="slider", integer=True, unit="kg",
                     value=300, defaultValue=300, min=50, max=3000, editable=True) | spec
        group = dict(id="cargo/cabinet", mod="cargo", label="Cabinet", status="ready", version="1.2.3", fields=[field])
        page.evaluate("g => ckModsUpdate({initialMod:g.mod,actions:[],preferences:[g]})", group)
        return page, page.get_by_role("slider", name="Capacity"), page.get_by_role("spinbutton", name="Capacity")

    def test_slider_with_stops_accepts_typed_values_between_them(self):
        page, slider, entry = self.open_slider(stops=[50, 100, 200, 300, 500, 1000, 1500, 3000])
        fill = lambda: float(page.locator(".field-track").evaluate("t => t.style.getPropertyValue('--fill')")[:-1])
        self.assertEqual(entry.input_value(), "300")
        self.assertEqual(page.locator(".field-tick").count(), 8)
        entry.fill("750")
        self.assertAlmostEqual(float(slider.input_value()), 4.5)
        self.assertAlmostEqual(fill(), 4.5 / 7 * 100, places=3)
        self.assertEqual(slider.get_attribute("aria-valuetext"), "750 kg")
        self.assertEqual(page.locator(".field-tick[aria-pressed=true]").count(), 0)
        for key, near, stop in (("ArrowRight", "510", "1000"), ("ArrowLeft", "990", "500")):
            entry.fill(near)
            slider.press(key)
            self.assertEqual(entry.input_value(), stop)
        slider.press("ArrowRight")
        self.assertEqual(entry.input_value(), "1000")
        entry.fill("750")
        box = slider.bounding_box()
        page.mouse.click(box["x"] + box["width"] - 10, box["y"] + box["height"] / 2)
        self.assertEqual(entry.input_value(), "3000")
        page.get_by_role("button", name="200", exact=True).click()
        self.assertEqual(entry.input_value(), "200")
        entry.click()
        entry.press("Control+a")
        entry.press_sequentially("1234")
        self.assertTrue(entry.evaluate("n => n === document.activeElement"))
        page.locator("#apply").click()
        self.assertEqual(unquote(page.title().split("|")[-1]), "cargo/cabinet/capacity:1.2.3:1234")

    def test_typed_slider_value_is_checked_before_it_is_applied(self):
        page, slider, entry = self.open_slider(stops=[50, 500, 3000])
        error = page.locator(".field-error")
        for text, message in (("", "Enter a valid number."), ("10.5", "Enter a valid number."),
                              ("49", "Outside the allowed range."), ("3001", "Outside the allowed range.")):
            with self.subTest(text=text):
                entry.fill(text)
                self.assertEqual(error.inner_text(), message)
                self.assertEqual(entry.input_value(), text)
                self.assertTrue(page.locator("#apply").is_disabled())
        self.assertIn("legacy-position", slider.get_attribute("class"))
        box = slider.bounding_box()
        page.mouse.click(box["x"] + 10, box["y"] + box["height"] / 2)
        self.assertEqual(entry.input_value(), "50")
        self.assertTrue(error.is_hidden())
        page.locator(".field-reset").click()
        self.assertEqual(entry.input_value(), "300")

    def test_continuous_slider_accepts_typed_values(self):
        page, slider, entry = self.open_slider(min=-10, max=10, step=0.5, integer=False, value=-5, defaultValue=0)
        self.assertEqual((slider.input_value(), entry.input_value()), ("-5", "-5"))
        self.assertNotIn("legacy-position", slider.get_attribute("class") or "")
        entry.fill("2.5")
        self.assertEqual(slider.input_value(), "2.5")
        slider.press("ArrowRight")
        self.assertEqual(entry.input_value(), "3")
        entry.fill("2.3")
        self.assertEqual(page.locator(".field-error").inner_text(), "Use the specified step.")

    def test_slider_with_stops_and_no_typed_value_shows_a_stored_value_between_them(self):
        page, slider, entry = self.open_slider(stops=[50, 500, 3000], editable=False, value=275)
        self.assertEqual(entry.count(), 0)
        self.assertEqual(page.locator(".field-reading output").inner_text(), "275")
        self.assertAlmostEqual(float(slider.input_value()), 0.5)

    LEAKS = """() => {
        window.leaked = [];
        // An event that is still unhandled here goes back to the game.
        for (const type of ["keydown","keyup"]) addEventListener(type,event => {
            if (!event.defaultPrevented) leaked.push(type + " " + event.key);
        });
    }"""

    def test_menu_keys_stay_in_the_page_and_keep_their_usual_effect(self):
        page = self.open_page("en")
        def field(id, **spec):
            return dict(id="demo/a/" + id, label=id, type="string", value="x", defaultValue="x") | spec
        fields = [field("Text"), field("Count", type="number", value=5, defaultValue=5),
                  field("Slider", type="number", widget="slider", value=10, defaultValue=5, min=0, max=10, editable=True),
                  field("Notes", widget="textarea"), field("Switch", type="boolean", value=False, defaultValue=False),
                  field("Choice", options=[dict(id="x", label="X"), dict(id="y", label="Y")])]
        group = dict(id="demo/a", mod="demo", label="Demo", status="ready", version="1.2.3", fields=fields)
        page.evaluate("g => ckModsUpdate({initialMod:g.mod,actions:[],preferences:[g]})", group)
        page.evaluate(self.LEAKS)
        text, count = page.get_by_role("textbox", name="Text"), page.get_by_role("spinbutton", name="Count")
        slider, notes = page.get_by_role("slider", name="Slider"), page.get_by_role("textbox", name="Notes")
        switch, search = page.get_by_role("switch", name="Switch"), page.locator(".list-search input")
        choice = page.get_by_role("combobox", name="Choice")
        for control in (text, count, page.get_by_role("spinbutton", name="Slider"), slider, notes, switch, search, choice):
            for key in ("Enter", "Space", "F1", "Shift"):
                control.press(key)
                page.keyboard.press("Escape") if control is choice else None
        self.assertEqual(page.evaluate("leaked"), [])
        self.assertEqual(count.input_value(), "5")
        self.assertEqual(sorted(notes.input_value()), ["\n", " ", "x"])
        self.assertTrue(switch.is_checked())
        slider.press("ArrowRight")  # Already at the end, so the browser would not use the key.
        self.assertEqual(page.evaluate("leaked"), [])
        for control, expected in ((text, "ab cd"), (search, "ab cd")):
            control.fill("")
            control.press_sequentially("ab cd")
            self.assertEqual(control.input_value(), expected)
        self.assertNotIn("keydown  ", page.evaluate("leaked"))

    def test_buttons_act_once_and_escape_closes_the_window(self):
        for key in ("Enter", "Space"):
            with self.subTest(key=key):
                page = self.open_page("en")
                group = dict(id="demo/a", mod="demo", label="Demo", status="ready", version="1.2.3", fields=[
                    dict(id="demo/a/on", label="On", type="boolean", value=False, defaultValue=False)])
                page.evaluate("g => ckModsUpdate({initialMod:g.mod,actions:[],preferences:[g]})", group)
                page.evaluate(self.LEAKS)
                page.get_by_role("switch", name="On").press("Space")
                page.locator("#apply").press(key)
                self.assertEqual(page.title().split("|")[1:3], ["1", "apply"])
                self.assertEqual(page.evaluate("leaked"), [])
        page = self.open_page("en")
        page.evaluate("ckModsUpdate({actions:[],preferences:[]})")
        page.evaluate(self.LEAKS)
        page.evaluate("document.activeElement.blur()")
        for key in ("Space", "Enter", "ArrowUp", "ArrowLeft", "e", "Backspace"):
            page.keyboard.press(key)
        self.assertEqual(page.title(), "CKM|ready")
        page.keyboard.press("Escape")
        self.assertEqual(page.title().split("|")[2], "close")
        self.assertEqual(page.evaluate("leaked"), [])

    def test_escape_closes_only_the_open_dialog(self):
        page = self.open_page("en")
        page.evaluate("ckModsUpdate({actions:[],preferences:[]})")
        page.evaluate(self.LEAKS)
        page.evaluate("document.body.append(Object.assign(document.createElement('dialog'),{id:'extra'})); extra.showModal()")
        page.keyboard.press("Escape")
        self.assertFalse(page.evaluate("extra.open"))
        self.assertEqual((page.title(), page.evaluate("leaked")), ("CKM|ready", []))

    def test_keys_still_scroll_the_page_while_there_is_room(self):
        page = self.open_page("en")
        page.evaluate("ckModsUpdate({actions:[],preferences:[]})")
        page.evaluate("""() => {
            const box = document.createElement("div"); box.id = "box"; box.tabIndex = 0;
            box.style.cssText = "height:100px;overflow:auto"; box.innerHTML = "<div style='height:1000px'></div>";
            document.body.append(box); box.focus();
        }""")
        page.evaluate(self.LEAKS)
        page.keyboard.press("End")
        page.wait_for_function("box.scrollTop >= 899")
        page.evaluate("leaked.length = 0")
        page.keyboard.press("End")
        page.keyboard.press("ArrowDown")
        self.assertEqual(page.evaluate("leaked"), [])

    def test_both_settings_pages_claim_game_keys(self):
        scripts = "Mods/CaretakerKit/Scripts/caretakerkit/"
        for name in ("mod_settings.lua", "wheel_view.lua"):
            self.assertIn('"game_keys.js"', self.package[scripts + name].decode())

    def test_captions_of_named_stops_never_overlap(self):
        page = self.open_page("en")
        for name in ("mods.css", "game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/" + name].decode())
        def slider(id, *labels):
            return dict(id="paintmanager/display/" + id, label=id, type="enum", widget="slider", value="0", defaultValue="0",
                        options=[dict(id=str(n), label=label) for n, label in enumerate(labels)])
        fields = [slider("Short", "35", "40", "45", "50"),
                  slider("Named", "No storms", "Rare", "Half as often", "Slightly fewer", "Original"),
                  slider("Crowded", *(f"Every {n} hours of play" for n in range(1, 9))),
                  slider("Endless", "A single caption that is wider than the whole settings window " * 3, "End"),
                  slider("Middle", "Low", "A middle caption that is wider than the whole settings window " * 3, "High"),
                  slider("Single", "Only")]
        group = dict(id="paintmanager/display", mod="paintmanager", label="PaintManager", status="ready", version="1", fields=fields)
        page.set_viewport_size(dict(width=1280, height=900))
        page.evaluate("g => ckModsUpdate({initialMod:g.mod,actions:[],preferences:[g]})", group)
        def rows():
            return page.evaluate("""() => [...document.querySelectorAll('.preference-row')].map(row => {
                const scale = row.querySelector('.field-scale').getBoundingClientRect(), last = row.querySelectorAll('.field-tick').length - 1;
                const stops = [...row.querySelectorAll('.field-stop')].map(node => node.getBoundingClientRect().left + 1);
                const shown = [...row.querySelectorAll('.field-tick')].map((node,i) => ({i,rect:node.getBoundingClientRect()}))
                    .filter(item => item.rect.width);
                return {wide:row.classList.contains('wide-choices'), last, shown:shown.map(item => item.i),
                    under:shown.every(({i,rect}) => !stops.length || rect.left <= stops[i] && stops[i] <= rect.right),
                    gaps:shown.slice(1).map((item,n) => item.rect.left - shown[n].rect.right),
                    inside:shown.every(({rect}) => rect.left >= scale.left - 5 && rect.right <= scale.right + 5)};
            })""")
        sizes = ((1280, 900), (1920, 1080), (760, 900), (500, 900), (1280, 900))
        for width, height in sizes:
            with self.subTest(width=width):
                page.set_viewport_size(dict(width=width, height=height))
                page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
                short, named, crowded, endless, middle, single = found = rows()
                for row in found:
                    self.assertTrue(row["inside"] and row["under"], row)
                    self.assertTrue(all(gap >= -0.5 for gap in row["gaps"]), row)
                self.assertEqual((short["wide"], short["shown"]), (False, [0, 1, 2, 3]))
                self.assertEqual((single["wide"], single["shown"]), (False, [0]))
                self.assertEqual({0, named["last"]} - set(named["shown"]), set())
                self.assertEqual(endless["shown"], [])
                self.assertEqual(middle["shown"], [0, 2])
                if width >= 760:
                    self.assertEqual({0, crowded["last"]} - set(crowded["shown"]), set())
                if width >= 1280:
                    self.assertEqual((named["wide"], named["shown"]), (True, [0, 1, 2, 3, 4]))
                    self.assertLess(len(crowded["shown"]), 8)
        page.get_by_role("button", name="Half as often", exact=True).click()
        self.assertEqual(page.get_by_role("slider", name="Named").get_attribute("aria-valuetext"), "Half as often")

    def test_highlights_follow_the_theme_and_reject_malformed_ranges(self):
        page = self.open_page("en")
        for file in ("mods.css","game_input.css","mod_list.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/"+file].decode())
        tones = ["accent","key","info","success","warning","danger","muted","#000000"]
        ranges = ",".join(f"{i*2}:1:{tone}" for i,tone in enumerate(tones))
        field = dict(id="test/a/power",label="A K I S W D M C",labelStyle=ranges,
                     type="boolean",defaultValue=False,value=False)
        group = dict(id="test/a",mod="test",label="Power",status="ready",version="1.2.3",fields=[field])
        model = dict(actions=[],preferences=[group],initialMod="test")
        colors = set()
        words = page.locator(".preference-row .word")
        for theme in ("classic","midnight","ocean","industrial","contrast"):
            page.evaluate("m=>ckModsUpdate(m)",dict(model,theme=theme))
            self.assertEqual(words.all_text_contents(),list("AKISWDMC"))
            samples = words.evaluate_all(r"""nodes => {
                const light = color => color.match(/\d+/g).slice(0,3).map(Number).reduce((sum,v,i)=>{
                    const c=v/255;
                    return sum + [.2126,.7152,.0722][i] * (c<=.04045 ? c/12.92 : ((c+.055)/1.055)**2.4);
                },0);
                const panel = document.createElement("div");
                panel.style.backgroundColor="var(--panel)";
                document.body.append(panel);
                const bg = getComputedStyle(panel).backgroundColor;
                panel.remove();
                return nodes.map(node=>{
                    const style=getComputedStyle(node);
                    const surface=node.tagName==="KBD" ? style.backgroundColor : bg;
                    return [style.color,(light(style.color)+.05)/(light(surface)+.05),style.textDecorationLine];
                });
            }""")
            colors.add(samples[0][0])
            for tone, (_,ratio,line) in zip(tones,samples):
                self.assertGreaterEqual(ratio,7 if theme=="contrast" else 4.5,(theme,tone))
                if theme=="contrast" and tone!="key":
                    self.assertIn("underline",line)
        self.assertEqual(len(colors),5)
        page.evaluate("m=>ckModsUpdate(m)",dict(model,highlights=False))
        self.assertEqual(words.count(),0)
        for invalid in ("99:2:key","0:1:key,0:1:info","0:1:#zzz","0:1:url(x)","0:1:noRole","0:1:key,"*250):
            field["labelStyle"] = invalid
            page.evaluate("m=>ckModsUpdate(m)",model)
            self.assertEqual(words.count(),0)
            self.assertEqual(page.locator(".preference-row .row-title").text_content(),field["label"])

    def test_rich_settings_and_action_words_use_code_points_and_safe_text_nodes(self):
        engine = Engine()
        host = engine.host(features="settings.1.define,settings.2.fields,actions.1.register,ui.1.richText,"
                                    "ui.1.buttonHints,ui.1.actionConfirmation")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute(r"""
            mod=assert(sdk.connect({modId="sample",modVersion="1.0.0"}))
            local rich=mod.ui.richText
            assert(mod.settings.define("general",{label=rich("[info]Инструменты[/info]"),storage="session",fields={
                {id="boost",type="boolean",default=true,label=rich("🔧 Режим [accent]BOOST[/accent]"),
                 shortDescription=rich("Нажмите [key]RMB[/key] · [color=#000001]заряд[/color]"),
                 description=rich("**[success]Включено[/success]**\r\n- [warning]Проверьте[/warning] [key]ПКМ[/key]")},
                {id="other",type="boolean",default=false,label="[accent]literal[/accent]"}}}))
            assert(mod.actions.register("run",{label=rich("Run [accent]now[/accent]"),context="any",
                buttonHint=rich("Use [muted]one[/muted]"),confirm=rich("Remove [danger]<img src=x>[/danger]?"),
                run=function() end}))
        """)
        engine.ticks()
        host.execute("""
            local Settings=require("caretakerkit.mod_settings")
            view=setmetatable({browser={ExecuteJavascript=function(_,js) message=js end}},Settings)
            view:update({service=service},{name="title",initialMod="sample"})
        """)
        page = self.open_page()
        page.set_default_timeout(2500)
        for name in ("mods.css","game_input.css"):
            page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/"+name].decode())
        page.evaluate(host.globals().message)
        self.assertEqual(page.locator(".preference-heading .word").text_content(),"Инструменты")
        self.assertEqual(page.locator(".preference-row .row-title .word").text_content(),"BOOST")
        self.assertEqual(page.locator(".hint kbd").text_content(),"RMB")
        self.assertNotEqual(page.locator(".hint .word:not([data-tone])").evaluate("n=>n.style.color"),"rgb(0, 0, 1)")
        self.assertEqual(page.locator(".help-line strong .word").text_content(),"Включено")
        self.assertEqual(page.locator(".help-line [data-tone=warning]").text_content(),"Проверьте")
        self.assertEqual(page.locator(".help-line kbd").text_content(),"ПКМ")
        self.assertTrue(page.get_by_text("[accent]literal[/accent]",exact=True).is_visible())
        self.assertEqual(page.locator(".hint [data-tone=muted]").text_content(),"one")
        page.locator('[id="action-sample/run"]').click()
        self.assertEqual(page.locator(".message-body [data-tone=accent]").text_content(),"now")
        self.assertEqual(page.locator(".action-question .word").text_content(),"<img src=x>")
        self.assertEqual(page.locator(".action-question img").count(),0)

    def test_action_caption_previews_reverts_and_applies_through_the_sdk(self):
        engine = Engine()
        host = engine.host(features="settings.1.define,settings.2.fields,actions.1.register,ui.1.buttonLabels,"
                                    "ui.1.buttonHints,ui.1.actionConfirmation,ui.1.richText")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute("""
            mod=assert(sdk.connect({modId="sample",modVersion="1.0.0"}))
            local L=assert(mod.i18n.define({sourceLocale="en",gameLanguage=function() return "en" end,
                picker={bind="general.language",widget="segments"}, names={en="English",fr="Français"},
                catalogs={en={name="Run [accent]loadout[/accent]",verb="Run",hint="Use this preset",question="Replace equipment?"},
                          fr={name="Lancer le profil",verb="Lancer",hint="Utiliser ce [info]profil[/info]",question="Remplacer le [warning]matériel[/warning] ?"}}}))
            local rich=mod.ui.richText
            prefs=assert(mod.settings.define("general",{label="Settings",storage="session",fields={
                {id="enabled",type="boolean",default=true,label="Enabled",shortDescription=rich(L:key("hint"))}}}))
            assert(mod.actions.register("run",{label=rich(L:key("name")),buttonLabel="Default",context="any",
                readButtonLabel=function() return L:key("verb") end,buttonHint=rich(L:key("hint")),confirm=rich(L:key("question")),
                run=function(e) source=e.source end}))
        """)
        engine.ticks()
        host.execute("""
            local Settings=require("caretakerkit.mod_settings")
            menu={service=service}
            messages={}
            view=setmetatable({browser={IsValid=function() return true end,
                ExecuteJavascript=function(_,js) table.insert(messages,js) end}}, Settings)
            screen={name="title",initialMod="sample",modsView=view}
            function drain() local batch=table.concat(messages,";"); messages={}; return batch end
            function command(...) view:command(menu,screen,...) end
            view:update(menu,screen)
        """)
        page = self.open_page("ru")
        page.set_default_timeout(2500)
        page.evaluate(host.globals().drain())
        def dispatch(expected):
            _, seq, cmd, key, value = page.title().split("|")
            self.assertEqual(cmd, expected)
            host.globals().command(int(seq), cmd, unquote(key), unquote(value))
            engine.ticks()
            page.evaluate(host.globals().drain())
        button = page.locator('[id="action-sample/run"]')
        self.assertEqual(button.inner_text(), "Run")
        self.assertEqual(page.get_by_text("Use this preset",exact=True).count(),2)
        self.assertEqual(page.locator(".row-title .word").text_content(),"loadout")
        page.get_by_role("button", name="Français").click()
        dispatch("previewLanguage")
        self.assertEqual(button.inner_text(), "Lancer")
        self.assertTrue(page.get_by_text("Lancer le profil",exact=True).is_visible())
        self.assertEqual(page.get_by_text("Utiliser ce profil",exact=True).count(),2)
        self.assertEqual(page.locator(".row-title .word").count(),0)
        self.assertEqual(page.locator(".hint .word").all_text_contents(),["profil","profil"])
        button.click()
        self.assertEqual(page.locator(".action-question").inner_text(),"Remplacer le matériel ?")
        self.assertEqual(page.locator(".action-question .word").text_content(),"matériel")
        self.assertEqual(page.evaluate("document.activeElement.textContent"),"Отмена")
        page.keyboard.press("Escape")
        self.assertFalse(page.locator("#message").is_visible())
        self.assertIsNone(lua.globals().source)
        self.assertEqual(lua.eval('prefs:get("language")'), ("auto", "ready"))
        self.assertEqual(host.eval('service.actions["sample/run"].buttonLabel'), "Run")
        page.locator("#defaults").click()
        self.assertEqual(button.inner_text(), "Run")
        self.assertEqual(page.locator(".row-title .word").text_content(),"loadout")
        lua.execute('assert(prefs:set("language","fr"))')
        engine.ticks()
        host.execute("view:update(menu,screen)")
        page.evaluate(host.globals().drain())
        self.assertEqual(button.inner_text(), "Lancer")
        button.click()
        page.locator("#message").get_by_role("button",name="Подтвердить").click()
        dispatch("action")
        self.assertEqual(lua.globals().source, "menu")

    def test_action_button_uses_value_then_caption_then_localized_open(self):
        page = self.open_page("ru")
        page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/mods.css"].decode())
        action = dict(id="sample/run",mod="sample",label="Loadout",page="Sample",available=True)
        def update(**fields):
            page.evaluate("a => ckModsUpdate({initialMod:'sample',actions:[a],preferences:[]})", dict(action,**fields))
        button = page.locator('[id="action-sample/run"]')
        hint = page.locator(".row:has(.action-button) .hint")
        update()
        self.assertEqual(button.inner_text(),"Открыть")
        self.assertEqual(hint.count(),0)
        update(buttonLabel="Run",value="Preset 1")
        self.assertEqual(button.inner_text(),"Preset 1")
        self.assertEqual(hint.inner_text(),"Нажмите, чтобы изменить значение.")
        update(buttonLabel="Run",value="Preset 1",buttonHint="Choose the next profile")
        self.assertEqual(hint.inner_text(),"Choose the next profile")
        update(buttonLabel="Run",value=None)
        self.assertEqual(button.inner_text(),"Run")
        self.assertEqual(hint.count(),0)
        update(buttonLabel="Run",available=False,buttonHint="Choose the next profile")
        self.assertTrue(button.is_disabled())
        self.assertEqual(hint.count(),1)
        self.assertNotIn("Choose the next profile", hint.inner_text())
        text = "<b>Run</b>" + "W"*150
        update(buttonLabel=text)
        self.assertEqual(button.text_content(),text)
        self.assertEqual(button.locator("b").count(),0)
        for width in (1280, 800):
            page.set_viewport_size(dict(width=width,height=720))
            self.assertTrue(button.evaluate("b=>b.scrollWidth<=b.clientWidth && b.offsetWidth<=b.parentElement.clientWidth"))

    def test_confirmation_cancels_safely_and_carries_the_registration_through_apply(self):
        page = self.open_page("en")
        action = dict(id="sample/run",mod="sample",label="Deposit",available=True,gameplay=True,
                      confirm="4.12",confirmText="Move <all> items?")
        group = dict(id="sample/view",mod="sample",label="Sample",status="ready",version="1.2.3",
                     fields=[dict(id="sample/view/test",label="My setting",type="boolean",value=True,defaultValue=True)])
        page.evaluate("m=>ckModsUpdate(m)",dict(initialMod="sample",actions=[action],preferences=[group]))
        run = page.locator('[id="action-sample/run"]')
        toggle = page.get_by_role("switch",name="My setting")
        toggle.click()
        run.click()
        self.assertEqual(page.locator(".action-question").inner_text(),"Move <all> items?")
        self.assertEqual(page.evaluate("document.activeElement.textContent"),"Stay")
        page.keyboard.press("Enter")
        self.assertFalse(toggle.is_checked())
        self.assertEqual(page.title(),"CKM|ready")
        run.click()
        page.get_by_role("button",name="Apply and run").click()
        self.assertIn("|applyAction||sample/run@4.12;sample/view/test:1.2.3:false",unquote(page.title()))
        page.evaluate("ckModsResult(1,false,'')")
        run.click()
        page.get_by_role("button",name="Discard and run").click()
        self.assertIn("|action|sample/run|4.12",unquote(page.title()))

    def test_gameplay_action_with_a_custom_label_uses_run_prompts_with_drafts(self):
        page = self.open_page("en")
        action = dict(id="sample/run",mod="sample",label="Run loadout",page="Sample",available=True,
                      gameplay=True,buttonLabel="Run")
        group = dict(id="sample/view",mod="sample",label="Sample",status="ready",version="1.2.3",
                     fields=[dict(id="sample/view/test",label="My setting",type="boolean",value=True,defaultValue=True)])
        page.evaluate("m => ckModsUpdate(m)",dict(initialMod="sample",actions=[action],preferences=[group]))
        page.get_by_role("switch",name="My setting").click()
        run = page.get_by_role("button",name="Run",exact=True)
        run.click()
        self.assertEqual(page.locator("#message-title").inner_text(),"Run this action with edited settings?")
        self.assertEqual(page.locator("#message .message-body").inner_text(),"Run loadout")
        page.get_by_role("button",name="Apply and run").click()
        self.assertIn("|applyAction||sample/run;sample/view/test:1.2.3:false",unquote(page.title()))
        page.evaluate("ckModsResult(1,false,'')")
        run.click()
        page.get_by_role("button",name="Discard and run").click()
        self.assertIn("|action|sample/run|",unquote(page.title()))

    def test_gameplay_action_offers_apply_discard_and_stay_with_drafts(self):
        page = self.open_page("en")
        action = dict(id="sample/open",mod="sample",label="Open paint window",page="Sample",available=True,gameplay=True)
        group = dict(id="sample/view",mod="sample",label="Sample",status="ready",version="1.2.3",
                     fields=[dict(id="sample/view/test",label="My setting",type="boolean",value=True,defaultValue=True)])
        page.evaluate("m => ckModsUpdate(m)",dict(initialMod="sample",actions=[action],preferences=[group]))
        page.get_by_role("switch",name="My setting").click()
        open_window = page.get_by_role("button",name="Open",exact=True)
        open_window.click()
        page.get_by_role("button",name="Stay").click()
        self.assertFalse(page.get_by_role("switch",name="My setting").is_checked())
        open_window.click()
        page.get_by_role("button",name="Apply and open").click()
        self.assertIn("|applyAction||sample/open;sample/view/test:1.2.3:false",unquote(page.title()))
        page.evaluate("ckModsResult(1,false,'')")
        open_window.click()
        page.get_by_role("button",name="Discard and open").click()
        self.assertIn("|action|sample/open|",unquote(page.title()))

    def test_multiple_choices_keep_declaration_order_and_reset_to_default(self):
        page = self.open_page("en")
        group = dict(id="sample/view",mod="sample",label="Sample",status="ready",version="4.5.6",
                     fields=[dict(id="sample/view/choices",label="Include",type="string",widget="checkboxes",
                                  multiple=True,defaultValue="a",value="a",options=[
                                      dict(id="a",label="Alpha"),dict(id="b",label="Beta"),dict(id="c",label="Gamma")])])
        page.evaluate("g => ckModsUpdate({initialMod:'sample',actions:[],preferences:[g]})",group)
        page.get_by_role("checkbox",name="Gamma").check()
        page.get_by_role("checkbox",name="Beta").check()
        self.assertTrue(page.get_by_role("checkbox",name="Alpha").is_checked())
        page.locator("#apply").click()
        self.assertIn("sample/view/choices:4.5.6:a%2Cb%2Cc",unquote(page.title()))
        page.evaluate("ckModsResult(1,false,'')")
        page.locator(".field-reset").click()
        self.assertTrue(page.get_by_role("checkbox",name="Alpha").is_checked())
        self.assertFalse(page.get_by_role("checkbox",name="Beta").is_checked())

    def test_packaged_settings_languages_and_mod_owned_labels(self):
        for language, heading, close, panel, copy in [
            ("en", "Mod Settings", "Close settings", "Compatibility", "Copy for author"),
            ("ru", "Настройки модов", "Закрыть настройки", "Совместимость", "Скопировать для автора"),
        ]:
            with self.subTest(language=language):
                page = self.open_page(language)
                mod = dict(id="fixture", name="Player {0}", modVersion="1.0", clientVersion="0.1",
                           hostVersion="0.12", features="", protocol=None, reasons=[], report="fixture")
                page.evaluate("model => ckModsUpdate(model)", dict(actions=[], preferences=[], compatibility=[mod], visibility={"debug":True}))
                self.assertEqual(page.locator(".window-title").inner_text(), heading)
                self.assertEqual(page.locator("#close").get_attribute("aria-label"), close)
                page.get_by_role("button", name=panel, exact=True).click()
                self.assertTrue(page.get_by_role("button", name=f"{copy} · Player {{0}} · fixture").is_visible())

    def open_shortcut(self):
        page = self.open_page()
        page.set_default_timeout(3500)
        page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/mods.css"].decode())
        page.evaluate("model => ckModsUpdate(model)", dict(initialMod="beta", preferences=[], actions=[
            dict(id="beta/ping", mod="beta", label="Ping", page="Beta", available=True,
                 assigned="F8", defaultKey="F8", keyVisible=True),
        ]))
        page.locator("#section-keys").click()
        page.locator(".key-button").click()
        return page

    def send_key(self, page, key, key_code, event_type="keydown", **properties):
        return page.evaluate("""([type, init]) => document.activeElement.dispatchEvent(
            new KeyboardEvent(type, {bubbles: true, cancelable: true, ...init}))""",
                             [event_type, dict(key=key, keyCode=key_code, **properties)])

    def test_cef_shortcuts_reach_host_with_empty_code(self):
        for key, vk, properties, expected in [
            ("F6", 117, {}, "F6"), ("F7", 118, dict(ctrlKey=True, shiftKey=True), "Ctrl+Shift+F7"),
            ("л", 75, {}, "K"), ("!", 49, dict(shiftKey=True), "Shift+ONE"),
            ("F12", 0, {}, "F12"), ("ArrowLeft", 37, {}, "LEFT"),
            ("л", 75, dict(code="KeyJ"), "J"),
            (";", 186, {}, "OEM_ONE"), ("б", 188, dict(ctrlKey=True), "Ctrl+OEM_COMMA"),
            (",", 0, {}, "OEM_COMMA"), ("[", 0, dict(code="Unidentified"), "OEM_FOUR"),
            ("+", 187, dict(shiftKey=True, code="Equal"), "Shift+OEM_PLUS"),
            ("1", 97, dict(location=3), "NUM_ONE"), ("+", 107, dict(location=3), "ADD"),
            ("0", 96, dict(code="Numpad0", location=3), "NUM_ZERO"),
            (",", 110, dict(location=3), "DECIMAL"),
        ]:
            with self.subTest(key=key, expected=expected):
                page = self.open_shortcut()
                self.send_key(page, key, vk, **properties)
                self.assertEqual(page.locator(".shortcut-capture").get_attribute("data-listening"), "false")
                self.assertFalse(self.send_key(page, key, vk, repeat=True, **properties))
                self.assertFalse(self.send_key(page, key, vk, "keyup", **properties))
                page.get_by_role("button", name="Подтвердить").click()
                self.assertEqual(unquote(page.title()), f"CKM|1|shortcut|beta/ping|{expected}")

    def test_cef_shortcut_dialog_preserves_navigation_and_rejects_unsupported_keys(self):
        page = self.open_shortcut()
        capture = page.locator(".shortcut-capture")
        status = page.locator("#shortcut-status")
        for key, vk in [("Control", 17), ("Shift", 16), ("Alt", 18)]:
            self.send_key(page, key, vk)
            self.assertEqual(status.get_attribute("data-kind"), "info")
            self.assertEqual(capture.get_attribute("data-listening"), "true")
        for key, vk, properties in [("Enter", 13, dict(location=3)), ("Unidentified", 0, {}), ("Meta", 91, dict(metaKey=True))]:
            self.send_key(page, key, vk, **properties)
            self.assertEqual(status.get_attribute("data-kind"), "error")
            self.assertEqual(capture.get_attribute("data-listening"), "true")
        self.send_key(page, "F1", 112)
        self.assertTrue(page.get_by_role("button", name="Подтвердить").is_disabled())
        self.assertTrue(self.send_key(page, "Tab", 9))
        self.assertTrue(self.send_key(page, "Tab", 9, "keyup"))
        self.send_key(page, "Escape", 27)
        self.assertEqual(page.locator("dialog[open]").count(), 0)
        self.assertNotIn("|shortcut|", page.title())

    def test_shortcut_tabs_list_is_explicit_and_preserves_captured_chord(self):
        page = self.open_shortcut()
        capture = page.locator(".shortcut-capture")
        select = page.locator(".shortcut-select")
        record = page.get_by_role("tab", name="Нажать клавиши")
        choose = page.get_by_role("tab", name="Выбрать из списка")
        self.assertEqual(record.get_attribute("aria-selected"), "true")
        self.assertTrue(capture.evaluate("b=>b===document.activeElement"))
        self.assertFalse(select.is_visible())
        self.send_key(page, "Unidentified", 0)
        self.assertIn("списка", page.locator("#shortcut-status").inner_text())
        self.assertFalse(select.is_visible())
        self.send_key(page, "ж", 186, ctrlKey=True)
        choose.click()
        self.assertEqual(select.input_value(), "OEM_ONE")
        self.assertEqual(capture.get_attribute("data-listening"), "false")
        self.assertEqual(page.locator(".shortcut-current kbd").inner_text(), "F8")
        self.assertEqual(page.locator(".shortcut-proposed kbd").all_text_contents(), ["Ctrl", ";"])
        self.assertTrue(self.send_key(page, "x", 88))
        self.assertEqual(select.input_value(), "OEM_ONE")
        select.select_option("F1")
        self.assertTrue(page.locator(".shortcut-primary").is_disabled())
        self.assertIn("Быстрые действия",page.locator("#shortcut-status").inner_text())
        select.select_option("ADD")
        page.get_by_role("button",name="Alt",exact=True).click()
        page.get_by_role("button",name="Shift",exact=True).click()
        self.assertEqual(page.locator(".shortcut-proposed kbd").all_text_contents(), ["Ctrl", "Shift", "Alt", "Num +"])
        record.click()
        self.assertEqual(capture.get_attribute("data-listening"), "true")
        choose.click()
        self.assertEqual(select.input_value(), "ADD")
        self.assertNotIn("|shortcut|",page.title())
        page.locator(".shortcut-primary").click()
        self.assertEqual(unquote(page.title()), "CKM|1|shortcut|beta/ping|Ctrl+Shift+Alt+ADD")

    def test_list_entries_resolve_for_both_editors(self):
        page = self.open_shortcut()
        page.get_by_role("tab", name="Выбрать из списка").click()
        values = page.locator(".shortcut-select option").evaluate_all("items=>items.map(o=>o.value)")
        self.assertEqual(len(set(values)), len(values))
        self.assertEqual(values[0], "")
        self.assertEqual(len(values[1:]), 103)
        # Use the actual UE4SS navigation spellings rather than SDK aliases.
        host = Engine().host()
        host.execute("""
            local Keys=require("caretakerkit.shortcut_keys")
            for _,v in ipairs({"LEFT_ARROW","RIGHT_ARROW","UP_ARROW","DOWN_ARROW","INS","DEL","PAGE_UP","PAGE_DOWN",
                "SPACE","RETURN","TAB","BACKSPACE","HOME","END","ZERO","ONE","TWO","THREE","FOUR","FIVE",
                "SIX","SEVEN","EIGHT","NINE"}) do Key[v]=1 end
            for n=1,24 do Key["F"..n]=111+n end
            for n=65,90 do Key[string.char(n)]=n end
            function check(base)
                local chord, native = Keys.resolve(service.wire, "Alt+"..base)
                assert(chord=="Alt+"..base and native and Keys.fromGame(native)==base,base)
            end
        """)
        for value in values[1:]:
            host.globals().check(value)
        page.locator(".shortcut-select").select_option("TAB")
        page.locator(".shortcut-primary").click()
        self.assertEqual(unquote(page.title()),"CKM|1|shortcut|beta/ping|TAB")

    def test_shortcut_list_reset_clear_cancel_and_wheel(self):
        for choice,expected in [("Вернуть исходное","@default"), ("Снять назначение",""), ("Отмена",None)]:
            page = self.open_shortcut()
            page.get_by_role("tab",name="Выбрать из списка").click()
            page.locator(".shortcut-select").select_option("OEM_COMMA")
            page.locator(".shortcut-dialog").get_by_role("button",name=choice,exact=True).click()
            if expected is None:
                self.assertNotIn("|shortcut|",page.title())
                page.locator(".key-button").click()
                self.assertEqual(page.locator(".shortcut-capture").get_attribute("data-listening"),"true")
            else:
                page.locator(".shortcut-primary").click()
                self.assertEqual(unquote(page.title()),"CKM|1|shortcut|beta/ping|"+expected)
        page=self.open_page("en")
        page.set_default_timeout(3500)
        page.add_style_tag(content=self.package["Mods/CaretakerKit/UI/mods.css"].decode())
        page.evaluate("ckModsUpdate({actions:[],preferences:[],opening:'F1'})")
        page.locator(".key-button").click()
        page.get_by_role("tab",name="Choose from list").click()
        page.locator(".shortcut-select").select_option("NUM_THREE")
        page.locator(".shortcut-primary").click()
        self.assertEqual(unquote(page.title()), "CKM|1|quickkey|quick-open|NUM_THREE")

    def test_edit_after_conflict_uses_current_revision_and_preserves_other_drafts(self):
        page = self.open_page()
        fields = [dict(id=f"test/general/{name}", label=name, type="string",
                       value="old", defaultValue="old") for name in ("first", "second", "third")]
        group = dict(mod="test", label="Test", status="ready", version="1.2.3", fields=fields)
        model = dict(actions=[], initialMod="test", preferences=[group])
        update = "model => window.ckModsUpdate(model)"
        page.evaluate(update, model)
        for field in fields:
            page.get_by_label(field["label"], exact=True).fill("draft")
        page.locator("#apply").click()
        self.assertIn("test/general/first:1.2.3:draft", unquote(page.title()))

        fields[0]["value"], fields[2]["value"] = "external", "external third"
        group["version"] = "1.2.4"
        page.evaluate(update, model)
        page.evaluate('ckModsResult(1, false, "settings_conflict")')
        self.assertEqual(page.get_by_label("second", exact=True).input_value(), "draft")
        self.assertIn("external", page.locator("#fields").inner_text())
        page.get_by_label("first", exact=True).fill("revised")
        page.get_by_role("button", name="Оставить моё значение · third").click()
        page.locator("#apply").click()
        edits = set(unquote(page.title()).split("|")[-1].split(","))
        self.assertEqual(edits, {"test/general/first:1.2.4:revised",
                                 "test/general/second:1.2.4:draft", "test/general/third:1.2.4:draft"})

    def test_external_kit_id_has_its_own_settings_and_navigation(self):
        page = self.open_page()
        page.evaluate("model => window.ckModsUpdate(model)", {
            "actions": [dict(id="kit/run", mod="kit", label="Consumer action", page="External mod", available=True)],
            "preferences": [],
        })
        self.assertEqual(page.locator("#edit-layout").count(), 1)
        page.get_by_role("button", name="External mod", exact=True).click()
        self.assertEqual(page.locator("#mod-title").inner_text(), "External mod")
        self.assertEqual(page.get_by_text("Consumer action", exact=True).count(), 1)
        self.assertEqual(page.locator("#edit-layout").count(), 0)
        page.get_by_role("button", name="Caretaker Kit", exact=True).click()
        self.assertEqual(page.locator("#edit-layout").count(), 1)
        self.assertEqual(page.locator('[id="mod-kit"]').count(), 1)

    def test_debug_only_compatibility_navigation_and_clipboard_paths(self):
        page = self.open_page()
        report = "Тест (qa.mapping)\nДоступные возможности: actions.1.register"
        mod = dict(id="qa.mapping", name="Тест", modVersion="1.2.0", clientVersion="0.9.0", recommended="0.11.0",
                   hostVersion="0.12.1", protocol="1", features="actions.1.register", outdated=True,
                   reasons=["Доступно обновление клиента. Автор мода может обновить встроенный SDK."], report=report)
        action = dict(id="test/open", mod="test", label="Open", page="Test", available=True)
        model = dict(actions=[action], preferences=[], compatibility=[mod],initialMod="test")
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        self.assertNotIn("Доступно обновление клиента", page.locator("body").inner_text())
        kit = page.locator("#mod-_caretakerkit")
        kit.click()
        tab = page.get_by_role("button",name="Совместимость",exact=True)
        self.assertEqual(tab.count(),0)
        debug = dict(model, visibility={"debug":True})
        page.evaluate(update,debug)
        self.assertTrue(tab.is_visible())
        self.assertEqual(tab.locator(".field-tag").get_attribute("title"),"Отладка")
        page.locator("#mod-test").click()
        self.assertEqual(tab.count(),0)
        self.assertNotIn("Доступно обновление клиента",page.locator("body").inner_text())
        kit.click()
        self.assertNotIn("Доступно обновление клиента",page.locator("body").inner_text())
        tab.click()
        self.assertIn("Протокол 1", page.locator(".compatibility-row").inner_text())
        page.evaluate(update,dict(model, visibility={"cheat":True}))
        self.assertEqual(tab.count(),0)
        self.assertEqual(page.locator("#section-settings").get_attribute("aria-current"),"page")
        self.assertNotIn("Доступно обновление клиента",page.locator("body").inner_text())
        page.evaluate(update,debug)
        tab.click()
        self.assertIn("Доступно обновление клиента", page.locator(".compatibility-row").inner_text())
        copy = page.get_by_role("button", name="Скопировать для автора · Тест · qa.mapping")
        page.evaluate('''Object.defineProperty(navigator, 'clipboard', {configurable:true,
            value:{ writeText: async text => {window.copied = text} }})''')
        copy.click()
        self.assertEqual(report, page.evaluate("copied"))
        page.evaluate('''Object.defineProperty(navigator, 'clipboard', {configurable:true, value:undefined});
            document.execCommand = command => {
                const text = document.activeElement;
                window.copied = text.value.slice(text.selectionStart, text.selectionEnd);
                return command === 'copy';
            }; window.copied = null''')
        copy.click()
        self.assertEqual(report, page.evaluate("copied"))
        page.evaluate("document.execCommand = () => false")
        copy.click()
        text = page.get_by_role("textbox", name="Текст отчёта")
        self.assertTrue(text.is_visible())
        self.assertEqual(report, text.input_value())
        self.assertTrue(text.evaluate("el => el.readOnly && el.selectionEnd === el.value.length"))
        page.get_by_role("button", name="Закрыть", exact=True).click()
        self.assertTrue(copy.evaluate("el => el === document.activeElement"))

    def test_saved_false_and_empty_text_render_and_long_draft_reaches_lua(self):
        page = self.open_page()
        common = {"unit": None, "hint": None, "min": None, "max": None, "step": None,
                  "options": [], "restart": False}
        fields = [
            dict(common, id="test/general/enabled", type="boolean", label="Enabled", value=False, defaultValue=True),
            *(dict(common, id=f"test/general/text{i}", type="string", label=f"Text {i}", value="", defaultValue="")
              for i in range(8)),
        ]
        page.evaluate("model => window.ckModsUpdate(model)", {
            "actions": [], "initialMod": "test", "preferences": [
                {"mod": "test", "label": "Test", "status": "ready", "version": "1.2.3", "fields": fields},
            ],
        })
        self.assertFalse(page.get_by_label("Enabled", exact=True).is_checked())
        self.assertEqual(page.get_by_label("Text 0", exact=True).input_value(), "")
        page.get_by_role("button", name="Сбросить · Enabled").click()
        self.assertTrue(page.get_by_label("Enabled", exact=True).is_checked())
        value = "雪,:|% " * 20
        for index in range(8):
            page.get_by_label(f"Text {index}", exact=True).fill(value)
        page.locator("#apply").click()

        host = Engine().sandbox()
        host.globals().viewClass = host.execute(
            (ROOT / "src/CaretakerKit/Scripts/caretakerkit/mod_settings.lua").read_text(encoding="utf-8")
        )
        host.execute('''
            view = setmetatable({lastCommand=0, browser={
                ExecuteJavascript=function(_,script) ack=script end,
            }},viewClass)
            view.command = function(_, _, _, seq, name, _, value)
                assert(seq == 1 and name == "apply")
                draft = value
            end
        ''')
        for _ in range(24):
            title = page.title()
            self.assertLess(len(title), 1450)
            host.eval("function(title) view:receivePart(nil,nil,title) end")(title)
            if (draft := host.globals().draft) is not None:
                break
            page.evaluate(host.globals().ack)
        else:
            self.fail("The entire settings draft did not reach Lua")
        edits = {key: (before, unquote(edited))
                 for key, before, edited in (entry.split(":") for entry in draft.split(","))}
        self.assertEqual(edits["test/general/enabled"], ("1.2.3", "true"))
        self.assertEqual(edits["test/general/text7"], ("1.2.3", value))
        self.assertEqual(len(edits), 9)
        page.evaluate("window.ckModsSaving(1)")
        self.assertEqual(page.locator("#state").inner_text(), "Сохраняется…")
        page.evaluate('window.ckModsResult(1, false, "Ошибка записи")')
        self.assertEqual(page.get_by_label("Text 7", exact=True).input_value(), value)

    @staticmethod
    def scoped_group(scope):
        return dict(
            id=f"test/{scope}", mod="test", label=f"Group {scope}", scope=scope,
            status="ready", version="1.2.3", fields=[
                dict(id=f"test/{scope}/text", label=f"Preference {scope}", type="string",
                     value="saved", defaultValue="default"),
            ],
        )

    def test_scoped_fields_show_loading_and_each_write_status(self):
        page = self.open_page()
        world, profile = self.scoped_group("world"), self.scoped_group("profile")
        profile["persistence"] = "saved"
        model = dict(actions=[], context="title", initialMod="test", preferences=[profile, world])
        world["status"] = "settings_loading"
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        self.assertTrue(page.get_by_text("Профиль · Записано в сохранение.", exact=True).is_visible())
        self.assertTrue(page.get_by_text("Загрузите сохранение", exact=True).is_visible())
        self.assertEqual(page.get_by_label("Preference world", exact=True).count(), 0)
        self.assertTrue(page.get_by_label("Preference profile", exact=True).is_enabled())
        world["status"] = "ready"
        for state, text in [
            ("staged", "Ожидает сохранения игры."),
            ("staged_local", "Записано локально. Ожидает сохранения игры."),
            ("local_saved", "Записано локально. Перенос в сейв ожидает."),
            ("saved", "Записано в сохранение."),
            ("save_failed", "Игра не сохранила изменения."),
            ("mirror_error", "Не удалось обновить локальную копию."),
        ]:
            with self.subTest(state=state):
                world["persistence"] = state
                page.evaluate(update, model)
                self.assertRegex(page.locator("#fields").inner_text(), f"Этот мир · .*{text}")
                self.assertTrue(page.get_by_label("Preference world", exact=True).is_enabled())

    def test_wait_stop_retry_timeout_and_recovery_without_exposing_provider_text(self):
        page = self.open_page("en")
        page.clock.install()
        account = self.scoped_group("profile")
        account.update(status="settings_waiting_account", modVersion="1.2.3", canPause=True)
        model = dict(actions=[], context="title", initialMod="test", kitVersion="0.14.0", preferences=[account])
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        page.get_by_role("button", name="Stop waiting").click()
        self.assertEqual(unquote(page.title()), "CKM|1|pauseSettings|test/profile|1.2.3")
        self.assertEqual(page.get_by_text("Waiting stopped", exact=True).count(), 0)
        page.evaluate('ckModsResult(1,true,"")')
        account.update(status="settings_polling_paused",version="1.2.4")
        page.evaluate(update,model)
        page.clock.fast_forward(8000)
        self.assertTrue(page.get_by_text("Waiting stopped", exact=True).is_visible())
        page.get_by_role("button", name="Retry").click()
        self.assertEqual(unquote(page.title()), "CKM|2|refreshSettings|test/profile|1.2.4")
        page.evaluate('ckModsResult(2,true,"")')
        account.update(status="settings_waiting_account",version="1.2.5")
        page.evaluate(update,model)
        page.evaluate('ckModsReadResult(2,"test/profile","settings_waiting_account")')
        page.clock.fast_forward(7100)
        self.assertTrue(page.get_by_text("The game did not return the active account.").is_visible())
        page.locator(".availability-details summary").click()
        self.assertIn("ACCOUNT_ID_UNAVAILABLE", page.locator(".availability-details pre").inner_text())
        account["status"] = "exception with private Steam ID and account path"
        page.evaluate(update, model)
        page.locator(".availability-details summary").click()
        report = page.locator(".availability-details pre").inner_text()
        self.assertIn("test 1.2.3", report)
        self.assertIn("MOD_PROVIDER_ERROR", report)
        self.assertNotIn("private", page.locator("#fields").inner_text())
        page.get_by_role("button", name="Retry").click()
        page.evaluate('ckModsResult(3,true,"")')
        page.evaluate('ckModsReadResult(3,"test/profile","settings_provider_error")')
        self.assertTrue(page.get_by_role("button", name="Retry").is_visible())
        account.update(status="ready",version="1.2.4")
        page.evaluate(update, model)
        self.assertEqual(page.locator(".availability-notice").count(), 0)
        self.assertEqual(page.get_by_label("Preference profile", exact=True).input_value(), "saved")

    def test_held_draft_allows_saving_an_independent_group_and_hidden_debug_stays_hidden(self):
        page = self.open_page("en")
        world, profile = self.scoped_group("world"), self.scoped_group("profile")
        model = dict(actions=[], context="game", initialMod="test", preferences=[profile,world])
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        page.get_by_label("Preference world", exact=True).fill("keep")
        world["status"] = "settings_read_failed"
        page.evaluate(update, model)
        self.assertTrue(page.get_by_role("button", name="OK", exact=True).is_disabled())
        page.get_by_label("Preference profile",exact=True).fill("apply")
        page.get_by_role("button", name="OK",exact=True).click()
        self.assertEqual(unquote(page.title()),"CKM|1|applyKeep||test/profile/text:1.2.3:apply")
        page.evaluate('ckModsResult(1,true,"")')
        world["fields"][0]["tags"] = "debug"
        page.evaluate(update, model)
        self.assertEqual(page.locator(".availability-notice").count(),0)
        world["status"] = "ready"
        world.update(version="1.2.5",scope=None)
        profile["fields"][0]["value"] = "apply"
        model["visibility"] = dict(debug=True)
        page.evaluate(update, model)
        self.assertEqual(page.get_by_label("Preference world", exact=True).input_value(),"keep")
        self.assertTrue(page.get_by_role("button",name="OK",exact=True).is_disabled())
        page.get_by_role("button",name="Keep my value · Preference world").click()
        self.assertTrue(page.get_by_role("button",name="OK",exact=True).is_enabled())

    def test_profile_conflict_buttons_send_explicit_choice_with_current_revision(self):
        page = self.open_page()
        profile = self.scoped_group("profile")
        profile["status"] = "settings_replica_conflict"
        model = dict(actions=[], initialMod="test", preferences=[profile])
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        self.assertEqual(page.get_by_label("Preference profile", exact=True).count(), 0)
        page.get_by_role("button", name="Использовать игровые данные").click()
        self.assertEqual(unquote(page.title()), "CKM|1|resolvePreference|test/profile|1.2.3/save")
        profile["version"] = "1.2.4"
        page.evaluate(update, model)
        page.evaluate('ckModsResult(1, false, "conflict")')
        page.get_by_role("button", name="Использовать локальную копию").click()
        self.assertEqual(unquote(page.title()), "CKM|2|resolvePreference|test/profile|1.2.4/local")
        profile["status"], profile["version"] = "ready", "1.2.5"
        page.evaluate(update, model)
        page.evaluate('ckModsResult(2, true, "ok")')
        self.assertEqual(page.get_by_label("Preference profile", exact=True).input_value(), "saved")

    def test_scoped_draft_does_not_automatically_adopt_a_new_revision_at_equal_value(self):
        page = self.open_page()
        world = self.scoped_group("world")
        model = dict(actions=[], initialMod="test", preferences=[world])
        update = "model => ckModsUpdate(model)"
        page.evaluate(update, model)
        control = page.get_by_label("Preference world", exact=True)
        control.fill("pending edit")
        world["version"] = "1.2.4"
        page.evaluate(update, model)
        self.assertEqual(control.input_value(), "pending edit")
        keep = page.get_by_role("button", name="Оставить моё значение · Preference world")
        self.assertTrue(keep.is_visible())
        keep.click()
        page.locator("#apply").click()
        payload = unquote(page.title()).split("|", 4)[-1]
        field, version, value = payload.split(":", 2)
        self.assertEqual((field, version, unquote(value)), ("test/world/text", "1.2.4", "pending edit"))
