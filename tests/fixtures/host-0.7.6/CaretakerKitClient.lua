-- CaretakerKitClient 0.5.1
-- SPDX-License-Identifier: MIT
local CLIENT_VERSION = "0.5.1"

local PREFIX = "CaretakerKit/1/"
local PROTOCOLS = "1"
local FEATURES = "actions.1.register,bindings.1.route,ui.1.registerPage,ui.1.providerValues,ui.1.rowImages,quickMenu.1.offer,quickMenu.1.appearance"
local CONTROLLER_KEYS = "bindings.1.controllerKeys"
local MAX_RECORD = 32768
local MAX_ACTIONS = 24
local MAX_IMAGE_BYTES = 18 * 1024
local TIMEOUT = 3
local LEASE = 5
local POLL_MS = 50

local function identifier(value)
    return type(value) == "string" and #value <= 64 and value:match("^[%w][%w_.%-]*$") ~= nil
end

local function version(value)
    return type(value) == "string" and #value <= 48
        and (value:match("^%d+%.%d+%.%d+$") or value:match("^%d+%.%d+%.%d+[%-%+][%w%.%+%-]+$")) ~= nil
end

local function label(value)
    if type(value) == "table" then value = value.fallback end
    if type(value) ~= "string" or #value == 0 or #value > 160 or not utf8.len(value) then return end
    -- Windows character classes operate on individual bytes, including UTF-8 continuation bytes.
    for _, cp in utf8.codes(value) do if cp < 32 or (cp >= 127 and cp <= 159) then return end end
    return value
end

local alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local imageSignatures = { png = "iVBORw0KGgo", jpeg = "/9j/", webp = "UklGR" }
local function rowImage(value)
    if type(value) ~= "table" or type(value.src) ~= "string" or #value.src > MAX_IMAGE_BYTES * 4 / 3 + 32 then
        return
    end
    local mime, data = value.src:match("^data:image/(%a+);base64,([A-Za-z0-9+/]+=?=?)$")
    local signature = imageSignatures[mime]
    if not signature or #data % 4 ~= 0 or data:sub(1, #signature) ~= signature then return end
    local alt = value.alt == "" and "" or label(value.alt)
    if not alt then return end
    return { src = value.src, alt = alt }
end

