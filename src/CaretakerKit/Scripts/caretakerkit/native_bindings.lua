local Locale = require("caretakerkit.locale")
local Entry = require("caretakerkit.CaretakerKitClient")._menuEntry
local valid = Entry.valid
local Controls = {}

-- Slate uses linear colors. The stock keybind row is 48 Slate units high,
-- with a 36-unit key field and VoyageRoboto at 9 pt (action) / 10 pt (key).
local function rgb(r, g, b)
    return { R = r, G = g, B = b, A = 1 }
end
local ink, muted = rgb(.91, .91, .91), rgb(.42, .42, .40)
local warm, amber = rgb(.77, .66, .50), rgb(.53, .37, .19)
local rowFace, keyFace, rule = rgb(.0024,.0024,.0024), rgb(.007,.007,.007), rgb(.021,.021,.021)
local headerFace, guide = rgb(.006,.006,.005), rgb(.064,.053,.040)
local function inset(left, top, right, bottom)
    return { Left = left, Top = top, Right = right, Bottom = bottom }
end
local zero = inset(0, 0, 0, 0)

local function setFont(font, state, size, face)
    if valid(state.font) then font.FontObject = state.font end
    font.TypefaceFontName = FName(face)
    font.Size = size
end

local function formatLabel(label, state, size, face, color)
    local font = label.Font
    setFont(font, state, size, face)
    label:SetFont(font)
    label:SetColorAndOpacity(Entry.slateColor(color))
end

local function label(menu, state, value, size, face, color)
    local text = menu:_object(state, "TextBlock")
    text:SetText(FText(value))
    text:SetAutoWrapText(true)
    formatLabel(text, state, size, face, color)
    return text
end

local function surface(menu, state, color)
    local border = menu:_object(state, "Border")
    border:SetPadding(zero)
    border:SetBrushColor(color)
    return border
end

local function heading(menu, state, parent, title, section)
    local back = surface(menu, state, section and rgb(.009,.009,.008) or headerFace)
    parent:AddChild(back)
    local line = menu:_object(state, "HorizontalBox")
    back:SetContent(line)
    local mark = menu:_object(state, "SizeBox")
    mark:SetWidthOverride(2)
    mark:SetHeightOverride(section and 17 or 12)
    mark:SetContent(surface(menu, state, amber))
    local slot = line:AddChild(mark)
    slot:SetPadding(inset(section and 2 or 10, 0, 6, 0))
    slot:SetVerticalAlignment(2)
    slot = line:AddChild(label(menu, state, title, section and 14 or 12, "Bold", section and ink or warm))
    slot:SetSize({ SizeRule = 1, Value = 1 })
    slot:SetPadding(inset(0, section and 8 or 4, 8, section and 8 or 4))
    slot:SetVerticalAlignment(2)
end

local function branch(menu, state, last)
    local box = menu:_object(state, "SizeBox")
    box:SetWidthOverride(25)
    local canvas = menu:_object(state, "CanvasPanel")
    box:SetContent(canvas)
    box:SetVisibility(3) -- Pure decoration; never intercept a click or focus.
    local function stroke(top, bottom, width, height)
        local slot = canvas:AddChildToCanvas(surface(menu, state, guide))
        slot:SetAnchors({ Minimum = { X = 0, Y = top }, Maximum = { X = 0, Y = bottom } })
        slot:SetOffsets(inset(10.5, 0, width, height))
    end
    stroke(0, last and .5 or 1, 1, 0)
    if last then stroke(.5, .5, 6, 1) end
    return box
end

local function actionField(menu, state, action, last)
    local height = menu:_object(state, "SizeBox")
    height:SetMinDesiredHeight(48)
    local slot = state.rows:AddChild(height)
    slot:SetPadding(inset(0, 0, 0, 1))
    local back = surface(menu, state, rowFace)
    height:SetContent(back)
    local line = menu:_object(state, "HorizontalBox")
    back:SetContent(line)
    local caption = menu:_object(state, "HorizontalBox")
    line:AddChild(caption):SetSize({ SizeRule = 1, Value = 1 })
    caption:AddChild(branch(menu, state, last))
    slot = caption:AddChild(label(menu, state, action.label, 9, "Regular", ink))
    slot:SetPadding(inset(1, 2, 5, 2))
    slot:SetSize({ SizeRule = 1, Value = 1 })
    slot:SetVerticalAlignment(2)

    -- Match both 192-unit stock key fields and their gutter at every UI scale.
    local keyArea = menu:_object(state, "SizeBox")
    keyArea:SetWidthOverride(392)
    slot = line:AddChild(keyArea)
    slot:SetPadding(inset(0, 5, 76, 5))
    slot:SetVerticalAlignment(2)
    local field = menu:_object(state, "VerticalBox")
    keyArea:SetContent(field)
    return field
end

local function keyStyle(style)
    Entry.rounded(style.Normal, keyFace, 0)
    Entry.rounded(style.Hovered, rgb(.022,.022,.022), 0, muted, 1)
    Entry.rounded(style.Pressed, rgb(.032,.032,.032), 0, ink, 1)
    style.NormalPadding, style.PressedPadding = zero, zero
