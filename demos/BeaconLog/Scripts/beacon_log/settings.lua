local ini = require("beacon_log.vendor.CaretakerKitIni")
local M = {}

function M.register(mod, client, modRoot)
    local text = assert(mod.i18n.define({
        sourceLocale = "en", names = { en = "English", ru = "Русский" },
        catalogs = {
            en = { report = "Report beacon status", display = "Display", visible = "Show range",
                radius = "Range", language = "Language", ["language.auto"] = "Game language",
                logs = "Logs", reportButton = "Log", logAgain = "Log again",
                reportHint = "Write the current range to the UE4SS log.",
                counter = "Report counter", reset = "Reset", resetQuestion = "Start the count over at zero?",
                counterHint = "Existing log entries stay in the file." },
            ru = { report = "Показать состояние маяка", display = "Отображение", visible = "Показывать дальность",
                radius = "Дальность", language = "Язык", ["language.auto"] = "Язык игры",
                logs = "Журналы", reportButton = "Записать в журнал", logAgain = "Записать ещё раз",
                reportHint = "Записать текущую дальность в журнал UE4SS.",
                counter = "Счётчик отчётов", reset = "Сбросить", resetQuestion = "Начать отсчёт с нуля?",
                counterHint = "Старые записи останутся в журнале." },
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
                domain = { kind = "range", min = 5, max = 200 },
                ui = { widget = "slider", stops = { 5, 25, 35, 50, 100, 200 }, editable = true } },
        },
    }))
    return group, text
end

return M
