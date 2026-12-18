-- Kit's spelling is also the persistent chord format. Existing clients know the
-- navigation names on the left, but UE4SS exports the constants on the right.
local Keys = {}
local constants = {
    LEFT="LEFT_ARROW", RIGHT="RIGHT_ARROW", UP="UP_ARROW", DOWN="DOWN_ARROW",
    PRIOR="PAGE_UP", NEXT="PAGE_DOWN", INSERT="INS", DELETE="DEL",
}
local legacy = {}
for base, code in pairs(constants) do legacy[code] = base end

-- These FKeys aren't in the controllerChord table of shipped 1.x clients.
local extended = {
    OEM_COMMA="Comma", OEM_PERIOD="Period", OEM_MINUS="Hyphen", OEM_PLUS="Equals",
    OEM_ONE="Semicolon", OEM_TWO="Slash", OEM_THREE="Tilde", OEM_FOUR="LeftBracket",
    OEM_FIVE="Backslash", OEM_SIX="RightBracket", OEM_SEVEN="Apostrophe",
    ADD="Add", SUBTRACT="Subtract", MULTIPLY="Multiply", DIVIDE="Divide", DECIMAL="Decimal",
    CAPS_LOCK="CapsLock", NUM_LOCK="NumLock", SCROLL_LOCK="ScrollLock",
}
local labels = {
    OEM_COMMA=",", OEM_PERIOD=".", OEM_MINUS="-", OEM_PLUS="=", OEM_ONE=";", OEM_TWO="/",
    OEM_THREE="`", OEM_FOUR="[", OEM_FIVE="\\", OEM_SIX="]", OEM_SEVEN="'",
    ADD="Num +", SUBTRACT="Num -", MULTIPLY="Num *", DIVIDE="Num /", DECIMAL="Num .",
    CAPS_LOCK="Caps Lock", NUM_LOCK="Num Lock", SCROLL_LOCK="Scroll Lock",
}
local fromGame = { SPACEBAR="SPACE", ENTER="RETURN", PAGEUP="PRIOR", PAGEDOWN="NEXT" }
for i, word in ipairs({"Zero","One","Two","Three","Four","Five","Six","Seven","Eight","Nine"}) do
    local code = "NUM_" .. word:upper()
    extended[code], labels[code] = "NumPad" .. word, "Num " .. (i-1)
end
for base, name in pairs(extended) do fromGame[name:upper()] = base end

function Keys.fromGame(name)
    return fromGame[name:upper()] or name:upper()
end

function Keys.constant(base)
    return constants[base] or base
end

function Keys.label(value)
    return (value:gsub("[^+]+$", labels))
end

function Keys.canonical(value)
    return (value:gsub("[^+]+$", legacy))
end

function Keys.base(value)
    return Keys.canonical(value):match("[^+]+$")
end

function Keys.controller(wire, value)
    local name, modifiers = wire.controllerChord(value)
    if name then return name, modifiers end
    local _, _, _, base, held = wire.chord(value)
    return extended[base], held
end

-- Validate before writing an override. The original default is always sent
-- back verbatim, as its UE4SS callback is keyed by the exact original string.
function Keys.resolve(wire, value)
    if type(value) ~= "string" or #value > 48 then return end
    local name, key, codes, base, mods = wire.chord(Keys.canonical(value))
    if not name or not codes then return end
    if extended[base] then return name, extended[base], mods, true end
    if not key and not (Key and Key[Keys.constant(base)]) then return end
    local gameKey = wire.controllerChord(name)
    if gameKey then return name, gameKey, mods, false end
end

return Keys
