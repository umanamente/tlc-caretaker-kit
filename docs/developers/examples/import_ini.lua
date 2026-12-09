-- Call defineImported(mod, legacy) with a client.settingsFile adapter for your old INI.
-- The new local JSON group becomes the writable source after the first import.
return function(mod, legacy)
    return mod.settings.define("importedDisplay", {
        label = "Imported display",
        fields = {
            { id = "showRange", label = "Show range", type = "boolean", default = true },
            { id = "radius", label = "Range", type = "number", default = 35 },
        },
        importFrom = function()
            local values, revision = legacy.read()
            if not values then return nil, revision end
            if revision == "" then return nil, "missing" end
            return values
        end,
    })
end
