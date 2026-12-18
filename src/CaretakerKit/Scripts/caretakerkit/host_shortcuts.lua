-- Only bindings that a released client cannot sample arrive here. Use the
-- engine input frame, not a new RegisterKeyBind callback on every edit.
local Input = {}
local keys = {}
local function key(name)
    if not keys[name] then keys[name] = { KeyName = FName(name, EFindName.FNAME_Find) } end
    return keys[name]
end

local function valid(obj)
    return obj and obj:IsValid()
end

local function gameplay(menu, pc, game)
    if menu.wheelState or menu.captureState or not valid(pc) or not pc:IsLocalController()
        or not valid(pc.PlayerInput) or not valid(pc.Pawn) or pc.bShowMouseCursor
        or not valid(game) or game:IsGamePaused(pc) then return false end
    for _, screen in pairs(menu.screens) do
        if valid(screen.panel) then return false end
    end
    return true
end

local modifiers = {Ctrl="Control", Shift="Shift", Alt="Alt"}
local function matches(pc, required, shortPress)
    local function held(name)
        local k = key(name)
        return pc:IsInputKeyDown(k) == true or (shortPress and pc:WasInputKeyJustPressed(k) == true)
    end
    for modifier, suffix in pairs(modifiers) do
        if (held("Left"..suffix) or held("Right"..suffix)) ~= (required[modifier] == true) then return false end
    end
    return true
end

function Input.sample(service, menu, pc, game)
    local samples = service.hostSamples
    if not samples or #samples == 0 then return end
    local active = not service.loading and gameplay(menu, pc, game)
    for _, sample in ipairs(samples) do
        if not active then
            sample.down, sample.pulse = nil, nil
        else
            local k = key(sample.keyName)
            local down = pc:IsInputKeyDown(k) == true
            local pulse = pc:WasInputKeyJustPressed(k) == true
            -- Require a released observation after (re)binding and on return
            -- from a menu. A held or repeated key can trigger only once.
            local edge = sample.down == false and (down or (pulse and not sample.pulse))
            sample.down, sample.pulse = down, pulse
            if edge and matches(pc, sample.modifiers, pulse and not down) then
                service:hostPress(sample)
            end
        end
    end
end

return Input
