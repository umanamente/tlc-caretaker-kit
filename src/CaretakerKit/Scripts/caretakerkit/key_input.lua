local KeyInput = {}

-- Most Unreal key names match the SDK after uppercasing. These names differ.
local aliases = { SpaceBar = "SPACE", Enter = "RETURN", PageUp = "PRIOR", PageDown = "NEXT" }
local SET_KEY = "/Script/UMG.InputKeySelector:SetSelectedKey"

local function nameWithModifiers(key, ctrl, shift, alt, cmd)
    local parts = {}
    if ctrl then parts[#parts + 1] = "Ctrl" end
    if shift then parts[#parts + 1] = "Shift" end
    if alt then parts[#parts + 1] = "Alt" end
    if cmd then parts[#parts + 1] = "Cmd" end
    if key then parts[#parts + 1] = key end
    return table.concat(parts, "+")
end

local function slateModifiers()
    local library = StaticFindObject("/Script/Engine.Default__KismetInputLibrary")
    if not library or not library:IsValid() then return end
    local keys = library:GetModifierKeysState()
    return { ctrl = library:ModifierKeysState_IsControlDown(keys), shift = library:ModifierKeysState_IsShiftDown(keys),
        alt = library:ModifierKeysState_IsAltDown(keys), cmd = library:ModifierKeysState_IsCommandDown(keys) }
end

function KeyInput.read(selector)
    -- GetSelectedKey is a C++ getter. This build reflects the SelectedKey property.
    local chord = selector.SelectedKey
    local name = chord.Key.KeyName
    if type(name) ~= "string" then name = name:ToString() end
    if name == "None" or name == "" then return end
    if name == "Escape" then return { cancel = true } end
    local ctrl, shift, alt = chord.bCtrl, chord.bShift, chord.bAlt
    local key = aliases[name] or name:upper()
    local raw = nameWithModifiers(key, ctrl, shift, alt, chord.bCmd)
    local snapshot = "none"
    if chord.bCmd then return { error = "The Windows key is not supported", raw = raw } end
    if ctrl or shift or alt then
        -- Slate may report just one modifier. Read all modifiers together in the
        -- selection frame, only if the native chord still agrees with the sample.
        local ok, held = pcall(slateModifiers)
        snapshot = ok and held and nameWithModifiers(nil, held.ctrl, held.shift, held.alt, held.cmd) or "unavailable"
        if snapshot == "" then snapshot = "none" end
        if ok and held and (not ctrl or held.ctrl) and (not shift or held.shift) and (not alt or held.alt) then
            if held.cmd then return { error = "The Windows key is not supported" } end
            ctrl, shift, alt = held.ctrl, held.shift, held.alt
        end
    end
    return { chord = nameWithModifiers(key, ctrl, shift, alt), raw = raw, modifiers = snapshot }
end

-- Read the rebuilt Enhanced Input mappings, which include the player's remaps.
function KeyInput.nativeKeys(pc, only)
    local keys = {}
    pcall(function()
        if not pc or not pc:IsValid() or not pc.PlayerInput:IsValid() then return end
        pc.PlayerInput.EnhancedActionMappings:ForEach(function(_, entry)
            local mapping = entry:get()
            local key = mapping.Key.KeyName:ToString()
            if only == nil or only == key then keys[key] = true end
        end)
    end)
    return keys
end

-- The same player profile backs the game's Controls menu, including secondary
-- slots and contexts (such as vehicles) that are inactive in the title screen.
function KeyInput.profileBindings(pc)
    local ok, bindings = pcall(function()
        if not pc or not pc:IsValid() then return end
        local library = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
        local class = StaticFindObject("/Script/EnhancedInput.EnhancedInputLocalPlayerSubsystem")
        local subsystem = library:GetLocalPlayerSubSystemFromPlayerController(pc, class)
        if not subsystem:IsValid() then return end
        local settings = subsystem:GetUserSettings()
        if not settings:IsValid() then return end
        local profile = settings:GetActiveKeyProfile()
        if not profile:IsValid() then return end
        local rows = {}
        profile.PlayerMappedKeys:ForEach(function(id, row)
            -- UE4SS TMap supplies a key and value. TSet supplies just the value.
            row:get().Mappings:ForEach(function(entry)
                local binding = entry:get()
                local key = binding.CurrentKey.KeyName:ToString()
                if key ~= "None" and key ~= "" then
                    local label = binding.DisplayName:ToString()
                    local mapping = id:get():ToString()
                    rows[#rows+1] = {key=key, mapping=mapping, label=label ~= "" and label or mapping}
                end
            end)
        end)
        if #rows > 0 then return rows end
    end)
    if ok then return bindings end
end

-- UE4SS multicast delegates accept UObject/UFunction pairs. A separate, owned
-- selector receives the chord with no bindings of its own. Its setter is called
-- synchronously and never touches an Enhanced Input profile or the visible selector.
function KeyInput.observe(menu, state, group)
    local selector = state.keySelector
    local delegate = selector.OnKeySelected
    if not delegate then return end
    local relay = menu:_object(state, "InputKeySelector")
    relay:SetVisibility(1) -- Collapsed. Keep it alive in this row's widget tree.
    group:AddChild(relay)
    local address = relay:GetAddress()
    local pre, post = RegisterHook(SET_KEY, function() end, function(context)
        if state.keySelector ~= selector or state.keyResult then return end
        local receiver = context:get()
        if receiver:GetAddress() ~= address then return end
        local ok, result = pcall(KeyInput.read, receiver)
        if ok and result then
            result.source = "event"
            state.keyResult = result
        elseif not ok then menu.log("shortcut event read: " .. tostring(result)) end
    end)
    state.keyObserver = { pre = pre, post = post, relay = relay }
    delegate:Add(relay, FName("SetSelectedKey"))
end

function KeyInput.disconnect(state)
    local observer = state.keyObserver
    if not observer then return end
    state.keyObserver = nil
    pcall(function() state.keySelector.OnKeySelected:Remove(observer.relay, FName("SetSelectedKey")) end)
    pcall(UnregisterHook, SET_KEY, observer.pre, observer.post)
end

return KeyInput
