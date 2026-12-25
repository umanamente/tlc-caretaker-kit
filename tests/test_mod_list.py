"""Categories, favorites and the saved layout of the list in Mod Settings."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import quote, unquote

from lupa.lua54 import LuaRuntime

from test_mod_icons import HOST_PREFIX, ModIconFixture
from test_prototype import CLIENT, ROOT, Engine, payload
from test_wheel_view import chromium_binary

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FEATURES = "actions.1.register,ui.1.registerPage,ui.1.modCategories"
CATALOG = json.loads((ROOT / "src/CaretakerKit/UI/mod_categories.json").read_text(encoding="utf-8"))
LOCALES = ROOT / "src/CaretakerKit/Scripts/caretakerkit/locales"


class ModCategoryTest(ModIconFixture, unittest.TestCase):
    def category(self, host, id="test.mod"):
        host.globals().id = id
        return host.eval("""(function()
            local c = service.clients[id].category
            if not c then return nil end
            return c.id .. "|" .. (c.label or "-") .. (c.nested and ("|" .. c.nested.id .. "|" .. c.nested.label) or "")
        end)()""")

    def test_author_category_reaches_the_host(self):
        host = self.engine.host(features=FEATURES)
        lua, _ = self.consumer("test.mod")
        self.engine.ticks()
        self.assertIsNone(self.category(host))
        for call, expected in (
                ('"power"', "power|-"),
                ('"power", {id="Quantum", label="Quantum"}', "power|-|quantum|Quantum"),
                ('{id="NWG", label="NWG"}', "nwg|NWG"),
                ('{id="nwg", label="NWG"}, {id="sockets", label="Longer Sockets"}', "nwg|NWG|sockets|Longer Sockets"),
                ("nil", None)):
            with self.subTest(call=call):
                lua.execute(f"assert(mod.ui.setCategory({call}))")
                self.engine.ticks()
                self.assertEqual(self.category(host), expected)

    def test_invalid_category_keeps_the_previous_one(self):
        host = self.engine.host(features=FEATURES)
        lua, _ = self.consumer("test.mod")
        lua.execute('assert(mod.ui.setCategory("ship"))')
        for call in ('"_fav"', '"two words"', "7", "{}", '{id="own"}', '{label="Own"}', '{id="own", label=""}',
                     '{id="own", label="a\\nb"}', '"ship", "winch"', '"ship", {id="winch"}', 'nil, {id="a", label="A"}'):
            with self.subTest(call=call):
                self.assertEqual(lua.eval(f"function() return mod.ui.setCategory({call}) end")(), (None, "invalid_category"))
        self.engine.ticks()
        self.assertEqual(self.category(host), "ship|-")
        lua.execute("mod:disconnect()")
        self.assertEqual(lua.eval('function() return mod.ui.setCategory("ship") end')(), (None, "disconnected"))

    def test_older_host_ignores_the_category(self):
        host = self.engine.host(features="actions.1.register,ui.1.registerPage")
        lua, _ = self.consumer("test.mod")
        lua.execute('assert(mod.ui.setCategory({id="own", label="Own"}))')
        self.engine.ticks()
        self.assertIsNone(self.category(host))
        self.assertIsNotNone(host.eval('service.actions["test.mod/open"]'))
        self.assertEqual(lua.eval('mod:supports("ui", 1, "modCategories")'), (False, "host_unsupported"))

    def test_label_follows_the_mod_language(self):
        host = self.engine.host(features=FEATURES)
        lua, _ = self.consumer("test.mod")
        lua.execute("""
            code = "en"
            local text = assert(mod.i18n.define({sourceLocale="en", picker=false, gameLanguage=function() return code end,
                catalogs={en={own="My mods", nested="Sockets"}, de={own="Meine Mods", nested="Buchsen"}}}))
            assert(mod.ui.setCategory({id="own", label=text:key("own")}, {id="sockets", label=text:key("nested")}))
            function refresh(value) code = value; text:refresh() end
        """)
        self.engine.ticks()
        self.assertEqual(self.category(host), "own|My mods|sockets|Sockets")
        lua.execute('refresh("de")')
        self.engine.ticks()
        self.assertEqual(self.category(host), "own|Meine Mods|sockets|Buchsen")

    def test_catalog_has_icons_translations_and_documentation(self):
        self.assertGreater(len(CATALOG), 10)
        identifier = LuaRuntime().execute(CLIENT)["_wire"]["identifier"]
        icons = json.loads((ROOT / "src/CaretakerKit/UI/mod_icons.json").read_text(encoding="utf-8"))
        labels = [category["label"] for category in CATALOG.values()]
        self.assertEqual(len(labels), len(set(labels)))
        for id, category in CATALOG.items():
            self.assertTrue(identifier(id) and id == id.lower(), id)
            self.assertIn(category["icon"], icons)
        for path in LOCALES.glob("*.lua"):
            catalog = LuaRuntime().execute(path.read_text(encoding="utf-8"))
            translated = [catalog[label] for label in labels]
            self.assertTrue(all(translated), path.name)
            self.assertEqual(len(translated), len(set(translated)), path.name)
        guide = (ROOT / "docs/developers/api/ui-setCategory.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"^\| `([a-z]+)` \| ([^|]+) \|", guide, re.M), list(zip(CATALOG, labels)))


class ModListStorageTest(unittest.TestCase):
    """The host stores the page's layout without reading it."""
    def setUp(self):
        self.host = Engine().host()
        self.host.execute("""
            Settings = require("caretakerkit.mod_settings")
            stored, writable = {}, true
            service.config.loadModList = function() loads = (loads or 0) + 1; return stored end
            service.config.saveModList = function(values) if writable then stored = values end return writable end
            menu, screen, sent = {service=service}, {name="title"}, {}
            view = setmetatable({lastCommand=0, browser={IsValid=function() return true end,
                ExecuteJavascript=function(_, js) sent[#sent+1] = js end}}, Settings)
            screen.modsView = view
        """)

    def model(self, first):
        self.host.globals().first = first
        self.host.execute("view:update(menu, screen, first)")
        text = self.host.eval("sent[#sent]")
        return json.loads(text[len("window.ckModsUpdate("):-1])

    def test_layout_goes_to_the_page_once_and_survives_a_reload(self):
        self.assertEqual(self.model(True)["modList"], "")
        self.assertNotIn("modList", self.model(False))
        text = '{"names":{"_p1":"Моё \\"избранное\\""}}'
        self.host.globals().text = text
        self.host.execute('sent = {}; view:command(menu, screen, 1, "modlist", "", text)')
        self.assertEqual(list(self.host.eval("sent").values()), ['window.ckModsResult(1,true,"")'])
        self.assertEqual(self.model(True)["modList"], text)
        self.assertEqual(self.host.eval("stored.layout"), text)
        self.assertEqual(self.host.eval("loads"), 1)

    def test_failed_and_oversize_writes_are_reported(self):
        self.host.execute('writable = false; view:command(menu, screen, 1, "modlist", "", "{}")')
        self.assertIn('window.ckModsResult(1,false,"Could not save settings.")', self.host.eval("sent[#sent]"))
        self.host.execute('writable = true; view:command(menu, screen, 2, "modlist", "", ("x"):rep(65537))')
        self.assertIn("ckModsResult(2,false", self.host.eval("sent[#sent]"))
        self.assertIsNone(self.host.eval("stored.layout"))
        self.assertEqual(self.model(True)["modList"], "")

    def test_long_layout_arrives_in_parts(self):
        text = json.dumps({"favorites": [f"author.mod-{i}" for i in range(200)]})
        encoded = quote(text, safe="")
        parts = [encoded[i:i + 1400] for i in range(0, len(encoded), 1400)]
        self.assertGreater(len(parts), 2)
        for index, part in enumerate(parts, 1):
            self.host.globals().title = f"CKM|1|part|modlist|{index}|{len(parts)}|{part}|"
            self.host.execute("view:receivePart(menu, screen, title)")
        self.assertEqual(self.host.eval("stored.layout"), text)

    def test_file_round_trip(self):
        with TemporaryDirectory() as folder:
            self.host.globals().path = (Path(folder) / "modlist.ck").as_posix()
            self.host.globals().sdk = self.host.execute(CLIENT)
            load, save = self.host.execute("""
                local Store = require("caretakerkit.binding_store")
                return Store.new(Store.modListCodec(sdk._wire), path)
            """)
            self.assertIsNone(load()["layout"])
            text = "Ж" * 32768
            self.assertTrue(save(self.host.table_from({"layout": text})))
            self.assertEqual(load()["layout"], text)


