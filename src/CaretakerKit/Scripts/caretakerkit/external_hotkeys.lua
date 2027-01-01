local Source = require("caretakerkit.hotkey_source")
local Scan = {}
local TICK_BUDGET = 0.030 -- seconds per game-thread callback, checked between operations
local MAX_STEPS = 480

-- Yield only from ordinary Lua. UE4SS directory access (including lazy fields)
-- needs the registered callback state, so the timer runs those requests directly.
local checkpoint = coroutine.yield
local function directoryField(dir, key)
    return checkpoint(function() return dir[key] end)
end

local function read(path, limit)
    local f <close>, reason, code = io.open(path, "rb")
    if not f then return nil, code == 2 and "missing" or reason end
    local chunks, size = {}, 0
    while size <= limit do
        local chunk, err = f:read(math.min(32768, limit + 1 - size))
        if err then return nil, err end
        if not chunk then break end
        size = size + #chunk
        chunks[#chunks + 1] = chunk
        if #chunk < 32768 then break end
        checkpoint()
    end
    if size > limit then return nil, "too large" end
    if #chunks > 1 then checkpoint() end
    local text = #chunks == 1 and chunks[1] or table.concat(chunks)
    if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end
    return text
end

local function norm(path)
    local parts = {}
    for part in path:gsub("\\","/"):gmatch("[^/]+") do
        if part == ".." then table.remove(parts)
        elseif part ~= "." then parts[#parts+1]=part:lower() end
    end
    return table.concat(parts,"/")
end

local function childPath(base,path)
    if path:match("^%a:") or path:match("^[/\\]") then return path end
    return base.."/"..path
end

local function childDirectories(node)
    local entries = {}
    for name, sub in pairs(node) do
        if type(sub)=="table" and name:sub(1,2)~="__" then
            entries[#entries+1]=name
            if #entries % 128 == 0 then checkpoint() end
        end
    end
    table.sort(entries)
    return entries
end

local function directories(root)
    local tree = assert(checkpoint(IterateGameDirectories), "directory enumeration unavailable")
    local loader = tree
    for _, key in ipairs({"Game", "Binaries", "Win64", "ue4ss"}) do
        loader = loader and rawget(loader, key)
    end
    local default = loader and rawget(loader, "Mods")
    local aim = norm(root)
    if default and norm(directoryField(default, "__absolute_path"))==aim then return default,loader end
    local function find(dir)
        local path = directoryField(dir, "__absolute_path")
        if path and norm(path)==aim then return dir end
        for _,name in ipairs(childDirectories(dir)) do
            local found=find(dir[name])
            if found then return found end
        end
    end
    for _,name in ipairs(childDirectories(tree)) do
        local found=find(tree[name])
        if found then return found,loader end
    end
end

local function configEntries(text, add)
    local section, line = "", 0
    for entry in (text.."\n"):gmatch("(.-)\n") do
        line=line+1
        if line % 64 == 0 then checkpoint() end
        local header=entry:match("^%s*%[([^%]]+)%]")
        if header then section=header else
            local key,value=entry:match("^%s*([%w_+-]+)%s*=%s*(.-)%s*$")
            if key and value~="" then add(section,key,value,line) end
        end
    end
end

-- The mod writes ordinary actions to Hotkeys, AutoLoot to ToggleKey, and
-- its three chest actions and cycle modifier to Controls (player_config.lua).
local primaryActions = {Context=true, Network=true, Routing=true, Deposit=true, Loadout=true}
local chestActions = {ChestSettings=true, ChestCopy=true, ChestPaste=true}
local actionScopes = {
    Network="global", Context="menu", Routing="menu", Deposit="world", Loadout="world",
    ChestSettings="world", ChestCopy="world", ChestPaste="world",
}
local actionLabels = {
    Context = "Chest or machine action",
    Network = "Open mod menu",
    Routing = "Toggle machine routing",
    Deposit = "Auto Deploy",
    Loadout = "Load active loadout",
    AutoLoot = "Toggle Auto Loot",
    ChestSettings = "Chest settings",
    ChestCopy = "Copy chest settings",
    ChestPaste = "Paste chest settings",
    LoadoutCycleModifier = "Cycle loadouts",
}
local namedKeys = {HOME=true, END=true, INSERT=true, DELETE=true, PAGEUP=true, PAGEDOWN=true,
    LMB=true, RMB=true, MMB=true, MOUSE4=true, MOUSE5=true}
local modifierNames = {CONTROL="Ctrl", CTRL="Ctrl", SHIFT="Shift", ALT="Alt"}

local function configuredChord(value)
    local compact = value:upper():gsub("%s", "")
    if compact:match("^%+") or compact:match("%+$") or compact:find("++", 1, true) then return end
    local key, mods = nil, {}
    for part in compact:gmatch("[^+]+") do
        local modifier = modifierNames[part]
        if modifier then
            if mods[modifier] then return end
            mods[modifier] = true
        else
            local f = tonumber(part:match("^F(%d+)$"))
            if key or not (namedKeys[part] or part:match("^[A-Z0-9]$") or (f and f >= 1 and f <= 24)) then return end
            key = part
        end
    end
    if not key then return end
    local parts = {}
    for _, name in ipairs({"Ctrl", "Shift", "Alt"}) do
        if mods[name] then parts[#parts + 1] = name end
    end
    parts[#parts + 1] = key
    return table.concat(parts, "+")
end

local function organized(text, rows, warn)
    local actions, cycle = {}, nil
    configEntries(text, function(section, field, value, line)
        local label
        if section == "Hotkeys" and primaryActions[field] or section == "Controls" and chestActions[field] then
            label = field
        elseif section == "AutoLoot" and field == "ToggleKey" then
            label = "AutoLoot"
        elseif section == "Controls" and field == "LoadoutCycleModifier" then
            cycle = {value=value, file="Config.ini", line=line, label=actionLabels[field]}
        end
        if label then
            local row = {file="Config.ini", line=line, label=actionLabels[label], scope=actionScopes[label]}
            actions[label] = row
            if value:upper():gsub("%s", "") == "NONE" then
                row.disabled = true
            else
                row.key = configuredChord(value)
                if not row.key then warn("OrganizedCaretaker/Config.ini:" .. line) end
            end
        end
    end)
    if cycle and actions.Loadout and actions.Loadout.key and cycle.value:lower() ~= "none" then
        cycle.scope = "world"
        cycle.key = configuredChord(cycle.value .. "+" .. actions.Loadout.key)
        if not cycle.key then warn("OrganizedCaretaker/Config.ini:" .. cycle.line) end
        rows[#rows + 1] = cycle
    end
    for _, row in pairs(actions) do
        if not row.disabled then rows[#rows + 1] = row end
    end
end

local function scanFiles(modsRoot, scan)
    local result = {mods = {}, warnings = {}}
    local jobs = {}
    local function warn(path)
        result.warnings[#result.warnings + 1] = path
    end
    local mods, loader = directories(modsRoot)
    if not mods then error("Mods directory unavailable: " .. modsRoot) end

    local controlFile = modsRoot .. "/mods.txt"
    local customControl = false
    if loader then
        local base = directoryField(loader, "__absolute_path")
        local cfg, err = read(base .. "/UE4SS-settings.ini", 256 * 1024)
        if not cfg and err ~= "missing" then warn("UE4SS-settings.ini") end
        configEntries(cfg or "", function(section, key, value)
            if section ~= "Overrides" then return end
            if key == "ControllingModsTxt" then
                controlFile = childPath(base, value)
                customControl = true
            elseif key == "+ModsFolderPaths" or
                    (key == "ModsFolderPath" and norm(childPath(base, value)) ~= norm(modsRoot)) then
                warn("ModsFolderPath: " .. value)
            end
        end)
    else
        warn("UE4SS-settings.ini")
    end

    local enabled = {}
    local list, err = read(controlFile, 512 * 1024)
    if not list and (customControl or err ~= "missing") then warn(controlFile) end
    local lineCount = 0
    for line in (list or ""):gmatch("[^\r\n]+") do
        lineCount = lineCount + 1
        if lineCount % 64 == 0 then checkpoint() end
        if not line:find(";", 1, true) then
            local name = line:gsub(" ", ""):match("^([^:]+):1")
            if name then enabled[name:lower()] = true end
        end
    end

    local function queueScripts(folder, relativeDir, group)
        for index, file in ipairs(directoryField(folder, "__files")) do
            if index % 64 == 0 then checkpoint() end
            local filename = file.__name:lower()
            if filename:match("%.lua$") and filename ~= "caretakerkitclient.lua" then
                jobs[#jobs + 1] = {group = group, path = file.__absolute_path, file = relativeDir .. "/" .. file.__name}
            end
        end
        for _, name in ipairs(childDirectories(folder)) do
            queueScripts(folder[name], relativeDir .. "/" .. name, group)
        end
    end

    local groups = {}
    for _, name in ipairs(childDirectories(mods)) do
        local dir = mods[name]
        if rawget(dir, "Scripts") and name:lower() ~= "caretakerkit" then
            local path = directoryField(dir, "__absolute_path")
            local active = enabled[name:lower()]
            if not active then
                local marker, markerError = read(path .. "/enabled.txt", 65536)
                active = marker ~= nil
                if not active and markerError ~= "missing" then warn(name .. "/enabled.txt") end
            end
            if active then
                local group = {name = name, rows = {}, clientIds = {}}
                groups[#groups + 1] = group
                queueScripts(dir.Scripts, "Scripts", group)
                if name:lower() == "organizedcaretaker" then
                    jobs[#jobs + 1] = {group = group, path = path .. "/Config.ini", file = "Config.ini"}
                end
            end
        end
    end

    scan.total = #jobs
    for index, job in ipairs(jobs) do
        checkpoint()
        local group = job.group
        local data = read(job.path, 2 * 1024 * 1024)
        if data and #data > 32768 then checkpoint() end
        if not data then
            warn(group.name .. "/" .. job.file)
        elseif job.file == "Config.ini" then
            organized(data, group.rows, warn)
        elseif data:find("RegisterKeyBind", 1, true) or
               (data:find("CaretakerKitClient", 1, true) and data:find("connect", 1, true)) then
            Source.inspect(data, job.file, group.name, group.rows, group.clientIds, checkpoint)
        end
        scan.done = index
    end
    for _, group in ipairs(groups) do
        if #group.rows > 0 then
            checkpoint()
            table.sort(group.rows, function(a, b)
                if (a.key == nil) ~= (b.key == nil) then return a.key ~= nil end
                if a.file == b.file then return a.line < b.line end
                return a.file < b.file
            end)
            result.mods[#result.mods + 1] = group
        end
    end
    return result
end

local function finish(scan, status, reason)
    if Scan.active ~= scan then return end
    Scan.active, Scan.status = nil, status
    if scan.handle then
        local ok, cancelled = pcall(CancelDelayedAction, scan.handle)
        if not ok or not cancelled then print("[CaretakerKit] Could not stop hotkey scan timer\n") end
    end
    coroutine.close(scan.worker) -- Also closes a partially read file on cancellation.
    if scan.peakStep >= 0.005 then
        print(("[CaretakerKit] Slowest hotkey scan step: %.1f ms\n"):format(scan.peakStep * 1000))
    end
    if reason then
        print("[CaretakerKit] Hotkey scan: " .. tostring(reason) .. "\n")
    end
end

function Scan.cancel(owner)
    local scan = Scan.active
    if scan and (not owner or scan.owner == owner) then finish(scan, "cancelled") end
end

-- The Windows clock can have millisecond resolution. Bound the number of
-- operations too, including when a platform clock stalls or rounds down.
local function tick(scan)
    local start = os.clock()
    local previous = start
    for _ = 1, MAX_STEPS do
        local result
        if scan.native then
            scan.value = scan.native()
            scan.native = nil
        else
            local ok, value = coroutine.resume(scan.worker, scan.value)
            scan.value = nil
            if not ok then error(value, 0) end
            if coroutine.status(scan.worker) == "dead" then result = value
            else scan.native = value end
        end
        local now = os.clock()
        scan.peakStep = math.max(scan.peakStep, now - previous)
        previous = now
        if result or now - start >= TICK_BUDGET then return result end
    end
end

function Scan.request(root, refresh, owner)
    if Scan.active then return end
    Scan.status = nil
    if Scan.snapshot and not refresh then return end
    local scan = {owner = owner, done = 0, peakStep = 0}
    scan.worker = coroutine.create(function() return scanFiles(root, scan) end)
    Scan.active = scan
    if type(CancelDelayedAction) ~= "function" then
        return finish(scan, "failed", "timer cancellation unavailable")
    end
    local scheduled, handle = pcall(LoopInGameThreadWithDelay, 1, function()
        -- A cancelled callback may already be in UE4SS's ready queue.
        if Scan.active ~= scan then return end
        local ok, result = pcall(tick, scan)
        if not ok then
            finish(scan, "failed", result)
        elseif result then
            Scan.snapshot = result
            finish(scan)
        end
    end)
    if scheduled and handle then scan.handle = handle
    else finish(scan, "failed", handle or "timer unavailable") end
end
return Scan
