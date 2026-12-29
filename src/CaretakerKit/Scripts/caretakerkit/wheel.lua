local View = require("caretakerkit.wheel_view")
local KeyInput = require("caretakerkit.key_input")
local Keys = require("caretakerkit.shortcut_keys")
local Wheel = {}
Wheel.__index = Wheel

local HOST = "/Game/UI/Game/HUD/BP_VoyageIngameEmpty"
local CLASS = "BP_VoyageIngameEmpty_C"
local keys = {}
local function key(name)
    if not keys[name] then keys[name] = { KeyName = FName(name, EFindName.FNAME_Find) } end
    return keys[name]
end

local function valid(object)
    return object and object:IsValid()
end

local function gameplay(pc, game)
    return valid(pc) and pc:IsLocalController() and valid(pc.Pawn) and valid(pc.PlayerInput)
        and valid(game) and not game:IsGamePaused(pc)
end

local function altDown(pc)
    return pc:IsInputKeyDown(key("LeftAlt")) or pc:IsInputKeyDown(key("RightAlt"))
end

local modifiers = {
    Ctrl = { "LeftControl", "RightControl" },
    Shift = { "LeftShift", "RightShift" },
    Alt = { "LeftAlt", "RightAlt" },
}

local function openingMatches(pc, chord, required, pulse)
    if chord == "F1" then return true end
    for modifier, names in pairs(modifiers) do
        local left, right = key(names[1]), key(names[2])
        local held = pc:IsInputKeyDown(left) or pc:IsInputKeyDown(right)
            or (pulse and (pc:WasInputKeyJustPressed(left) or pc:WasInputKeyJustPressed(right)))
        if (held == true) ~= (required[modifier] == true) then return false end
    end
    return true
end

local function hostClass()
    local widget = StaticFindObject(HOST .. "." .. CLASS)
    if valid(widget) then return widget end
    local registry = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    return registry:GetAsset({ PackageName = FName(HOST, EFindName.FNAME_Add),
        AssetName = FName(CLASS, EFindName.FNAME_Add) })
end

local function dimensions(state)
    local size = state.layout:GetViewportSize(state.pc)
    local dpi = state.layout:GetViewportScale(state.pc)
    assert(size.X > 0 and size.Y > 0 and dpi > 0, "quick menu viewport unavailable")
    return size.X, size.Y, dpi
end

function Wheel.new(menu, service, log)
    return setmetatable({ menu = menu, service = service, log = log }, Wheel)
end

-- The only asynchronous callbacks set flags. Every UObject read, widget change and
-- command dispatch happens in the game-thread input frame.
function Wheel:signal(name)
    if name == "open" then self.press = true
    elseif name == "cancel" then self.escape = true
    elseif self.menu.wheelState then self.menu.wheelState[name] = true end
end

local confirmationKeys = { "LeftMouseButton", "Enter", "Gamepad_FaceButton_Bottom", "Gamepad_RightThumbstick" }
local wheelKeys = { "LeftMouseButton", "RightMouseButton", "MiddleMouseButton", "ThumbMouseButton",
    "ThumbMouseButton2", "MouseScrollUp", "MouseScrollDown", "MouseWheelAxis", "Escape", "Enter",
    "Left", "Right", "Up", "Down", "PageUp", "PageDown", "Gamepad_DPad_Up", "Gamepad_DPad_Down",
    "Gamepad_DPad_Left", "Gamepad_DPad_Right", "Gamepad_LeftShoulder", "Gamepad_RightShoulder",
    "Gamepad_FaceButton_Right", "Gamepad_FaceButton_Bottom", "Gamepad_RightThumbstick" }
local function contextOptions(ignoreHeld)
    return { bForceImmediately = true, bIgnoreAllPressedKeysUntilRelease = ignoreHeld, bNotifyUserSettings = false }
end

local function inputSubsystem(pc)
    local lib = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
    local cls = StaticFindObject("/Script/EnhancedInput.EnhancedInputLocalPlayerSubsystem")
    local subsystem = lib:GetLocalPlayerSubSystemFromPlayerController(pc, cls)
    assert(valid(subsystem), "local Enhanced Input subsystem unavailable")
    return subsystem
