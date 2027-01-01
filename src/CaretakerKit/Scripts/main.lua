local Client = require("caretakerkit.CaretakerKitClient")
local Locale = require("caretakerkit.locale")
local Service = require("caretakerkit.service")
local Menu = require("caretakerkit.menu")
local Hotkeys = require("caretakerkit.external_hotkeys")
local Wheel = require("caretakerkit.wheel")
local HostShortcuts = require("caretakerkit.host_shortcuts")
local Store = require("caretakerkit.binding_store")
local WheelLayout = require("caretakerkit.wheel_layout")
local Save = require("caretakerkit.save_store")
local NativeSave = require("caretakerkit.save_native")

local HOST_VERSION = "1.7.0"

local function log(message)
    print("[CaretakerKit] " .. message .. "\n")
end

local root = debug.getinfo(1, "S").source:gsub("\\", "/"):match("^@(.*)/Scripts/main%.lua$")
local loadManifest = loadfile(root .. "/Scripts/caretakerkit/manifest.lua", "t", {})
local manifest = loadManifest and loadManifest() or {}
local loadBindings, saveBindings = Store.new(Client._wire, root .. "/bindings.ck")
local loadWheel, saveWheel = Store.wheel(Client._wire, root .. "/wheel.ck")
local profile = Client._wire.localProfile()
local function userSetting(name, codec)
    codec = codec or Client._wire
    local fallback = root .. "/" .. name .. ".ck"
    if not profile or profile == "" then return Store.new(codec, fallback) end
    local function valid(bytes)
        local values = codec.decode(bytes)
        return values and values.format == "1"
    end
    local path, prepare, write = Client._wire.localLocation(profile, "host", name .. ".ck",
        profile .. "/CaretakerKit-" .. name .. ".ck", valid, fallback)
    local load, save = Store.new(codec, path)
    local lastError
    local function read()
        local ok, reason = prepare()
        if reason and reason ~= lastError then log(name .. ": " .. reason) end
        lastError = reason
        if ok then return load() end
        return {}
    end
    return read, function(values) return write(function() return save(values) end) end
end
local loadVisibility, saveVisibility = userSetting("visibility")
local loadLanguage, saveLanguage = userSetting("language")
local loadTheme, saveTheme = userSetting("theme")
local loadModList, saveModList = userSetting("modlist", Store.modListCodec(Client._wire))
Locale.preference = loadLanguage().language or "auto"
Locale.refresh(Client._menuEntry)
local saves = Save.new(Client._wire, NativeSave.new(), log)
local service = Service.new(Client._wire, { version = HOST_VERSION, recommendedClient = manifest.recommendedClient,
    sdkUrl = manifest.sdkUrl,
    loadVisibility = loadVisibility, saveVisibility = saveVisibility, saveLanguage = saveLanguage,
    loadTheme = loadTheme, saveTheme = saveTheme,
    loadModList = loadModList, saveModList = saveModList,
    protocols = "1", features = Client._wire.features, log = log, saves = saves,
    loadBindings = loadBindings, saveBindings = saveBindings, wheelLayout = WheelLayout.new(loadWheel, saveWheel) })
local menu = Menu.new(service, log)
local wheel = Wheel.new(menu, service, log)
menu.wheel = wheel
local active, lastError = true, nil
local lastNoticeOwner

local ok, loop = pcall(LoopInGameThreadWithDelay, 50, function()
    if not active then return end
    local ran, err = pcall(function()
        service:pump()
        if not service.loading then
            local owner = Client._wire.read(Client._menuEntry.noticeOwnerKey)
            if service.session and owner and owner.owner ~= lastNoticeOwner then
                Client._menuEntry.removeNotices()
                lastNoticeOwner = owner.owner
            end
            menu:pump()
        end
    end)
    if not ran and lastError ~= tostring(err) then
        lastError = tostring(err)
        log(lastError)
    end
end)
if not ok or not loop then log("game thread unavailable: " .. tostring(loop)); return end

local function inputFrame()
    if not active or service.loading then return end
    local ran, err = pcall(function()
        menu:sampleShortcut()
        wheel:pump()
        HostShortcuts.sample(service, menu, wheel.observedPC, wheel.game)
        menu:animate()
    end)
    if not ran then
        wheel:reset()
        if lastError ~= tostring(err) then lastError = tostring(err); log("quick menu: " .. lastError) end
    end
end
local frameOK, frame
if type(LoopInGameThreadAfterFrames) == "function" then
    frameOK, frame = pcall(LoopInGameThreadAfterFrames, 1, inputFrame)
end
if not frameOK or not frame then frameOK, frame = pcall(LoopInGameThreadWithDelay, 10, inputFrame) end
menu.hasInputFrame = frameOK and frame ~= nil and frame ~= false
service.hasInputFrame = menu.hasInputFrame
if frameOK and frame and Key then
    local function bind(code, event)
        if not code then return end
        local bound = pcall(RegisterKeyBind, code, {}, function()
            if active and not service.loading then wheel:signal(event) end
        end)
        if not bound then log("quick menu key binding unavailable: " .. event) end
    end
    bind(Key.LEFT_MOUSE_BUTTON, "mousePress")
elseif not frameOK or not frame then
    log("quick menu input frame unavailable")
end

if type(RegisterLoadMapPreHook) == "function" and type(RegisterLoadMapPostHook) == "function" then
    RegisterLoadMapPreHook(function()
        service.loading = true
        Hotkeys.cancel()
        service:cancel()
        saves:travel()
        wheel:reset()
        pcall(menu.stop, menu)
    end)
    RegisterLoadMapPostHook(function() service.loading = false end)
end

local saveHooks = {}
local function saveEvent(event, callback)
    if type(RegisterHook) ~= "function" then return end
    local path = "/Script/Voyage.VoyageSaveIndicatorWidget:" .. event
    local ok, pre, post = pcall(RegisterHook, path, function(_, ...)
        if not active or service.loading then return end
        local ran, err = pcall(callback, ...)
        if not ran then log(event .. ": " .. tostring(err)) end
    end)
    if ok then saveHooks[#saveHooks + 1] = {path, pre, post} end
end
saveEvent("OnSaveGameBegin", function(player)
    saves:beginSave(player:get():GetSaveGamePlatformUserIdK2())
end)
saveEvent("OnSaveGameCompleted", function(index, success, auto)
    saves:completeSave(index:get(), success:get(), auto:get())
end)

ModRef.OnUnload = function()
    active = false
    Hotkeys.cancel()
    if type(UnregisterHook) == "function" then
        for _, hook in ipairs(saveHooks) do pcall(UnregisterHook, table.unpack(hook)) end
    end
    if CancelDelayedAction then pcall(CancelDelayedAction, loop) end
    if CancelDelayedAction and frame then pcall(CancelDelayedAction, frame) end
    service:stop()
    wheel:reset()
    pcall(menu.stop, menu)
end
