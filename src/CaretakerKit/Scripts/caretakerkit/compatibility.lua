local Locale = require("caretakerkit.locale")
local Compatibility = {}

local function identifiers(text, numeric)
    if text == "" or text:find("[^A-Za-z0-9.%-]") then return end
    local parts = {}
    for part in (text .. "."):gmatch("([^.]*)%.") do
        if part == "" or (numeric and part:match("^0%d+$")) then return end
        parts[#parts + 1] = part
    end
    return parts
end

local function semver(value)
    if type(value) ~= "string" then return end
    local major, minor, patch, tail = value:match("^(%d+)%.(%d+)%.(%d+)(.*)$")
    if not major then return end
    local core = { major, minor, patch }
    for _, part in ipairs(core) do if part:match("^0%d+$") then return end end
    local plus = tail:find("+", 1, true)
    if plus then
        if not identifiers(tail:sub(plus + 1)) then return end
        tail = tail:sub(1, plus - 1)
    end
    if tail == "" then return core, {} end
    if tail:sub(1, 1) ~= "-" then return end
    local prerelease = identifiers(tail:sub(2), true)
    if prerelease then return core, prerelease end
end

local function lessNumber(left, right)
    if #left ~= #right then return #left < #right end
    return left < right
end

local function lessASCII(left, right)
    for i = 1, math.min(#left, #right) do
        local a, b = left:byte(i), right:byte(i)
        if a ~= b then return a < b end
    end
    return #left < #right
end

function Compatibility.older(installed, recommended)
    local left, leftPre = semver(installed)
    local right, rightPre = semver(recommended)
    if not left or not right then return false end
    for i = 1, 3 do if left[i] ~= right[i] then return lessNumber(left[i], right[i]) end end
    if #leftPre == 0 or #rightPre == 0 then return #leftPre > #rightPre end
    for i = 1, math.min(#leftPre, #rightPre) do
        local a, b = leftPre[i], rightPre[i]
        if a ~= b then
            local aNumeric, bNumeric = a:match("^%d+$"), b:match("^%d+$")
            if aNumeric and bNumeric then return lessNumber(a, b) end
            if aNumeric or bNumeric then return aNumeric ~= nil end
            return lessASCII(a, b)
        end
    end
    return #leftPre < #rightPre
end

local function orderedKeys(map)
    local keys = {}
    for key in pairs(map) do keys[#keys + 1] = key end
    table.sort(keys)
    return keys
end

local function publicLabel(text)
    -- Accept mod metadata only. Omit labels that look like paths or account identifiers.
    if not text or text:find("[/\\]") or text:match("^%a:") then return end
    if text:lower():find("steam[_ ]?id") or text:lower():find("steam_%d+:%d+:%d+")
        or text:find("%[[Uu]:%d+:%d+%]") then return end
    for digits in text:gmatch("%d+") do if #digits >= 17 then return end end
    return text
end

local function rowFor(service, entry, hostFeatures)
    local config = service.config
    local id = publicLabel(entry.id) or Locale.text("[redacted]")
    local pageId = orderedKeys(entry.pages)[1]
    local name = publicLabel(entry.name) or (pageId and publicLabel(entry.pages[pageId].label)) or id
    local row = { id = id, name = name, protocol = entry.protocol, clientVersion = entry.clientVersion,
        modVersion = publicLabel(entry.modVersion) or Locale.text("[redacted version]"), hostVersion = config.version,
        recommended = config.recommendedClient,
        features = table.concat(orderedKeys(entry.features), ", "), reasons = {} }
    row.outdated = Compatibility.older(row.clientVersion, row.recommended)
    local reasons = row.reasons
    if not row.protocol then
        reasons[#reasons + 1] = Locale.text("No common protocol. The mod runs in standalone mode.")
    else
        for _, key in ipairs(orderedKeys(entry.requested or {})) do
            if not entry.features[key] and #key <= 64 and publicLabel(key)
                and key:match("^[A-Za-z0-9_.%-]+%.%d+%.[A-Za-z0-9_.%-]+$") then
                local message
                if hostFeatures[key] then
                    message = Locale.text("Mod author: update the embedded SDK.")
                elseif entry.offered[key] then
                    message = Locale.text("Player: update Caretaker Kit to a version that supports this feature.")
                else
                    message = Locale.text("Both the embedded SDK and Caretaker Kit lack this feature.")
                end
                reasons[#reasons + 1] = key .. " — " .. message
            end
        end
    end
    if row.outdated then
        reasons[#reasons + 1] = Locale.text("Client update available. The mod author can update the embedded SDK.")
    end
    local recommended = row.recommended
    if Compatibility.older(recommended, row.clientVersion) then recommended = nil end
    local report = {
        name .. (name ~= id and " (" .. id .. ")" or "") .. " " .. row.modVersion,
        "Caretaker Kit " .. row.hostVersion,
        Locale.text("Embedded SDK ") .. (publicLabel(row.clientVersion) or Locale.text("[redacted version]"))
            .. (recommended and Locale.text(", recommended ") .. recommended or ""),
        row.protocol and Locale.text("Negotiated protocol ") .. row.protocol or Locale.text("No negotiated protocol"),
        Locale.text("Available features: ") .. (row.features ~= "" and row.features or Locale.text("none")),
        #reasons > 0 and table.concat(reasons, "\n") or Locale.text("All requested features are available."),
    }
    if config.sdkUrl then report[#report + 1] = Locale.text("Official SDK: ") .. config.sdkUrl end
    row.report = table.concat(report, "\n")
    return row
end

function Compatibility.rows(service)
    local rows = {}
    local hostFeatures = service.wire.words(service.config.features)
    for _, id in ipairs(orderedKeys(service.clients)) do
        rows[#rows + 1] = rowFor(service, service.clients[id], hostFeatures)
    end
    return rows
end

return Compatibility