def group(id, label=None):
    return dict(id=id + "/a", mod=id, modName=label or id.capitalize(), label="Settings", status="ready", version="1.0.0",
                fields=[dict(id=id + "/a/on", label="Enabled", type="boolean", value=False, defaultValue=False)])


def suggest(id, label=None, nested=None):
    return dict(id=id, label=label, nested=dict(id=nested.lower(), label=nested) if nested else None)


@unittest.skipUnless(sync_playwright and chromium_binary(), "requires Chromium and Playwright")
class ModListBrowserTest(unittest.TestCase):
    # Acts as the host: requests each part and acknowledges complete commands.
    HOST = """() => {
        window.commands = []; window.accept = true; window.hold = false;
        let last = 0, text = "";
        setInterval(() => {
            const part = document.title.split("|"), seq = Number(part[1]);
            if (part[0] !== "CKM" || !seq || seq <= last || hold) return;
            let name = part[2], value = part[4];
            if (name === "part") {
                const index = Number(part[4]);
                if (index === 1) text = "";
                if (window.lastPart === seq + "/" + index) return;
                window.lastPart = seq + "/" + index;
                text += part[6]; name = part[3]; value = text;
                if (index < Number(part[5])) return ckModsPart(seq, index);
            }
            last = seq;
            commands.push([name, decodeURIComponent(value)]);
            ckModsResult(seq, accept, accept ? "" : "Could not save settings.");
        }, 5);
    }"""

    @classmethod
    def setUpClass(cls):
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(executable_path=chromium_binary())
        cls.addClassCleanup(cls.browser.close)
        _, cls.package = payload()

    def open(self, mods, layout="", viewport=(1280, 900), **extra):
        page = self.browser.new_page(viewport=dict(width=viewport[0], height=viewport[1]))
        self.addCleanup(page.close)
        page.set_default_timeout(3000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        file = lambda name: self.package[HOST_PREFIX + "UI/" + name].decode()  # noqa: E731
        page.set_content(file("mods.html"))
        for name in ("mods.css", "game_input.css", "mod_list.css"):
            page.add_style_tag(content=file(name))
        page.evaluate("([categories, icons]) => { ckModCategories = categories; ckModIcons = icons }",
                      [CATALOG, json.loads(file("mod_icons.json"))])
        for name in ("localization.js", "game_keys.js", "shortcut.js", "mod_list.js", "mods.js"):
            page.add_script_tag(content=file(name))
        page.evaluate(self.HOST)
        self.model = dict(actions=[], preferences=[group(id) for id in mods], visibility={},
                          categories={id: value for id, value in mods.items() if value}, **extra)
        page.evaluate("model => ckModsUpdate(model)", {**self.model, "modList": layout})
        self.settle(page)
        return page

    def settle(self, page):
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def outline(self, page):
        """Read the visible list as nested [heading, count, ...] lists and mod names."""
        return page.evaluate("""() => {
            const read = host => [...host.children].flatMap(node => {
                if (node.matches("section")) {
                    const head = node.querySelector(":scope > .cat-head"), body = node.querySelector(":scope > .cat-body");
                    const name = head.querySelector(".cat-name")?.textContent ?? "input";
                    return [[name + " " + (head.querySelector(".cat-count")?.textContent ?? ""), ...(body.offsetHeight ? read(body) : [])]];
                }
                if (node.matches(".mod-row")) return [node.querySelector(".mod-label").textContent];
                return node.matches(".cat-body") ? read(node) : node.matches(".cat-empty") ? ["(" + node.textContent + ")"] : [];
            });
            return read(document.querySelector("#mods"));
        }""")

    def saved(self, page):
        page.wait_for_function("commands.some(command => command[0] === 'modlist')")
        text = page.evaluate("commands.filter(command => command[0] === 'modlist').at(-1)[1]")
        page.evaluate("commands.length = 0")
        return json.loads(text)

    def drag(self, page, source, target, place=0.5, release=True):
        page.locator(source).scroll_into_view_if_needed()
        start = page.locator(source).bounding_box()
        page.mouse.move(start["x"] + 60, start["y"] + start["height"] / 2)
        page.mouse.down()
        page.mouse.move(start["x"] + 70, start["y"] + start["height"] / 2 + 10, steps=3)
        end, area = page.locator(target).bounding_box(), page.locator("#mods").bounding_box()
        above = end["y"] < area["y"]
        if above or end["y"] + end["height"] > area["y"] + area["height"]:
            # Holding the pointer at the edge scrolls the list.
            page.mouse.move(area["x"] + 60, area["y"] + (6 if above else area["height"] - 6))
            page.wait_for_function("""([target, above]) => {
                const list = document.querySelector("#mods"), rect = document.querySelector(target).getBoundingClientRect();
                const area = list.getBoundingClientRect();
                return above ? rect.top >= area.top + 45 || list.scrollTop === 0
                    : rect.bottom <= area.bottom - 45 || list.scrollTop + list.clientHeight >= list.scrollHeight - 1;
            }""", arg=[target, above])
            end = page.locator(target).bounding_box()
        page.mouse.move(end["x"] + 60, end["y"] + end["height"] * place, steps=4)
        if release:
            page.mouse.up()
            self.settle(page)

    MODS = {"alpha": suggest("power"), "beta": suggest("power"), "gamma": suggest("power", nested="Quantum"),
            "delta": suggest("nwg", "NWG"), "epsilon": suggest("nwg", "NWG", "Sockets"), "zeta": None,
            "eta": suggest("removed-builtin")}

    def test_authors_categories_nest_and_unknown_ones_are_uncategorized(self):
        page = self.open(self.MODS)
        self.assertEqual(self.outline(page), ["Caretaker Kit",
            ["Generators & batteries 3", ["Quantum 1", "Gamma"], "Alpha", "Beta"],
            ["NWG 2", ["Sockets 1", "Epsilon"], "Delta"], ["Uncategorized 2", "Eta", "Zeta"]])

    def test_plain_list_without_categories(self):
        page = self.open({"beta": None, "alpha": None})
        self.assertEqual(self.outline(page), ["Caretaker Kit", "Alpha", "Beta"])
        self.assertEqual(page.locator("#mods section").count(), 0)
        page.locator("#star-beta").click()
        self.assertEqual(self.outline(page), ["Caretaker Kit", ["Favorites 1", "Beta"], ["Uncategorized 1", "Alpha"]])

    def test_favorites_and_collapse_survive_a_restart(self):
        page = self.open(self.MODS)
        page.locator("#star-gamma").click()
        page.locator("#star-alpha").click()
        page.locator("#cat-nwg").click()
        expected = ["Caretaker Kit", ["Favorites 2", "Gamma", "Alpha"], ["Generators & batteries 1", "Beta"], ["NWG 2"],
                    ["Uncategorized 2", "Eta", "Zeta"]]
        self.assertEqual(self.outline(page), expected)
        layout = self.saved(page)
        self.assertEqual((layout["favorites"], layout["closed"]), (["gamma", "alpha"], ["nwg"]))
        again = self.open(self.MODS, json.dumps(layout))
        self.assertEqual(self.outline(again), expected)
        again.locator("#star-gamma").click()
        self.assertIn(["Quantum 1", "Gamma"], self.outline(again)[2])

    def test_dragging_moves_and_orders_mods(self):
        page = self.open(self.MODS)
        self.drag(page, "#mod-zeta", "#mod-beta", 0.2)
        self.assertEqual(self.outline(page)[1], ["Generators & batteries 4", ["Quantum 1", "Gamma"], "Alpha", "Zeta", "Beta"])
        self.drag(page, "#mod-alpha", '[id="cat-nwg/sockets"]')
        self.assertEqual(self.outline(page)[2], ["NWG 3", ["Sockets 2", "Alpha", "Epsilon"], "Delta"])
        layout = self.saved(page)
        self.assertEqual(layout["placed"], {"zeta": "power", "alpha": "nwg/sockets"})
        # Back at the author's choice, the mod follows its author again.
        self.drag(page, "#mod-alpha", "#mod-beta", 0.9)
        self.assertEqual(self.saved(page)["placed"], {"zeta": "power"})
        # The release is not a click, so the open mod stays.
        self.assertEqual(page.locator("#mod-title").inner_text(), "Caretaker Kit")

    def test_dragging_a_category_and_cancelling(self):
        page = self.open(self.MODS)
        before = self.outline(page)
        self.drag(page, "#cat-nwg", "#cat-power", 0.1, release=False)
        self.assertEqual(page.locator(".drag-ghost").inner_text(), "NWG")
        page.keyboard.press("Escape")
        page.mouse.up()
        self.settle(page)
        self.assertEqual(self.outline(page), before)
        self.assertEqual(page.locator(".drag-ghost,.drop-line").count(), 0)
        self.assertEqual(page.evaluate("commands"), [])
        self.drag(page, "#cat-nwg", "#cat-power", 0.1)
        self.assertEqual([row[0] for row in self.outline(page)[1:]],
                         ["NWG 2", "Generators & batteries 3", "Uncategorized 2"])
        self.drag(page, '[id="cat-nwg/sockets"]', "#mod-alpha")
        self.assertEqual(self.outline(page)[2], ["Generators & batteries 4", ["Quantum 1", "Gamma"], ["Sockets 1", "Epsilon"],
                                                 "Alpha", "Beta"])
        self.assertEqual(self.saved(page)["parents"], {"nwg/sockets": "power"})

    def test_player_category_create_rename_nest_and_delete(self):
        page = self.open(self.MODS)
        page.get_by_role("button", name="New category", exact=True).click()
        page.keyboard.type("Everyday")
        page.keyboard.press("Enter")
        self.assertEqual(self.outline(page)[1], ["Everyday 0", "(Drag mods here)"])
        self.drag(page, "#mod-zeta", ".cat-empty")
        page.locator("#cat-_p1").click(button="right")
        page.get_by_role("menuitem", name="New nested category").click()
        page.keyboard.type("Rare")
        # A click elsewhere keeps the name and still reaches the row.
        page.locator("#mod-delta").click()
        self.assertEqual(page.locator("#mod-title").inner_text(), "Delta")
        self.drag(page, "#mod-beta", '[id="cat-_p2"]')
        self.assertEqual(self.outline(page)[1], ["Everyday 2", ["Rare 1", "Beta"], "Zeta"])
        page.locator("#cat-power").click(button="right")
        page.get_by_role("menuitem", name="Rename").click()
        page.keyboard.type("Electricity")
        page.keyboard.press("Enter")
        self.assertEqual(self.outline(page)[2][0], "Electricity 2")
        layout = self.saved(page)
        self.assertEqual(layout["names"], {"_p1": "Everyday", "_p2": "Rare", "power": "Electricity"})
        page = self.open(self.MODS, json.dumps(layout))
        page.locator("#cat-_p2").click(button="right")
        page.get_by_role("menuitem", name="Delete category").click()
        self.assertEqual(self.outline(page)[1], ["Everyday 2", "Beta", "Zeta"])
        page.locator("#cat-_p1").click(button="right")
        page.get_by_role("menuitem", name="Delete category").click()
        self.assertEqual(self.outline(page)[1:], [["Electricity 3", ["Quantum 1", "Gamma"], "Alpha", "Beta"],
            ["NWG 2", ["Sockets 1", "Epsilon"], "Delta"], ["Uncategorized 2", "Eta", "Zeta"]])

    def test_menu_moves_a_mod_and_reset_restores_the_authors_layout(self):
        page = self.open(self.MODS)
        original = self.outline(page)
        page.locator("#mod-zeta").click(button="right")
        page.keyboard.press("Escape")
        self.assertEqual(page.locator(".list-popup").count(), 0)
        page.locator("#mod-zeta").click(button="right")
        page.get_by_role("menuitem", name="Quantum").click()
        self.assertEqual(self.outline(page)[1][1], ["Quantum 2", "Gamma", "Zeta"])
        page.locator("#star-delta").click()
        page.get_by_role("button", name="Mod list options").click()
        page.get_by_role("menuitem", name="Restore authors’ layout").click()
        page.get_by_role("button", name="Restore layout").click()
        self.assertEqual(self.outline(page)[1], ["Favorites 1", "Delta"])
        page.locator("#star-delta").click()
        self.assertEqual(self.outline(page), original)
        self.assertEqual({key: value for key, value in self.saved(page).items() if value}, {})

    def test_search_filters_and_escape_clears_it_first(self):
        page = self.open(self.MODS)
        page.locator("#cat-power").click()
        page.locator("#list-search").fill("AMM")
        self.assertEqual(self.outline(page), [["Generators & batteries 1", ["Quantum 1", "Gamma"]]])
        page.locator("#list-search").fill("sock")
        self.assertEqual(self.outline(page), [["NWG 1", ["Sockets 1", "Epsilon"]]])
        page.locator("#list-search").fill("nothing like it")
        self.assertEqual(self.outline(page), ["(No mods found)"])
        page.keyboard.press("Escape")
        self.assertEqual(len(self.outline(page)), 4)
        self.assertFalse(page.evaluate("commands.some(command => command[0] === 'close')"))
        page.keyboard.press("Escape")
        page.wait_for_function("commands.some(command => command[0] === 'close')")

    def test_absent_mods_keep_their_place(self):
        layout = dict(favorites=["gone", "alpha"], placed={"gone2": "_p1", "beta": "missing-category"},
                      order={"_p1": ["m:gone2", "m:zeta"]}, names={"_p1": "Mine"}, parents={}, closed=[])
        page = self.open(self.MODS, json.dumps(layout))
        self.assertEqual(self.outline(page)[1], ["Favorites 1", "Alpha"])
        self.assertIn("Beta", self.outline(page)[2])
        page.locator("#star-beta").click()
        saved = self.saved(page)
        self.assertEqual(saved["favorites"], ["gone", "alpha", "beta"])
        self.assertEqual(saved["placed"], layout["placed"])
        self.assertEqual(saved["order"], layout["order"])

    def test_damaged_layout_opens_the_default_list(self):
        for layout in ("{", "[]", "null", '{"favorites":"alpha","placed":[1],"order":{"power":7},"names":{"_p1":5},"closed":{}}'):
            with self.subTest(layout=layout):
                self.assertEqual(len(self.outline(self.open(self.MODS, layout))), 4)

    def test_saving_the_list_leaves_settings_usable_and_precedes_closing(self):
        page = self.open(self.MODS, initialMod="alpha")
        page.evaluate("hold = true")
        page.locator("#star-beta").click()
        page.wait_for_function("document.title.includes('|modlist|')")
        self.assertTrue(page.locator("#apply").is_enabled())
        self.assertEqual(page.locator("#state").inner_text(), "")
        page.get_by_role("switch", name="Enabled").click()
        page.locator("#star-gamma").click()
        page.locator("#apply").click()
        self.assertTrue(page.locator("#apply").is_disabled())
        page.evaluate("hold = false")
        page.wait_for_function("commands.length === 3")
        commands = page.evaluate("commands")
        self.assertEqual([command[0] for command in commands], ["modlist", "modlist", "apply"])
        self.assertEqual(json.loads(commands[1][1])["favorites"], ["beta", "gamma"])
        self.assertEqual(commands[2][1], "alpha/a/on:1.0.0:true")

    def test_failed_save_is_shown_and_offered_again(self):
        page = self.open(self.MODS)
        page.evaluate("accept = false")
        page.locator("#star-beta").click()
        page.wait_for_function("document.querySelector('#state').dataset.kind === 'error'")
        self.assertEqual(page.locator("#state").inner_text(), "Could not save settings.")
        page.evaluate("accept = true; commands.length = 0")
        page.locator("#close").click()
        page.wait_for_function("commands.length === 2")
        self.assertEqual([command[0] for command in page.evaluate("commands")], ["modlist", "close"])

    def test_long_layout_uses_parts_and_too_long_does_not_block_the_page(self):
        mods = {f"mod-{index}": suggest("power") for index in range(60)}
        page = self.open(mods)
        self.drag(page, "#mod-mod-3", "#mod-mod-1", 0.2)
        self.assertEqual(self.saved(page)["order"]["power"][1], "m:mod-3")
        page = self.open(mods, json.dumps({"favorites": ["x" * 60 + str(index) for index in range(1500)]}))
        page.locator("#star-mod-1").click()
        page.wait_for_function("document.querySelector('#state').dataset.kind === 'error'")
        page.locator("#close").click()
        page.wait_for_function("commands.some(command => command[0] === 'close')")

    def test_pending_edits_are_marked_through_collapsed_categories(self):
        page = self.open(self.MODS, initialMod="gamma")
        page.get_by_role("switch", name="Enabled").click()
        self.assertIn("mod-dirty", page.locator("#mod-gamma").get_attribute("class"))
        self.assertFalse(page.locator("#cat-power .cat-dot").is_visible())
        page.locator("#cat-power").click()
        self.assertTrue(page.locator("#cat-power .cat-dot").is_visible())
        self.assertEqual(page.locator("section.has-current").first.get_attribute("data-entry"), "c:power")

    def test_host_update_during_a_drag_waits_for_the_drop(self):
        page = self.open(self.MODS)
        self.drag(page, "#mod-zeta", "#mod-beta", 0.2, release=False)
        self.model["preferences"].append(group("theta"))
        self.model["categories"]["theta"] = suggest("power")
        page.evaluate("model => ckModsUpdate(model)", self.model)
        self.assertEqual(page.locator(".drop-line").count(), 1)
        page.mouse.up()
        self.settle(page)
        self.assertEqual(self.outline(page)[1],
                         ["Generators & batteries 5", ["Quantum 1", "Gamma"], "Alpha", "Zeta", "Beta", "Theta"])

    def test_list_scrolls_inside_the_window(self):
        mods = {f"mod-{index}": suggest(list(CATALOG)[index % 16]) for index in range(48)}
        for viewport in ((1920, 1080), (1280, 720), (1000, 700), (700, 740)):
            with self.subTest(viewport=viewport):
                page = self.open(mods, viewport=viewport)
                sizes = page.evaluate("""() => {
                    const list = document.querySelector("#mods"), side = document.querySelector(".sidebar").getBoundingClientRect();
                    const filters = document.querySelector(".field-filters").getBoundingClientRect(), rect = list.getBoundingClientRect();
                    return {scrolls:list.scrollHeight > list.clientHeight, width:list.scrollWidth - list.clientWidth,
                        fits:filters.bottom <= side.bottom + 1 && rect.bottom <= filters.top + 1, height:rect.height,
                        page:document.documentElement.scrollHeight - innerHeight};
                }""")
                self.assertTrue(sizes["scrolls"] and sizes["fits"], sizes)
                self.assertEqual(sizes["width"], 0)
                self.assertGreater(sizes["height"], 150)
                self.assertLessEqual(sizes["page"], 0)

    def test_slider_track_keeps_its_place_as_the_reading_grows(self):
        page = self.open({"alpha": None}, initialMod="alpha")
        self.model["preferences"][0]["fields"] = [
            dict(id="alpha/a/amount", label="Amount", type="number", widget="slider", value=5, defaultValue=5, min=0, max=1000, step=0.5),
            dict(id="alpha/a/mode", label="Mode", type="enum", widget="slider", value="off", defaultValue="off",
                 options=[dict(id="off", label="Off"), dict(id="far", label="As far as possible"), dict(id="on", label="On")])]
        page.evaluate("model => ckModsUpdate(model)", self.model)
        for index, values in ((0, ("5", "12.5", "1000", "999.5")), (1, ("0", "1", "2"))):
            slider = page.locator('input[type="range"]').nth(index)
            boxes = set()
            for value in values:
                slider.evaluate("(node, value) => { node.value = value; node.dispatchEvent(new Event('input')) }", value)
                box = slider.bounding_box()
                boxes.add((round(box["x"], 1), round(box["width"], 1)))
            self.assertEqual(len(boxes), 1, boxes)


if __name__ == "__main__":
    unittest.main()