local function base64(data)
    local parts = {}
    local function digit(index) return alphabet:sub(index + 1, index + 1) end
    for i = 1, #data, 3 do
        local a, b, c = data:byte(i, i + 2)
        local bits = a << 16 | (b or 0) << 8 | (c or 0)
        parts[#parts + 1] = digit(bits >> 18) .. digit((bits >> 12) & 63)
            .. (b and digit((bits >> 6) & 63) or "=") .. (c and digit(bits & 63) or "=")
    end
    return table.concat(parts)
end

local source = debug.getinfo(1, "S").source:gsub("\\", "/")
local modRoot = source:match("^@(.*)/Scripts/")
local function loadRowImage(path, alt)
    if type(path) ~= "string" or #path > 240 or not path:match("^[%w_][%w_./%-]*$")
        or path:find("//", 1, true) or path:find("/.", 1, true) then return nil, "invalid_image_path" end
    local ext = (path:match("%.([%a]+)$") or ""):lower()
    local mime = ext == "jpg" and "jpeg" or ext
    if not imageSignatures[mime] then return nil, "invalid_image_format" end
    if not modRoot then return nil, "image_root_unavailable" end
    local file = io.open(modRoot .. "/" .. path, "rb")
    if not file then return nil, "image_file_unavailable" end
    local data = file:read(MAX_IMAGE_BYTES + 1)
    file:close()
    if not data or #data > MAX_IMAGE_BYTES then return nil, "invalid_image_size" end
    local image = rowImage({ src = "data:image/" .. mime .. ";base64," .. base64(data), alt = alt or "" })
    if not image then return nil, "invalid_row_image" end
    return image
end

local function color(value)
    if type(value) == "string" and value:match("^#%x%x%x%x%x%x$") then return value:upper() end
end

local directions = { N = true, NE = true, E = true, SE = true, S = true, SW = true, W = true, NW = true }
local function quickStyle(options)
    local text, icon = options.text, options.icon
    if text ~= nil and (type(text) ~= "string" or not label(text) or utf8.len(text) > 4 or text:match("^ *$")) then return end
    if icon ~= nil and (type(icon) ~= "string" or #icon > 240 or not icon:match("^/[%w_][%w_/]*%.[%w_]+$")) then return end
    local bg, fg = color(options.background), color(options.foreground)
    if (options.background ~= nil and not bg) or (options.foreground ~= nil and not fg)
        or (options.direction ~= nil and not directions[options.direction]) then return end
    return { text = text, icon = icon, background = bg, foreground = fg, direction = options.direction }
end

-- A bounded, length-prefixed field map. No code or UObject crosses the wire.
local function encode(fields)
    local keys, parts = {}, {}
    for key in pairs(fields) do
        if #keys >= 128 or #key > 132 or not key:match("^[%w_./%-]+$") then return end
        keys[#keys + 1] = key
    end
    table.sort(keys)
    for _, key in ipairs(keys) do
        local value = tostring(fields[key])
        parts[#parts + 1] = key .. "=" .. #value .. ":" .. value
    end
    local record = table.concat(parts)
    if #record <= MAX_RECORD then return record end
end

local function decode(record)
    if type(record) ~= "string" or #record > MAX_RECORD then return end
    local fields, offset, count = {}, 1, 0
    while offset <= #record do
        local first, last, key, digits = record:find("([%w_./%-]+)=(%d+):", offset)
        if first ~= offset or #key > 132 or #digits > 5 or fields[key] ~= nil or count >= 128 then return end
        local tail = last + tonumber(digits)
        if tail > #record then return end
        fields[key], offset, count = record:sub(last + 1, tail), tail + 1, count + 1
    end
    return fields
end

local function read(key)
    if not ModRef then return end
    local ok, value = pcall(function() return ModRef:GetSharedVariable(PREFIX .. key) end)
    if ok then return decode(value) end
end

local function write(key, fields)
    if not ModRef then return false end
    local record = fields == nil and "" or encode(fields)
    if not record then return false end
    return pcall(function() ModRef:SetSharedVariable(PREFIX .. key, record) end)
end

local function live(fields)
    local age = fields and tonumber(fields.time) and os.time() - tonumber(fields.time)
    return age and age >= -1 and age <= LEASE
end

local function token()
    local counter = read("sequence") or {}
    local n = (math.tointeger(counter.value) or 0) + 1
    if write("sequence", { value = n }) then return tostring(n) end
end

local function words(value)
    local result = {}
    if type(value) == "string" and #value <= 1024 then
        for word in value:gmatch("[^,]+") do result[word] = true end
    end
    return result
end

local function chord(value)
    if type(value) ~= "string" or #value > 48 or value == "" then return end
    local modifiers = { Ctrl = "CONTROL", Shift = "SHIFT", Alt = "ALT" }
    local seen, base, parts = {}, nil, 0
    for part in (value .. "+"):gmatch("([^+]*)%+") do
        if base or seen[part] or part == "" then return end
        if modifiers[part] then seen[part] = true else base = part end
    end
    if not base or not base:match("^[A-Z0-9_]+$") then return end
    local names, codes = {}, {}
    for _, name in ipairs({ "Ctrl", "Shift", "Alt" }) do
        if seen[name] then
            parts = parts + 1
            names[#names + 1] = name
            codes[parts] = ModifierKey and ModifierKey[modifiers[name]]
        end
    end
    names[#names + 1] = base
    return table.concat(names, "+"), Key and Key[base], #codes == parts and codes or nil, base, seen
end

local function controllerChord(value)
    local _, _, _, base, modifiers = chord(value)
    if not base then return end
    local names = { ZERO = "Zero", ONE = "One", TWO = "Two", THREE = "Three", FOUR = "Four", FIVE = "Five",
        SIX = "Six", SEVEN = "Seven", EIGHT = "Eight", NINE = "Nine", SPACE = "SpaceBar", TAB = "Tab",
        BACKSPACE = "BackSpace", RETURN = "Enter", LEFT = "Left", RIGHT = "Right", UP = "Up", DOWN = "Down",
        HOME = "Home", END = "End", INSERT = "Insert", DELETE = "Delete", PRIOR = "PageUp", NEXT = "PageDown" }
    if base:match("^[A-Z]$") or base:match("^F%d%d?$") then return base, modifiers end
    if names[base] then return names[base], modifiers end
end

local function valid(object)
    return object and object:IsValid()
end

local Entry = {
    buttonPackage = "/Game/UI/Game/HUD/BP_VoyageCheat_MenuButton_Widget",
    buttonName = "BP_VoyageCheat_MenuButton_Widget_C",
    emptyPackage = "/Game/UI/Game/HUD/BP_VoyageIngameEmpty",
    emptyName = "BP_VoyageIngameEmpty_C",
    titleClass = "/Game/UI/Menu/BP_VoyageMainMenu.BP_VoyageMainMenu_C",
    pauseClass = "/Game/UI/Menu/BP_VoyageInGameMenu.BP_VoyageInGameMenu_C",
    screens = {
        { class = "BP_VoyageMainMenu_C", name = "title" },
        { class = "BP_VoyageModsMenu_C", name = "catalog", label = "Mod Settings" },
        { class = "BP_VoyageInGameMenu_C", name = "pause" },
    },
}
Entry.click = Entry.buttonPackage .. "." .. Entry.buttonName ..
    ":BndEvt__BP_VoyageCheat_MenuButton_Widget_Button_" ..
    "K2Node_ComponentBoundEvent_0_OnButtonClickedEvent__DelegateSignature"

function Entry.valid(object)
    local ok, result = pcall(valid, object)
    return ok and result == true
end

function Entry.visible(widget)
    if not Entry.valid(widget) then return false end
    local visibility = widget:GetVisibility()
    return visibility ~= 1 and visibility ~= 2 and visibility ~= "Collapsed" and visibility ~= "Hidden"
end

function Entry.active(state)
    local screen = state.screen
    if not Entry.visible(screen) then return false end
    if state.name ~= "pause" then return true end
    if not Entry.valid(state.pc) or not Entry.valid(state.game) or not state.game:IsGamePaused(state.pc) then return false end
    local parent = screen:GetParent()
    if not Entry.valid(parent) then return screen:IsInViewport() end
    while Entry.valid(parent) do
        if not Entry.visible(parent) then return false end
        parent = parent:GetParent()
    end
    return true
end

function Entry.widgetClass(package, name)
    local path = package .. "." .. name
    local class = StaticFindObject(path)
    if not Entry.valid(class) then
        local registry = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        if Entry.valid(registry) then
            class = registry:GetAsset({ PackageName = FName(package, EFindName.FNAME_Add),
                AssetName = FName(name, EFindName.FNAME_Add) })
        end
    end
    assert(Entry.valid(class) and class:IsA("/Script/CoreUObject.Class")
        and class:GetFullName():match("^[^ ]+ (.+)$") == path, "menu class unavailable: " .. name)
    return class
end

function Entry.button(library, class, state, title)
    local widget = library:Create(state.pc, class, state.pc)
    assert(Entry.valid(widget), "button creation failed in " .. state.name)
    assert(Entry.valid(widget.Button) and Entry.valid(widget.ButtonText), "button controls unavailable in " .. state.name)
    widget.Text = title
    widget.ButtonText:SetText(FText(title))
    return widget
end

function Entry.viewportHost(library, pc)
    local host = library:Create(pc, Entry.widgetClass(Entry.emptyPackage, Entry.emptyName), pc)
    assert(Entry.valid(host) and Entry.valid(host.WidgetTree), "menu host unavailable")
    return host
end

function Entry.attach(canvas, widget, x, y, width, height, anchor, alignment)
    assert(Entry.valid(canvas) and canvas:IsA("/Script/UMG.CanvasPanel"), "menu canvas unavailable")
    local slot = canvas:AddChildToCanvas(widget)
    assert(Entry.valid(slot), "could not attach menu to canvas")
    anchor = anchor or { X = 1, Y = 0.5 }
    slot:SetAnchors({ Minimum = anchor, Maximum = anchor })
    slot:SetAlignment(alignment or anchor)
    slot:SetPosition({ X = x, Y = y })
    slot:SetSize({ X = width, Y = height })
    slot:SetZOrder(200)
    return slot
end

function Entry.slateColor(color)
    return { SpecifiedColor = color, ColorUseRule = 0 }
end

function Entry.rounded(brush, fill, radius, edge, width)
    brush.DrawAs = 4 -- ESlateBrushDrawType.RoundedBox
    brush.TintColor = Entry.slateColor(fill)
    local outline = brush.OutlineSettings
    outline.RoundingType = 0
    outline.CornerRadii = { X = radius, Y = radius, Z = radius, W = radius }
    outline.Width = width or 0
    if edge then outline.Color = Entry.slateColor(edge) end
end

function Entry.surface(screen, spec)
    if not Entry.visible(screen) or (spec.name == "title" and Entry.visible(screen.ModsBtn)) then return end
    local pc = screen:GetOwningPlayer()
    if not Entry.valid(pc) or not pc:IsLocalController() then
        if spec.name == "title" then
            local game = StaticFindObject("/Script/Engine.Default__GameplayStatics")
            if Entry.valid(game) then pc = game:GetPlayerController(screen, 0) end
        else
            for _, candidate in ipairs(FindAllOf("VoyagePlayerController") or {}) do
                if Entry.valid(candidate) and candidate:IsLocalController() and Entry.valid(candidate:GetWorld()) then
                    pc = candidate
                    break
                end
            end
        end
    end
    local tree = screen.WidgetTree
    if not Entry.valid(pc) or not pc:IsLocalController() or not Entry.valid(tree)
        or not Entry.valid(tree.RootWidget) then return end
    local state = { screen = screen, pc = pc, tree = tree, name = spec.name,
        game = spec.name == "pause" and StaticFindObject("/Script/Engine.Default__GameplayStatics") or nil }
    if Entry.active(state) then return state end
end

function Entry.place(library, state, widget)
    local canvas = state.tree.RootWidget
    if state.name == "catalog" then
        Entry.attach(canvas, widget, -42, -286, 240, 48)
        return 240, 48
    end
    if state.name == "pause" and not canvas:IsA("/Script/UMG.CanvasPanel") then
        state.entryHost = Entry.viewportHost(library, state.pc)
        canvas = state.entryHost.WidgetTree.RootWidget
        state.entryHost:SetVisibility(4) -- SelfHitTestInvisible
        canvas:SetVisibility(4)
    end
    Entry.attach(canvas, widget, -32, -28, 278, 60, { X = 1, Y = 1 })
    return 278, 60
end

function Entry.syncViewport(state, open)
    local host = state.entryHost
    if Entry.valid(host) and open ~= host:IsInViewport() then
        if open then host:AddToViewport(9799) else host:RemoveFromParent() end
    end
end

function Entry.russian()
    local ok, language = pcall(function()
        local api = StaticFindObject("/Script/Engine.Default__KismetInternationalizationLibrary")
        local tag = api:GetCurrentLanguage()
        return type(tag) == "string" and tag or tag:ToString()
    end)
    return not ok or language == "" or language:lower():sub(1, 2) == "ru"
end

local function contextAllows(mode, source, ownsInput)
    if mode == "any" and source ~= "hotkey" then return true end
    local player = FindFirstOf("VoyagePlayerController")
    if not valid(player) or not player:IsLocalController() then return false end
    local gameplay = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    if not valid(gameplay) or gameplay:IsGamePaused(player) then return false end
    if player.bShowMouseCursor == true and not (source == "hotkey" and ownsInput and ownsInput()) then return false end
    return mode == "any" or valid(player.Pawn)
end

local Client = { CLIENT_VERSION = CLIENT_VERSION }
Client._menuEntry = Entry
-- Private implementation shared with the packaged host. Consumer mods use connect().
Client._wire = { read = read, write = write, encode = encode, decode = decode, token = token,
    live = live, words = words, chord = chord, label = label, identifier = identifier,
    controllerChord = controllerChord, version = version, protocols = PROTOCOLS, quickStyle = quickStyle, rowImage = rowImage,
    features = FEATURES .. "," .. CONTROLLER_KEYS, timeout = TIMEOUT }

local physical, mods = {}, {}
local loop, keyLoop, loading = nil, nil, false
local nextGeneration = 0

-- Keep the ownership key and widget marker stable across SDK releases.
Entry.noticeOwnerKey = "missing-host-owner"
local NOTICE_MARKER = "CaretakerKitMissingHostNotice_"
-- Use the game's Nexus search until the mod has a permanent page.
local NEXUS_URL = "https://www.nexusmods.com/games/thelastcaretaker/search?keyword=CaretakerKit"
local NOTICE_GRACE = 5
local modsRoot = modRoot and modRoot:match("^(.*)/[^/]+$")
local notice, missingSince, checkedAt, entryMissing, noticeError

function Entry.removeNotices()
    local parents = {}
    for _, widget in ipairs(FindAllOf("CanvasPanel") or {}) do
        if Entry.valid(widget) and widget:GetFullName():match("[.:]" .. NOTICE_MARKER .. "%d+_%d+$") then
            local parent = widget:GetParent()
            if Entry.valid(parent) then
                parents[parent:GetAddress()] = true
                widget:RemoveFromParent()
            end
        end
    end
    if next(parents) then
        for _, host in ipairs(FindAllOf(Entry.emptyName) or {}) do
            if Entry.valid(host) and host:IsInViewport() and Entry.valid(host.WidgetTree) then
                local root = host.WidgetTree.RootWidget
                if Entry.valid(root) and parents[root:GetAddress()] then host:RemoveFromParent() end
            end
        end
    end
end

local function dropNoticeEntry(current, address, state)
    current.screens[address] = nil
    if state.buttonAddress then current.buttons[state.buttonAddress] = nil end
    if Entry.valid(state.marker) then state.marker:RemoveFromParent() end
    if Entry.valid(state.entryHost) then state.entryHost:RemoveFromParent() end
end

local function stopNotice()
    local current = notice
    if not current then return end
    notice = nil
    for address, state in pairs(current.screens) do dropNoticeEntry(current, address, state) end
    if current.hookPre then pcall(UnregisterHook, Entry.click, current.hookPre, current.hookPost) end
    local owner = read(Entry.noticeOwnerKey)
    if owner and owner.owner == current.owner then write(Entry.noticeOwnerKey) end
end

local function hostLive()
    local hello = read("host")
    return live(hello) and math.tointeger(hello.session) ~= nil
end

local function hostEntryMissing(now)
    if not modsRoot then return false end
    if checkedAt ~= now then
        checkedAt = now
        local file, _, code = io.open(modsRoot .. "/CaretakerKit/Scripts/main.lua", "rb")
        if file then file:close() end
        entryMissing = not file and code == 2
    end
    return entryMissing
end

local function noticeLabel()
    return Entry.russian() and "Установить CaretakerKit" or "Install CaretakerKit"
end

local function reportNoticeError(err)
    err = tostring(err)
    if noticeError ~= err then
        noticeError = err
        print("[CaretakerKitClient] Install notice: " .. err .. "\n")
    end
end

local noticeFace = { R = .055, G = .106, B = .125, A = 1 }
local noticeText = { R = .93, G = .95, B = .92, A = 1 }
local noticeAccent = { R = 1, G = .75, B = .44, A = 1 }
local noticeFrame = { R = .83, G = .63, B = .39, A = 1 }
local topLeft, center = { X = 0, Y = 0 }, { X = .5, Y = .5 }
local noPadding = { Left = 0, Right = 0, Top = 0, Bottom = 0 }

local function noticeWidget(current, state, name)
    local class = StaticFindObject("/Script/UMG." .. name)
    assert(Entry.valid(class), "notice class unavailable: " .. name)
    current.serial = current.serial + 1
    local widget = StaticConstructObject(class, state.tree,
        FName("CaretakerKitNotice_" .. current.owner .. "_" .. current.serial), EObjectFlags.RF_Transient)
    assert(Entry.valid(widget), "could not construct notice " .. name)
    widget:SetVisibility(3) -- HitTestInvisible
    return widget
end

local function styleNotice(current, state, widget, width, height)
    local function stroke(canvas, x, y, length, thickness, angle, color)
        local part = noticeWidget(current, state, "Border")
        Entry.rounded(part.Background, color, thickness / 2)
        local slot = Entry.attach(canvas, part, x, y, length, thickness, topLeft, center)
        slot:SetZOrder(201)
        if angle ~= 0 then part:SetRenderTransformAngle(angle) end
    end

    local columns = math.floor(width / 18)
    local spacing = (width - 24) / (columns - 1)
    for column = 1, columns do
        local x = 12 + (column - 1) * spacing
        stroke(state.marker, x, 1, 9, 1.5, 0, noticeFrame)
        stroke(state.marker, x, height - 1, 9, 1.5, 0, noticeFrame)
    end
    for row = 1, 3 do
        local y = row * height / 4
        stroke(state.marker, 1, y, 7, 1.5, 90, noticeFrame)
        stroke(state.marker, width - 1, y, 7, 1.5, 90, noticeFrame)
    end

    local icon = noticeWidget(current, state, "CanvasPanel")
    stroke(icon, 7.2, 12.4, 19.6, 2, -62, noticeAccent)
    stroke(icon, 16.8, 12.4, 19.6, 2, 62, noticeAccent)
    stroke(icon, 12, 21, 19.4, 2, 0, noticeAccent)
    stroke(icon, 12, 11.5, 5.5, 2, 90, noticeAccent)
    stroke(icon, 12, 17, 2.2, 2.2, 0, noticeAccent)

    local button, label = widget.Button, widget.ButtonText
    local style = button.WidgetStyle
    Entry.rounded(style.Normal, noticeFace, 6)
    Entry.rounded(style.Hovered, { R = .09, G = .16, B = .18, A = 1 }, 6)
    Entry.rounded(style.Pressed, { R = .04, G = .08, B = .10, A = 1 }, 6)
    style.NormalPadding, style.PressedPadding = noPadding, noPadding
    button:SetBackgroundColor({ R = 1, G = 1, B = 1, A = 1 })

    local iconSize = noticeWidget(current, state, "SizeBox")
    iconSize:SetWidthOverride(24)
    iconSize:SetHeightOverride(24)
    iconSize:SetContent(icon)
    icon.Slot:SetPadding(noPadding)
    local row = noticeWidget(current, state, "HorizontalBox")
    row:AddChild(iconSize):SetVerticalAlignment(2)
    label:RemoveFromParent()
    local font = label.Font
    font.Size = state.name == "catalog" and 15 or 16
    label:SetFont(font)
    label:SetColorAndOpacity(Entry.slateColor(noticeText))
    label:SetAutoWrapText(false)
    local labelSlot = row:AddChild(label)
    labelSlot:SetPadding({ Left = 10, Right = 0, Top = 0, Bottom = 0 })
    labelSlot:SetVerticalAlignment(2)
    button:SetContent(row)
    row.Slot:SetPadding({ Left = 13, Right = 13, Top = 0, Bottom = 0 })
    row.Slot:SetHorizontalAlignment(1)
    row.Slot:SetVerticalAlignment(2)
end

local function attachNotice(current, state)
    if not current.hookPre then
        current.library = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        assert(Entry.valid(current.library), "widget library unavailable")
        current.buttonClass = Entry.widgetClass(Entry.buttonPackage, Entry.buttonName)
        current.hookPre, current.hookPost = RegisterHook(Entry.click, function(context)
            if notice ~= current then return end
            local widget = context:get()
            if Entry.valid(widget) then current.clicked = current.buttons[widget:GetAddress()] or current.clicked end
        end)
    end
    local class = StaticFindObject("/Script/UMG.CanvasPanel")
    assert(Entry.valid(class), "notice canvas class unavailable")
    current.serial = current.serial + 1
    state.marker = StaticConstructObject(class, state.tree,
        FName(NOTICE_MARKER .. current.owner .. "_" .. current.serial), EObjectFlags.RF_Transient)
    assert(Entry.valid(state.marker), "notice canvas creation failed")
    state.marker:SetVisibility(4) -- SelfHitTestInvisible
    local width, height = Entry.place(current.library, state, state.marker)
    local caption = noticeLabel()
    local button = Entry.button(current.library, current.buttonClass, state, caption)
    Entry.attach(state.marker, button, 0, 0, width, height, topLeft)
    styleNotice(current, state, button, width, height)
    state.button = button
    state.buttonAddress = button:GetAddress()
    state.caption = caption
    current.buttons[state.buttonAddress] = state
end

local function scanNotices(current)
    local caption = noticeLabel()
    for address, state in pairs(current.screens) do
        if not Entry.valid(state.screen) or not Entry.valid(state.button) or not Entry.valid(state.marker)
            or not Entry.valid(state.marker:GetParent())
            or (state.name == "title" and Entry.visible(state.screen.ModsBtn)) then
            dropNoticeEntry(current, address, state)
        elseif state.caption ~= caption then
            state.caption = caption
            state.button.Text = caption
            state.button.ButtonText:SetText(FText(caption))
        end
    end
    for _, spec in ipairs(Entry.screens) do
        for _, screen in ipairs(FindAllOf(spec.class) or {}) do
            if Entry.valid(screen) and not current.screens[screen:GetAddress()]
                and not screen:GetFullName():find("Default__", 1, true) then
                local state = Entry.surface(screen, spec)
                if state then
                    local address = screen:GetAddress()
                    current.screens[address] = state
                    local ok, err = pcall(attachNotice, current, state)
                    if not ok then
                        dropNoticeEntry(current, address, state)
                        reportNoticeError(err)
                    end
                end
            end
        end
    end
end

local function pumpNotice()
    if loading or not next(mods) or not modsRoot or hostLive() then
        missingSince = nil
        stopNotice()
        return
    end
    local now = os.time()
    missingSince = missingSince or now
    if now - missingSince < NOTICE_GRACE or not hostEntryMissing(now) then
        stopNotice()
        return
    end

    -- Claim and UI changes run without yielding on the game thread.
    local owner = read(Entry.noticeOwnerKey)
    if notice and (not owner or notice.owner ~= owner.owner) then stopNotice() end
    if not notice then
        if live(owner) or type(FindAllOf) ~= "function" then return end
        local id = token()
        if not id then return end
        if owner and owner.owner then Entry.removeNotices() end
        if not write(Entry.noticeOwnerKey, { owner = id, time = now }) then return end
        owner = read(Entry.noticeOwnerKey)
        if not owner or owner.owner ~= id then return end
        notice = { owner = id, screens = {}, buttons = {}, serial = 0 }
    end
    if notice.lastScan ~= now then
        if not write(Entry.noticeOwnerKey, { owner = notice.owner, time = now }) then
            stopNotice()
            return
        end
        notice.lastScan = now
        scanNotices(notice)
    end
    for _, state in pairs(notice.screens) do Entry.syncViewport(state, Entry.active(state)) end

    local clicked = notice.clicked
    notice.clicked = nil
    if clicked and notice.buttons[clicked.buttonAddress] == clicked and Entry.active(clicked)
        and notice.lastLaunch ~= now then
        local latest = read(Entry.noticeOwnerKey)
        if latest and latest.owner == notice.owner and not hostLive() then
            notice.lastLaunch = now
            local system = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
            assert(Entry.valid(system), "browser launcher unavailable")
            system:LaunchURL(NEXUS_URL)
        end
    end
end

local function log(state, message)
    print("[CaretakerKitClient " .. state.id .. "] " .. message .. "\n")
end

local function invoke(state, action, source, session)
    if not state.active or loading or not action or state.actions[action.id] ~= action then
        return nil, "stale_action"
    end
    local ok, allowed = pcall(contextAllows, action.context, source, action.ownsInput)
    if not ok or not allowed then return nil, "input_context_unavailable" end
    local context = { source = source, session = session, actionId = state.id .. "/" .. action.id }
    if action.canRun then
        local checked, available, reason = pcall(action.canRun, context)
        if not checked then log(state, tostring(available)); return nil, "availability_error" end
        if available ~= true then return nil, label(reason) or "action_unavailable" end
    end
    local ran, result, reason = pcall(action.run, context)
    if not ran then log(state, tostring(result)); return nil, "handler_error" end
    if result == false then return nil, label(reason) or "action_rejected" end
    return true
end

local function runHotkey(state, action, session)
    local done, reason = invoke(state, action, "hotkey", session)
    if not done then log(state, "hotkey " .. action.id .. ": " .. tostring(reason)) end
end

local function enqueuePress(state, id, name)
    if #state.presses < 16 and state.actions[id] then
        state.presses[#state.presses + 1] = { chord = name, id = id, action = state.actions[id] }
    end
end

local function installPhysical(name)
    if physical[name] then return true end
    local _, key, modifiers = chord(name)
    if math.type(key) ~= "integer" or not modifiers or type(RegisterKeyBind) ~= "function" then
        return nil, "key_unavailable"
    end
    local ok = pcall(RegisterKeyBind, key, modifiers, function()
        if loading then return end
        for _, state in pairs(mods) do
            if state.active and not state.collision and #state.presses < 16 then
                for id, binding in pairs(state.bindings) do
                    if binding.effective == name then
                        enqueuePress(state, id, name)
                        break
                    end
                end
            end
        end
    end)
    if not ok then return nil, "key_registration_failed" end
    physical[name] = true
    return true
end

local function nativeKey(name)
    return { KeyName = FName(name, EFindName.FNAME_Find) }
end

local function sampleChangedKeys()
    if loading then return end
    local pc, currentModifiers
    for _, state in pairs(mods) do
        if state.active and not state.collision then
            for id, binding in pairs(state.bindings) do
                local sample = binding.sample
                if sample then
                    if not pc then
                        pc = FindFirstOf("VoyagePlayerController")
                        if not valid(pc) or not pc:IsLocalController() or not valid(pc.PlayerInput) then return end
                    end
                    local down = pc:IsInputKeyDown(sample.key)
                    local pulse = pc:WasInputKeyJustPressed(sample.key)
                    if sample.down == false and (down or (pulse and not sample.pulse)) then
                        currentModifiers = currentModifiers or {
                            Ctrl = pc:IsInputKeyDown(nativeKey("LeftControl")) or pc:IsInputKeyDown(nativeKey("RightControl")),
                            Shift = pc:IsInputKeyDown(nativeKey("LeftShift")) or pc:IsInputKeyDown(nativeKey("RightShift")),
                            Alt = pc:IsInputKeyDown(nativeKey("LeftAlt")) or pc:IsInputKeyDown(nativeKey("RightAlt")),
                        }
                        local matches = true
                        for name, held in pairs(currentModifiers) do
                            if held ~= (sample.modifiers[name] == true) then matches = false; break end
                        end
                        if matches then enqueuePress(state, id, binding.effective) end
                    end
                    sample.down, sample.pulse = down, pulse
                end
            end
        end
    end
end

local function imageKey(state, pageId)
    return "page-images/" .. state.id .. "/" .. pageId
end

local function clearPageImages(state, pageId, page)
    if not page.imagePublished then return end
    local key = imageKey(state, pageId)
    local record = read(key)
    if record and record.owner == state.owner and record.revision == tostring(page.imageRevision) then write(key) end
end

local function publish(state, target)
    local fields = { owner = state.owner, time = os.time(), revision = state.revision,
        modVersion = state.version, clientVersion = CLIENT_VERSION, protocols = PROTOCOLS,
        features = keyLoop and Client._wire.features or FEATURES,
        target = target or "" }
    for id, action in pairs(state.actions) do
        local binding = state.bindings[id]
        fields["a." .. id] = encode({ label = action.label, context = action.context, gen = action.gen,
            default = binding and binding.default, show = binding and (binding.show and 1 or 0),
            canRoute = binding and 1, quick = action.quick and 1, value = action.value,
            appearance = action.quickStyle and encode(action.quickStyle) })
    end
    for id, page in pairs(state.pages) do
        if page.imageFields and page.imagePublished ~= state.owner then
            page.imageFields.owner = state.owner
            if not write(imageKey(state, id), page.imageFields) then return end
            page.imagePublished = state.owner
        end
        fields["p." .. id] = encode({ label = page.label, buttons = table.concat(page.buttons, ","),
            imageRevision = page.imageRevision })
    end
    if write("client/" .. state.id, fields) then
        state.published, state.target, state.lastPublish = state.revision, target, fields.time
    end
end

local function claim(state)
    local roster = read("roster") or {}
    local current = read("client/" .. state.id)
    if roster[state.id] and roster[state.id] ~= state.owner and current and current.owner == roster[state.id]
        and live(current) then
        if not state.collision then log(state, "duplicate_mod_id") end
        state.collision = true
        state.status = "duplicate_mod_id"
        return false
    end
    if not state.owner then state.owner = token() end
    if not state.owner then return false end
    if roster[state.id] ~= state.owner then
        local count = 0
        for id, owner in pairs(roster) do
            local other = read("client/" .. id)
            if other and other.owner == owner and live(other) then count = count + 1 else roster[id] = nil end
        end
        if count >= 48 then state.status = "roster_full"; return false end
        roster[state.id] = state.owner
        if not write("roster", roster) then return false end
        state.published = nil
    end
    state.collision = false
    return true
end

local function clearHost(state)
    state.session, state.features, state.inflight = nil, {}, nil
    state.sent, state.lastCommand = {}, 0
    for _, binding in pairs(state.bindings) do binding.hosted = false end
end

local function handleReply(state, hello, reply)
    if not hello or not reply or reply.session ~= hello.session or reply.owner ~= state.owner
        or reply.revision ~= tostring(state.revision) then return end
    local features = words(reply.features)
    if reply.status ~= "ok" or not words(PROTOCOLS)[reply.protocol] or not words(hello.protocols)[reply.protocol]
        or not version(hello.hostVersion) or reply.hostVersion ~= hello.hostVersion then
        state.status = reply.status == "no_common_protocol" and reply.status or "invalid_welcome"
        return
    end
    local first = state.session == nil
    state.session, state.features, state.status = hello.session, features, "connected"
    for id, binding in pairs(state.bindings) do
        local route = features["bindings.1.route"] and decode(reply["r." .. id])
        if route and route.gen == state.actions[id].gen and (route.status == "ok" or route.status == "conflict")
            and (route.chord == "" or route.chord == chord(route.chord)) then
            local available = route.chord == "" or physical[route.chord]
            if binding.effective ~= route.chord then binding.sample = nil end
            if not available and keyLoop and features[CONTROLLER_KEYS] then
                local name, modifiers = controllerChord(route.chord)
                if name then
                    binding.sample = binding.sample or { key = nativeKey(name), modifiers = modifiers }
                    available = true
                end
            end
            if available then
                binding.effective, binding.hosted, binding.status = route.chord, true, route.status
            else
                binding.status = "key_unavailable"
            end
        end
    end
    if first then log(state, "connected to " .. hello.hostVersion .. " via protocol " .. reply.protocol) end
end

local function handleCommand(state)
    local command = read("command/" .. state.id)
    local seq = command and math.tointeger(command.seq)
    if not seq or seq <= state.lastCommand or command.session ~= state.session or command.owner ~= state.owner then
        return
    end
    state.lastCommand = seq
    local action = state.actions[command.action or ""]
    local done, reason
    local source = command.source
    if action and action.gen == command.gen and (source == "menu" or source == "quickMenu") and live(command)
        and os.time() - tonumber(command.time) < TIMEOUT then
        done, reason = invoke(state, action, source, state.session)
    end
    write("result/" .. state.id, { session = state.session, owner = state.owner, seq = seq,
        status = done and "ok" or (reason or "stale_action") })
end

local function dispatchPresses(state)
    local job = state.inflight
    if job then
        local reply = read("grant/" .. state.id)
        if reply and reply.session == state.session and reply.owner == state.owner and reply.seq == tostring(job.seq) then
            state.inflight = nil
            local binding = state.bindings[job.action.id]
            if reply.status == "ok" and not loading and binding and binding.hosted and binding.effective == job.chord then
                runHotkey(state, job.action, state.session)
            end
        elseif os.time() - job.time >= TIMEOUT then
            state.inflight = nil
            log(state, "hotkey acknowledgement timed out")
        end
    end
    if state.inflight or loading then return end
    local press = table.remove(state.presses, 1)
    if not press then return end
    local binding = state.bindings[press.id]
    if not binding or binding.effective ~= press.chord or state.actions[press.id] ~= press.action then return end
    if not binding.hosted then runHotkey(state, press.action); return end
    state.seq = state.seq + 1
    local now = os.time()
    if write("press/" .. state.id, { session = state.session, owner = state.owner, seq = state.seq,
        action = press.id, gen = press.action.gen, chord = press.chord, time = now }) then
        state.inflight = { seq = state.seq, action = press.action, chord = press.chord, time = now }
    end
end

local function poll(state)
    local hello = read("host")
    if not live(hello) or not math.tointeger(hello.session) then hello = nil end
    local target = hello and hello.session
    if state.observed ~= target then
        clearHost(state)
        state.observed, state.since = target, os.time()
    end
    state.status = state.session and "connected" or (target and "negotiating" or "host_unavailable")
    if claim(state) then
        if state.sampled ~= os.time() then
            state.sampled = os.time()
            for _, action in pairs(state.actions) do
                if action.readValue then
                    local ok, value = pcall(action.readValue)
                    local current = ok and label(value) or nil
                    if action.value ~= current then
                        action.value = current
                        state.revision = state.revision + 1
                    end
                end
            end
        end
        if state.published ~= state.revision or state.target ~= target or state.lastPublish ~= os.time() then
            publish(state, target)
        end
        if target then
            handleReply(state, hello, read("welcome/" .. state.id))
            if state.status == "negotiating" and os.time() - state.since >= TIMEOUT then
                state.status = "handshake_timeout"
            end
        end
        if state.session then
            for _, subscription in ipairs(state.subscriptions) do
                if not state.sent[subscription] and state.features[subscription.feature] then
                    state.sent[subscription] = true
                    local ok, err = pcall(subscription.handler, state.api[subscription.namespace])
                    if not ok then log(state, tostring(err)) end
                end
            end
            handleCommand(state)
        end
        dispatchPresses(state)
    elseif not state.collision then
        -- A loader without shared variables still gets the local key path.
        dispatchPresses(state)
    end
end

local function startLoop()
    if loop then return true end
    if type(LoopInGameThreadWithDelay) ~= "function" then return nil, "game_thread_unavailable" end
    local ok, handle = pcall(LoopInGameThreadWithDelay, POLL_MS, function()
        for _, state in pairs(mods) do
            local ran, err = pcall(poll, state)
            if not ran and state.lastError ~= tostring(err) then
                state.lastError = tostring(err)
                log(state, state.lastError)
            end
        end
        local ran, err = pcall(pumpNotice)
        if not ran then reportNoticeError(err) end
    end)
    if not ok or not handle then return nil, "game_thread_unavailable" end
    loop = handle
    if type(LoopInGameThreadAfterFrames) == "function" then
        local scheduled, frames = pcall(LoopInGameThreadAfterFrames, 1, function()
            local ran, err = pcall(sampleChangedKeys)
            if not ran then
                for _, state in pairs(mods) do
                    if state.keyError ~= tostring(err) then
                        state.keyError = tostring(err)
                        log(state, "controller shortcut: " .. state.keyError)
                    end
                end
            end
        end)
        if scheduled then keyLoop = frames end
    end
    if type(RegisterLoadMapPreHook) == "function" and type(RegisterLoadMapPostHook) == "function" then
        RegisterLoadMapPreHook(function()
            loading = true
            local stopped, err = pcall(stopNotice)
            if not stopped then reportNoticeError(err) end
            for _, state in pairs(mods) do state.presses, state.inflight = {}, nil end
        end)
        RegisterLoadMapPostHook(function() loading = false end)
    end
    return true
end

local function actionId(state, ref)
    if type(ref) == "string" then return state.actions[ref] and ref end
    if type(ref) == "table" then
        local action = state.actions[ref.id]
        if action and action.handle == ref then return ref.id end
    end
end

local function changed(state)
    state.revision = state.revision + 1
end

local function registration(state, collection, id, item, remove)
    local handle = { id = id }
    item.handle = handle
    function handle:unregister()
        if not state.active or collection[id] ~= item then return nil, "stale_registration" end
        collection[id] = nil
        if remove then remove() end
        changed(state)
        return true
    end
    function handle:invalidate()
        if not state.active or collection[id] ~= item then return nil, "stale_registration" end
        changed(state)
        return true
    end
    changed(state)
    return handle
end

function Client.connect(options)
    if type(options) ~= "table" or not identifier(options.modId) or not version(options.modVersion) then
        return nil, "invalid_consumer"
    end
    local id = options.modId
    if mods[id] then
        if mods[id].version == options.modVersion then return mods[id].api end
        return nil, "duplicate_mod_id"
    end
    local mod = { actions = {}, bindings = {}, ui = {}, quickMenu = {} }
    local state = { id = id, version = options.modVersion, active = true, api = mod, revision = 0, seq = 0,
        status = "starting", actions = {}, bindings = {}, pages = {}, presses = {}, features = {},
        subscriptions = {}, sent = {}, lastCommand = 0 }
    mods[id] = state
    local ready, reason = startLoop()
    if not ready then state.status = reason end

    function mod.actions.register(actionIdValue, spec)
        if not state.active or not identifier(actionIdValue) or type(spec) ~= "table" or not label(spec.label)
            or type(spec.run) ~= "function" or (spec.canRun ~= nil and type(spec.canRun) ~= "function")
            or (spec.readValue ~= nil and type(spec.readValue) ~= "function")
            or (spec.ownsInput ~= nil and type(spec.ownsInput) ~= "function")
            or (spec.context and spec.context ~= "any" and spec.context ~= "gameplay") then
            return nil, "invalid_action"
        end
        local count = 0
        for _ in pairs(state.actions) do count = count + 1 end
        if count >= MAX_ACTIONS and not state.actions[actionIdValue] then return nil, "action_limit" end
        nextGeneration = nextGeneration + 1
        local item = { id = actionIdValue, gen = tostring(nextGeneration), label = label(spec.label),
            context = spec.context or "gameplay", run = spec.run, canRun = spec.canRun,
            readValue = spec.readValue, ownsInput = spec.ownsInput }
        state.actions[actionIdValue] = item
        return registration(state, state.actions, actionIdValue, item, function() state.bindings[actionIdValue] = nil end)
    end

    function mod.actions.invoke(ref)
        return invoke(state, state.actions[actionId(state, ref) or ""], "local")
    end

    function mod.bindings.register(ref, spec)
        local action = actionId(state, ref)
        if not state.active or not action or type(spec) ~= "table" or type(spec.showIn or {}) ~= "table"
            or not chord(spec.default) then return nil, "invalid_binding" end
        if not ready then return nil, reason end
        local name = chord(spec.default)
        for other, existing in pairs(state.bindings) do
            if other ~= action and (existing.effective == name or existing.default == name) then
                return nil, "binding_conflict"
            end
        end
        local installed, err = installPhysical(name)
        if not installed then return nil, err end
        local old = state.bindings[action]
        local effective = old and old.effective or name
        if old and not old.hosted and old.effective == old.default then effective = name end
        local binding = { default = name, effective = effective, hosted = old and old.hosted or false,
            show = not spec.showIn or spec.showIn.framework ~= false, sample = old and old.sample }
        state.bindings[action] = binding
        return registration(state, state.bindings, action, binding)
    end

    function mod.bindings.get(ref)
        local idValue = actionId(state, ref)
        local binding = idValue and state.bindings[idValue]
        if not binding then return nil, "binding_missing" end
        return { chord = binding.effective ~= "" and binding.effective or nil, default = binding.default,
            assigned = binding.effective ~= "", route = binding.hosted and "host" or "local", status = binding.status }
    end

    function mod.quickMenu.offer(ref, options)
        local action = state.actions[actionId(state, ref) or ""]
        if options == nil then options = {} end
        if not state.active or not action or type(options) ~= "table"
            or (options.defaultPinned ~= nil and type(options.defaultPinned) ~= "boolean") then return nil, "invalid_offer" end
        local appearance = quickStyle(options)
        if not appearance then return nil, "invalid_offer_style" end
        action.quickStyle = appearance
        action.quick = options.defaultPinned ~= false
        changed(state)
        return true
    end

    mod.ui.image = loadRowImage

    function mod.ui.registerPage(pageId, spec)
        if not state.active or not identifier(pageId) or type(spec) ~= "table" or not label(spec.label)
            or type(spec.buttons) ~= "table" or #spec.buttons > MAX_ACTIONS then return nil, "invalid_page" end
        local count = 0
        for _ in pairs(state.pages) do count = count + 1 end
        if count >= 4 and not state.pages[pageId] then return nil, "page_limit" end
        local ids, imageFields = {}, {}
        for _, ref in ipairs(spec.buttons) do
            local row = type(ref) == "table" and ref.action ~= nil and ref or nil
            local action = actionId(state, row and row.action or ref)
            if not action then return nil, "unknown_action" end
            ids[#ids + 1] = action
            if row and row.image ~= nil then
                local image = rowImage(row.image)
                if not image then return nil, "invalid_row_image" end
                imageFields["a." .. action] = encode(image)
            end
        end
        local page = { label = label(spec.label), buttons = ids }
        if next(imageFields) then
            page.imageRevision = state.revision + 1
            imageFields.revision = page.imageRevision
            imageFields.owner = string.rep("0", 32) -- Reserve space before the consumer has claimed a token.
            if not encode(imageFields) then return nil, "page_images_too_large" end
            page.imageFields = imageFields
        end
        local previous = state.pages[pageId]
        if previous then clearPageImages(state, pageId, previous) end
        state.pages[pageId] = page
        return registration(state, state.pages, pageId, page, function() clearPageImages(state, pageId, page) end)
    end

    local function capability(namespace, major, name)
        if identifier(namespace) and math.type(major) == "integer" and major > 0 and identifier(name) then
            return namespace .. "." .. major .. "." .. name
        end
    end

    function mod:supports(namespace, major, name)
        local key = capability(namespace, major, name)
        if not key then return false, "invalid_capability" end
        if not words(keyLoop and Client._wire.features or FEATURES)[key] then return false, "client_unsupported" end
        if not state.session then return false, state.status end
        if not state.features[key] then return false, "host_unsupported" end
        return true
    end

    function mod:whenAvailable(namespace, major, name, handler)
        local key = capability(namespace, major, name)
        if not key or type(handler) ~= "function" then return nil, "invalid_subscription" end
        if not words(keyLoop and Client._wire.features or FEATURES)[key] then return nil, "client_unsupported" end
        local subscription = { feature = key, namespace = namespace, handler = handler }
        state.subscriptions[#state.subscriptions + 1] = subscription
        return true
    end

    function mod:status()
        return { status = state.status, session = state.session, clientVersion = CLIENT_VERSION }
    end

    function mod:disconnect()
        if not state.active then return end
        state.active, state.status = false, "disconnected"
        clearHost(state)
        mods[id] = nil
        if not next(mods) then
            missingSince = nil
            if type(IsInGameThread) == "function" and IsInGameThread() then
                local stopped, err = pcall(stopNotice)
                if not stopped then reportNoticeError(err) end
            elseif notice then
                -- OnUnload can run outside the game thread. Let the next owner remove the marker.
                local owner = read(Entry.noticeOwnerKey)
                if owner and owner.owner == notice.owner then
                    write(Entry.noticeOwnerKey, { owner = notice.owner })
                end
            end
        end
        if state.owner then
            for pageId, page in pairs(state.pages) do clearPageImages(state, pageId, page) end
            local published = read("client/" .. id)
            if published and published.owner == state.owner then write("client/" .. id) end
        end
    end

    return mod
end

--[[
MIT License
Copyright (c) 2026 CaretakerKit contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
]]
return Client
