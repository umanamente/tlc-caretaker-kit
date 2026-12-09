local Locale = require("caretakerkit.locale")
local Layout = {}
Layout.__index = Layout

local sizes = { [4] = true, [8] = true, [12] = true }
local directions = { N = 0, NE = 1, E = 2, SE = 3, S = 4, SW = 5, W = 6, NW = 7 }

local function copy(values)
    local result = {}
    for key, value in pairs(values) do result[key] = value end
    return result
end

local function fullId(value)
    if type(value) ~= "string" then return end
    local mod, action = value:match("^([%w][%w_.%-]*)/([%w][%w_.%-]*)$")
    if mod and #mod <= 64 and #action <= 64 then return value end
end

local function color(value)
    if type(value) == "string" and value:match("^#%x%x%x%x%x%x$") then return value:upper() end
end

local function name(value)
    if type(value) ~= "string" or #value > 144 or value:find("[%z\1-\31\127]") then return end
    value = value:match("^ *(.-) *$")
    local length = utf8.len(value)
    if length and length >= 1 and length <= 36 then return value end
end

local function bounded(value, maximum)
    return math.max(1, math.min(maximum, math.tointeger(value) or 1))
end

local maxSets, maxPages = 12, 32

local function selectPage(layout, setIndex, pageIndex)
    local set = layout.sets[setIndex]
    local page = set.pages[pageIndex]
    layout.activeSet, layout.page, layout.size = setIndex, pageIndex, set.size
    layout.slots, layout.colors = page.slots, page.colors
end

