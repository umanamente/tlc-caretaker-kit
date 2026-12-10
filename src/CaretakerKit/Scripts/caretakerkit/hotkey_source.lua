-- Inspect calls without compiling or executing a mod's Lua.
local Context = require("caretakerkit.hotkey_context")
local Source = {}

local function tokens(source)
    local values, lines = {}, {}
    local pos, line = 1, 1
    while pos <= #source do
        local start = pos
        local ch = source:sub(pos,pos)
        local value
        if ch:match("%s") then
            pos = source:match("^%s+()",pos)
        elseif ch == "-" and source:sub(pos,pos+1) == "--" or ch == "[" then
            local comment = ch == "-"
            local equals, content = source:match("^%[(=*)%[()",pos + (comment and 2 or 0))
            if equals then
                local _, last = source:find("]"..equals.."]",content,true)
                pos = (last or #source) + 1
                if not comment then value = '"…"' end
            elseif comment then pos = source:find("[\r\n]",pos+2) or #source+1
            else value, pos = ch, pos+1 end
        elseif ch == '"' or ch == "'" then
            pos = pos+1
            while pos <= #source do
                local stop = source:find("["..ch.."\\]",pos)
                if not stop then pos = #source+1; break end
                if source:sub(stop,stop) == ch then pos = stop+1; break end
                pos = stop+2
            end
            value = '"'..source:sub(start+1,pos-2)..'"'
        elseif ch:match("[%w_]") then
            value, pos = source:match("^([%w_]+)()",pos)
        else value, pos = ch, pos+1 end
        if value then values[#values+1], lines[#values+1] = value, line end
        local _, breaks = source:sub(start,pos-1):gsub("\r?\n","")
        line = line+breaks
    end
    return values, lines
end

local modifiers = {CONTROL="Ctrl", CTRL="Ctrl", SHIFT="Shift", ALT="Alt"}
local vkNames = {[1]="LMB",[2]="RMB",[4]="MMB",[13]="Enter",[27]="Escape",[32]="Space"}
local function keyAt(t, i, constants)
    if t[i] == "Key" and t[i+1] == "." and (t[i+2] or ""):match("^[%w_]+$") then
        return t[i+2], i+3
    end
    local code = tonumber(t[i])
    if code and math.type(code) == "integer" and code >= 0 and code <= 255 then
        if code >= 112 and code <= 135 then return "F"..(code-111),i+1 end
        if code >= 65 and code <= 90 or code >= 48 and code <= 57 then return string.char(code),i+1 end
        return vkNames[code] or string.format("VK 0x%02X",code),i+1
    end
    return constants[t[i]], i+1
end

local function chordAt(t, i, constants)
    local key, after = keyAt(t,i,constants)
    if not key or t[after] ~= "," then return end
    local at = after+1
    local mods = {}
    if t[at] == "{" then
        at = at+1
        while t[at] ~= "}" do
            local mod = modifiers[t[at+2]]
            if t[at] ~= "ModifierKey" or t[at+1] ~= "." or not mod then return end
            mods[mod] = true
            at = at+3
            if t[at] == "," then at=at+1 elseif t[at] ~= "}" then return end
        end
        if t[at+1] ~= "," then return end
        at = at+2
    elseif t[at] ~= "function" and t[at+1] ~= ")" then
        -- A variable or expression in the modifier position is unresolved.
        return
    end
    local parts = {}
    for _, name in ipairs({"Ctrl","Shift","Alt"}) do if mods[name] then parts[#parts+1]=name end end
    parts[#parts+1] = key
    return table.concat(parts,"+"), at
end

local registers = {RegisterKeyBind=true,RegisterKeyBindAsync=true}
function Source.inspect(source, file, mod, rows, clientIds)
    local t, lines = tokens(source)
    local constants, writes = {}, {}
    local sdkNames, handles = {}, {}
    -- Resolve only single, unambiguous local assignments; shadowing invalidates the guess.
    for i,name in ipairs(t) do
        if t[i+1] == "=" or t[i-1] == "local" then writes[name]=(writes[name] or 0)+1 end
    end
    local context = Context.reader(t, mod, file, writes)
    for i,name in ipairs(t) do
        if t[i-1] == "local" and t[i+1] == "=" and writes[name] == 1 then
            local value, after = keyAt(t,i+2,constants)
            if t[after] == ";" or not t[after] or lines[after] > lines[after-1] then constants[name]=value end
        end
        if t[i-1] == "local" and t[i+1] == "=" and t[i+2] == "require" then
            local module = t[i+3] == "(" and t[i+4] or t[i+3]
            if module and (module == '"CaretakerKitClient"' or module:match('[./]CaretakerKitClient"$')) then
                sdkNames[name] = true
            end
        end
        if name == "connect" and t[i-1] == "." and sdkNames[t[i-2]] and t[i+1] == "(" and t[i+2] == "{" then
            local target = i-4
            if t[i-3] == "=" then
                while t[target-1] == "," do target = target-2 end
                if t[target-1] == "local" then
                    for j=i+3,#t do
                        if t[j] == "}" or t[j] == "{" then break end
                        if t[j] == "modId" and t[j+1] == "=" then
                            handles[t[target]] = (t[j+2] or ""):match('^"([%w_.-]+)"$')
                            if clientIds and handles[t[target]] then clientIds[handles[t[target]]:lower()] = true end
                            break
                        end
                    end
                end
            end
        end
        local first
        if registers[name] and t[i+1] == "(" and t[i-1] ~= "." and t[i-1] ~= ":" and t[i-1] ~= "function" then first=i+2
        elseif name=="pcall" and t[i+1]=="(" and registers[t[i+2]] and t[i+3]=="," then first=i+4 end
        if first then
            local chord, callback = chordAt(t,first,constants)
            local scope, role, label = context(callback)
            local fallbackId
            if t[i-4] == "if" and t[i-3] == "not" and t[i-1] == "then" then
                fallbackId = handles[t[i-2]]
            end
            rows[#rows+1] = {key=chord, label=label, scope=scope, role=role, file=file, line=lines[i], fallbackId=fallbackId}
        end
    end
end
return Source