end

function Controls.styleButton(state, widget)
    local button, text = widget.Button, widget.ButtonText
    keyStyle(button.WidgetStyle)
    button:SetBackgroundColor(rgb(1, 1, 1))
    formatLabel(text, state, 10, "Regular", ink)
    text:SetJustification(1) -- ETextJustify::Center
    text:SetAutoWrapText(true)
    text.Slot:SetHorizontalAlignment(2)
    text.Slot:SetVerticalAlignment(2)
    text.Slot:SetPadding(inset(4, 2, 4, 2))
end

function Controls.styleSelector(state, style, text)
    keyStyle(style)
    setFont(text.Font, state, 10, "Regular")
    text.ColorAndOpacity = Entry.slateColor(ink)
end

local function mounted(dialog)
    return valid(dialog) and (dialog:IsInViewport() or valid(dialog:GetParent()))
end

function Controls.active(state)
    return mounted(state.screen) and Entry.visible(state.screen)
end

local function mount(menu, dialog)
    if dialog:GetFullName():find("Default__", 1, true) or not mounted(dialog) or not valid(dialog:GetWorld()) then return end
    -- Character is a bound remap container in the Update 7 Keybindings tab.
    -- Its ScrollBox also owns the game's other categories.
    local character = dialog.Character
    local scroll = valid(character) and character:GetParent()
    if not valid(scroll) or not scroll:IsA("/Script/UMG.ScrollBox") then return end
    local tree, pc = dialog.WidgetTree, dialog:GetOwningPlayer()
    if not valid(pc) then
        local game = StaticFindObject("/Script/Engine.Default__GameplayStatics")
        pc = game:GetPlayerController(dialog, 0)
    end
    if not valid(tree) or not valid(pc) or not pc:IsLocalController() then return end
    menu:_hook()
    local state = { name = "controls", screen = dialog, tree = tree, pc = pc, scroll = scroll, buttons = {} }
    menu.controls[dialog:GetAddress()] = state
    state.panel = menu:_object(state, "VerticalBox")
    assert(valid(scroll:AddChild(state.panel)), "could not attach mod keybindings")
    state.font = StaticFindObject("/Game/UI/VoyageRoboto.VoyageRoboto")
    heading(menu, state, state.panel, Locale.text("Mod keybindings"), true)
    state.rows = menu:_object(state, "VerticalBox")
    local lines = surface(menu, state, rule)
    state.panel:AddChild(lines)
    lines:SetContent(state.rows)
    state.status = label(menu, state,
        Locale.text("Mod shortcuts save immediately."), 9, "Regular", muted)
    state.panel:AddChild(state.status):SetPadding(inset(10, 4, 10, 4))
    menu:_rows(state)
    menu.log("attached mod keybindings to Options")
end

function Controls.scan(menu)
    for address, state in pairs(menu.controls) do
        if not mounted(state.screen) or not valid(state.panel) or not valid(state.panel:GetParent())
            or not valid(state.pc) or not valid(state.screen:GetWorld()) then
            menu:_close(state, false)
            menu.controls[address] = nil
        end
    end
    for _, dialog in ipairs(FindAllOf("BP_Options_Dialog_C") or {}) do
        if valid(dialog) and not menu.controls[dialog:GetAddress()] then
            local ok, err = pcall(mount, menu, dialog)
            if not ok then
                local address = dialog:GetAddress()
                if menu.controls[address] then menu:_close(menu.controls[address], false) end
                menu.controls[address] = nil
                if menu.lastControlsError ~= tostring(err) then
                    menu.lastControlsError = tostring(err)
                    menu.log("native keybindings: " .. tostring(err))
                end
            end
        end
    end
end

-- Ignore revisions caused by unrelated mod settings. Only a change to a row in
-- this editor invalidates its widgets and any capture still awaiting input.
function Controls.signature(service)
    local rows = {}
    for _, id in ipairs(service.actionOrder) do
        local action = service.actions[id]
        if action.default and action.showGame == "1" then
            rows[#rows + 1] = table.concat({ id, action.client.owner or "", action.gen or "",
                action.page or action.client.name or action.client.id, action.label, action.default,
                action.assigned, action.routeStatus or "" }, "\0")
        end
    end
    return table.concat(rows, "\1")
end

function Controls.rows(menu, state)
    local groups, group = {}, nil
    for _, id in ipairs(menu.service.actionOrder) do
        local action = menu.service.actions[id]
        if action.default and action.showGame == "1" then
            if not group or group.id ~= action.client.id then
                group = { id = action.client.id, title = action.page or action.client.name or action.client.id }
                groups[#groups + 1] = group
            end
            group[#group + 1] = action
        end
    end
    for _, actions in ipairs(groups) do
        heading(menu, state, state.rows, actions.title, false)
        for index, action in ipairs(actions) do
            menu:_shortcut(state, actionField(menu, state, action, index == #actions), action)
        end
    end
    state.panel:SetVisibility(#groups > 0 and 0 or 1)
    state.bindingSignature = Controls.signature(menu.service)
end

return Controls
