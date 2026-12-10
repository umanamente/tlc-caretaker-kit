local Locale = require("caretakerkit.locale")
local Conflicts = {}

-- Resolve names used by Unreal, the Kit SDK and mod INIs to the same UE4SS key.
local aliases = {
    LEFTMOUSEBUTTON="LEFT_MOUSE_BUTTON", LMB="LEFT_MOUSE_BUTTON", RIGHTMOUSEBUTTON="RIGHT_MOUSE_BUTTON",
    RMB="RIGHT_MOUSE_BUTTON", MIDDLEMOUSEBUTTON="MIDDLE_MOUSE_BUTTON", MMB="MIDDLE_MOUSE_BUTTON",
    THUMBMOUSEBUTTON="XBUTTON_ONE", MOUSE4="XBUTTON_ONE", THUMBMOUSEBUTTON2="XBUTTON_TWO", MOUSE5="XBUTTON_TWO",
    ENTER="RETURN", SPACEBAR="SPACE", DELETE="DEL", INSERT="INS", PAGEUP="PAGE_UP", PRIOR="PAGE_UP",
    PAGEDOWN="PAGE_DOWN", NEXT="PAGE_DOWN", LEFT="LEFT_ARROW", RIGHT="RIGHT_ARROW", UP="UP_ARROW", DOWN="DOWN_ARROW",
    CAPSLOCK="CAPS_LOCK", NUMLOCK="NUM_LOCK", SCROLLLOCK="SCROLL_LOCK", TILDE="OEM_THREE",
    PRINTSCREEN="PRINT_SCREEN", LEFTCOMMAND="LEFT_WIN", RIGHTCOMMAND="RIGHT_WIN",
    -- UE4SS omits standalone modifier keys from Key. Numeric registrations can still name them.
    LEFTSHIFT="VK 0XA0", RIGHTSHIFT="VK 0XA1", LEFTCONTROL="VK 0XA2", RIGHTCONTROL="VK 0XA3",
    LEFTALT="VK 0XA4", RIGHTALT="VK 0XA5",
    SEMICOLON="OEM_ONE", EQUALS="OEM_PLUS", COMMA="OEM_COMMA", HYPHEN="OEM_MINUS", PERIOD="OEM_PERIOD",
    SLASH="OEM_TWO", LEFTBRACKET="OEM_FOUR", BACKSLASH="OEM_FIVE", RIGHTBRACKET="OEM_SIX", APOSTROPHE="OEM_SEVEN",
}
for i, word in ipairs({"ZERO","ONE","TWO","THREE","FOUR","FIVE","SIX","SEVEN","EIGHT","NINE"}) do
    aliases[tostring(i-1)] = word
    aliases["NUMPAD"..word] = "NUM_"..word
end

local function identity(chord)
    if not chord or chord == "" then return end
    -- All three producers already emit modifiers in Ctrl, Shift, Alt order.
    local prefix, base = chord:upper():match("^(.-)([^+]+)$")
    if not base then return end
    base = aliases[base] or base
    local vk = tonumber(base:match("^VK 0X(%x+)$") or "", 16) or (Key and Key[base])
    return prefix .. tostring(vk or base)
end

-- Stable Enhanced Input mapping names survive language changes and player remaps.
local worldMappings = {}
for id in ("MoveForward MoveBackward MoveRight MoveLeft jump Crouch Sprint Interact InteractTwo InteractThree PrimaryAction Drop HolsterNext HolsterPrevious Melee ADS Inspect SecondaryAction Reload Throttle Brake SteerRight SteerLeft ExitVehicle Anchor VehicleSwitchCamera Horn GyroCopterThrottleUp GyroCopterThrottleDown GyroCopterSteeringLeft GyroCopterSteeringRight GyroCopterTiltForward GyroCopterTiltBackward GyroCopterTiltSideLeft GyroCopterTiltSideRight GyroCopterDrop ForkliftUp ForkliftDown Handbrake ForkliftTiltUp ForkliftTiltDown"):gmatch("%S+") do worldMappings[id]=true end
local function gameScope(id)
    if not id then return end
    if id=="OpenPauseMenu" then return "pause" end
    if id:match("^Menu") then return "menu" end
    if worldMappings[id] or id:match("^Macro%d+$") or id:match("^ActionBar%d+$") then return "world" end
