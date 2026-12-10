local Source = require("caretakerkit.hotkey_source")
local Scan = {}

local function read(path, limit)
    local f, reason, code = io.open(path, "rb")
    if not f then return nil, code == 2 and "missing" or reason end
    local text = f:read(limit+1) or ""
    f:close()
    if #text <= limit then return text:gsub("^\239\187\191","") end
    return nil, "too large"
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
        if type(sub)=="table" and name:sub(1,2)~="__" then entries[#entries+1]=name end
    end
    table.sort(entries)
    return entries
end

local function directories(root)
    local tree = assert(IterateGameDirectories(), "directory enumeration unavailable")
    local game = tree.Game
    local loader = game and game.Binaries and game.Binaries.Win64 and game.Binaries.Win64.ue4ss
    local default = loader and loader.Mods
    local aim = norm(root)
    if default and norm(default.__absolute_path)==aim then return default,loader end
    local function find(dir)
        if dir.__absolute_path and norm(dir.__absolute_path)==aim then return dir end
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

-- UE4SS directory access must run directly in a registered Lua state. Schedule one
-- source per worker tick and publish the complete snapshot on the game-thread poll.
local function prepareScan(modsRoot)
    local result = {mods = {}, warnings = {}}
    local jobs = {}
    local function warn(path)
        result.warnings[#result.warnings + 1] = path
    end
    local mods, loader = directories(modsRoot)
    if not mods then
        warn(modsRoot)
        return function() return result end
    end

    local controlFile = modsRoot .. "/mods.txt"
    local customControl = false
    if loader then
        local base = loader.__absolute_path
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
    for line in (list or ""):gmatch("[^\r\n]+") do
        if not line:find(";", 1, true) then
            local name = line:gsub(" ", ""):match("^([^:]+):1")
            if name then enabled[name:lower()] = true end
        end
    end

    local function queueScripts(folder, relativeDir, group)
        for _, file in ipairs(folder.__files) do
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
        if dir.Scripts and name:lower() ~= "caretakerkit" then
            local active = enabled[name:lower()]
            if not active then
                local marker, markerError = read(dir.__absolute_path .. "/enabled.txt", 65536)
                active = marker ~= nil
                if not active and markerError ~= "missing" then warn(name .. "/enabled.txt") end
            end
            if active then
                local group = {name = name, rows = {}, clientIds = {}}
                groups[#groups + 1] = group
                queueScripts(dir.Scripts, "Scripts", group)
                if name:lower() == "organizedcaretaker" then
                    jobs[#jobs + 1] = {group = group, path = dir.__absolute_path .. "/Config.ini", file = "Config.ini"}
                end
            end
        end
    end

    local index = 0
    return function()
        index = index + 1
        local job = jobs[index]
        if job then
            local group = job.group
            local data = read(job.path, 2 * 1024 * 1024)
            if not data then
                warn(group.name .. "/" .. job.file)
            elseif job.file == "Config.ini" then
                organized(data, group.rows, warn)
            elseif data:find("RegisterKeyBind", 1, true) or data:find("connect", 1, true) then
                Source.inspect(data, job.file, group.name, group.rows, group.clientIds)
            end
            return
        end
        for _, group in ipairs(groups) do
            if #group.rows > 0 then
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
end

function Scan.request(root, refresh)
    if Scan.running or (Scan.snapshot and not refresh) then return end
    Scan.running = true
    local step
    local function failed(reason)
        print("[CaretakerKit] Hotkey scan: " .. tostring(reason) .. "\n")
        Scan.snapshot = {mods = Scan.snapshot and Scan.snapshot.mods or {}, warnings = {root}}
        Scan.running = false
    end
    local function tick()
        if not step then step = prepareScan(root) end
        return step()
    end
    local scheduled, err = pcall(LoopAsync, 1, function()
        local ok, result = pcall(tick)
        if not ok then
            failed(result)
            return true
        end
        if result then
            Scan.snapshot = result
            Scan.running = false
            return true
        end
        return false
    end)
    if not scheduled then failed(err) end
end
return Scan
