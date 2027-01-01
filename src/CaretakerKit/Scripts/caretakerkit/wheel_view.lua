local Locale = require("caretakerkit.locale")
local Appearance = require("caretakerkit.appearance")
-- The settings preview and the HUD render the same SVG in the game's UE WebBrowser.
-- Only an author's cooked Texture2D icon is drawn by Slate, above the browser.
local View = {}
View.__index = View
local center = { X = 0.5, Y = 0.5 }
local origin = { X = 0, Y = 0 }
local source = debug.getinfo(1, "S").source:gsub("\\", "/")
local uiDir = source:match("^@(.*)/Scripts/caretakerkit/wheel_view%.lua$")
local documents = {}
-- The original wheel has a 140-unit radius, 13-unit compass ticks and one unit
-- of antialiasing clearance. Scale that drawing uniformly to the whole viewport.
local wheelRadius, hudHeight, minHUDWidth = 140, 308, 470

function View.viewport(width, height)
    local scale = math.min(height/hudHeight, width/minHUDWidth)
    return {width=width/scale, height=height/scale, scale=scale}
end

local function valid(object)
    return object and object:IsValid()
end

local function readAsset(name)
    if documents[name] then return documents[name] end
    assert(uiDir, "Caretaker Kit UI directory unavailable")
    local file = assert(io.open(uiDir .. "/UI/" .. name, "rb"))
    local content = file:read("*a")
    file:close()
    documents[name] = content
    return content
end

local function place(canvas, widget, offset, anchor, alignment, width, height)
    local slot = canvas:AddChildToCanvas(widget)
    slot:SetAnchors({ Minimum = anchor, Maximum = anchor })
    slot:SetAlignment(alignment)
    slot:SetPosition(offset)
    slot:SetSize({ X = width, Y = height })
    return slot
end

local function jsonString(s)
    -- Escaping '<' also keeps author-controlled labels from ending an inline script.
    local escaped = tostring(s):gsub('[%z\1-\31\\"<]', function(c)
        return string.format("\\u%04x", c:byte())
    end)
    return '"' .. escaped .. '"'
end

local function optional(s)
    return s and jsonString(s) or "null"
end

local palette = {
    { "#214847", "#b4eedf", "#89d1bc" }, { "#5c452b", "#ffe1a7", "#e6b86d" },
    { "#353a53", "#dfdeff", "#b4b7e9" }, { "#5c3631", "#ffd7b7", "#efa786" },
}