end

local routine = {back={"Escape"}, select={"Enter"}, click={"LMB"},
    navigate={"Tab","Left","Right","Up","Down"}, scroll={"MouseScrollUp","MouseScrollDown","MouseWheelAxis"}}
local function windowBinding(scope)
    return scope=="modal" or scope=="focused" or scope=="window"
end

local function assessment(a,b,keys,open)
    if not a.scope or not b.scope then return "unknown" end
    if a.scope=="global" or b.scope=="global" then return "warn" end
    if windowBinding(b.scope) and not windowBinding(a.scope) then a,b=b,a end
    if windowBinding(a.scope) then
        if windowBinding(b.scope) then
            if a.scope=="modal" and b.scope=="modal" and open[a.owner] and open[b.owner] then return "warn" end
            if not (keys[a.role] and keys[b.role]) then return "unknown" end
            return "both"
        end
        if keys[a.role] and (a.scope=="modal" and b.scope~="tool" or a.scope=="focused" and b.scope=="menu") then return "window" end
        return "unknown"
    end
    if (a.scope=="menu" and b.scope=="world") or (a.scope=="world" and b.scope=="menu") then return "separate" end
    return "warn"
end

function Conflicts.index(groups, service, native, openWindows)
    openWindows = openWindows or {}
    local chords, clientFolders, usual = {}, {}, {}
    for role, names in pairs(routine) do
        for _,name in ipairs(names) do
            local key=identity(name)
            usual[key]=usual[key] or {}
            usual[key][role]=true
        end
    end
    local function add(chord, owner, display, label, scope, role)
        local key = identity(chord)
        if not key then return end
        local bucket = chords[key] or {}
        chords[key] = bucket
        bucket[#bucket+1] = {owner=owner, name=display, label=label, scope=scope, role=role}
    end
    for _, group in ipairs(groups) do
        local owner = group.name:lower()
        for id in pairs(group.clientIds or {}) do clientFolders[id] = owner end
        for _, row in ipairs(group.rows) do
            add(row.key, owner, group.name, row.label and Locale.text(row.label), row.scope, row.role)
        end
    end
    for _, action in pairs(service.actions or {}) do
        local client = action.client
        local owner = clientFolders[client.id] or client.id:lower()
        add(action.assigned, owner, client.name or client.id, action.label, action.context=="gameplay" and "world" or "global")
    end
    if service.openingChord then
        add(service:openingChord(), "caretakerkit", "Caretaker Kit", Locale.text("Quick actions"), "world")
    end
    for _, binding in ipairs(native or {}) do
        add(binding.key, false, nil, binding.label, gameScope(binding.mapping))
    end
    return function(folder, row)
        local key = identity(row.key)
        local current = {owner=folder:lower(), scope=row.scope, role=row.role}
        local peers, grouped = {}, {}
        local warning = false
        for _, other in ipairs(chords[key] or {}) do
            if other.owner~=current.owner then
                local status = assessment(current, other, usual[key] or {}, openWindows)
                warning = warning or status=="warn"
                local byStatus = grouped[other.owner] or {}
                grouped[other.owner] = byStatus
                local peer = byStatus[status]
                if not peer then
                    peer = {name=other.name, labels={}, status=status}
                    peers[#peers+1], byStatus[status] = peer, peer
                end
                if other.label and other.label~="" then peer.labels[other.label]=true end
            end
        end
        table.sort(peers,function(a,b)
            if a.status~=b.status then
                if a.status=="warn" or b.status=="warn" then return a.status=="warn" end
                return a.status<b.status
            end
            if not a.name then return false end
            return not b.name or a.name<b.name
        end)
        return peers,key,warning
    end
end

return Conflicts
