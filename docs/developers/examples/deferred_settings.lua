-- Pass your mod's game-thread scheduler as enqueue. It must call each accepted task once.
-- This example deliberately uses a session-owned snapshot so completion is observable.
return function(mod, enqueue)
    local values, revision = {}, 0
    return mod.settings.define("deferred", {
        label = "Deferred display", async = true,
        fields = {{ id = "enabled", label = "Enabled", type = "boolean", default = true }},
        storage = {
            read = function() return values, revision end,
            apply = function(changes, expected, complete)
                enqueue(function()
                    if expected ~= revision then
                        complete(nil, "settings_conflict")
                        return
                    end
                    for key, value in pairs(changes) do values[key] = value end
                    revision = revision + 1
                    complete(true)
                end)
                return "pending"
            end,
        },
    })
end
