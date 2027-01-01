local Locale = require("caretakerkit.locale")
local Appearance = require("caretakerkit.appearance")
local Settings = {}
Settings.__index = Settings
local Compatibility = require("caretakerkit.compatibility")
local Hotkeys = require("caretakerkit.external_hotkeys")
local Conflicts = require("caretakerkit.hotkey_conflicts")
local HotkeyContext = require("caretakerkit.hotkey_context")
local KeyInput = require("caretakerkit.key_input")
local Store = require("caretakerkit.binding_store")

local source = debug.getinfo(1, "S").source:gsub("\\", "/")
local ui = source:match("^@(.*)/Scripts/caretakerkit/mod_settings%.lua$")
local cachedLanguage, cachedDocument
-- Existing providers expose these settings as cycle actions with a readable value.
local settingValues = {
    ["paintmanager/showNames"] = { "off|выкл.|выкл|Выкл.|Выкл", "on|вкл.|вкл|Вкл.|Вкл" },
    ["shipnetautomation/debugTools"] = { "off", "on" },
    ["sharklure/target"] = { "barge", "character" },
    ["sharklure/threat"] = { "+1", "+10", "+100", "+400" },
}

local function settingIndex(action)
    if action and action.confirm then return end
    local values = action and action.context == "any" and settingValues[action.fullId]
    if not values or not action.value then return end
    local value = action.value:lower()
    for index, aliases in ipairs(values) do
        for alias in aliases:gmatch("[^|]+") do
            if alias == value then return index end
        end
    end
end

local function asset(name)
    local file = assert(io.open(ui .. "/UI/" .. name, "rb"))
    local data = file:read("*a")
    file:close()
    return data
end

local function html()
    local language = Locale.language
    if cachedLanguage == language then return cachedDocument end
    local preview = ({ru="wheel-preview-ru.b64", en="wheel-preview.b64"})[language] or "wheel-preview-symbols.b64"
    local imageType = (language == "ru" or language == "en") and "webp" or "svg+xml"
    local document = asset("mods.html")
        :gsub('<html lang="en">', '<html lang="' .. language .. '">')
        :gsub('<title>[^<]*</title>', '<title>CKM:loading</title>')
        :gsub('<link rel="stylesheet" href="settings.css">', function()
            return '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'">'
                .. '<style>' .. asset("mods.css") .. '\n' .. asset("game_input.css")
                .. '\nbody { background:transparent } .desk { background:var(--backdrop) }'
                -- Default selects the game's software cursor. Other CEF shapes can also
                -- show a Windows cursor, while "none" hides the game's cursor as well.
                .. '\nhtml,html * { cursor:default !important }'
                .. '\n.mod-icon { display:block; color:var(--aqua) }'
                .. '\n.mod-icon-slot { --icon-size:22px; display:block; position:relative; width:var(--icon-size); height:var(--icon-size); flex:0 0 var(--icon-size); overflow:hidden }'
                .. '\n.mod-icon-slot:empty::before { content:""; position:absolute; top:50%; left:50%; transform:translate(-50%,-50%);'
                .. ' width:8px; height:8px; border:1px solid currentColor; border-radius:50%; color:var(--muted); opacity:.74 }'
                .. '\n.mod[aria-current="page"] .mod-icon-slot:empty::before { color:inherit }'
                .. '\n.mod-icon-slot .mod-icon { width:100%; height:100%; max-width:100%; max-height:100%; object-fit:contain }'
                .. '\n.mod[aria-current] .mod-icon { color:inherit } .mod-label { min-width:0; overflow-wrap:anywhere }'
                .. '\n.brand .mod-icon { width:38px; height:38px; padding:5px; border:1px solid var(--aqua); border-radius:5px }'
                .. '\n@media(max-width:760px){.mod-icon-slot{--icon-size:20px}}'
                .. '\n@media(max-height:520px){.topbar{height:48px}.page-heading{padding-top:10px}h1{font-size:27px}.footer{padding-block:7px}}'
                .. '\n.preference-heading { margin:16px 0 2px; font-size:15px }'
                .. '\n.preference-row .text { width:100%; min-width:0 } .preference-row .button { white-space:nowrap }\n'
                .. asset("mod_list.css")
                .. '</style>'
        end)
        :gsub('<script defer src="[^"]*"></script>','')
        :gsub('</body>', function()
            return '<script>window.addEventListener("error",function(){if(document.title==="CKM:loading")document.title="CKM:error"})</script>'
                .. '<script>' .. Locale.browserScript() .. asset("localization.js") .. '</script>'
                .. '<script>window.ckWheelPreview="data:image/' .. imageType .. ';base64,' .. asset(preview) .. '";</script>'
                .. '<script>window.ckModIcons=' .. asset("mod_icons.json") .. ';</script>'
                .. '<script>window.ckModCategories=' .. asset("mod_categories.json") .. ';</script>'
                .. '<script>' .. asset("game_keys.js") .. '</script>'
                .. '<script>' .. asset("shortcut.js") .. '</script>'
                .. '<script>' .. asset("mod_list.js") .. '</script>'
                .. '<script>' .. asset("mods.js") .. '</script></body>'
        end)
    cachedLanguage, cachedDocument = language, document
    return document
