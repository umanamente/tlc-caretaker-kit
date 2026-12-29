local client = require("ck_demo_alpha.vendor.CaretakerKitClient")
local mod, reason = client.connect({ modId = "caretakerkit.demo.alpha", modName = "Demo Alpha", modVersion = "0.1.0" })
assert(mod, reason)
if mod.ui.setIcon then assert(mod.ui.setIcon("tools")) end
if mod.ui.setCategory then assert(mod.ui.setCategory("tools")) end

if mod.settings then
    assert(mod.settings.define("display", {
        label = "Demo Alpha",
        fields = {
            { id = "enabled", type = "boolean", label = "Enabled", default = true },
            { id = "scale", type = "number", label = "Scale", default = 1, min = 0.5, max = 2, step = 0.25 },
            { id = "caption", type = "string", label = "Caption", default = "" },
        },
    }))
end

local count = 0
local action = assert(mod.actions.register("ping", {
    label = "Ping Alpha",
    context = "any",
    run = function(event)
        count = count + 1
        print(string.format("[CaretakerKit Demo Alpha] invocation=%d source=%s route=%s\n",
            count, event.source, event.session and "host" or "local"))
    end,
}))
assert(mod.quickMenu.offer(action, { text = "A", background = "#214847", foreground = "#B4EEDF", direction = "N" }))
assert(mod.bindings.register(action, { default = "Ctrl+Shift+F6", showIn = { framework = true } }))
assert(mod:whenAvailable("ui", 1, "registerPage", function(ui)
    assert(ui.registerPage("demo", { label = "Demo Alpha", buttons = { action } }))
end))

if ModRef then ModRef.OnUnload = function() mod:disconnect() end end
