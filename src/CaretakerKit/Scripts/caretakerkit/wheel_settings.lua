local Locale = require("caretakerkit.locale")
local View = require("caretakerkit.wheel_view")
local Settings = {}

-- Render in prototype pixels. ScaleBox fits the entire surface to smaller game viewports.
local WIDTH, HEIGHT = 932, 780
local layoutMessages = {
    ["wheel layout changed"] = "The layout changed. Drag the action again.",
    ["invalid pointer mode"] = "One of the values is invalid.",
    ["invalid wheel slot"] = "Select a slot.",
    ["invalid wheel size"] = "One of the values is invalid.",
    ["invalid wheel color"] = "Enter a color in #RRGGBB format.",
    ["invalid wheel transfer"] = "Could not identify the source or destination slot.",
    ["action unavailable"] = "This action is no longer available.",
    ["could not save quick wheel layout"] = "Could not save the layout.",
}

local function resetDraft(view, saved)
    local revision = view.draft and (view.draft.revision + 1) or saved.revision
    view.baseline, view.draft = saved:draft(), saved:draft()
    view.draft.revision = revision
end

function Settings.open(menu, state, canvas)
    local scale = menu:_object(state, "ScaleBox")
    state.panel = scale
    scale:SetStretch(2)
    scale:SetStretchDirection(1)
    local slot = canvas:AddChildToCanvas(scale)
    slot:SetAnchors({ Minimum = { X = .025, Y = .04 }, Maximum = { X = .975, Y = .96 } })
    slot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
    slot:SetZOrder(201)
    local box = menu:_object(state, "SizeBox")
    box:SetWidthOverride(WIDTH)
    box:SetHeightOverride(HEIGHT)
    local boxSlot = scale:AddChild(box)
    boxSlot:SetHorizontalAlignment(2)
    boxSlot:SetVerticalAlignment(2)
    local surface = menu:_object(state, "CanvasPanel")
    box:SetContent(surface)
    state.frameworkView = View.new(menu, state, surface, menu.service, {
        mode = "settings", width = WIDTH, height = HEIGHT,
    })
    resetDraft(state.frameworkView, menu.service.wheelLayout)
    state.frameworkView:select(1 + menu.service.wheelLayout.size // 4)
    state.modelRevision = menu.service.modelRevision
end

local function setting(menu, view, name, arg, value)
    local layout = view.draft
    if name == "presentation" then return layout:setPresentation(arg) end
    if name == "newSet" or name == "renameSet" then
        local ok, reason = layout:nameSet(arg, name == "newSet")
        if ok then view:select(nil) end
        return ok, reason
    end
    if name == "set" or name == "page" or name == "newPage" then
        local ok, reason
        if name == "set" then ok, reason = layout:chooseSet(tonumber(arg))
        elseif name == "page" then ok, reason = layout:choosePage(tonumber(arg))
        else ok, reason = layout:addPage() end
        if ok then view:select(nil) end
        return ok, reason
    end
    if name == "size" then
        local ok, reason = layout:setSize(tonumber(arg))
        if ok then view:select(1 + layout.size // 4) end
        return ok, reason
    end
    if name == "transfer" then
        local size, revision, source, target = tostring(arg):match("^(%d+)/(%d+)/(%d+)/(%d+)$")
        if not size then return nil, Locale.text(layoutMessages["invalid wheel transfer"]) end
        source, target = tonumber(source), tonumber(target)
        local ok, reason = layout:transfer(tonumber(size), tonumber(revision), source, target, value)
        if not ok then return nil, Locale.text(layoutMessages[reason]) or reason end
        if target > 0 then view:select(target)
        elseif source > 0 then view:select(source) end
        return true
    end
    local size, index, revision = tostring(arg):match("^(%d+)/(%d+)/(%d+)$")
    if not size then size, index = tostring(arg):match("^(%d+)/(%d+)$") end
    index = tonumber(index)
    if tonumber(size) ~= layout.size or not index or index > layout.size
        or revision and tonumber(revision) ~= layout.revision then
        return nil, Locale.text("The layout changed. Select the slot again.")
    end
    if name == "select" then
        view:select(index > 0 and index or nil)
        return true
    end
    if index < 1 then return nil, Locale.text("Select a slot.") end
    if name == "assign" then
        if value ~= "" and not (menu.service.actions[value] and menu.service.actions[value].quick) then
            return nil, Locale.text("This action is no longer available.")
        end
        return layout:assign(index, value ~= "" and value or nil)
    end
    if name == "color" then return layout:setColor(index, value ~= "" and value or nil) end
    return nil, Locale.text("Unknown command.")
end

function Settings.pump(menu, state)
    local view = state.frameworkView
    local saved = menu.service.wheelLayout
    if not view.draft or (view.baseline.revision ~= saved.revision and not view.baseline:changes(view.draft).changed) then
        resetDraft(view, saved)
        view:update()
    end
    view.draft.catalog = saved.catalog
    local name, arg, value = view:pollCommand()
    if name == "back" then menu:_showMods(state); return end
    local ok, reason = true, nil
    if name == "revert" then
        resetDraft(view, saved)
        view:select(1 + view.draft.size // 4)
    elseif name == "apply" then
        local candidate = view.draft:draft()
        ok, reason = candidate:setPointerMode(arg)
        if ok then ok, reason = saved:applyDraft(candidate, view.baseline.revision) end
        if ok then menu:_showMods(state); return end
        reason = Locale.text(layoutMessages[reason]) or reason
    elseif name then
        ok, reason = setting(menu, view, name, arg, value)
    end
    if state.modelRevision ~= menu.service.modelRevision or (name and name ~= "select") then
        view:update()
        state.modelRevision = menu.service.modelRevision
    end
    if name and name ~= "select" then
        view:message(ok and "" or (Locale.text("Change not saved. ") .. tostring(Locale.text(layoutMessages[reason]) or reason)))
    end
end

return Settings
