"""Palette contracts for the offline browser documents."""
import re
import unittest

from test_prototype import payload


class ThemeTests(unittest.TestCase):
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