local function actionPalette(id)
    if not id then return palette[1] end
    local hash = 0
    for i = 1, #id do hash = (hash*31 + id:byte(i)) % 65521 end
    return palette[1 + hash % #palette]
end

local function rgb(value)
    return tonumber(value:sub(2, 3), 16), tonumber(value:sub(4, 5), 16), tonumber(value:sub(6, 7), 16)
end

local function lineColor(fill)
    for _, colors in ipairs(palette) do
        if fill:lower() == colors[1] then return colors[3] end
    end
    local r, g, b = rgb(fill)
    local function light(component) return math.floor(component*.47 + 255*.53 + .5) end
    return string.format("#%02x%02x%02x", light(r), light(g), light(b))
end

local function texture(path)
    local asset = StaticFindObject(path)
    if not valid(asset) then
        local package, name = path:match("^(/[%w_/]+)%.([%w_]+)$")
        if not package then return end
        local registry = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        if valid(registry) then
            asset = registry:GetAsset({ PackageName = FName(package, EFindName.FNAME_Add),
                                        AssetName = FName(name, EFindName.FNAME_Add) })
        end
    end
    if valid(asset) and asset:IsA("/Script/Engine.Texture2D") then return asset end
end

function View:_texture(path)
    if not path then return end
    local cached = self.textures[path]
    if valid(cached) then return cached end
    local ok, asset = pcall(texture, path)
    if ok and valid(asset) then
        self.textures[path] = asset
        return asset
    end
end

function View:_icon(i, path)
    local prior = self.icons[i]
    if prior and prior.path == path then return true end
    if prior then prior.image:RemoveFromParent(); self.icons[i] = nil end
    local asset = self:_texture(path)
    if not asset then return false end
    local image = self.menu:_object(self.state, "Image")
    image:SetBrushFromTexture(asset, false)
    image:SetVisibility(1)
    local slot = place(self.root, image, origin, origin, center, 1, 1)
    slot:SetZOrder(1)
    self.icons[i] = { path = path, slot = slot, image = image }
    return true
end

function View:layout()
    return self.draft or self.service.wheelLayout
end

function View:pageSlots()
    local layout = self:layout()
    if self.mode == "hud" and self.page and layout.pageSlots then return layout:pageSlots(self.page) end
    return layout.slots, layout.colors
end

function View:setPage(page)
    if self.page == page then return end
    self.page = page
    self.geometryTitle, self.boardRadius = nil, nil
    self.listRects, self.labelRects = nil, nil
    self:update()
end

function View:_geometryId()
    local layout = self:layout()
    if layout.sets then return layout.revision .. "." .. (self.page or layout.page) end
end

function View:_model()
    local service, layout = self.service, self:layout()
    local slots, catalog = {}, {}
    local assignments, customColors = self:pageSlots()
    local pageCount = layout.pageCount and layout:pageCount() or 1
    for i = 1, layout.size do
        local id = assignments[i]
        local action = id and service.actions[id]
        if action and not action.quick then action = nil end
        local style = action and action.quickStyle or {}
        local colors = Appearance.get(self.service.theme).slot or actionPalette(id)
        local background = customColors[i] or style.background or colors[1]
        local foreground = style.foreground or colors[2]
        local hasIcon = self:_icon(i, style.icon)
        slots[i] = table.concat({
            '{"id":', optional(id), ',"label":', jsonString(action and action.label or id or ""),
            ',"available":', tostring(action ~= nil), ',"text":', jsonString(style.text or "·"),
            ',"icon":', optional(style.icon), ',"useIcon":', tostring(hasIcon),
            ',"background":', optional(style.background), ',"foreground":', optional(style.foreground),
            ',"color":', optional(customColors[i]), ',"fill":', jsonString(background),
            ',"ink":', jsonString(foreground), ',"line":', jsonString(background == colors[1] and colors[3] or lineColor(background)), '}',
        })
    end
    for i = layout.size + 1, 12 do self:_icon(i, nil) end
    if self.mode == "settings" then
        for _, id in ipairs(service.actionOrder) do
            local a = service.actions[id]
            if a and a.quick then
                local style, colors = a.quickStyle or {}, Appearance.get(self.service.theme).slot or actionPalette(id)
                local fill = style.background or colors[1]
                catalog[#catalog+1] = table.concat({
                    '{"id":', jsonString(id), ',"label":', jsonString(a.label),
                    ',"text":', optional(style.text), ',"fill":', jsonString(fill),
                    ',"ink":', jsonString(style.foreground or colors[2]), ',"line":', jsonString(fill == colors[1] and colors[3] or lineColor(fill)),
                    ',"icon":', optional(style.icon), ',"useIcon":', tostring(self:_texture(style.icon) ~= nil), '}',
                })
            end
        end
    end
    local changes = self.baseline and self.baseline:changes(layout)
    local settingsFields = ""
    if self.mode == "settings" and layout.sets then
        local sets, locations = {}, {}
        for i in ipairs(layout.sets) do sets[i] = jsonString(layout:setDisplayName(i)) end
        for id, location in pairs(layout:locations()) do
            locations[#locations + 1] = jsonString(id) .. ':{"page":' .. location.page .. ',"index":' .. location.index .. '}'
        end
        table.sort(locations)
        settingsFields = ',"activeSet":' .. layout.activeSet .. ',"sets":[' .. table.concat(sets, ",")
            .. '],"locations":{' .. table.concat(locations, ",") .. '}'
    end
    return table.concat({ '{"mode":', jsonString(self.mode), ',"width":', self.logicalWidth,
        ',"theme":', jsonString(self.service.theme or "classic"),
        ',"height":', self.logicalHeight, ',"selected":', self.selected or 0, ',"size":', layout.size,
        ',"revision":', layout.revision, self.mode == "settings" and ',"dragTextures":true' or '',
        ',"presentation":', jsonString(layout.presentation or "wheel"),
        ',"page":', self.page or layout.page or 1, ',"pageCount":', pageCount,
        ',"geometryId":', optional(self:_geometryId()), settingsFields,
        changes and (',"changedLayout":' .. tostring(changes.changed) .. ',"changedSize":' .. tostring(changes.size) .. ',"changedSlots":' .. jsonString(changes.slots)
            .. ',"changedColors":' .. jsonString(changes.colors)) or '',
        ',"pointerMode":', jsonString(layout.pointerMode or "sector"),
        ',"radius":', self.radius, ',"slots":[', table.concat(slots, ","),
        '],"catalog":[', table.concat(catalog, ","), ']}' })
end

function View.new(menu, state, canvas, service, options)
    options = options or {}
    local mode, width, scale = options.mode or "hud", options.width or 880, options.scale or 1
    local radius = mode == "hud" and wheelRadius or math.min(wheelRadius, width * (width < 375 and .205 or width < 520 and .226 or .204))
    local height = options.height or (mode == "hud" and hudHeight or math.floor(2*radius + (width < 520 and 86 or 90) + .5))
    local self = setmetatable({
        menu = menu, state = state, service = service, icons = {}, textures = {}, mode = mode, page = mode == "hud" and 1 or nil,
        logicalWidth = width, logicalHeight = height, scale = scale, width = width*scale, height = height*scale,
        radius = radius, inner = radius*(width < 375 and .43 or .37), dirty = true,
    }, View)
    local cls = StaticFindObject("/Script/WebBrowserWidget.WebBrowser")
    assert(valid(cls), "The game WebBrowserWidget module is unavailable")
    self.root = menu:_object(state, "CanvasPanel")
    menu.serial = menu.serial + 1
    self.browser = StaticConstructObject(cls, state.panelTree or state.tree,
        FName("CaretakerKit_WheelWeb_" .. menu.serial), EObjectFlags.RF_Transient)
    assert(valid(self.browser), "Could not construct the Caretaker Kit browser surface")
    -- The HUD is entirely hit-test invisible; the input controller owns the opening shortcut.
    self.root:SetVisibility(self.mode == "settings" and 4 or 3)
    self.browser:SetVisibility(self.mode == "settings" and 0 or 3)
    place(self.root, self.browser, origin, origin, origin, self.width, self.height)
    place(canvas, self.root, { X = options.x or 0, Y = options.y or 0 }, center, center, self.width, self.height)
    return self
end

function View:update()
    self.dirty = true
end

function View:select(index)
    if index == 0 then index = nil end
    if self.selected ~= index then self.selected, self.selectionDirty = index, true end
end

function View:message(text)
    self.notice = text
end

function View:direction(x, y)
    if x == 0 and y == 0 then return nil end
    local count = self:layout().size
    return math.floor(math.atan(x, -y)*count/(2*math.pi) + .5) % count + 1
end

function View:hit(dx, dy, pointerMode)
    local x = dx/self.scale + self.logicalWidth/2
    local y = dy/self.scale + self.logicalHeight/2
    if x < 0 or y < 0 or x > self.logicalWidth or y > self.logicalHeight then return nil end
    local layout = self:layout()
    if layout.pageCount and layout:pageCount() > 1 then
        local navY = layout.presentation == "list" and self.logicalHeight - 12 or self.logicalHeight/2 + 23
        if math.abs(y-navY) <= 10 then
            local dx = x-self.logicalWidth/2
            if dx >= -48 and dx <= -28 then return -1 end
            if dx >= 28 and dx <= 48 then return -2 end
        end
    end
    if self.mode == "hud" and layout.presentation == "list" then
        for i, box in pairs(self.listRects or {}) do
            if x >= box[1] and x <= box[3] and y >= box[2] and y <= box[4] then return i end
        end
        return 0
    end
    local rx = x - (self.boardX or self.logicalWidth/2)
    local ry = y - (self.boardY or self.logicalHeight/2)
    local inner = self.boardHole or self.inner
    if rx*rx + ry*ry <= inner*inner then return 0 end
    if pointerMode == "labels" and self.labelRects then
        for i, box in pairs(self.labelRects) do
            if x >= box[1] and x <= box[3] and y >= box[2] and y <= box[4] then return i end
        end
    end
    return self:direction(rx, ry)
end

function View:_positionIcons()
    local c = self.scale
    local count = self:layout().size
    local size = math.min(28, self.boardRadius*.24)
    if self.mode == "settings" then
        -- Index zero is a temporary brush. The real slot assignments stay intact until release.
        local action = self.dragId and self.service.actions[self.dragId]
        local style = action and action.quick and action.quickStyle
        self:_icon(0, style and style.icon)
    end
    for slot, icon in pairs(self.icons) do
        local index = slot
        if slot == 0 then index = self.dragTo end
        local show = index ~= nil and not self.editing and slot ~= self.dragTo
        if show then
            local theta = (index-1) * (2*math.pi/count)
            local x = self.boardX + math.sin(theta)*self.boardRadius*.716
            local y = self.boardY - math.cos(theta)*self.boardRadius*.716
            local iconSize = size
            if self.listRects then
                local box = self.listRects[index]
                if box then x, y, iconSize = box[1]+15, (box[2]+box[4])/2, 15
                else show = false end
            end
            icon.slot:SetPosition({ X=x*c, Y=y*c })
            icon.slot:SetSize({ X=iconSize*c, Y=iconSize*c })
            if self.mode == "settings" then
                icon.image:SetRenderOpacity(slot > 0 and slot == self.dragFrom and .32 or 1)
            end
            show = show and y-iconSize/2 >= 0 and y+iconSize/2 <= self.logicalHeight
        end
        icon.image:SetVisibility(show and 3 or 1)
    end
end

local function unescape(value)
    return (value:gsub("%%(%x%x)", function(hex) return string.char(tonumber(hex, 16)) end))
end

local function dragPreview(service, layout, fields)
    if not fields or fields == "" then return end
    local from, to, id = fields:match("^|(%d+)|(%-?%d+)|([^|]+)$")
    if not from then return end
    from, to, id = tonumber(from), tonumber(to), unescape(id)
    if from > layout.size or to < -1 or to > layout.size then return end
    if from == 0 then
        local action = service.actions[id]
        if not action or not action.quick then return end
        if layout.locations then
            if layout:locations()[id] then return end
        else
            for i = 1, layout.size do if layout.slots[i] == id then return end end
        end
    elseif layout.slots[from] ~= id then
        return
    end
    return from, to > 0 and to ~= from and to or nil, id
end

function View:_hudGeometry(title)
    local layout = self:layout()
    local count = layout.size
    if self.geometryTitle == title and self.geometryRevision == layout.revision and self.geometryCount == count then return false end
    self.geometryTitle, self.geometryRevision, self.geometryCount = title, layout.revision, count
    self.boardX, self.boardY, self.boardRadius, self.boardHole, self.labelRects = nil, nil, nil, nil, nil
    self.listRects = nil
    local geometryId = self:_geometryId()
    if geometryId then
        local payload, version = title:match("^(.*)|([%d.]+)$")
        if version ~= geometryId then return false end
        title = payload
    end
    local mark, x, y, radius, hole, boxes = title:match("^(CK[HL])|([%d%.%-]+)|([%d%.%-]+)|([%d%.]+)|([%d%.]+)|([%d,;%-]+)$")
    local list = layout.presentation == "list"
    if mark ~= (list and "CKL" or "CKH") then return false end
    x, y, radius, hole = tonumber(x), tonumber(y), tonumber(radius), tonumber(hole)
    local w, h = self.logicalWidth, self.logicalHeight
    if not x or not y or not radius or not hole or math.abs(x-w/2)>1 or math.abs(y-h/2)>1
        or math.abs(radius-self.radius)>1 or math.abs(hole-self.inner)>1 then return false end
    local assignments = self:pageSlots()
    local rects, i = {}, 0
    for raw in (boxes..";"):gmatch("([^;]*);") do
        i=i+1
        if i>count then return false end
        if assignments[i] then
            local a,b,c,d = raw:match("^(%-?%d+),(%-?%d+),(%-?%d+),(%-?%d+)$")
            if not a then return false end
            local left,top,right,bottom = tonumber(a)/10,tonumber(b)/10,tonumber(c)/10,tonumber(d)/10
            -- The browser pads each text target by 3 units horizontally and 2 vertically.
            if right<=left or bottom<=top or left< -3.1 or top< -2.1
                or right>w+3.1 or bottom>h+2.1 or bottom-top>64 then return false end
            local leftColumn = i==1 or i>count/2+1
            if not list and ((leftColumn and right>x-radius+4) or (not leftColumn and left<x+radius-4)) then return false end
            rects[i] = {math.max(0,left), math.max(0,top), math.min(w,right), math.min(h,bottom)}
        elseif raw ~= "-" then
            return false
        end
    end
    if i~=count then return false end
    self.boardX,self.boardY,self.boardRadius,self.boardHole = x,y,radius,hole
    if list then self.listRects = rects else self.labelRects = rects end
    return true
end

function View:pump()
    if not valid(self.browser) then return end
    local title = self.browser:GetTitleText()
    title = type(title) == "string" and title or title:ToString()
    local x, y, r, editing, sequence, name, arg, value, preview = title:match(
        "^CKW|([%d%.%-]+)|([%d%.%-]+)|([%d%.]+)|([01])|(%d+)|([^|]*)|([^|]*)|([^|]*)(.*)$")
    local changed, documentLoaded
    if self.mode == "hud" then
        changed = self:_hudGeometry(title)
        documentLoaded = title == "CKP" or (title:sub(1,4) == "CKH|" or title:sub(1,4) == "CKL|")
    else
        documentLoaded = x ~= nil
        local from, to, id = dragPreview(self.service, self:layout(), editing == "0" and preview)
        changed = self.boardX ~= tonumber(x) or self.boardY ~= tonumber(y) or self.boardRadius ~= tonumber(r)
            or self.editing ~= (editing == "1") or self.dragFrom ~= from or self.dragTo ~= to or self.dragId ~= id
        self.dragFrom, self.dragTo, self.dragId = from, to, id
        self.editing = editing == "1"
        self.boardX, self.boardY, self.boardRadius = tonumber(x), tonumber(y), tonumber(r)
    end
    if not documentLoaded then
        if changed and self.mode == "settings" then
            for _, icon in pairs(self.icons) do icon.image:SetVisibility(1) end
        end
        -- LoadString is a no-op until Slate has constructed the browser. Retry after mount.
        local now = os.time()
        if not self.nextLoad or now >= self.nextLoad then
            local settings = self.mode == "settings" and readAsset("game_keys.js") .. readAsset("wheel_settings.js") or ""
            local data = self:_model()
            local html = readAsset("wheel.html")
                :gsub('<html lang="en">', '<html lang="' .. Locale.language .. '">')
                :gsub("/%*__CK_LOCALIZATION__%*/", function() return Locale.browserScript() .. readAsset("localization.js") end)
                :gsub("/%*__CK_SETTINGS__%*/", function() return settings end)
            html = html:gsub("/%*__CK_MODEL__%*/", function() return data end)
            local styles = readAsset("themes.css")
            if self.mode == "settings" then styles = styles .. readAsset("game_input.css") end
            html = html:gsub("</head>", function() return "<style>" .. styles .. "</style></head>" end)
            self.browser:LoadString(html, "https://caretaker-kit.invalid/quick-actions")
            self.nextLoad = now + (self.nextLoad and 8 or 2)
        end
        return
    end
    if self.mode == "settings" and not self.focusSet then
        self.browser:SetUserFocus(self.state.pc)
        self.focusSet = true
    end
    local layout = self:layout()
    if self.dirty or self.layoutRevision ~= layout.revision or self.serviceRevision ~= self.service.modelRevision then
        self.browser:ExecuteJavascript("window.ckWheelUpdate(" .. self:_model() .. ")")
        self.layoutRevision, self.serviceRevision = layout.revision, self.service.modelRevision
        self.dirty, self.selectionDirty, changed = false, false, true
    elseif self.selectionDirty then
        self.browser:ExecuteJavascript("window.ckWheelSelect(" .. (self.selected or 0) .. ")")
        self.selectionDirty = false
    end
    if changed and self.boardRadius then self:_positionIcons() end
    if self.notice then
        self.browser:ExecuteJavascript("window.ckSettingsMessage?.(" .. jsonString(self.notice) .. ")")
        self.notice = nil
    end
    sequence = tonumber(sequence)
    if self.mode == "settings" and sequence > 0 and sequence ~= self.lastCommand and not self.command then
        self.lastCommand = sequence
        self.command = { unescape(name), unescape(arg), unescape(value) }
        self.browser:ExecuteJavascript("window.ckWheelAck(" .. sequence .. ")")
    end
end

function View:pollCommand()
    self:pump()
    local command = self.command
    self.command = nil
    if command then return table.unpack(command) end
end

function View:destroy()
    if valid(self.root) then self.root:RemoveFromParent() end
    self.browser, self.root, self.icons, self.textures = nil, nil, {}, {}
end

return View
