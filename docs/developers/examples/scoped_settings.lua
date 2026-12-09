-- Keep account-wide preferences and world-specific settings in separate groups.
return function(mod, updateWorld)
    local profile = assert(mod.settings.define("profileDisplay", {
        label = "Profile display", storage = "mirrored", scope = "profile",
        fields = {{ id = "labels", label = "Show labels", type = "boolean", default = true }},
    }))
    local world = assert(mod.settings.define("worldBeacon", {
        label = "World beacon", storage = "save", scope = "world",
        fields = {{ id = "enabled", label = "Enable beacon", type = "boolean", default = false }},
    }))
    local function refresh(group)
        local value, status = group:get("enabled")
        if status == "ready" then updateWorld(value) end
    end
    assert(world:onChanged(refresh))
    refresh(world)
    return profile, world
end