end

local function makeMapping(owner, names)
    local function create(class, outer)
        local cls = StaticFindObject("/Script/EnhancedInput." .. class)
        return StaticConstructObject(cls, outer, FName("None", EFindName.FNAME_Find), EObjectFlags.RF_Transient)
    end
    local mapping = create("InputMappingContext", owner)
    local consume = create("InputAction", mapping)
    consume.bConsumeInput, consume.bConsumesActionAndAxisMappings = true, true
    for _, name in ipairs(names) do mapping:MapKey(consume, key(name)) end
    return mapping
end

local function blockMappings(state)
    local subsystem = inputSubsystem(state.pc)
    if not valid(state.mapping) then state.mapping = makeMapping(state.host, wheelKeys) end
    state.subsystem = subsystem
    subsystem:AddMappingContext(state.mapping, 2147483647, contextOptions(false))
end

function Wheel:_removeDefaultGuard()
    local guard = self.defaultGuard
    self.defaultGuard = nil
    if not guard then return end
    if valid(guard.subsystem) and valid(guard.mapping) then
        local held = valid(guard.pc) and guard.pc:IsInputKeyDown(key("F1")) == true
        guard.subsystem:RemoveMappingContext(guard.mapping, contextOptions(held))
    end
end

function Wheel:_defaultGuard(pc, enabled)
    if self.defaultGuard and (not enabled or self.defaultGuard.pc:GetAddress() ~= pc:GetAddress()) then
        self:_removeDefaultGuard()
    end
    if not enabled or self.defaultGuard or self.guardFailed then return end
    local ok, reason = pcall(function()
        local subsystem, mapping = inputSubsystem(pc), makeMapping(pc, {"F1"})
        -- Default F1 predates configurable opening. Claim that key before the
        -- first input frame so an assigned native Macro 1 cannot also fire.
        subsystem:AddMappingContext(mapping, 2147483646, contextOptions(false))
        self.defaultGuard = { subsystem = subsystem, mapping = mapping, pc = pc }
    end)
    if not ok then
        self.guardFailed = true
        self.log("quick menu default mapping unavailable: " .. tostring(reason))
    end
end

