"""Palette contracts for the offline browser documents."""
import re
import unittest

from test_prototype import CLIENT, Engine, payload


class ThemeTests(unittest.TestCase):
    def test_old_host_keeps_plain_labels_and_never_receives_tagged_text(self):
        engine = Engine()
        host = engine.host(features="settings.1.define,settings.2.fields,actions.1.register,ui.1.buttonHints,ui.1.actionConfirmation")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute("""
            local mod = assert(sdk.connect({modId="plain",modVersion="1.0.0"}))
            local rich = mod.ui.richText
            local ref, reason = rich(42)
            assert(not ref and reason=="invalid_rich_text")
            assert(rich("[key]K[/accent] [color=red]X[/color]"):resolve()=="[key]K[/accent] [color=red]X[/color]")
            assert(not rich(string.rep("x",16385)):resolve())
            assert(rich(string.rep("[key]K[/key]",65)):resolve()==string.rep("K",65))
            assert(mod.actions.register("run",{label=rich("[accent]Run[/accent]"),buttonHint=rich("Use [key]E[/key]"),
                confirm=rich("Remove [danger]all[/danger]?"),run=function() end}))
            assert(mod.settings.define("tools",{label=rich("[info]Tools[/info]"),storage="session",fields={
                {id="a",label=rich("Use [accent]BOOST[/accent]"),type="boolean",default=false,
                description=rich("Hold [key]RMB[/key].")}}}))
        """)
        engine.ticks()
        host.execute("""
            local action=service.actions["plain/run"]
            local group=service.clients.plain.settings.tools
            assert(action.label=="Run" and action.buttonHint=="Use E" and action.confirmText=="Remove all?")
            assert(group.label=="Tools" and group.fields[1].label=="Use BOOST" and group.fields[1].description=="Hold RMB.")
            assert(not service.wire.read("client/plain").styles and not group.styles)
        """)

    def test_style_budget_never_displaces_action_labels_or_confirmation(self):
        engine = Engine()
        host = engine.host(features="actions.1.register,ui.1.richText,ui.1.buttonHints,ui.1.actionConfirmation")
        lua = engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute("""
            local mod=assert(sdk.connect({modId="full",modVersion="1.0.0"}))
            local title=mod.ui.richText(string.rep("[accent]X[/accent]",64))
            for i=1,24 do
                assert(mod.actions.register("a"..i,{label=title,buttonHint=title,confirm=title,run=function() end}))
            end
        """)
        engine.ticks()
        host.execute("""
            assert(#service.actionOrder==24 and not service.clients.full.styles)
            for _,id in ipairs(service.actionOrder) do
                local action=service.actions[id]
                assert(action.label==string.rep("X",64) and action.buttonHint==action.label)
                assert(action.confirm and action.confirmText==action.label)
            end
        """)

    def test_theme_survives_restart_and_rejects_unknown_values_or_failed_writes(self):
        Engine().sandbox().execute("""
            local Service = require("caretakerkit.service")
            local stored = {theme="bad"}
            local config = {loadTheme=function() return stored end,
                saveTheme=function(values) stored=values; return true end}
            local service = Service.new({},config)
            assert(service.theme=="classic" and service.highlights)
            assert(service:setTheme("ocean",false) and not Service.new({},config).highlights)
            assert(service:setTheme("classic") and not Service.new({},config).highlights)
            assert(service:setTheme("classic",true) and Service.new({},config).highlights)
            assert(not service:setTheme("unknown") and stored.theme=="classic")
            for _,name in ipairs({"midnight","ocean","industrial","contrast","classic"}) do
                assert(service:setTheme(name))
                assert(Service.new({},config).theme==name)
            end
            config.saveTheme=function() return false end
            assert(not service:setTheme("midnight",false) and service.theme=="classic" and service.highlights)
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
