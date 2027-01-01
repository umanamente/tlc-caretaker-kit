local Locale = require("caretakerkit.locale")
local Appearance = require("caretakerkit.appearance")
local Menu = {}
local Keys = require("caretakerkit.shortcut_keys")
Menu.__index = Menu
local WheelSettings = require("caretakerkit.wheel_settings")
local ModSettings = require("caretakerkit.mod_settings")
local KeyInput = require("caretakerkit.key_input")
local Controls = require("caretakerkit.native_bindings")
local Entry = require("caretakerkit.CaretakerKitClient")._menuEntry
local valid, visible, screenActive = Entry.valid, Entry.visible, Entry.active
local widgetClass = Entry.widgetClass
local rounded, slateColor = Entry.rounded, Entry.slateColor

local function padding(x, y)
    return { Left = x, Right = x, Top = y, Bottom = y }
end

local function append(parent, child)
    local slot = parent:AddChild(child)
    assert(valid(slot), "could not append widget")
    return slot
end

function Menu.new(service, log)
    local self = setmetatable({ service = service, log = log, screens = {}, controls = {},
        callbacks = {}, events = {}, serial = 0 }, Menu)
    if type(NotifyOnNewObject) == "function" then
        -- A new widget does not yet have its Slate tree. Wake the regular game-thread
        -- pass without waiting for the once-per-second discovery scan.
        local function wake()
            self.lastScan = nil
        end
        for _, class in ipairs({ Entry.titleClass, Entry.pauseClass }) do
            local ok, reason = pcall(NotifyOnNewObject, class, wake)
            if not ok then log("menu notification unavailable for " .. class .. ": " .. tostring(reason)) end
        end
    end
    return self
end

function Menu:_hook()
    if self.hookPre and valid(self.library) and valid(self.buttonClass) then return end
    self:_unhook()
    self.library = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
    assert(valid(self.library), "widget library unavailable")
    self.buttonClass = widgetClass(Entry.buttonPackage, Entry.buttonName)
    self.hookPre, self.hookPost = RegisterHook(Entry.click, function(context)
        local object = context:get()
        local record = valid(object) and self.callbacks[object:GetAddress()]
        if record and #self.events < 16 then self.events[#self.events + 1] = record end
    end)
end

function Menu:_unhook()
    if self.hookPre then pcall(UnregisterHook, Entry.click, self.hookPre, self.hookPost) end
    self.hookPre, self.hookPost, self.library, self.buttonClass = nil, nil, nil, nil
end

function Menu:_object(state, name)
    local class = StaticFindObject("/Script/UMG." .. name)
    assert(valid(class), "missing UMG class " .. name)
    self.serial = self.serial + 1
    local widget = StaticConstructObject(class, state.panelTree or state.tree,
        FName("CaretakerKit_" .. name .. "_" .. self.serial), EObjectFlags.RF_Transient)
    assert(valid(widget), "could not construct " .. name)
    return widget
end

function Menu:_label(state, parent, value)
    local text = self:_object(state, "TextBlock")
    text:SetText(FText(value))
    text:SetAutoWrapText(true)
    append(parent, text):SetPadding(padding(4, 4))
    return text
end

