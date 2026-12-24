local ini = require("beacon_log.vendor.CaretakerKitIni")
local M = {}

function M.register(mod, client, modRoot)
    local text = assert(mod.i18n.define({
        sourceLocale = "en", names = { en = "English", ru = "Русский" },
        catalogs = {
            en = { report = "Report beacon status", display = "Display", visible = "Show range",
                radius = "Range", language = "Language", ["language.auto"] = "Game language",
                logs = "Logs" },
            ru = { report = "Показать состояние маяка", display = "Отображение", visible = "Показывать дальность",
                radius = "Дальность", language = "Язык", ["language.auto"] = "Язык игры",
                logs = "Журналы" },
        },
        picker = { widget = "segments" },
    }))
    local profile = os.getenv("LOCALAPPDATA")
    local path = assert(client.prepareUserFile("example.beacon-log", "config.ini", {
        legacyPath = profile and (profile .. "/CaretakerKit-BeaconLog-example.ini"),
        defaultPath = modRoot .. "/config.default.ini",
    }))
    local codec = assert(ini.codec({
        showRange = { section = "Display", key = "ShowRange", type = "boolean" },
        radius = { section = "Display", key = "Radius", type = "number" },
    }))
    local group = assert(mod.settings.define("display", {
        label = text:key("display"), storage = assert(client.settingsFile(path, codec)),
        fields = {
            { id = "showRange", label = text:key("visible"), type = "boolean", default = true },
            { id = "radius", label = text:key("radius"), valueType = "integer", default = 35,
                domain = { kind = "choices", values = { 25, 35, 50 } }, ui = { widget = "slider" } },
        },
    }))
    return group, text
end

return M
