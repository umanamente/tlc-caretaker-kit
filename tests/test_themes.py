"""Palette contracts for the offline browser documents."""
import re
import unittest

from test_prototype import Engine, payload


class ThemeTests(unittest.TestCase):
    def test_theme_survives_restart_and_rejects_unknown_values_or_failed_writes(self):
        Engine().sandbox().execute("""
            local Service = require("caretakerkit.service")
            local stored = {theme="bad"}
            local config = {loadTheme=function() return stored end,
                saveTheme=function(values) stored=values; return true end}
            local service = Service.new({},config)
            assert(service.theme=="classic")
            assert(not service:setTheme("unknown") and stored.theme=="bad")
            for _,name in ipairs({"midnight","ocean","industrial","contrast","classic"}) do
                assert(service:setTheme(name))
                assert(Service.new({},config).theme==name)
            end
            config.saveTheme=function() return false end
            assert(not service:setTheme("midnight") and service.theme=="classic")
            config.saveTheme=function() error("write error") end
            assert(not service:setTheme("ocean") and service.theme=="classic")
        """)

    def test_classic_is_embedded_in_settings_and_available_to_both_wheel_modes(self):
        _, files = payload()
        ui = {k.split("/")[-1]: v.decode() for k, v in files.items() if "/UI/" in k and k.endswith((".css", ".js", ".html"))}
        palette = ui["themes.css"]
        self.assertIn(palette, ui["mods.css"])
        self.assertNotIn("@import", ui["mods.css"])
        self.assertIn("--panel:#10272b", palette)
        self.assertIn("--aqua:#75dbcd", palette)
        self.assertIn("--empty-slot:#213238", palette)
        for name in ("mods.css", "game_input.css", "mod_list.css", "wheel.html", "wheel_settings.js"):
            styles = palette + ui[name]
            used = set(re.findall(r"var\((--[\w-]+)\)", styles))
            defined = set(re.findall(r"(--[\w-]+)\s*:", styles))
            dynamic = {"--fill", "--paint", "--accent", "--shift"}
            self.assertFalse(used - defined - dynamic, (name, used - defined - dynamic))
