-- English keys belong to Kit. Mod labels and player-entered names never enter this catalog.
local Locale = {language="en", gameLanguage="en", preference="auto", locales={}}

function Locale.supports(code)
    if code == "auto" then return true end
    for _, item in ipairs(Locale.locales) do
        if item[1] == code then return true end
    end
    return false
end

function Locale.refresh(entry)
    Locale.locales = entry.locales
    Locale.gameLanguage = entry.resolveLanguage(entry.gameLanguage())
    if not Locale.supports(Locale.preference) then Locale.preference = "auto" end
    Locale.language = Locale.preference == "auto" and Locale.gameLanguage or Locale.preference
end

local function messages()
    if Locale.language ~= "en" then return require("caretakerkit.locales." .. Locale.language) end
end

function Locale.text(english)
    local catalog = messages()
    return catalog and catalog[english] or english
end

local function quote(text)
    return '"' .. text:gsub('[%z\1-\31\\"<]', function(char)
        return string.format("\\u%04x",char:byte())
    end) .. '"'
end

-- Keep the native and CEF translations identical and send only the active language.
function Locale.browserScript()
    local pairsJS, names = {}, {}
    for key, value in pairs(messages() or {}) do
        pairsJS[#pairsJS+1] = quote(key) .. ":" .. quote(value)
    end
    for _, item in ipairs(Locale.locales) do
        names[#names+1] = quote(item[1]) .. ":" .. quote(item[2])
    end
    return "window.ckMessages={" .. table.concat(pairsJS,",") .. "};window.ckLanguages={" .. table.concat(names,",") .. "};\n"
end

return Locale
