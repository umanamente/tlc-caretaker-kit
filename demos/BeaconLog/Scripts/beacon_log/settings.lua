local ini = require("beacon_log.vendor.CaretakerKitIni")
local M = {}

function M.register(mod, client, modRoot)
    local text = assert(mod.i18n.define({
        sourceLocale = "en", names = { en = "English", ru = "Русский" },
        catalogs = {
            en = { report = "Report [accent]beacon status[/accent]", display = "Display", visible = "Show range",
                rangeHint = "Include the [info]distance[/info] in each report.",
                rangeHelp = "When off, the log says [warning]hidden[/warning]. The saved range stays [success]unchanged[/success].",
                radius = "Range", language = "Language", ["language.auto"] = "Game language",
                logs = "Logs", reportButton = "Log", logAgain = "Log again",
                reportHint = "Write the current range to the [info]UE4SS[/info] log.",
                counter = "Report counter", reset = "Reset", resetQuestion = "Start the count over at [warning]zero[/warning]?",
                counterHint = "Existing log entries stay in the file." },
            ru = { report = "Показать [accent]состояние маяка[/accent]", display = "Отображение", visible = "Показывать дальность",
                rangeHint = "Включать [info]расстояние[/info] в каждый отчёт.",
                rangeHelp = "Если выключить, в журнале появится [warning]hidden[/warning]. Дальность [success]сохранится[/success].",
                radius = "Дальность", language = "Язык", ["language.auto"] = "Язык игры",
                logs = "Журналы", reportButton = "Записать в журнал", logAgain = "Записать ещё раз",
                reportHint = "Записать текущую дальность в журнал [info]UE4SS[/info].",
                counter = "Счётчик отчётов", reset = "Сбросить", resetQuestion = "Начать отсчёт с [warning]нуля[/warning]?",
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
            { id = "showRange", label = text:key("visible"), type = "boolean", default = true,
                shortDescription = mod.ui.richText(text:key("rangeHint")),
                description = mod.ui.richText(text:key("rangeHelp")) },
            { id = "radius", label = text:key("radius"), valueType = "integer", default = 35,
                domain = { kind = "range", min = 5, max = 200 },
                ui = { widget = "slider", stops = { 5, 25, 35, 50, 100, 200 }, editable = true } },
        },
    }))
    return group, text
end

return M
