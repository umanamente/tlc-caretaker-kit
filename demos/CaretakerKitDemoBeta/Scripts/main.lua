local client = require("ck_demo_beta.vendor.CaretakerKitClient")
local mod, reason = client.connect({ modId = "caretakerkit.demo.beta", modName = "Demo Beta", modVersion = "0.1.0" })
assert(mod, reason)

local count = 0
local action = assert(mod.actions.register("ping", {
    label = "Ping Beta",
    context = "any",
    run = function(event)
        count = count + 1
        print(string.format("[CaretakerKit Demo Beta] invocation=%d source=%s route=%s\n",
            count, event.source, event.session and "host" or "local"))
    end,
}))
assert(mod.quickMenu.offer(action, { text = "PING", background = "#5C452B", foreground = "#FFE1A7", direction = "E" }))
assert(mod.bindings.register(action, { default = "Ctrl+Shift+F7", showIn = { framework = true } }))
assert(mod:whenAvailable("ui", 1, "registerPage", function(ui)
    assert(ui.registerPage("demo", { label = "Demo Beta", buttons = { action } }))
end))

if ModRef then ModRef.OnUnload = function() mod:disconnect() end end