function Wheel:_prepare(pc, game)
    local old = self.cache
    if old and valid(old.host) and old.host:IsInViewport() and valid(old.pc)
        and old.pc:GetAddress() == pc:GetAddress() then return old end
    local press, escape = self.press, self.escape
    self:reset(true)
    self.press, self.escape = press, escape
    local menu = self.menu
    menu:_hook()
    local host = menu.library:Create(pc, hostClass(), pc)
    assert(valid(host) and valid(host.WidgetTree.RootWidget), "quick menu host unavailable")
    local state = { name = "quick menu", host = host, tree = host.WidgetTree, pc = pc, game = game,
        buttons = {}, layout = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") }
    self.cache = state
    assert(valid(state.layout), "quick menu viewport library unavailable")
    -- A pointer-only Slate button captures the mouse through button-up. It
    -- never takes keyboard focus, so raw keyboard input stays with the viewport.
    local shield = menu:_button(state, state.buttons, "", function() state.uiClick = true end)
    state.surface = shield.Button
    state.surface.IsFocusable = false
    state.surface:SetClickMethod(0) -- DownAndUp captures even when released outside the viewport.
    shield:SetRenderOpacity(0.001)
    local slot = state.tree.RootWidget:AddChildToCanvas(shield)
    slot:SetAnchors({Minimum = {X = 0, Y = 0}, Maximum = {X = 1, Y = 1}})
    slot:SetOffsets({Left = 0, Top = 0, Right = 0, Bottom = 0})
    slot:SetZOrder(-1)
    -- _prepare runs only inside an admitted opening gesture. Finish building the tree
    -- before its first viewport attachment, and buffer any initial browser paint.
    host:SetRenderOpacity(0)
    host:SetVisibility(3)
    self:_fit(state)
    host:AddToViewport(9801)
    return state
end

function Wheel:_fit(state)
    local w, h, dpi = dimensions(state)
    if state.view and w == state.w and h == state.h and dpi == state.dpi then return end
    if state.view then state.view:destroy(); state.view = nil end
    state.view = View.new(self.menu, state, state.tree.RootWidget, self.service,
        View.viewport(w / dpi, h / dpi))
    state.w, state.h, state.dpi = w, h, dpi
    if state.page then state.view:setPage(state.page) end
end

local function blockGameplay(state)
    -- Keep raw PlayerInput up to date while the wheel owns the input stack. UIOnly
    -- stops forwarding the release and analog updates to the player controller.
    local host = state.host
    if not valid(host.InputComponent) then
        local class = StaticFindObject("/Script/EnhancedInput.EnhancedInputComponent")
        if not valid(class) then class = StaticFindObject("/Script/Engine.InputComponent") end
        local component = StaticConstructObject(class, state.pc, FName("CaretakerKitInput_" .. host:GetAddress()),
            EObjectFlags.RF_Transient)
        assert(valid(component), "quick menu input component unavailable")
        host.InputComponent = component
    end
    host:SetInputActionPriority(2147483647)
    host:SetInputActionBlocking(true)
    host:RegisterInputComponent()
    state.blocked = true
end

function Wheel:_open(state)
    local pc = state.pc
    self:_fit(state)
    self.menu.wheelState = state
    state.cursor, state.pawn = pc.bShowMouseCursor, pc.Pawn:GetAddress()
    state.altDown = altDown(pc)
    local layout = self.service.wheelLayout
    state.presentation = layout.presentation or "wheel"
    state.page, state.stickDirection = 1, 0
    state.view:setPage(1)
    state.revision = layout.revision
    state.pointerMode = self.service.wheelLayout.pointerMode
    state.mousePress, state.uiClick, state.pending, state.selected = false, false, nil, 0
    state.surfaceDown, state.coldMouse = false, false
    state.mouseEchoFrames = 0
    state.device = state.presentation == "list" and "navigation" or "mouse"
    state.lastX, state.lastY = nil, nil
    state.stickX, state.stickY = nil, nil
    state.view:select(nil)
    state.host:SetVisibility(4) -- Only the pointer shield participates in hit testing.
    state.view.root:SetRenderOpacity(1)
    state.host:SetRenderOpacity(state.view.boardRadius and 1 or 0)
    blockGameplay(state)
    local mapped, mapError = pcall(blockMappings, state)
    if not mapped and not self.mappingWarning then
        self.mappingWarning = true
        self.log("quick wheel using pointer shield without Enhanced Input mapping: " .. tostring(mapError))
    end
    pc:SetIgnoreMoveInput(true)
    state.move = true
    pc:SetIgnoreLookInput(true)
    state.look = true
    state.claim = true
    state.actorClicks = pc.bEnableClickEvents
    pc.bEnableClickEvents = false
    pc.bShowMouseCursor = true
    local before = state.layout:GetMousePositionOnViewport(pc)
    state.startX, state.startY, state.pointerReady = before.X, before.Y, false
    pc:SetMouseLocation(math.floor(state.w / 2), math.floor(state.h / 2))
    local after = state.layout:GetMousePositionOnViewport(pc)
    state.pointerReady = math.abs(after.X - state.w / state.dpi / 2) <= 2
        and math.abs(after.Y - state.h / state.dpi / 2) <= 2
    state.view:pump()
    if state.view.boardRadius then state.host:SetRenderOpacity(1) end
    self.log("quick wheel opened")
end

function Wheel:close(restore, reason)
    local state = self.menu.wheelState
    if not state then return end
    self.menu.wheelState = nil
    if valid(state.pc) and not state.pc:IsInputKeyDown(key(state.openKey)) then self.locked = nil end
    if reason then self.log("quick wheel closed (" .. reason .. ")") end
    state.pending, state.uiClick, state.mousePress = nil, false, false
    for i = #self.menu.events, 1, -1 do
        if self.menu.events[i].state == state then table.remove(self.menu.events, i) end
    end
    if valid(state.subsystem) and valid(state.mapping) then
        local removed, reason = pcall(function()
            local ignoreHeld = false
            if valid(state.pc) and valid(state.pc.PlayerInput) then
                for _, name in ipairs(wheelKeys) do
                    if state.pc:IsInputKeyDown(key(name)) then ignoreHeld = true; break end
                end
            end
            state.subsystem:RemoveMappingContext(state.mapping, contextOptions(ignoreHeld))
        end)
        if not removed then self.log("quick wheel mapping removal failed: " .. tostring(reason)) end
    end
    state.subsystem = nil
    if valid(state.host) then
        if state.blocked then pcall(function() state.host:UnregisterInputComponent() end) end
        pcall(function() state.host:SetVisibility(2) end)
    end
    if valid(state.pc) then
        if state.move then pcall(function() state.pc:SetIgnoreMoveInput(false) end) end
        if state.look then pcall(function() state.pc:SetIgnoreLookInput(false) end) end
        if state.claim then pcall(function() state.pc.bEnableClickEvents = state.actorClicks end) end
        if state.claim and restore ~= false then
            pcall(function()
                state.pc.bShowMouseCursor = state.cursor
            end)
        end
    end
    state.blocked, state.move, state.look, state.claim = nil, nil, nil, nil
end

function Wheel:reset(keepGuard)
    self:close()
    local state = self.cache
    self.cache, self.press, self.locked, self.escape = nil, false, nil, false
    self.observedPC, self.wasDown, self.wasPulse, self.nextPlayer = nil, nil, nil, nil
    if not keepGuard then pcall(self._removeDefaultGuard, self); self.guardFailed = nil end
    if not state then return end
    pcall(self.menu._clear, self.menu, state.buttons)
    if state.view then pcall(state.view.destroy, state.view) end
    if valid(state.host) then pcall(function() state.host:RemoveFromParent() end) end
end

local function quickActionAt(service, state, index)
    local slots = state.view:pageSlots()
    local id = index and slots[index]
    local action = id and service.actions[id]
    return action and action.quick and id or nil
end

local function step(state, service, delta)
    local count = service.wheelLayout.size
    local index = state.selected and state.selected > 0 and state.selected or (delta > 0 and 0 or 1)
    for _ = 1, count do
        index = (index - 1 + delta) % count + 1
        if quickActionAt(service, state, index) then
            state.selected = index
            return
        end
    end
    state.selected = 0
end

function Wheel:_page(state, delta)
    local layout = self.service.wheelLayout
    local count = layout.pageCount and layout:pageCount() or 1
    if count <= 1 then return false end
    state.page = (state.page - 1 + delta) % count + 1
    state.selected, state.device = 0, "navigation"
    state.view:setPage(state.page)
    state.view:select(nil)
    self.log("quick menu page " .. state.page .. "/" .. count)
    return true
end

local function point(state, service, mouseInput)
    local mouse = state.layout:GetMousePositionOnViewport(state.pc)
    local x, y = mouse.X - state.w / state.dpi / 2, mouse.Y - state.h / state.dpi / 2
    if not state.pointerReady then
        state.pointerReady = (math.abs(x) <= 2 and math.abs(y) <= 2)
            or math.abs(mouse.X - state.startX) >= 1 or math.abs(mouse.Y - state.startY) >= 1
        if not state.pointerReady then x, y = 0, 0 end
    end
    local moved = state.lastX and (math.abs(x-state.lastX) >= .5 or math.abs(y-state.lastY) >= .5)
    state.lastX, state.lastY = x, y
    local sx = state.pc:GetInputAnalogKeyState(key("Gamepad_RightX"))
    local sy = -state.pc:GetInputAnalogKeyState(key("Gamepad_RightY"))
    local magnitude = sx*sx + sy*sy
    local stickMoved = not state.stickX or math.abs(state.stickX-sx) >= .03 or math.abs(state.stickY-sy) >= .03
    state.stickX, state.stickY = sx, sy
    if mouseInput or moved then
        state.device = "mouse"
    elseif state.presentation == "list" then
        local direction = sy >= .55 and 1 or sy <= -.55 and -1 or 0
        if direction ~= 0 and state.stickDirection ~= direction then
            state.device = "navigation"
            step(state, service, direction)
            state.stickDirection = direction
        elseif math.abs(sy) < .25 then state.stickDirection = 0 end
    elseif stickMoved and magnitude >= .35*.35 then
        state.device = "stick"
    end
    if state.device == "mouse" then
        state.selected = state.view:hit(x, y, state.pointerMode)
    elseif state.device == "stick" and magnitude >= .35*.35 then
        state.selected = state.view:direction(sx, sy)
    elseif state.device == "stick" and magnitude < .22*.22 then
        state.selected = 0
    end
    if state.selected and state.selected > 0 and not quickActionAt(service, state, state.selected) then state.selected = nil end
    state.view:select(state.selected and state.selected > 0 and state.selected or nil)
end

function Wheel:_finish(state, id, reason)
    local action = id and self.service.actions[id]
    self:close(true, reason)
    if action and action.quick then
        local ok, reason = self.service:invoke(id, function(result)
            self.log(id .. " quick menu result: " .. result)
        end, "quickMenu")
        if not ok then self.log(id .. " quick menu: " .. tostring(reason)) end
    end
end

local function holding(state, name)
    return state.pc:IsInputKeyDown(key(name))
        or (name == "LeftMouseButton" and state.surface:IsPressed())
end

function Wheel:_waitForUp(state, name, id, reason, keepOpen)
    -- Snapshot the choice on press. Keep the input context and mouse capture
    -- until release has also passed through Slate and Enhanced Input.
    local action = id and self.service.actions[id]
    state.pending = { name = name, id = id, index = state.selected, reason = reason,
        gen = action and action.gen, owner = action and action.client and action.client.owner,
        upFrames = 0, keepOpen = keepOpen, sawHeld = holding(state, name) }
    if not keepOpen then state.view.root:SetRenderOpacity(0) end
end

function Wheel:_drain(state, freshPress, mouseUp)
    local pending = state.pending
    local action = pending.id and self.service.actions[pending.id]
    if pending.id and (not action or quickActionAt(self.service, state, pending.index) ~= pending.id
        or pending.gen ~= action.gen or pending.owner ~= (action.client and action.client.owner)) then
        pending.id, pending.keepOpen = nil, true
        if pending.name == "LeftMouseButton" then state.mouseEchoFrames = mouseUp and 0 or 3 end
        state.view.root:SetRenderOpacity(1)
    end
    if pending.keepOpen and freshPress and pending.upFrames > 0 then
        -- The old button has gone up and the player has clicked again.
        state.pending = nil
        return false
    end
    if holding(state, pending.name) or (pending.cancelKey and holding(state, pending.cancelKey)) then
        pending.upFrames, pending.sawHeld = 0, true
        return true
    end
    pending.upFrames = pending.upFrames + 1
    local observedUp = pending.sawHeld or (mouseUp and pending.name == "LeftMouseButton")
    if pending.keepOpen and (observedUp or pending.upFrames >= 2) then state.pending = nil
    elseif pending.upFrames >= 2 then self:_finish(state, pending.id, pending.reason) end
    return true
end

function Wheel:_cancel(state, reason, cancelKey)
    if state.pending then
        state.pending.id, state.pending.keepOpen, state.pending.reason = nil, false, reason
        state.pending.cancelKey = cancelKey or state.pending.cancelKey
        state.view.root:SetRenderOpacity(0)
        self:_drain(state)
        return
    end
    for _, name in ipairs(confirmationKeys) do
        if holding(state, name) then
            self:_waitForUp(state, name, nil, reason)
            state.pending.cancelKey = cancelKey
            return
        end
    end
    if cancelKey then self:_waitForUp(state, cancelKey, nil, reason); return end
    self:close(true, reason)
end

function Wheel:_active(state)
    local pc = state.pc
    if not gameplay(pc, state.game) then
        self:close(false, "gameplay ended")
        return
    end
    if pc.Pawn:GetAddress() ~= state.pawn or not valid(state.host) or not state.host:IsInViewport() or not pc.bShowMouseCursor then
        self:close(true, "gameplay HUD changed")
        return
    end
    if pc:WasInputKeyJustPressed(key("Escape")) then return self:_cancel(state, "Escape", "Escape") end
    if pc:WasInputKeyJustPressed(key("Gamepad_FaceButton_Right")) then
        return self:_cancel(state, "gamepad cancel", "Gamepad_FaceButton_Right")
    end
    if state.revision ~= self.service.wheelLayout.revision then return self:_cancel(state, "layout changed") end
    -- PlayerInput may retain an Alt press after the window loses focus. Treat only
    -- a new Alt press or a fresh Tab with Alt down as a switch away from the wheel.
    local alt = altDown(pc)
    if (alt and pc:WasInputKeyJustPressed(key("Tab")))
        or (not state.openModifiers.Alt and (pc:WasInputKeyJustPressed(key("LeftAlt"))
        or pc:WasInputKeyJustPressed(key("RightAlt")) or (alt and not state.altDown))) then
        return self:_cancel(state, "Alt pressed")
    end
    state.altDown = alt
    self:_fit(state)
    local surfaceDown = state.surface:IsPressed()
    local mousePress = state.mousePress or pc:WasInputKeyJustPressed(key("LeftMouseButton"))
        or (surfaceDown and not state.surfaceDown)
    state.surfaceDown = surfaceDown
    local clickEcho = state.uiClick and state.mouseEchoFrames > 0
    point(state, self.service, mousePress or (state.uiClick and not clickEcho))
    if math.abs(state.lastX) > state.w / state.dpi / 2 or math.abs(state.lastY) > state.h / state.dpi / 2 then
        self:_cancel(state, "cursor outside viewport")
        return
    end
    local down = pc:IsInputKeyDown(key(state.openKey)) == true
    local pulse = pc:WasInputKeyJustPressed(key(state.openKey)) == true
    local edge = not self.wasDown and ((pulse and not self.wasPulse) or down)
    local toggled = edge and openingMatches(pc, state.openChord, state.openModifiers, pulse and not down)
    self.wasDown, self.wasPulse = down, pulse
    if toggled then return self:_cancel(state, "toggle") end
    local button
    if mousePress then state.coldMouse = not state.view.boardRadius end
    if state.uiClick or (mousePress and not state.pending) then
        state.mouseEchoFrames = 0
    elseif state.mouseEchoFrames > 0 and not surfaceDown and not pc:IsInputKeyDown(key("LeftMouseButton")) then
        state.mouseEchoFrames = state.mouseEchoFrames - 1
    end
    if (mousePress or state.uiClick and not clickEcho) and not state.coldMouse then button = "LeftMouseButton"
    elseif state.openKey ~= "Enter" and pc:WasInputKeyJustPressed(key("Enter")) then button = "Enter"
    elseif pc:WasInputKeyJustPressed(key("Gamepad_FaceButton_Bottom")) then button = "Gamepad_FaceButton_Bottom"
    elseif pc:WasInputKeyJustPressed(key("Gamepad_RightThumbstick")) then button = "Gamepad_RightThumbstick" end
    local sawMouseUp = state.uiClick
    state.uiClick, state.mousePress = false, false
    if state.pending then
        local freshPress = button and (button ~= "LeftMouseButton" or mousePress)
        if self:_drain(state, freshPress, sawMouseUp) then
            if self.menu.wheelState and (not state.pending or state.pending.keepOpen) then state.view:pump() end
            return
        end
    end
    -- The first open can outrun CEF startup. Never execute a sector the player
    -- hasn't seen, even when a click coincides with the first paint.
    if not state.view.boardRadius then
        state.host:SetRenderOpacity(0)
        state.view:pump()
        if state.view.boardRadius then state.host:SetRenderOpacity(1) end
        return
    end
    local function pressed(name)
        return name ~= state.openKey and pc:WasInputKeyJustPressed(key(name))
    end
    local pageDelta
    if pressed("PageUp") or pressed("Gamepad_LeftShoulder") or pressed("MouseScrollUp") then pageDelta = -1
    elseif pressed("PageDown") or pressed("Gamepad_RightShoulder") or pressed("MouseScrollDown") then pageDelta = 1 end
    if button == "LeftMouseButton" and (state.selected == -1 or state.selected == -2) then
        if self:_page(state, state.selected == -1 and -1 or 1) then
            self:_waitForUp(state, button, nil, "page", true)
        else self:_cancel(state, "page") end
        state.view:pump()
        return
    end
    if pageDelta and self:_page(state, pageDelta) then
        state.view:pump()
        return
    end
    local delta
    if pressed("Up") or pressed("Left") or pressed("Gamepad_DPad_Up") or pressed("Gamepad_DPad_Left") then delta = -1
    elseif pressed("Down") or pressed("Right") or pressed("Gamepad_DPad_Down") or pressed("Gamepad_DPad_Right") then delta = 1 end
    if delta then
        state.device = "navigation"
        step(state, self.service, delta)
        state.view:select(state.selected)
    end
    if button then
        local id = quickActionAt(self.service, state, state.selected)
        local empty = state.selected ~= 0 and not id
        if empty and button == "LeftMouseButton" and mousePress then
            -- Slate's DownAndUp button can echo the original press after the
            -- pointer has moved onto an assigned sector.
            -- Keep a short up-event window even when only the raw press was
            -- observed. A later independent Slate-only click remains usable.
            state.mouseEchoFrames = sawMouseUp and 0 or 3
        end
        if empty and sawMouseUp and button == "LeftMouseButton" and not holding(state, button) then
            state.view:pump()
            return
        end
        self:_waitForUp(state, button, id, "click", empty)
    else
        state.view:pump()
    end
end

function Wheel:_playerForInput(force)
    if valid(self.observedPC) and valid(self.observedPC.PlayerInput) then return self.observedPC end
    local now = os.time()
    if not force and self.nextPlayer and now < self.nextPlayer then return end
    self.nextPlayer = now + 1
    local pc = FindFirstOf("VoyagePlayerController")
    if valid(pc) and pc:IsLocalController() and valid(pc.PlayerInput) then
        self.observedPC, self.wasDown, self.wasPulse = pc, nil, nil
        return pc
    end
end

function Wheel:pump()
    local pressed = self.press
    self.press = false
    local state = self.menu.wheelState
    if self.escape then
        self.escape = false
        if state then self:_cancel(state, "Escape") end
        return
    end
    if state then
        -- Consume the UI click on the input frame, including a short down/up
        -- entirely between two samples of IsPressed().
        for i = #self.menu.events, 1, -1 do
            if self.menu.events[i].state == state then
                table.remove(self.menu.events, i)
                state.uiClick = true
            end
        end
        return self:_active(state)
    end
    local pc = self:_playerForInput(pressed)
    if not pc then return end
    local chord = self.service.openingChord and self.service:openingChord() or "F1"
    local name, required = "F1", {}
    if self.service.wire then name, required = Keys.controller(self.service.wire, chord) end
    if self.opening ~= chord then
        self.opening, self.wasDown, self.wasPulse, self.locked = chord, nil, nil, nil
    end
    local game = self.game
    if not valid(game) then
        game = StaticFindObject("/Script/Engine.Default__GameplayStatics")
        self.game = game
    end
    local admitted = gameplay(pc, game) and not pc.bShowMouseCursor
    self:_defaultGuard(pc, admitted and chord == "F1" and self.service.wire ~= nil)
    if not name or chord == "" then return end
    local down = pc:IsInputKeyDown(key(name)) == true
    local pulse = pc:WasInputKeyJustPressed(key(name)) == true
    if self.locked then
        if valid(self.locked) and down then return end
        self.locked = nil
    end
    local edge = (pulse and not self.wasPulse) or (self.wasDown == false and down)
    self.wasDown, self.wasPulse = down, pulse
    if not admitted or not (down or pulse) or not (edge or pressed and chord == "F1")
        or not openingMatches(pc, chord, required, pulse and not down) then return end
    local wire = self.service.wire
    if wire and wire.confirming and wire.confirming() then return end
    if chord ~= "F1" and KeyInput.nativeKeys(pc, name)[name] then
        if self.nativeConflict ~= chord then self.log("quick menu shortcut now used by game: " .. chord) end
        self.nativeConflict = chord
        return
    end
    self.nativeConflict = nil
    local prepared = self:_prepare(pc, game)
    prepared.openKey, prepared.openChord, prepared.openModifiers = name, chord, required
    self.observedPC, self.wasDown, self.wasPulse = pc, down, pulse
    self.locked = pc
    self:_open(prepared)
end

return Wheel
