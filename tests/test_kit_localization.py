import re
import unittest
from html.parser import HTMLParser

from test_prototype import CLIENT, ROOT, Engine


class ShellLabels(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tag = None
        self.labels = set()

    def handle_starttag(self, tag, attrs):
        self.tag = tag
        for name, value in attrs:
            if name in {"aria-label", "title", "placeholder"} and value:
                self.labels.add(value)

    def handle_data(self, data):
        if self.tag not in {"style", "script"} and re.search(r"[a-z]", data, re.I):
            self.labels.add(data.strip())


class KitLocalizationTests(unittest.TestCase):
    def test_shipped_catalogs_cover_browser_and_native_keys(self):
        lua = Engine().sandbox()
        sdk = lua.execute(CLIENT)
        entry = sdk["_menuEntry"]
        locale = lua.eval('require("caretakerkit.locale")')[0]
        locale.refresh(entry)
        languages = [item[1] for _, item in entry.locales.items()]
        self.assertCountEqual(languages, ["en", "de", "es-419", "es-ES", "fi", "fr", "it", "ja",
                                          "pl", "pt-BR", "ru", "sv-FI", "uk", "zh-Hans"])
        root = ROOT / "src/CaretakerKit"
        data = root / "Scripts/caretakerkit/locales"
        catalogs = {p.stem:dict(lua.execute(p.read_text(encoding="utf-8")).items()) for p in data.glob("*.lua")}
        self.assertCountEqual(catalogs, set(languages) - {"en"})
        keys = set(catalogs["ru"])
        for template in (ROOT / "tools/prototypes/mod-settings/index.html", root / "UI/wheel.html"):
            shell = ShellLabels()
            shell.feed(template.read_text(encoding="utf-8"))
            self.assertFalse(shell.labels - keys - {"Caretaker Kit", "PaintManager"}, str(template))
        calls = re.compile(r'''(?:ckText|Locale\.text)\(\s*(["'])([^"'\n]+)\1''')
        for path in [*root.rglob("*.js"), *root.rglob("*.html"), *root.rglob("*.lua"),
                     ROOT / "tools/prototypes/mod-settings/shortcut.js"]:
            if data not in path.parents:
                self.assertFalse({key for _, key in calls.findall(path.read_text("utf-8"))} - keys, str(path))
        for language, catalog in catalogs.items():
            with self.subTest(language=language):
                self.assertEqual(set(catalog), keys)
                for key, value in catalog.items():
                    self.assertTrue(value.strip(), key)
                    self.assertCountEqual(re.findall(r"\{\d+\}", key), re.findall(r"\{\d+\}", value), key)
                locale.preference = language
                locale.refresh(entry)
                self.assertEqual(locale.text("Mod Settings"), catalog["Mod Settings"])
                self.assertIn(catalog["Mod Settings"], locale.browserScript())
        for tag, expected in (("es_MX","es-419"), ("pt","pt-BR"), ("sv-SE","sv-FI"),
                              ("zh-CN","zh-Hans"), ("zh-Hant-TW","en"), ("fr-CA","fr"), ("unknown","en")):
            self.assertEqual(entry.resolveLanguage(tag), expected)