local function fields(layout)
    local values = { pointerMode = layout.pointerMode, presentation = layout.presentation, opening = layout.opening,
        activeSet = layout.activeSet, setCount = #layout.sets }
    local remaining = copy(layout.known)
    for index, set in ipairs(layout.sets) do
        local prefix = "set." .. index .. "."
        values[prefix .. "name"], values[prefix .. "size"], values[prefix .. "pages"] = set.name, set.size, #set.pages
        for pageIndex, page in ipairs(set.pages) do
            local base = prefix .. pageIndex .. "."
            for i = 1, set.size do
                local id = page.slots[i]
                if id then remaining[id] = nil; values[base .. "slot." .. i] = id end
                values[base .. "color." .. i] = page.colors[i]
            end
        end
    end
    local unassigned = {}
    for id in pairs(remaining) do unassigned[#unassigned + 1] = id end
    table.sort(unassigned)
    values.unassigned = table.concat(unassigned, ",")
    return values
end

function Layout.new(load, save)
    local values = load and load() or {}
    local self = setmetatable({
        pointerMode = values.pointerMode == "labels" and "labels" or "sector",
        presentation = values.presentation == "list" and "list" or "wheel",
        opening = values.opening or "F1",
        known = {}, sets = {}, catalog = {}, revision = 0, save = save,
    }, Layout)
    for index = 1, bounded(values.setCount, maxSets) do
        local prefix = values.setCount and ("set." .. index .. ".") or ""
        local size = tonumber(values[prefix .. "size"])
        local set = { name = name(values[prefix .. "name"]), size = sizes[size] and size or 8, pages = {} }
        self.sets[index] = set
        local assigned = {}
        for pageIndex = 1, bounded(values[prefix .. "pages"], maxPages) do
            local page = { slots = {}, colors = {} }
            set.pages[pageIndex] = page
            local base = values.setCount and (prefix .. pageIndex .. ".") or ""
            for i = 1, set.size do
                local id = fullId(values[base .. "slot." .. i])
                if id and not assigned[id] then
                    assigned[id], self.known[id], page.slots[i] = true, true, id
                end
                page.colors[i] = color(values[base .. "color." .. i])
            end
        end
    end
    for id in (values.unassigned or ""):gmatch("[^,]+") do
        if fullId(id) then self.known[id] = true end
    end
    selectPage(self, bounded(values.activeSet, #self.sets), 1)
    return self
end

function Layout:_edit()
    local state = { pointerMode = self.pointerMode, presentation = self.presentation,
        opening = self.opening, sets = {}, known = copy(self.known) }
    for index, set in ipairs(self.sets) do
        local pages = {}
        for pageIndex, page in ipairs(set.pages) do
            pages[pageIndex] = { slots = copy(page.slots), colors = copy(page.colors) }
        end
        state.sets[index] = { name = set.name, size = set.size, pages = pages }
    end
    selectPage(state, self.activeSet, self.page)
    return state
end

function Layout:draft()
    local draft = self:_edit()
    draft.catalog, draft.revision = self.catalog, self.revision
    return setmetatable(draft, Layout)
end

function Layout:changes(draft)
    local before = self.sets[draft.activeSet]
    before = before and before.pages[draft.page]
    local slots, colors = {}, {}
    for i = 1, draft.size do
        if (before and before.slots[i]) ~= draft.slots[i] then slots[#slots + 1] = i end
        if (before and before.colors[i]) ~= draft.colors[i] then colors[#colors + 1] = i end
    end
    local base, nextFields = fields(self), fields(draft)
    local changed = false
    for key, value in pairs(nextFields) do if base[key] ~= value then changed = true; break end end
    for key in pairs(base) do if nextFields[key] == nil then changed = true; break end end
    return {
        size = self.sets[draft.activeSet] ~= nil and self.sets[draft.activeSet].size ~= draft.size,
        slots = table.concat(slots, ", "), colors = table.concat(colors, ", "), changed = changed,
    }
end

function Layout:applyDraft(draft, baseRevision)
    if self.revision ~= baseRevision then return nil, "wheel layout changed" end
    if not self:changes(draft).changed then return true end
    local nextState = draft:_edit()
    selectPage(nextState, nextState.activeSet, 1)
    return self:_commit(nextState)
end

-- Discovery must still be usable on a read-only installation. Explicit player edits
-- take effect only once they have been persisted; both paths save the whole snapshot.
function Layout:_commit(nextState, discovery)
    local saved = not self.save or self.save(fields(nextState))
    if saved or discovery then
        self.sets, self.known = nextState.sets, nextState.known
        self.pointerMode = nextState.pointerMode
        self.presentation, self.opening = nextState.presentation, nextState.opening
        selectPage(self, nextState.activeSet, nextState.page)
        self.revision = self.revision + 1
        self.retryAt = not saved and os.time() + 10 or nil
    end
    if not saved then return nil, "could not save quick wheel layout" end
    return true
end

function Layout:retrySave()
    if self.retryAt and os.time() >= self.retryAt then
        if self.save(fields(self)) then self.retryAt = nil else self.retryAt = os.time() + 10 end
    end
end

local function nextFree(slots, size)
    for i = 1, size, size // 4 do if not slots[i] then return i end end
    for i = 1, size do if not slots[i] then return i end end
end

function Layout:sync(actions, order)
    self.catalog = actions
    local nextState, pending
    for _, id in ipairs(order) do
        local action = actions[id]
        if action.quick and not self.known[id] then
            if not nextState then nextState, pending = self:_edit(), {} end
            nextState.known[id] = true
            if action.defaultPinned ~= false then
                local first = nextState.sets[1]
                local slots = first.pages[1].slots
                local direction = directions[action.quickStyle and action.quickStyle.direction]
                local index = direction and (1 + math.floor(direction * first.size / 8 + .5) % first.size)
                if index and not slots[index] then slots[index] = id
                else pending[#pending + 1] = id end
            end
        end
    end
    if not nextState then return true end
    local first = nextState.sets[1]
    local pageIndex = 1
    for _, id in ipairs(pending) do
        local page = first.pages[pageIndex]
        local index = nextFree(page.slots, first.size)
        while not index and pageIndex < maxPages do
            pageIndex = pageIndex + 1
            page = first.pages[pageIndex] or { slots = {}, colors = {} }
            first.pages[pageIndex] = page
            index = nextFree(page.slots, first.size)
        end
        if not index then break end
        page.slots[index] = id
    end
    return self:_commit(nextState, true)
end

function Layout:setSize(size)
    if not sizes[size] then return nil, "invalid wheel size" end
    if self.size == size then return true end
    local nextState = self:_edit()
    local set = nextState.sets[self.activeSet]
    set.size = size
    for _, page in ipairs(set.pages) do
        local slots, colors = {}, {}
        for i = 1, self.size do
            -- Increasing maps to the nearest direction, resolving ties clockwise.
            -- Decreasing retains exact directions; the rest return to the tray.
            local numerator = (i - 1) * size
            if size > self.size or numerator % self.size == 0 then
                local target = math.floor(numerator / self.size + .5) % size + 1
                slots[target], colors[target] = page.slots[i], page.colors[i]
            end
        end
        page.slots, page.colors = slots, colors
    end
    selectPage(nextState, self.activeSet, self.page)
    return self:_commit(nextState)
end

function Layout:setOpening(value)
    if self.opening == value then return true end
    local nextState = self:_edit()
    nextState.opening = value
    return self:_commit(nextState)
end

function Layout:setPresentation(presentation)
    if presentation ~= "wheel" and presentation ~= "list" then return nil, Locale.text("Unknown view.") end
    if self.presentation == presentation then return true end
    local nextState = self:_edit()
    nextState.presentation = presentation
    return self:_commit(nextState)
end

function Layout:chooseSet(index)
    if not self.sets[index] then return nil, Locale.text("Set unavailable.") end
    if self.activeSet == index then return true end
    local nextState = self:_edit()
    selectPage(nextState, index, 1)
    return self:_commit(nextState)
end

function Layout:setDisplayName(index)
    return self.sets[index].name or (index == 1 and Locale.text("Default") or (Locale.text("Set ") .. index))
end

function Layout:nameSet(value, create)
    local title = name(value)
    if not title then return nil, Locale.text("Enter a set name between 1 and 36 characters.") end
    if create and #self.sets >= maxSets then return nil, Locale.text("Set limit reached.") end
    for index in ipairs(self.sets) do
        if self:setDisplayName(index) == title then
            if not create and index == self.activeSet then return true end
            return nil, Locale.text("A set with this name already exists.")
        end
    end
    local nextState = self:_edit()
    local index = self.activeSet
    if create then
        index = #nextState.sets + 1
        nextState.sets[index] = { size = self.size, pages = {{ slots = {}, colors = {} }} }
    end
    nextState.sets[index].name = title
    selectPage(nextState, index, create and 1 or self.page)
    return self:_commit(nextState)
end

function Layout:pageCount()
    return #self.sets[self.activeSet].pages
end

function Layout:pageSlots(index)
    local page = self.sets[self.activeSet].pages[index]
    if page then return page.slots, page.colors end
end

function Layout:choosePage(index)
    if not self.sets[self.activeSet].pages[index] then return nil, Locale.text("Page unavailable.") end
    if index ~= self.page then
        selectPage(self, self.activeSet, index)
        self.revision = self.revision + 1
    end
    return true
end

function Layout:addPage()
    if self:pageCount() >= maxPages then return nil, Locale.text("Page limit reached.") end
    local nextState = self:_edit()
    local pages = nextState.sets[self.activeSet].pages
    pages[#pages + 1] = { slots = {}, colors = {} }
    selectPage(nextState, self.activeSet, #pages)
    return self:_commit(nextState)
end

function Layout:locations()
    local assigned = {}
    for pageIndex, page in ipairs(self.sets[self.activeSet].pages) do
        for index, id in pairs(page.slots) do assigned[id] = { page = pageIndex, index = index } end
    end
    return assigned
end

function Layout:setPointerMode(mode)
    if mode ~= "sector" and mode ~= "labels" then return nil, "invalid pointer mode" end
    if self.pointerMode == mode then return true end
    local nextState = self:_edit()
    nextState.pointerMode = mode
    return self:_commit(nextState)
end

local function validIndex(index, size)
    return type(index) == "number" and math.tointeger(index) and index >= 1 and index <= size
end

function Layout:assign(index, id)
    if not validIndex(index, self.size) then return nil, "invalid wheel slot" end
    if self.slots[index] == id then return true end
    if id ~= nil and (not self.catalog[id] or not self.catalog[id].quick) then return nil, "action unavailable" end
    local nextState = self:_edit()
    if id then
        for _, page in ipairs(nextState.sets[self.activeSet].pages) do
            for i, assigned in pairs(page.slots) do if assigned == id then page.slots[i] = nil end end
        end
        nextState.known[id] = true
    end
    nextState.slots[index] = id
    return self:_commit(nextState)
end

-- Index 0 is the tray of available, unassigned actions. The drag carries
-- the layout version and source ID that were visible when it started.
function Layout:transfer(size, revision, source, target, id)
    if self.size ~= size or self.revision ~= revision then return nil, "wheel layout changed" end
    if not fullId(id) or (source ~= 0 and not validIndex(source, size))
        or (target ~= 0 and not validIndex(target, size)) then return nil, "invalid wheel transfer" end
    if source == 0 then
        local action = self.catalog[id]
        if not self.known[id] or not action or not action.quick then return nil, "action unavailable" end
        if self:locations()[id] then return nil, "wheel layout changed" end
    elseif self.slots[source] ~= id then
        return nil, "wheel layout changed"
    end
    if source == target then return true end

    local nextState = self:_edit()
    if source > 0 then nextState.slots[source] = self.slots[target] end
    if target > 0 then nextState.slots[target] = id end
    return self:_commit(nextState)
end

function Layout:setColor(index, value)
    if not validIndex(index, self.size) then return nil, "invalid wheel slot" end
    if value ~= nil and not color(value) then return nil, "invalid wheel color" end
    local normalized = color(value)
    if self.colors[index] == normalized then return true end
    local nextState = self:_edit()
    nextState.colors[index] = normalized
    return self:_commit(nextState)
end

return Layout