function Menu:_button(state, list, title, callback)
    local widget = Entry.button(self.library, self.buttonClass, state, title)
    local address = widget:GetAddress()
    list[#list + 1] = { widget = widget, address = address }
    self.callbacks[address] = { state = state, run = callback, address = address }
    return widget
end

local GEAR_SPEED = 180 -- Degrees per second.

local function settingsLabel()
    return Locale.text("Mod Settings")
end

local function tintEntry(state, colors)
    local style = state.entry.Button.WidgetStyle
    -- Edit the native style in place; SetStyle exceeds UE4SS's reflected argument buffer.
    rounded(style.Normal, colors.face, 6, colors.edge, 1.5)
    rounded(style.Hovered, colors.hover, 6, colors.accent, 2)
    rounded(style.Pressed, colors.pressed or colors.face, 6, colors.accent, 2)
    for _, part in ipairs(state.gearParts) do
        if valid(part.widget) then rounded(part.widget.Background, colors[part.role], part.radius) end
    end
    state.entryPalette = colors
end

function Menu:_styleSettingsEntry(state)
    local entry = state.entry
    local button, label = entry.Button, entry.ButtonText
    local style = button.WidgetStyle
    local colors = Appearance.get(self.service.theme)
    style.NormalPadding, style.PressedPadding = padding(0, 0), padding(0, 0)
    button:SetBackgroundColor({ R = 1, G = 1, B = 1, A = 1 })

    -- The cooked button's VoyageRoboto does not guarantee a gear glyph. Four
    -- crossed bars form eight teeth, with a rounded hub and a dark centre.
    local gear = self:_object(state, "CanvasPanel")
    gear:SetVisibility(3) -- HitTestInvisible
    local centre = { X = .5, Y = .5 }
    state.gearParts = {}
    local function gearPart(width, height, radius, role, angle)
        local part = self:_object(state, "Border")
        state.gearParts[#state.gearParts+1] = {widget=part, role=role, radius=radius}
        local slot = gear:AddChildToCanvas(part)
        slot:SetAnchors({ Minimum = centre, Maximum = centre })
        slot:SetAlignment(centre)
        slot:SetPosition({ X = 0, Y = 0 })
        slot:SetSize({ X = width, Y = height })
        if angle then part:SetRenderTransformAngle(angle) end
    end
    for angle = 0, 135, 45 do gearPart(30, 6, 1.5, "accent", angle) end
    gearPart(22, 22, 11, "accent")
    gearPart(9, 9, 4.5, "face")
    tintEntry(state, colors)
    local icon = self:_object(state, "SizeBox")
    icon:SetWidthOverride(32)
    icon:SetHeightOverride(32)
    icon:SetContent(gear)
    gear.Slot:SetPadding(padding(0, 0))
    state.gear = gear

    local row = self:_object(state, "HorizontalBox")
    row:SetVisibility(3)
    append(row, icon):SetVerticalAlignment(2)
    label:RemoveFromParent()
    local font = label.Font
    font.Size = 18
    label:SetFont(font)
    label:SetColorAndOpacity(slateColor(colors.ink))
    label:SetAutoWrapText(false)
    local labelSlot = append(row, label)
    labelSlot:SetPadding({ Left = 12, Right = 0, Top = 0, Bottom = 0 })
    labelSlot:SetVerticalAlignment(2)
    button:SetContent(row)
    row.Slot:SetPadding(padding(16, 6))
    row.Slot:SetHorizontalAlignment(2)
    row.Slot:SetVerticalAlignment(2)
end

-- The settings page is transparent until it is ready, so the entry reports progress.
local function settingsLoading(state)
    local view = state.modsView
    return view ~= nil and not view.ready and not view.failed
end

function Menu:_syncEntry(state)
    local loading = settingsLoading(state)
    local caption = settingsLabel()
    if state.settingsCaption ~= caption then
        state.settingsCaption, state.entry.Text = caption, caption
    end
    local shown = loading and Locale.text("Loading…") or caption
    if state.shownCaption ~= shown then
        state.shownCaption = shown
        state.entry.ButtonText:SetText(FText(shown))
    end
    if loading then
        state.loadingSince = state.loadingSince or os.clock()
    elseif state.loadingSince then
        state.loadingSince = nil
        if valid(state.gear) then state.gear:SetRenderTransformAngle(0) end
    end
end

-- Runs every frame when frame callbacks are available, otherwise with the regular pass.
function Menu:animate()
    for _, state in pairs(self.screens) do
        if state.loadingSince and valid(state.gear) then
            state.gear:SetRenderTransformAngle((os.clock() - state.loadingSince) * GEAR_SPEED % 360)
        end
    end
end

-- Share the native entry's canvas (including the pause menu viewport host).
-- The notice must outlive the browser and its temporary widget tree.
function Menu:_restartButton(state, caption)
    local entry = self:_button(state, state.entries, caption, function()
        if not valid(state.panel) and (self.service.restartCount or 0) > 0 then
            state.showRestarts = true
            self:_open(state)
        end
    end)
    local canvas = state.entry:GetParent()
    local owner = { tree = state.entryHost and state.entryHost.WidgetTree or state.tree }
    local button, label = entry.Button, entry.ButtonText
    local style = button.WidgetStyle
    local strokes = {}
    style.NormalPadding, style.PressedPadding = padding(0,0), padding(0,0)
    button:SetBackgroundColor({R=1,G=1,B=1,A=1})
    local row = self:_object(owner, "HorizontalBox")
    row:SetVisibility(3)
    -- Build both marks from Slate brushes. The cooked font may lack the restart glyph.
    local function mark()
        local canvas = self:_object(owner, "CanvasPanel")
        local box = self:_object(owner, "SizeBox")
        box:SetWidthOverride(20)
        box:SetContent(canvas)
        canvas.Slot:SetPadding(padding(0,0))
        append(row,box)
        return canvas
    end
    local function stroke(parent, x, y, width, height, angle)
        local part = self:_object(owner, "Border")
        strokes[#strokes+1] = part
        local centre = {X=.5,Y=.5}
        local slot = parent:AddChildToCanvas(part)
        slot:SetAnchors({Minimum=centre,Maximum=centre})
        slot:SetAlignment(centre)
        slot:SetPosition({X=x,Y=y})
        slot:SetSize({X=width,Y=height})
        part:SetRenderTransformAngle(angle)
    end
    local cycle = mark()
    for i = 0, 12 do
        local angle = 45 + i * 22.5
        stroke(cycle, 2 + 6.5*math.cos(math.rad(angle)), 6.5*math.sin(math.rad(angle)), 3.7, 2, angle+90)
    end
    stroke(cycle, 5.5, -3.5, 7, 2, 0)
    stroke(cycle, 8, -6, 7, 2, 90)
    label:RemoveFromParent()
    local font = label.Font
    font.Size = 12
    label:SetFont(font)
    label:SetAutoWrapText(true)
    label:SetJustification(1)
    local body = append(row, label)
    body:SetSize({SizeRule=1,Value=1})
    body:SetPadding(padding(4,0))
    body:SetVerticalAlignment(2)
    local badge = self:_object(owner, "Border")
    local number = self:_object(owner, "TextBlock")
    number:SetFont(font)
    badge:SetContent(number)
    number.Slot:SetPadding(padding(6,1))
    append(row,badge):SetVerticalAlignment(2)
    local arrow = mark()
    stroke(arrow, 2, -2.5, 9, 2, 45)
    stroke(arrow, 2, 2.5, 9, 2, -45)
    button:SetContent(row)
    row.Slot:SetHorizontalAlignment(0)
    row.Slot:SetVerticalAlignment(0)
    row.Slot:SetPadding(padding(7,1))
    if state.name == "catalog" then
        Entry.attach(canvas, entry, -42, -340, 240, 44)
    else
        Entry.attach(canvas, entry, -32, -95, 278, 42, {X=1,Y=1})
    end
    state.restartEntry, state.restartNumber = entry, number
    state.tintRestart = function(colors)
        local face = colors.slot and colors.face or {R=.031,G=.033,B=.023,A=1}
        local current = button.WidgetStyle
        rounded(current.Normal, face, 5, colors.slot and colors.edge or {R=.37,G=.24,B=.09,A=1}, 1)
        rounded(current.Hovered, colors.slot and colors.hover or {R=.085,G=.068,B=.037,A=1}, 5, colors.accent, 1.5)
        rounded(current.Pressed, face, 5, colors.accent, 2)
        for _, part in ipairs(strokes) do rounded(part.Background, colors.accent, 1) end
        rounded(badge.Background, colors.accent, 4)
        label:SetColorAndOpacity(slateColor(colors.accent))
        number:SetColorAndOpacity(slateColor(face))
    end
end

function Menu:_syncRestart(state)
    local count = self.service.restartCount or 0
    if count == state.restartCount and state.restartLanguage == Locale.language and state.restartTheme == self.service.theme then return end
    if count > 0 then
        local caption = Locale.text("Game restart required")
        if not state.restartEntry then self:_restartButton(state, caption) end
        state.tintRestart(Appearance.get(self.service.theme))
        state.restartEntry.Text = caption
        state.restartEntry.ButtonText:SetText(FText(caption))
        state.restartNumber:SetText(FText(tostring(count)))
        state.restartEntry:SetVisibility(0)
    elseif state.restartEntry then
        if state.restartEntry.Button:HasUserFocus(state.pc) then state.entry.Button:SetUserFocus(state.pc) end
        state.restartEntry:SetVisibility(1) -- Collapsed
    end
    state.restartCount, state.restartLanguage, state.restartTheme = count, Locale.language, self.service.theme
end

function Menu:_clear(list)
    for _, child in ipairs(list) do
        self.callbacks[child.address] = nil
        if valid(child.widget) then child.widget:RemoveFromParent() end
    end
end

function Menu:_close(state, focus)
    KeyInput.disconnect(state)
    if state.frameworkView then
        state.frameworkView:destroy()
        state.frameworkView = nil
    end
    self:_clear(state.buttons)
    if state.modsView then state.modsView:destroy() end
    state.buttons = {}
    if valid(state.panel) then state.panel:RemoveFromParent() end
    if valid(state.host) then state.host:RemoveFromParent() end
    state.panel, state.status, state.scroll, state.host, state.panelTree = nil, nil, nil, nil, nil
    state.modsView = nil
    state.initialMod = nil
    state.showRestarts = nil
    state.modsDraft = nil
    if self.captureState == state then self.captureState = nil end
    state.editing, state.keySelector, state.keyResult, state.shortcutButtons = nil, nil, nil, nil
    if focus and valid(state.entry) then state.entry.Button:SetUserFocus(state.pc) end
end

function Menu:sampleShortcut()
    local state = self.captureState
    if not state or state.keyResult or not valid(state.keySelector) then return end
    local selector = state.keySelector
    if selector:GetIsSelectingKey() then
        if not state.keySelecting then self.log("shortcut capture " .. state.editing) end
        state.keySelecting = true
        return
    end
    -- The selector starts empty so re-selecting the existing shortcut still
    -- produces a result. Escape/focus loss ends capture with no selected key.
    state.keyResult = KeyInput.read(selector)
    if not state.keyResult and state.keySelecting then state.keyResult = { cancel = true } end
end

function Menu:_finishShortcut(state, result)
    local id = state.editing
    local saved, reason
    if not result.cancel and not result.error then saved, reason = self.service:assign(id, result.chord) end
    local message = Locale.text(result.error) or reason or (result.cancel and Locale.text("Shortcut unchanged")
        or Locale.text("Shortcut saved"))
    if reason == "binding_conflict" then
        message = Locale.text("Another action already uses this shortcut")
        for _, action in pairs(self.service.actions) do
            if action.fullId ~= id and action.assigned and result.chord
                and Keys.canonical(action.assigned) == Keys.canonical(result.chord) then
                message = Locale.text("Already used by ") .. action.label
                break
            end
        end
    elseif reason == "invalid_chord" then message = Locale.text("This key is not supported") end
    if result.raw then
        self.log("shortcut input " .. (result.source or "frame") .. " raw=" .. result.raw
            .. " modifiers=" .. (result.modifiers or "none") .. " result=" .. (result.chord or message))
    end
    if saved or result.cancel then state.editing = nil end
    self.log("shortcut " .. id .. " " .. (result.chord or (result.cancel and "cancel" or "default")) .. " " .. message)
    self:_rows(state, id)
    state.status:SetText(FText(message))
end

function Menu:_shortcut(state, group, action)
    local fullId = action.fullId
    local key = action.assigned == "" and Locale.text("Unassigned") or Keys.label(action.assigned)
    if action.routeStatus == "conflict" then key = Locale.text("Shortcut conflict") end
    local row = self:_button(state, state.buttons, key, function()
        if state.editing == fullId then state.editing = nil else state.editing = fullId end
        self:_rows(state, fullId)
        if state.editing then
            state.status:SetText(FText(Locale.text("Choose a shortcut. Esc cancels.")))
        end
    end)
    Controls.styleButton(state, row)
    local keyBox = self:_object(state, "SizeBox")
    keyBox:SetMinDesiredHeight(36)
    keyBox:SetContent(row)
    append(group, keyBox)
    state.shortcutButtons[fullId] = row
    if state.editing ~= fullId then return end
    local selector = self:_object(state, "InputKeySelector")
    -- Configure the embedded Slate button before the selector builds its widget.
    -- SetButtonStyle would marshal the entire native style through UE4SS.
    local style, text = selector.WidgetStyle, selector.TextStyle
    Controls.styleSelector(state, style, text)
    selector:SetAllowModifierKeys(true)
    selector:SetAllowGamepadKeys(false)
    selector:SetKeySelectionText(FText(Locale.text("Press keys…")))
    selector:SetNoKeySpecifiedText(FText(Locale.text("Choose shortcut")))
    selector:SetEscapeKeys({ { KeyName = FName("Escape") } })
    append(group, selector):SetPadding(padding(4, 2))
    state.keySelector, self.captureState = selector, state
    local observed, failure = pcall(KeyInput.observe, self, state, group)
    if not observed then
        KeyInput.disconnect(state)
        self.log("shortcut event unavailable: " .. tostring(failure))
    end
    local controls = self:_object(state, "HorizontalBox")
    append(group, controls)
    local clear = self:_button(state, state.buttons, Locale.text("Clear"), function()
        self:_finishShortcut(state, { chord = "" })
    end)
    local reset = self:_button(state, state.buttons, Locale.text("Reset"), function()
        self:_finishShortcut(state, {})
    end)
    for _, command in ipairs({ clear, reset }) do
        local slot = append(controls, command)
        Controls.styleButton(state, command)
        slot:SetSize({ SizeRule = 1, Value = 1 })
        slot:SetPadding(padding(2, 1))
    end
end

function Menu:_rows(state, focusId)
    KeyInput.disconnect(state)
    if self.captureState == state then self.captureState = nil end
    state.shortcutButtons = {}
    state.keySelector, state.keySelecting, state.keyResult = nil, nil, nil
    self:_clear(state.buttons)
    state.buttons = {}
    state.rows:ClearChildren()
    Controls.rows(self, state)
    state.modelRevision = self.service.modelRevision
    if focusId then
        local row = state.shortcutButtons[focusId]
        local target = state.keySelector or (row and row.Button)
        if row then state.scroll:ScrollWidgetIntoView(state.keySelector or row, false, 0, 0) end
        if valid(target) then target:SetUserFocus(state.pc) end
        self.log("shortcut focus " .. focusId .. " " .. (state.keySelector and "selector" or (row and "row" or "navigation")))
    end
end

-- Use the same VoyageFocusableButtonWidget as the player's Continue command.
function Menu:openFromPause(state, action, confirmed)
    if confirmed ~= action.confirm then return nil, "action_unavailable" end
    if self.onResume or state.name ~= "pause" or not screenActive(state) or not valid(state.pc.Pawn) then
        return nil, "action_unavailable"
    end
    local button = state.screen.ContinueBtn
    if not valid(button) or not button:IsA("/Script/Voyage.VoyageFocusableButtonWidget")
        or not visible(button) or not button:GetIsEnabled() then return nil, "action_unavailable" end
    local pending = {id=action.fullId, owner=action.client.owner, gen=action.gen, confirmed=confirmed,
        pc=state.pc:GetAddress(), pawn=state.pc.Pawn:GetAddress(), expires=os.time()+6}
    local ok, clicked = pcall(function() return button:Click() end)
    if not ok or not clicked then return nil, "action_unavailable" end
    self.onResume = pending
    self:_close(state,false)
    return true
end

function Menu:resume()
    local pending = self.onResume
    if not pending then return end
    local pc = FindFirstOf("VoyagePlayerController")
    local action = self.service.actions[pending.id]
    if os.time() >= pending.expires or not valid(pc) or pc:GetAddress() ~= pending.pc or not valid(pc.Pawn)
        or pc.Pawn:GetAddress() ~= pending.pawn or not action or action.gen ~= pending.gen or action.client.owner ~= pending.owner then
        self.onResume = nil
        return
    end
    local gameplay = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    if valid(gameplay) and not gameplay:IsGamePaused(pc) and not pc.bShowMouseCursor then
        self.onResume = nil
        self.service:invoke(pending.id, function(result) self.log(pending.id .. " resume result: " .. result) end,
            "menu", pending.confirmed)
    end
end

function Menu:_viewportHost(pc)
    return Entry.viewportHost(self.library, pc)
end

function Menu:_canvas(state)
    local canvas = state.tree.RootWidget
    if not canvas:IsA("/Script/UMG.CanvasPanel") then
        -- The pause widget is an InvalidationBox around the stock navigation list.
        -- Mount the same panel in an owned viewport widget for that screen.
        state.host = self:_viewportHost(state.pc)
        state.panelTree = state.host.WidgetTree
        canvas = state.panelTree.RootWidget
    end
    return canvas
end

function Menu:_showMods(state)
    local draft = state.modsDraft
    self:_close(state, false)
    state.initialMod = "_caretakerkit"
    state.modsDraft = draft
    self:_open(state)
end

function Menu:_open(state)
    ModSettings.open(self, state, self:_canvas(state))
    if valid(state.host) then state.host:AddToViewport(9800) end
end

function Menu:_showWheel(state, draft)
    self:_close(state, false)
    state.modsDraft = draft
    WheelSettings.open(self, state, self:_canvas(state))
    if valid(state.host) then state.host:AddToViewport(9800) end
end

function Menu:_entry(screen, spec)
    local state = Entry.surface(screen, spec)
    if not state then return end
    self:_hook()
    state.entries, state.buttons = {}, {}
    self.screens[screen:GetAddress()] = state
    local caption = settingsLabel()
    local entry = self:_button(state, state.entries, caption, function()
        -- A repeated click must not cancel a window the player cannot see yet.
        if settingsLoading(state) then return end
        if valid(state.panel) then self:_close(state, true) else self:_open(state) end
    end)
    state.entry = entry
    if spec.name ~= "catalog" then
        self:_styleSettingsEntry(state)
    end
    state.settingsCaption, state.shownCaption = caption, caption
    Entry.place(self.library, state, entry)
    self.log("attached " .. caption .. " to " .. spec.name)
end

function Menu:_drop(address, state)
    self:_close(state, false)
    self:_clear(state.entries)
    if valid(state.entryHost) then state.entryHost:RemoveFromParent() end
    self.screens[address] = nil
end

function Menu:_scan()
    Controls.scan(self)
    for address, state in pairs(self.screens) do
        local screen = state.screen
        if not valid(screen) or not valid(state.entry) or not valid(state.entry:GetParent())
            or (state.name == "title" and visible(screen.ModsBtn)) then
            self:_drop(address, state)
        end
    end
    for _, spec in ipairs(Entry.screens) do
        for _, screen in ipairs(FindAllOf(spec.class) or {}) do
            if valid(screen) and not screen:GetFullName():find("Default__", 1, true)
                and not self.screens[screen:GetAddress()] then
                local ok, err = pcall(self._entry, self, screen, spec)
                if not ok then
                    local address = screen:GetAddress()
                    if self.screens[address] then self:_drop(address, self.screens[address]) end
                    if self.lastAttachError ~= tostring(err) then
                        self.lastAttachError = tostring(err)
                        self.log("menu attach: " .. self.lastAttachError)
                    end
                end
            end
        end
    end
end

function Menu:_updateShortcuts(state)
    if state.modelRevision ~= self.service.modelRevision then
        if state.bindingSignature ~= Controls.signature(self.service) then
            state.editing = nil
            self:_rows(state)
            state.status:SetText(FText(Locale.text("Mod shortcuts updated.")))
            return
        end
        state.modelRevision = self.service.modelRevision
    end
    local action = state.editing and self.service.actions[state.editing]
    if state.editing and (not action or not action.default or action.showGame ~= "1") then
        local previous = state.editing
        state.editing = nil
        self:_rows(state, previous)
    elseif state.keyResult then
        self:_finishShortcut(state, state.keyResult)
    end
end

function Menu:pump()
    if not self.hasInputFrame then
        self:sampleShortcut()
        self:animate()
    end
    local now = os.time()
    if self.lastScan ~= now then
        Locale.refresh(Entry)
        self.lastScan = now
        local ok, err = pcall(self._scan, self)
        if not ok and self.lastError ~= tostring(err) then
            self.lastError = tostring(err)
            self.log("menu attach: " .. self.lastError)
        end
    end
    for _, state in pairs(self.controls) do
        if valid(state.panel) and valid(state.panel:GetParent()) then
            if Controls.active(state) then
                self:_updateShortcuts(state)
            elseif state.editing then
                state.editing = nil
                self:_rows(state)
            end
        end
    end
    local events = self.events
    self.events = {}
    for _, event in ipairs(events) do
        local state = event.state
        if self.callbacks[event.address] == event and (self.wheelState == state
            or (state.rows and Controls.active(state) and self.controls[state.screen:GetAddress()] == state)
            or (screenActive(state) and self.screens[state.screen:GetAddress()] == state)) then
            local ok, err = pcall(event.run)
            if not ok then
                self.log("menu click: " .. tostring(err))
                if self.wheelState == state then self.wheel:close() else self:_close(state, false) end
            end
        end
    end
    for _, state in pairs(self.screens) do
        local open = screenActive(state)
        Entry.syncViewport(state, open)
        if open and state.settingsCaption and valid(state.entry) then
            if not state.restartUnavailable then
                local ok, reason = pcall(self._syncRestart, self, state)
                if not ok then
                    state.restartUnavailable = true
                    self.log("restart notice unavailable: " .. tostring(reason))
                end
            end
            local focused = state.entry.Button:HasUserFocus(state.pc)
            local colors = Appearance.get(self.service.theme)
            if focused ~= state.settingsFocused or state.entryPalette ~= colors then
                if state.gearParts and state.entryPalette ~= colors then tintEntry(state, colors) end
                state.entryPalette = colors
                state.settingsFocused = focused
                state.entry.ButtonText:SetColorAndOpacity(slateColor(focused and colors.accent or colors.ink))
            end
        end
        if valid(state.panel) then
            if not open then
                self:_close(state, false)
            elseif state.frameworkView then
                WheelSettings.pump(self, state)
            elseif state.modsView then
                state.modsView:pump(self, state)
            end
        end
        if open and state.settingsCaption and valid(state.entry) then self:_syncEntry(state) end
    end
    self:resume()
end

function Menu:clear()
    self.events = {}
    self.onResume = nil
    for address, state in pairs(self.controls) do
        self:_close(state, false)
        self.controls[address] = nil
    end
    for address, state in pairs(self.screens) do self:_drop(address, state) end
end

function Menu:stop()
    self:clear()
    self:_unhook()
end

return Menu
