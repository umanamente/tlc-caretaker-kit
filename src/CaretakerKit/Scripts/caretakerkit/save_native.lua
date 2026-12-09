local Native = {}
local VOYAGE, ENGINE = "/Script/Voyage.", "/Script/Engine."
local WORLD_KEYS = { world = "CaretakerKit.Settings", profile = "CaretakerKit.Profile" }
local MAX_PAYLOAD, MAX_FILE = 32768, 131072

local function valid(value)
    return value and value:IsValid()
end

local function isA(value, class)
    return valid(value) and value:IsA(class) == true
end

local function cdo(namespace, name)
    local object = StaticFindObject(namespace .. "Default__" .. name)
    assert(isA(object, namespace .. name), name .. " unavailable")
    return object
end

local function stringValue(value)
    return type(value) == "string" and value or value:ToString()
end

local function payload(raw)
    assert(type(raw) == "string" and #raw <= MAX_PAYLOAD and not raw:find("%z") and utf8.len(raw),
        "Invalid save data")
    return raw
end

function Native.readFile(path)
    local file, _, code = io.open(path, "rb")
    if not file then return code == 2 and "" or nil end
    local raw = file:read(MAX_FILE + 1)
    local closed = file:close()
    if raw and closed and #raw > 0 and #raw <= MAX_FILE then return raw end
end

-- Compare the file last read, keep one backup, and publish only verified staged bytes.
function Native.replaceFile(path, staged, expected)
    if Native.readFile(path) ~= expected then return nil, "settings_conflict" end
    local backup = path .. ".bak"
    if expected ~= "" then
        os.remove(backup)
        if not os.rename(path, backup) then return nil, "settings_write_failed" end
    end
    if os.rename(staged, path) then return true end
    if expected ~= "" then os.rename(backup, path) end
    return nil, "settings_write_failed"
end

function Native.new()
    return setmetatable({}, { __index = Native })
end

function Native:context()
    local ok, result = pcall(function()
        local game = FindFirstOf("VoyageGameInstance")
        if not isA(game, VOYAGE .. "VoyageGameInstance") then return end
        local player = game:GetPrimaryPlayer()
        if not isA(player, ENGINE .. "LocalPlayer") then return end
        local saves = cdo(VOYAGE, "VoyageSaveGame")
        local id = stringValue(saves:GetSaveGameUserId(player))
        if #id ~= 17 or not id:match("^765%d+$") then return end
        local root = stringValue(saves:GetSaveGameRootDirectory()):gsub("\\", "/"):gsub("/+$", "")
        if root == "" or root:find("%z") then return end
        local parent = root:match("^(.*)/[^/]+$")
        if not parent then return end
        local profile = { key = root .. "/" .. id, id = id, index = player:GetSaveGamePlatformUserIdK2(),
            localPrefix = parent .. "/CaretakerKit." .. id }
        local controller = player.PlayerController
        if not game:IsPlaying() or not isA(controller, VOYAGE .. "VoyagePlayerController")
            or not controller:IsLocalController() then return profile end
        local hud, state, world = controller:GetHUD(), controller.PlayerState, controller:GetWorld()
        if not isA(hud, VOYAGE .. "VoyageHUD") or not isA(state, VOYAGE .. "VoyagePlayerState") or not valid(world)
            or hud:GetOwningPlayerController():GetAddress() ~= controller:GetAddress()
            or state:GetWorld():GetAddress() ~= world:GetAddress()
            or hud:GetWorld():GetAddress() ~= world:GetAddress() then return profile end
        profile.world = table.concat({ profile.key, world:GetAddress(), controller:GetAddress(),
            hud:GetAddress(), state:GetAddress() }, "|")
        profile.controller = controller
        return profile
    end)
    if ok then return result end
end

-- A save predating Kit has no embedded world ID. Bind its first local edit
-- to the stock slot actually loaded, using a read-only fingerprint.
function Native:checkpoint(context, completed, auto)
    local ok, result = pcall(function()
        local subsystem = FindFirstOf("VoyageGameStateSubsystem")
        if not isA(subsystem, VOYAGE .. "VoyageGameStateSubsystem") then return end
        local slot = stringValue(subsystem:GetLastSaveTravelSlotName())
        if completed then
            slot = stringValue(auto and subsystem:GetLastAutoSaveSlotName() or subsystem:GetLastSaveSlotName())
        end
        local tail = slot:match("^" .. context.id .. "/" .. context.id .. "_(.+)$")
        if not tail or not (tail:match("^%d+$") or tail:match("^AutoSave_%d+$")) then return end
        local file = io.open(context.key .. "/" .. context.id .. "_" .. tail .. ".sav", "rb")
        if not file then return end
        local size = file:seek("end")
        local first, last
        if size and size > 0 and file:seek("set", 0) then
            first = file:read(math.min(4096, size))
            if file:seek("set", math.max(0, size - 4096)) then last = file:read(math.min(4096, size)) end
        end
        file:close()
        if not first or not last then return end
        local hash = 0xcbf29ce484222325
        local sample = tail .. "\0" .. first .. last
        for i = 1, #sample do hash = (hash ~ sample:byte(i)) * 0x100000001b3 end
        return string.format("%016x%016x", size, hash)
    end)
    if ok then return result end
end

local function readHUD(library, controller, name)
    local out = {}
    local found = library:GetPersistentHudData(controller, name, out)
    if found == false then return "" end
    assert(found == true and out.bIsString == true, "Invalid world save data")
    return payload(stringValue(out.StringValue))
end

function Native:readWorld(context, scope)
    local ok, raw = pcall(function()
        return readHUD(cdo(VOYAGE, "VoyageBlueprintUIFunctionLibrary"), context.controller,
            FName(WORLD_KEYS[scope or "world"], EFindName.FNAME_Add))
    end)
    if ok then return raw end
    return nil, "settings_read_failed"
end

function Native:writeWorld(context, expected, raw, scope)
    local attempted = false
    local ok, result, reason = pcall(function()
        payload(raw)
        local current = self:context()
        if not current or current.world ~= context.world then return nil, "settings_conflict" end
        local library = cdo(VOYAGE, "VoyageBlueprintUIFunctionLibrary")
        local name = FName(WORLD_KEYS[scope or "world"], EFindName.FNAME_Add)
        if readHUD(library, current.controller, name) ~= expected then return nil, "settings_conflict" end
        attempted = true
        assert(library:SetPersistentHudData(current.controller, name,
            { IntValue = 0, FloatValue = 0, StringValue = raw, bIsString = true }) == true)
        assert(readHUD(library, current.controller, name) == raw)
        local after = self:context()
        assert(after and after.world == current.world)
        return true
    end)
    if ok then return result, reason end
    return nil, attempted and "result_unknown" or "settings_write_failed"
end

function Native:guid()
    local ok, value = pcall(function()
        local library = cdo(ENGINE, "KismetGuidLibrary")
        return stringValue(library:Conv_GuidToString(library:NewGuid())):gsub("%-", ""):lower()
    end)
    if ok and #value == 32 and value:match("^[0-9a-f]+$") and value ~= string.rep("0", 32) then return value end
end

return Native