end

local function str(s)
    if s == nil then return "null" end
    return '"' .. tostring(s):gsub('[%z\1-\31\\"<]', function(c)
        return string.format("\\u%04x", c:byte())
    end) .. '"'
end

local function unescape(value)
    return (value:gsub("%%(%x%x)", function(hex) return string.char(tonumber(hex, 16)) end))
end

local function typedValue(field, value)
    if value == nil then return nil end
    if field.type == "boolean" then return value == "true" end
    if field.type == "number" then return tonumber(value) end
    return value
end

local function formatRanges(styles, key, property)
    if styles and styles[key] then return ',"' .. property .. '":' .. str(styles[key]) end
    return ""
end

local function actionStyles(styles, id)
    if not styles or not id then return "" end
    return formatRanges(styles, "a." .. id, "labelStyle")
        .. formatRanges(styles, "h." .. id, "hintStyle")
        .. formatRanges(styles, "c." .. id, "confirmStyle")
end

local function settingsModel(service, previewGroups)
    local groups, replaced = {}, {}
    if previewGroups then
        for _, group in pairs(previewGroups) do groups[#groups+1] = group end
    else
        for _, client in pairs(service.clients) do
            for _, group in pairs(client.settings) do groups[#groups + 1] = group end
        end
    end
    table.sort(groups, function(left, right) return left.fullId < right.fullId end)
    local rows = {}
    for _, group in ipairs(groups) do
        local fields = {}
        for _, field in ipairs(group.fields) do
            if field.legacyAction then replaced[group.client.id .. "/" .. field.legacyAction] = true end
            local choices = {}
            for _, option in ipairs(field.options) do
                choices[#choices + 1] = '{"id":' .. str(option.id) .. ',"label":' .. str(option.label) .. '}'
            end
            local json = service.wire.jsonValue
            local stops = {}
            for value in (field.stops or ""):gmatch("[^,]+") do stops[#stops+1] = json(tonumber(value)) end
            fields[#fields + 1] = table.concat({
                '{"id":', str(group.fullId .. "/" .. field.id), ',"label":', str(field.label),
                formatRanges(group.styles, "l." .. field.id, "labelStyle"),
                formatRanges(group.styles, "h." .. field.id, "hintStyle"),
                formatRanges(group.styles, "d." .. field.id, "helpStyle"),
                ',"type":', str(field.type), ',"defaultValue":', json(typedValue(field, field.default)),
                ',"value":', json(typedValue(field, field.value)), ',"unit":', str(field.unit), ',"hint":', str(field.hint),
                ',"min":', json(tonumber(field.min)), ',"max":', json(tonumber(field.max)),
                ',"step":', json(tonumber(field.step)), ',"restart":', field.restart == "1" and "true" or "false",
                ',"restartFrom":', str(field.restartFrom),
                ',"language":', field.language == "1" and "true" or "false", ',"widget":', str(field.widget), ',"description":', str(field.description), ',"tags":', str(field.tags),
                ',"stops":[', table.concat(stops, ","), '],"editable":', field.editable == "1" and "true" or "false",
                ',"alwaysVisible":', field.alwaysVisible == "1" and "true" or "false",
                ',"integer":', field.integer == "1" and "true" or "false", ',"multiple":', field.multiple == "1" and "true" or "false",
                ',"options":[', table.concat(choices, ","), ']}',
            })
        end
        rows[#rows + 1] = table.concat({
            '{"mod":', str(group.client.id), ',"modName":', str(group.client.name), ',"label":', str(group.label), ',"status":', str(group.status),
            formatRanges(group.styles, "title", "labelStyle"),
            ',"id":', str(group.fullId), ',"modVersion":', str(group.client.modVersion),
            ',"canPause":', group.client.features["settings.2.pausePolling"] and "true" or "false",
            ',"scope":', str(group.scope), ',"persistence":', str(group.persistence),
            ',"version":', str(table.concat({ group.client.owner, group.gen, group.revision }, ".")),
            ',"fields":[', table.concat(fields, ","), ']}',
        })
    end
    return table.concat(rows, ","), replaced
end

local function compatibilityModel(service)
    if not service.config.visibility or service.config.visibility.debug ~= "1" then return "" end
    local rows = {}
    for _, row in ipairs(Compatibility.rows(service)) do
        local reasons = {}
        for _, reason in ipairs(row.reasons) do reasons[#reasons + 1] = str(reason) end
        rows[#rows + 1] = table.concat({
            '{"id":', str(row.id), ',"name":', str(row.name), ',"modVersion":', str(row.modVersion),
            ',"clientVersion":', str(row.clientVersion), ',"recommended":', str(row.recommended),
            ',"hostVersion":', str(row.hostVersion), ',"protocol":', str(row.protocol),
            ',"features":', str(row.features), ',"reasons":[', table.concat(reasons, ","), ']',
            ',"outdated":', row.outdated and "true" or "false", ',"report":', str(row.report), '}',
        })
    end
    return table.concat(rows, ",")
end

-- The page keeps the player's list layout after its first model.
local function modListLayout(config)
    if config.modList == nil then
        config.modList = config.loadModList and config.loadModList().layout or ""
    end
    return config.modList
end

local function model(menu, state, first)
    local rows, icons, categories = {}, {}, {}
    local preferences, replaced = settingsModel(menu.service)
    for id, client in pairs(menu.service.clients) do
        local icon = client.icon
        if icon then
            icons[#icons + 1] = str(id) .. ':{"preset":' .. str(icon.preset) .. ',"src":' .. str(icon.src) .. '}'
        end
        local category = client.category
        if category then
            local nested = category.nested
            categories[#categories + 1] = str(id) .. ':{"id":' .. str(category.id) .. ',"label":' .. str(category.label)
                .. ',"nested":' .. (nested and '{"id":' .. str(nested.id) .. ',"label":' .. str(nested.label) .. '}' or "null") .. '}'
        end
    end
    table.sort(icons)
    table.sort(categories)
    for _, id in ipairs(menu.service.actionOrder) do
        local action = menu.service.actions[id]
        rows[#rows + 1] = table.concat({
            '{"id":', str(id), ',"mod":', str(action.client.id),
            ',"page":', str(action.page), ',"label":', str(action.label), ',"value":', str(action.value),
            ',"buttonLabel":', str(action.buttonLabel), ',"buttonHint":', str(action.buttonHint),
            actionStyles(action.client.styles, action.id),
            ',"confirm":', str(action.confirm), ',"confirmText":', str(action.confirmText),
            ',"setting":', settingIndex(action) or "null",
            ',"replaced":', replaced[id] and "true" or "false",
            ',"image":', action.image and ('{"src":' .. str(action.image.src) .. ',"alt":' .. str(action.image.alt) .. '}') or "null",
            ',"assigned":', str(action.assigned), ',"defaultKey":', str(action.default),
            ',"keyVisible":', action.default and action.show == "1" and "true" or "false",
            ',"conflict":', action.routeStatus == "conflict" and "true" or "false",
            ',"tags":', str(action.tags), ',"gameplay":', action.context == "gameplay" and "true" or "false",
            ',"available":', (action.context ~= "gameplay" or state.name == "pause") and "true" or "false", '}',
        })
    end
    local config = menu.service.config
    if not config.visibility and config.loadVisibility then config.visibility = config.loadVisibility() end
    local visible = {}
    for tag, value in pairs(menu.service.config.visibility or {}) do
        if value == "1" then visible[#visible+1] = str(tag) .. ":true" end
    end
    table.sort(visible)
    return '{"context":' .. str(state.name == "pause" and "game" or "title") .. ',"kitVersion":' .. str(menu.service.config.version)
        .. ',"kitLanguage":' .. str(Locale.preference) .. ',"gameLanguage":' .. str(Locale.gameLanguage)
        .. ',"theme":' .. str(menu.service.theme or "classic")
        .. ',"highlights":' .. tostring(menu.service.highlights ~= false)
        .. ',"visibility":{' .. table.concat(visible,",") .. '},"initialMod":' .. str(state.initialMod) .. ',"draft":' .. str(state.modsDraft)
        .. ',"showRestarts":' .. (state.showRestarts and "true" or "false")
        .. ',"opening":' .. str(menu.service.openingChord and menu.service:openingChord() or "F1")
        .. ',"actions":[' .. table.concat(rows, ",") .. '],"preferences":[' .. preferences
        .. '],"icons":{' .. table.concat(icons, ",") .. '},"categories":{' .. table.concat(categories, ",")
        .. '},' .. (first and '"modList":' .. str(modListLayout(config)) .. ',' or "") .. '"compatibility":['
        .. compatibilityModel(menu.service) .. ']}'
end

local LOADING_DELAY = 3
local BOOT_TITLE = "CKM:browser"
local function fill(canvas, widget, z)
    local slot = canvas:AddChildToCanvas(widget)
    slot:SetAnchors({ Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } })
    slot:SetOffsets({ Left = 0, Top = 0, Right = 0, Bottom = 0 })
    slot:SetZOrder(z)
end

function Settings.open(menu, state, canvas)
    local root = menu:_object(state, "CanvasPanel")
    state.panel = root
    root:SetVisibility(0)
    fill(canvas, root, 201)
    state.modsView = setmetatable({ root=root, openedAt=os.time(), lastCommand=0 }, Settings)
end

function Settings:destroy()
    Hotkeys.cancel(self)
    if self.browser and self.browser:IsValid() then
        if not self.ready then pcall(function() self.browser:LoadURL("about:blank") end) end
        self.browser:RemoveFromParent()
    end
end

function Settings:clearNotice(menu, state)
    if not self.overlay then return end
    menu:_clear(state.buttons)
    state.buttons = {}
    self.overlay:RemoveFromParent()
    self.overlay = nil
end

function Settings:showNotice(menu, state, failed)
    self:clearNotice(menu, state)
    local overlay = menu:_object(state, "Border")
    self.overlay = overlay
    overlay:SetBrushColor({R=.015,G=.035,B=.045,A=.85})
    overlay:SetHorizontalAlignment(2)
    overlay:SetVerticalAlignment(2)
    fill(self.root, overlay, 1)
    local card = menu:_object(state, "Border")
    overlay:SetContent(card)
    local colors = Appearance.get(menu.service.theme)
    card:SetBrushColor(colors.slot and colors.face or {R=.035,G=.08,B=.095,A=1})
    card:SetPadding({Left=24,Right=24,Top=18,Bottom=18})
    local body = menu:_object(state, "VerticalBox")
    card:SetContent(body)
    if not failed then
        local spinner = menu:_object(state, "CircularThrobber")
        body:AddChild(spinner):SetHorizontalAlignment(2)
    end
    local message = failed and "Could not open mod settings. Close this window and try again." or "Loading mod settings…"
    menu:_label(state, body, Locale.text(message)):SetJustification(1)
    local cancel = menu:_button(state, state.buttons, Locale.text(failed and "Close" or "Stop"), function()
        if state.modsView == self then menu:_close(state, true) end
    end)
    body:AddChild(cancel):SetHorizontalAlignment(2)
    cancel.Button:SetUserFocus(state.pc)
end

function Settings:startBrowser(menu, state)
    local cls = StaticFindObject("/Script/WebBrowserWidget.WebBrowser")
    assert(cls and cls:IsValid(), "The game WebBrowserWidget module is unavailable")
    menu.serial = menu.serial + 1
    local browser = StaticConstructObject(cls, state.panelTree or state.tree,
        FName("CaretakerKit_ModSettings_" .. menu.serial), EObjectFlags.RF_Transient)
    assert(browser and browser:IsValid(), "Could not create mod settings browser")
    self.browser = browser
    -- The initial local document acknowledges that Slate and Chromium are both ready.
    -- LoadString sent before the Slate browser exists can be lost on the first open.
    browser.InitialURL = "data:text/html,%3Ctitle%3E" .. BOOT_TITLE .. "%3C/title%3E"
    browser.bSupportsTransparency = true
    browser:SetVisibility(3) -- Paint the page without taking input during startup.
    fill(self.root, browser, 0)
end

local function browserTitle(browser)
    local text = browser:GetTitleText()
    return type(text) == "string" and text or text:ToString()
end

function Settings:waitForPage(menu, state)
    if not self.browser then
        -- Creating the browser can stall the game thread. Let the menu draw its loading state first.
        if not self.announced then
            self.announced = true
            return
        end
        self:startBrowser(menu, state)
    end
    assert(self.browser:IsValid(), "Mod settings browser was destroyed while loading")
    local title = browserTitle(self.browser)
    if title == BOOT_TITLE and not self.submitted then
        self.browser:LoadString(html(), "https://caretaker-kit.invalid/mod-settings")
        self.submitted = true
    elseif title == "CKM:error" then
        error("Mod settings page failed during initialization")
    elseif self.submitted and title == "CKM|ready" then
        self:update(menu, state, true)
        self:clearNotice(menu, state)
        self.browser:SetVisibility(0)
        self.browser:SetUserFocus(state.pc)
        self.ready = true
        menu.log("HTML mod settings ready from " .. state.name .. " after " .. (os.time()-self.openedAt) .. "s")
        return
    end
    if not self.overlay and os.time() - self.openedAt >= LOADING_DELAY then
        self:showNotice(menu, state, false)
    end
end

function Settings:update(menu, state, first)
    self.browser:ExecuteJavascript("window.ckModsUpdate(" .. model(menu, state, first) .. ")")
    state.showRestarts = nil
    self.serviceRevision = menu.service.modelRevision
end

function Settings:complete(menu, state, seq, ok, message)
    if state.modsView ~= self or not self.browser:IsValid() then return end
    self:update(menu, state)
    self:reply(seq, ok, message)
end

function Settings:reply(seq, ok, message)
    self.browser:ExecuteJavascript("window.ckModsResult(" .. seq .. "," .. (ok and "true" or "false")
        .. "," .. str(message) .. ")")
end

function Settings:sendHotkeys(service)
    local scan = Hotkeys.active
    if scan then
        if self.hotkeyDone ~= scan.done or self.hotkeyTotal ~= scan.total then
            self.browser:ExecuteJavascript("window.ckHotkeyProgress(" .. scan.done .. "," ..
                (scan.total or "null") .. ")")
            self.hotkeyDone, self.hotkeyTotal = scan.done, scan.total
        end
        return
    end
    local snapshot=Hotkeys.snapshot
    if self.hotkeyDone == nil and self.hotkeySnapshot == snapshot and self.hotkeyStatus == Hotkeys.status
            and self.hotkeyRevision == service.modelRevision then return end
    self.hotkeyDone, self.hotkeyTotal = nil, nil
    self.hotkeyRevision = service.modelRevision
    self.hotkeySnapshot, self.hotkeyStatus = snapshot, Hotkeys.status
    local visible, groups, warnings = {}, {}, {}
    for _,group in ipairs(snapshot and snapshot.mods or {}) do
        local rows = {}
        for _,r in ipairs(group.rows) do
            if not (r.fallbackId and service.clients[r.fallbackId:lower()]) then
                rows[#rows+1] = r
            end
        end
        if #rows>0 then visible[#visible+1] = {name=group.name, rows=rows, clientIds=group.clientIds} end
    end
    local matches = Conflicts.index(visible, service, self.nativeHotkeys, self.openHotkeyWindows)
    local seen, count = {}, 0
    for _, group in ipairs(visible) do
        local rows = {}
        for _, row in ipairs(group.rows) do
            local peers, key, warning = matches(group.name, row)
            local owners = {}
            for _, peer in ipairs(peers) do
                local labels = {}
                for label in pairs(peer.labels) do labels[#labels+1] = str(label) end
                table.sort(labels)
                owners[#owners+1] = "["..str(peer.name)..",["..table.concat(labels,",").."],"..str(peer.status).."]"
            end
            if warning and not seen[key] then
                seen[key], count = true, count + 1
            end
            rows[#rows+1] = "["..str(row.key)..","..str(row.label)..","..str(row.file)..","..row.line..
                ",["..table.concat(owners,",").."]]"
        end
        groups[#groups+1] = "["..str(group.name)..",["..table.concat(rows,",").."]]"
    end
    for _,warning in ipairs(snapshot and snapshot.warnings or {}) do warnings[#warnings+1]=str(warning) end
    local status = Hotkeys.status and "," .. str(Hotkeys.status) or ""
    self.browser:ExecuteJavascript("window.ckExternalHotkeys(["..table.concat(groups,",").."],["..
        table.concat(warnings,",").."],false,"..count..","..
        tostring(self.nativeHotkeys ~= nil)..status..")")
end

local errors = {
    binding_conflict = "A mod action already uses this shortcut.",
    native_binding_conflict = "The game already uses this shortcut.",
    quick_binding_conflict = "This shortcut opens quick actions.",
    invalid_chord = "Caretaker Kit does not support this key.",
    ["F1 opens the quick menu"] = "F1 is reserved for the quick wheel.",
    ["could not save bindings"] = "Could not save the binding.",
    action_unavailable = "Action unavailable.",
    confirmation_busy = "Action unavailable.",
    confirmation_required = "Action unavailable.",
    confirmation_unavailable = "Action unavailable.",
    result_unknown = "The mod did not confirm the change. Check the current value.",
    settings_conflict = "Settings changed. Review the current values and edit again.",
    settings_invalid_value = "One of the values is invalid.",
    settings_unavailable = "Mod settings are currently unavailable.",
    settings_write_failed = "Could not save settings.",
    settings_save_limit = "Caretaker Kit data exceeds the size limit.",
    settings_busy = "This mod is already saving its settings.",
}

local function errorMessage(code)
    return Locale.text(errors[code]) or code
end

local function collectPreference(service, entryId, groupId, fieldId, before, value, grouped, edits)
    local client = service.clients[entryId]
    local group = client and client.settings[groupId]
    if not group or group.status ~= "ready" or not group.byId[fieldId] then return nil, "settings_unavailable" end
    local owner, gen, revision = before:match("^(%d+)%.(%d+)%.(%d+)$")
    if owner ~= client.owner or gen ~= group.gen or revision ~= group.revision then return nil, "settings_conflict" end
    local edit = grouped[group.fullId]
    if not edit then
        edit = { entryId = entryId, groupId = groupId, generation = gen, revision = revision,
            owner = owner, label = group.label, scope = group.scope, changes = {} }
        grouped[group.fullId], edits[#edits + 1] = edit, edit
    end
    edit.changes[fieldId] = unescape(value)
    return true
end

function Settings:apply(menu, state, seq, payload, keepOpen)
    local edits, seen, grouped = {}, {}, {}
    local service = menu.service
    if #payload > 65536 then return self:complete(menu, state, seq, false, Locale.text(errors.settings_invalid_value)) end
    for change in payload:gmatch("[^,]+") do
        local id, before, value = change:match("^([%w_.%-/]+):([%d.]+):(.*)$")
        if not id or seen[id] then return self:complete(menu, state, seq, false, Locale.text(errors.settings_invalid_value)) end
        seen[id] = true
        local entryId, groupId, fieldId = id:match("^([^/]+)/([^/]+)/([^/]+)$")
        if entryId then
            local ok, reason = collectPreference(service, entryId, groupId, fieldId, before, value, grouped, edits)
            if not ok then return self:complete(menu, state, seq, false, errorMessage(reason)) end
        else
            local action = service.actions[id]
            local current, target = settingIndex(action), tonumber(value)
            before = tonumber(before)
            if not current or not settingValues[id][before] or not settingValues[id][target] then
                return self:complete(menu, state, seq, false, Locale.text(errors.settings_invalid_value))
            end
            if current ~= before and current ~= target then
                return self:complete(menu, state, seq, false, Locale.text(errors.settings_conflict))
            end
            edits[#edits + 1] = { id = id, value = current, target = target, label = action.label,
                owner = action.client.owner, generation = action.gen, count = #settingValues[id] }
        end
    end
    self.applying = { seq = seq, edits = edits, index = 1, keepOpen = keepOpen }
end

function Settings:applyNext(menu, state)
    local apply = self.applying
    local edit = apply.edits[apply.index]
    if not edit then
        if apply.open then
            self.applying = nil
            local action = menu.service.actions[apply.open.id]
            local ok, reason
            if action and action.client.owner == apply.open.owner and action.gen == apply.open.gen then
                ok, reason = menu:openFromPause(state,action,apply.open.confirmed)
            end
            if not ok then self:complete(menu,state,apply.seq,false,errorMessage(reason or "action_unavailable")) end
            return
        end
        if apply.keepOpen then
            self.applying = nil
            self:complete(menu, state, apply.seq, true, Locale.text("Settings applied."))
            return
        end
        menu:_close(state, true)
        return
    end
    local function fail(message)
        self.applying = nil
        self:complete(menu, state, apply.seq, false, edit.label .. " · " .. message)
    end
    if edit.groupId then
        if edit.reply then
            if edit.reply ~= "ok" then return fail(errorMessage(edit.reply)) end
            if edit.scope then apply.keepOpen = true end
            apply.index = apply.index + 1
        elseif not edit.queued then
            local ok, reason = menu.service:applySettings(edit.entryId, edit.groupId, edit.owner, edit.generation,
                edit.revision, edit.changes, function(result) edit.reply = result end, function()
                    if state.modsView == self and self.browser:IsValid() then
                        self.browser:ExecuteJavascript("window.ckModsSaving(" .. apply.seq .. ")")
                    end
                end)
            if not ok then return fail(errorMessage(reason)) end
            edit.queued = true
        end
        return
    end
    local action = menu.service.actions[edit.id]
    local current = settingIndex(action)
    if not current or action.client.owner ~= edit.owner or action.gen ~= edit.generation then
        return fail(errors.action_unavailable)
    end
    if edit.expected then
        if not edit.reply then return end
        if edit.reply ~= "ok" then return fail(errorMessage(edit.reply)) end
        if current == edit.expected then
            edit.value, edit.expected, edit.reply = current, nil, nil
        elseif current ~= edit.value or os.time() >= edit.deadline then
            return fail(errors.result_unknown)
        else return end
    end
    if current == edit.target then
        apply.index = apply.index + 1
    elseif current ~= edit.value then
        fail(Locale.text("The value changed in another window."))
    else
        edit.expected, edit.deadline = current % edit.count + 1, os.time() + 6
        local queued, reason = menu.service:invoke(edit.id, function(result) edit.reply = result end)
        if not queued then fail(errorMessage(reason)) end
    end
end

function Settings:command(menu, state, seq, name, id, value)
    local service = menu.service
    if name == "hotkeys" then
        self.wantsHotkeys = id ~= "leave"
        if id == "cancel" or id == "leave" then
            Hotkeys.cancel(self)
        else
            self.hotkeyRevision = nil
            self.hotkeyDone, self.hotkeyTotal = nil, nil
            self.nativeHotkeys = KeyInput.profileBindings(state.pc)
            self.openHotkeyWindows = HotkeyContext.openWindows()
            Hotkeys.request(ui:match("^(.*)/[^/]+$"), id == "refresh", self)
        end
        if self.wantsHotkeys then self:sendHotkeys(service) end
        self:reply(seq, true, "")
    elseif name == "close" then
        menu:_close(state, true)
    elseif name == "refreshSettings" or name == "pauseSettings" then
        local function result(code)
            if state.modsView == self and self.browser:IsValid() then
                self:update(menu, state)
                self.browser:ExecuteJavascript("window.ckModsReadResult(" .. seq .. "," .. str(id) .. "," .. str(code) .. ")")
            end
        end
        local command = name == "pauseSettings" and service.pauseSettings or service.refreshSettings
        local queued, reason = command(service, id, value, result)
        self:complete(menu, state, seq, true, "")
        if not queued then result(reason) end
    elseif name == "previewLanguage" then
        local modId, groupId, fieldId = id:match("^([^/]+)/([^/]+)/([^/]+)$")
        local version, language = value:match("^([%d.]+)/([%w_%-]+)$")
        local function done(status, groups, actions)
            if state.modsView ~= self or not self.browser:IsValid() then return end
            if groups then
                local labels = {}
                for action in pairs(service.clients[modId].actions) do
                    local text = service.wire.label(actions["a." .. action])
                    if text then
                        labels[#labels+1] = str(modId .. "/" .. action) .. ':{"label":' .. str(text)
                            .. actionStyles(actions.styles, action)
                            .. ',"buttonLabel":' .. str(actions["b." .. action])
                            .. ',"buttonHint":' .. str(actions["h." .. action])
                            .. ',"confirmText":' .. str(actions["c." .. action]) .. '}'
                    end
                end
                local rows = settingsModel(service, groups)
                self.browser:ExecuteJavascript("window.ckModsPreview(" .. str(id) .. "," .. str(language)
                    .. ",[" .. rows .. "],{" .. table.concat(labels,",") .. "})")
            end
            self:complete(menu,state,seq,groups ~= nil,groups and "" or errorMessage(status))
        end
        local ok, reason = service:previewLanguage(modId,groupId,fieldId,version,language,done)
        if not ok then done(reason) end
    elseif name == "theme" then
        local saved = service:setTheme(value)
        self:reply(seq, saved, saved and "" or errorMessage("settings_write_failed"))
    elseif name == "highlights" then
        local saved = (value == "0" or value == "1") and service:setTheme(service.theme, value == "1")
        self:reply(seq, saved, saved and "" or errorMessage("settings_write_failed"))
    elseif name == "kitLanguage" then
        local code, draft = value:match("^([%w-]+);(.*)$")
        if not Locale.supports(code) or not service.config.saveLanguage or not service.config.saveLanguage({language=code}) then
            return self:complete(menu,state,seq,false,errorMessage("settings_write_failed"))
        end
        Locale.preference = code
        Locale.refresh(require("caretakerkit.CaretakerKitClient")._menuEntry)
        state.initialMod, state.modsDraft = "_caretakerkit", draft
        self.ready, self.lastCommand, self.openedAt = false, 0, os.time()
        self.browser:LoadString(html(), "https://caretaker-kit.invalid/mod-settings")
    elseif name == "visibility" then
        local config = service.config
        if not service.wire.identifier(id) or (value ~= "0" and value ~= "1") then return end
        local nextValues = {}
        for tag, current in pairs(config.visibility or {}) do nextValues[tag] = current end
        nextValues[id] = value == "1" and "1" or nil
        local saved = config.saveVisibility and config.saveVisibility(nextValues)
        if saved then config.visibility = nextValues; service.modelRevision = service.modelRevision + 1 end
        self:complete(menu,state,seq,saved,saved and "" or errorMessage("settings_write_failed"))
    elseif name == "modlist" then
        -- The page already shows this layout, so an acknowledgement is enough.
        local config = service.config
        local saved = #value <= Store.maxModList and config.saveModList and config.saveModList({layout=value})
        if saved then config.modList = value end
        self:reply(seq, saved, saved and "" or errorMessage("settings_write_failed"))
    elseif name == "wheel" then
        menu:_showWheel(state, value ~= "" and value or nil)
    elseif name == "applyAction" then
        local actionId, confirmed, changes = value:match("^([%w_.%/-]+)@(%d+%.%d+);(.*)$")
        if not actionId then actionId, changes = value:match("^([%w_.%/-]+);(.*)$") end
        local action = service.actions[actionId]
        if not action or action.confirm ~= confirmed or action.context ~= "gameplay" or state.name ~= "pause" then
            return self:complete(menu,state,seq,false,errorMessage("action_unavailable"))
        end
        self:apply(menu,state,seq,changes)
        if self.applying then self.applying.open = {id=actionId,owner=action.client.owner,gen=action.gen,confirmed=confirmed} end
    elseif name == "apply" or name == "applyKeep" then
        self:apply(menu, state, seq, value, name == "applyKeep")
    elseif name == "resolvePreference" then
        local modId, groupId = id:match("^([^/]+)/([^/]+)$")
        local owner, gen, revision, choice = value:match("^(%d+)%.(%d+)%.(%d+)/(%a+)$")
        local function done(result)
            self:complete(menu, state, seq, result == "ok",
                result == "ok" and Locale.text("Settings copies reconciled.") or errorMessage(result))
        end
        if not modId or not choice then return done("settings_conflict") end
        local queued, reason = service:applySettings(modId, groupId, owner, gen, revision, {}, done, nil, choice)
        if not queued then done(reason) end
    elseif name == "action" then
        local action = service.actions[id]
        local confirmed = value ~= "" and value or nil
        if not action or confirmed ~= action.confirm then
            return self:complete(menu,state,seq,false,errorMessage("action_unavailable"))
        end
        if action.context == "gameplay" and state.name == "pause" then
            local ok, reason = menu:openFromPause(state, action, confirmed)
            if not ok then self:complete(menu,state,seq,false,errorMessage(reason)) end
        elseif action.context ~= "gameplay" and not settingIndex(action) then
            local queued, reason = service:invoke(id, function(result)
                self:complete(menu, state, seq, result == "ok",
                    result == "ok" and Locale.text("Done") or (errorMessage(result)))
            end, "menu", confirmed)
            if not queued then self:complete(menu, state, seq, false, errorMessage(reason)) end
        else
            self:complete(menu, state, seq, false, errors.action_unavailable)
        end
    elseif name == "quickkey" then
        local chord
        if value ~= "@default" then chord = value end
        local ok, reason = service:assignOpening(chord, KeyInput.nativeKeys(state.pc))
        menu.log("quick menu shortcut " .. (chord or "default") .. " " .. (ok and "saved" or tostring(reason)))
        self:complete(menu, state, seq, ok, ok and Locale.text("Opening shortcut saved.") or (errorMessage(reason)))
    elseif name == "shortcut" then
        local action = service.actions[id]
        if not action or action.show ~= "1" then
            self:complete(menu, state, seq, false, errors.action_unavailable)
            return
        end
        local chord = value
        if value == "@default" then chord = nil end
        local ok, reason = service:assign(id, chord)
        menu.log("settings shortcut " .. id .. " " .. (chord or "default") .. " " .. (ok and "saved" or tostring(reason)))
        self:complete(menu, state, seq, ok, ok and Locale.text("Binding saved.") or (errorMessage(reason)))
    else
        self:complete(menu, state, seq, false, Locale.text("Unknown command."))
    end
end

function Settings:receivePart(menu, state, title)
    local seq, name, index, count, payload = title:match("^CKM|(%d+)|part|(%a+)|(%d+)|(%d+)|([^|]+)|$")
    seq, index, count = tonumber(seq), tonumber(index), tonumber(count)
    if not seq or seq <= self.lastCommand or not count or count < 2 or count > 71
        or index < 1 or index > count or #payload > 1400
        or (name ~= "apply" and name ~= "applyKeep" and name ~= "applyAction" and name ~= "wheel" and name ~= "kitLanguage"
            and name ~= "modlist") then return end
    local transfer = self.transfer
    if index == 1 and (not transfer or seq > transfer.seq) then
        transfer = { seq = seq, name = name, count = count, parts = {} }
        self.transfer = transfer
    end
    if not transfer or seq ~= transfer.seq or name ~= transfer.name or count ~= transfer.count
        or index ~= #transfer.parts + 1 then return end
    transfer.parts[index] = payload
    if index == count then
        self.lastCommand, self.transfer = seq, nil
        self:command(menu, state, seq, name, "", unescape(table.concat(transfer.parts)))
    else
        self.browser:ExecuteJavascript("window.ckModsPart(" .. seq .. "," .. index .. ")")
    end
end

function Settings:pump(menu, state)
    if self.failed then return end
    if not self.ready then
        local ok, reason = pcall(self.waitForPage, self, menu, state)
        if not ok then
            self.failed = true
            menu.log("HTML mod settings unavailable: " .. tostring(reason))
            self:showNotice(menu, state, true)
        end
        return
    end
    local title = browserTitle(self.browser)
    if self.serviceRevision ~= menu.service.modelRevision then self:update(menu, state) end
    if self.wantsHotkeys then self:sendHotkeys(menu.service) end
    if self.applying then self:applyNext(menu, state); return end
    if title:find("|part|", 1, true) then self:receivePart(menu, state, title); return end
    local seq, name, id, value = title:match("^CKM|(%d+)|(%a+)|([^|]*)|([^|]*)$")
    seq = tonumber(seq)
    if seq and seq > self.lastCommand then
        self.lastCommand = seq
        self:command(menu, state, seq, name, unescape(id), unescape(value))
    end
end

return Settings
