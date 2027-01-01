local client = require("beacon_log.vendor.CaretakerKitClient")
local settings = require("beacon_log.settings")
local mod = assert(client.connect({
    modId = "example.beacon-log", modName = "Beacon Log", modVersion = "1.0.0",
}))

local modRoot = assert(debug.getinfo(1, "S").source:gsub("\\", "/"):match("^@(.*)/Scripts/main%.lua$"))
local preferences, text = settings.register(mod, client, modRoot)
local showRange, radius
local function refresh(group)
    local visible, status = group:get("showRange")
    if status == "ready" then
        showRange, radius = visible, group:get("radius")
    else
        showRange, radius = nil, nil
    end
end
assert(preferences:onChanged(refresh))
refresh(preferences)

-- Suggest a nested category inside a built-in one. Kit translates "tools", the mod translates its own label.
if mod.ui.setCategory then
    assert(mod.ui.setCategory("tools", { id = "example.logs", label = text:key("logs") }))
end

local count = 0
local again = text:key("logAgain")
local report = assert(mod.actions.register("report", {
    label = mod.ui.richText(text:key("report")), buttonLabel = text:key("reportButton"), context = "any",
    buttonHint = mod.ui.richText(text:key("reportHint")),
    readButtonLabel = function() if count > 0 then return again end end,
    run = function(event)
        count = count + 1
        local range = showRange == nil and "unavailable" or (showRange and radius .. "m" or "hidden")
        print(string.format("[Beacon Log] invocation=%d source=%s range=%s\n", count, event.source, range))
    end,
}))
assert(mod.bindings.register(report, { default = "Ctrl+Shift+F10" }))
assert(mod.quickMenu.offer(report, { text = "LOG" }))
-- A harmless way to test confirmation from the menu, a shortcut or the wheel.
local reset = assert(mod.actions.register("resetCount", {
    label = text:key("counter"), buttonLabel = text:key("reset"), context = "any",
    buttonHint = text:key("counterHint"), confirm = mod.ui.richText(text:key("resetQuestion")),
    run = function() count = 0 end,
}))
assert(mod.bindings.register(reset, { default = "Ctrl+Shift+F9" }))
assert(mod.quickMenu.offer(reset, { text = "RST", defaultPinned = false }))
assert(mod:whenAvailable("ui", 1, "registerPage", function(ui)
    assert(ui.registerPage("main", { label = "Beacon Log", buttons = { report, reset } }))
end))

ModRef.OnUnload = function()
    mod:disconnect()
end
