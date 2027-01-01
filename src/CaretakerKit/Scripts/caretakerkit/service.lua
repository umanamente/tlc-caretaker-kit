local Keys = require("caretakerkit.shortcut_keys")
local Service = {}
Service.__index = Service
local SETTINGS_TIMEOUT = 30

local function sortedKeys(map)
    local keys = {}
    for key in pairs(map) do keys[#keys + 1] = key end
    table.sort(keys)
    return keys
end

local function intersect(left, right)
    local common = {}
    for key in pairs(left) do if right[key] then common[key] = true end end
    return common
end

local function chooseProtocol(common)
    local selected = 0
    for key in pairs(common) do
        local protocol = math.tointeger(key)
        if protocol and protocol > selected then selected = protocol end
    end
    if selected > 0 then return tostring(selected) end
end

local function finish(request, status)
    if request.done then pcall(request.done, status, request.seq) end
end

local Appearance = require("caretakerkit.appearance")

function Service:setTheme(name, highlights)
    if not Appearance.valid(name) or not self.config.saveTheme then return false end
    if highlights == nil then highlights = self.highlights end
    local ok, saved = pcall(self.config.saveTheme, {theme=name, highlights=highlights and "1" or "0"})
    if not ok or not saved then return false end
    self.theme, self.highlights = name, highlights
    self.modelRevision = self.modelRevision + 1
    return true
end

function Service.new(wire, config)
    local ok, saved = pcall(config.loadTheme or function() return {} end)
    local theme = ok and type(saved) == "table" and saved.theme
    return setmetatable({ wire = wire, config = config, clients = {}, actions = {}, actionOrder = {},
        theme = Appearance.valid(theme) and theme or "classic",
        highlights = not (ok and type(saved) == "table" and saved.highlights == "0"),
        wheelLayout = config.wheelLayout, overrides = {}, modelRevision = 0, nextCommand = 0,
        restartBaselines = {}, restartCount = 0 }, Service)
end

local function initials(label)
    local letters = {}
    for word in label:gmatch("[^ _./:%-]+") do
        local first = word:match(utf8.charpattern)
        letters[#letters + 1] = first:match("^[a-z]$") and first:upper() or first
        if #letters == 2 then break end
    end
    if #letters == 1 then
        local second = label:match("^[A-Z][a-z]+([A-Z])")
        if second then letters[2] = second end
    end
    return #letters > 0 and table.concat(letters) or "•"
end

-- Accept only small, ASCII range descriptions. The renderer checks each range
-- against its actual string and the allowlist of roles before styling anything.
local function textStyles(wire, entry, packet)
    if not entry.features["ui.1.richText"] or not packet.styles then return end
    local styles = wire.decode(packet.styles)
    if not styles then return end
    for key, value in pairs(styles) do
        if #value > 1280 or value:find("[^%w#:,]") then styles[key] = nil end
    end
    return styles
end

local function preferenceGroup(wire, entry, id, reference, preview)
    local gen, revision = reference:match("^(%d+)/(%d+)$")
    if not gen then return end
    local key = (preview and "preview/" or "preferences/") .. entry.id .. "/" .. id
    local packet = wire.read(key)
    if not packet or packet.preview ~= preview or packet.owner ~= entry.owner or packet.gen ~= gen or packet.revision ~= revision
        or not wire.label(packet.label) or not wire.label(packet.status) then return end
    local group = { id = id, fullId = entry.id .. "/" .. id, gen = gen, revision = revision,
        label = packet.label, status = packet.status, client = entry, async = packet.async == "1", fields = {}, byId = {} }
    group.styles = textStyles(wire, entry, packet)
    if group.async and not entry.features["settings.1.async"] then return end
    if packet.scope then
        if not group.async or not entry.features["settings.1.scoped"]
            or (packet.scope ~= "profile" and packet.scope ~= "world")
            or (packet.storage ~= "save" and packet.storage ~= "mirrored") then return end
        group.scope, group.storage, group.persistence = packet.scope, packet.storage, wire.label(packet.persistence)
    end
    for index = 1, 24 do
        local item = packet[tostring(index)]
        if not item then break end
        local field = wire.decode(item)
        if not field or not wire.identifier(field.id) or not wire.label(field.label)
            or group.byId[field.id] then return end
        if field.type ~= "boolean" and field.type ~= "number" and field.type ~= "string" and field.type ~= "enum" then return end
        local inline = wire.decode(field.options) or {}
        field.options = {}
        local function appendOptions(record, count)
            for i = 1, count do
                local option = wire.decode(record[tostring(i)])
                if not option or not wire.label(option.id) or not wire.label(option.label) then return false end
                field.options[#field.options + 1] = option
            end
            return true
        end
        if field.parts then
            local parts, total = math.tointeger(field.parts), math.tointeger(field.optionCount)
            if not entry.features["settings.2.fields"] or not total or total < 0
                or parts ~= math.max(1, math.ceil(total/48)) then return end
            for page = 1, parts do
                local part = wire.read(key .. "/" .. field.id .. "/" .. page)
                if not part or part.preview ~= preview or part.owner ~= packet.owner or part.gen ~= gen or part.textRevision ~= packet.textRevision
                    or not appendOptions(part, math.min(48, total - #field.options)) then return end
                if page == 1 then field.description = part.help end
            end
        else
            local count = 0
            while inline[tostring(count+1)] do count = count+1 end
            if not appendOptions(inline, count) then return end
        end
        group.fields[#group.fields + 1] = field
        group.byId[field.id] = field
    end
    if #group.fields > 0 then return group end
end

local function clientModel(wire, current, id, packet, protocol, features, offered)
    local entry = { id = id, owner = packet.owner, revision = packet.revision, protocol = protocol,
        clientVersion = packet.clientVersion, modVersion = packet.modVersion, features = features, offered = offered,
        name = wire.label(packet.modName), requested = wire.words(packet.requested, 2048),
        actions = {}, pages = {}, settings = {}, queue = {}, lastPress = 0 }
    if current and current.owner == entry.owner then
        entry.lastPress, entry.queue, entry.inflight = current.lastPress, current.queue, current.inflight
    end
    if not protocol then return entry end
    entry.styles = textStyles(wire, entry, packet)
    if features["ui.1.modIcons"] then
        if wire.presetIcon(packet.iconPreset) then
            entry.icon = { preset = packet.iconPreset }
        elseif math.tointeger(packet.iconRevision) then
            local asset = wire.read("mod-icon/" .. id)
            if asset and asset.owner == packet.owner and asset.revision == packet.iconRevision then
                local src = wire.modIconSource(asset.src)
                if src then entry.icon = { src = src } end
            end
        end
    end
    if features["ui.1.modCategories"] and wire.identifier(packet.category) then
        entry.category = { id = packet.category:lower(), label = wire.label(packet.categoryLabel) }
        local label = wire.label(packet.subcategoryLabel)
        if label and wire.identifier(packet.subcategory) then
            entry.category.nested = { id = packet.subcategory:lower(), label = label }
        end
    end
    for key, value in pairs(packet) do
        local actionId = key:match("^a%.(.+)$")
        if actionId and features["actions.1.register"] and wire.identifier(actionId) then
            local action = wire.decode(value)
            if action and wire.label(action.label) and math.tointeger(action.gen)
                and (action.context == "any" or action.context == "gameplay") then
                action.id, action.fullId, action.client = actionId, id .. "/" .. actionId, entry
                -- Earlier clients advertised one visibility flag for their shortcut.
                if action.showGame == nil then action.showGame = action.show end
                action.defaultPinned = action.quick == "1"
                local appearance = features["quickMenu.1.appearance"] and wire.decode(action.appearance)
                local style = appearance and wire.quickStyle(appearance)
                action.quick = features["quickMenu.1.offer"] and (action.defaultPinned or type(style) == "table")
                action.quickStyle = style or {}
                action.quickStyle.text = action.quickStyle.text or initials(action.label)
                action.value = features["ui.1.providerValues"] and wire.label(action.value) or nil
                action.buttonLabel = features["ui.1.buttonLabels"] and wire.buttonLabel(packet["b." .. actionId]) or nil
                action.buttonHint = features["ui.1.buttonHints"] and wire.buttonLabel(packet["h." .. actionId]) or nil
                action.confirm = features["ui.1.actionConfirmation"] and action.confirm == "1"
                    and (entry.owner .. "." .. action.gen) or nil
                action.confirmText = action.confirm and wire.buttonLabel(packet["c." .. actionId]) or nil
                if not features["bindings.1.route"] or action.canRoute ~= "1"
                    or action.default ~= wire.chord(action.default) then action.default = nil end
                entry.actions[actionId] = action
            end
        end
        local pageId = key:match("^p%.(.+)$")
        if pageId and features["ui.1.registerPage"] and wire.identifier(pageId) then
            local page = wire.decode(value)
            if page and wire.label(page.label) then
                page.buttons = wire.pageButtons(page.buttons)
                if features["ui.1.rowImages"] and math.tointeger(page.imageRevision) then
                    local images = wire.read("page-images/" .. id .. "/" .. pageId)
                    if images and images.owner == packet.owner and images.revision == page.imageRevision then
                        page.images = {}
                        for button in pairs(page.buttons) do
                            page.images[button] = wire.rowImage(wire.decode(images["a." .. button]))
                        end
                    end
                end
                entry.pages[pageId] = page
            end
        end
        local settingsId = key:match("^s%.(.+)$")
        if settingsId and features["settings.1.define"] and wire.identifier(settingsId) then
            entry.settings[settingsId] = preferenceGroup(wire, entry, settingsId, value)
        end
    end
    return entry
end

-- Keep the first authoritative value for this run, independent of menu, language,
-- client registration and group revisions. Preview packets never reach this path.
function Service:_trackRestarts(previous)
    local count = 0
    local saves = self.config.saves
    for _, entry in pairs(self.clients) do
        local prior = previous[entry.id]
        for _, group in pairs(entry.settings) do
            local context = ""
            if group.scope then
                local published = saves and saves.published[group.fullId]
                context = published and published.restartContext
                -- While the SDK is catching up after travel, an unrelated roster
                -- change can rescan a packet that still belongs to the old save.
                -- Only a new group revision can belong to the new context.
                local old = prior and prior.owner == entry.owner and prior.settings[group.id]
                if old and old.gen == group.gen and old.revision == group.revision then
                    group.restartContext = old.restartContext
                    if context ~= group.restartContext then context = nil end
                else
                    group.restartContext = context
                end
            end
            for _, field in ipairs(group.fields) do
                field.restartFrom = nil
                if context and group.status == "ready" and field.restart == "1" and field.value ~= nil then
                    local baseline = self.restartBaselines[context] or {}
                    self.restartBaselines[context] = baseline
                    local key = group.fullId .. "/" .. field.id .. ":" .. field.type
                    local first = baseline[key]
                    if first == nil then
                        baseline[key] = field.value
                    elseif first ~= field.value and (field.type ~= "number" or tonumber(first) ~= tonumber(field.value)) then
                        field.restartFrom = first
                        count = count + 1
                    end
                end
            end
        end
    end
    self.restartCount = count
end

function Service:_scan()
    local wire = self.wire
    local roster = wire.read("roster") or {}
    local nextClients = {}
    local changed = false
    local hostFeatures = wire.words(self.config.features)
    for id, owner in pairs(roster) do
        local packet = wire.identifier(id) and wire.read("client/" .. id)
        if packet and packet.owner == owner and packet.target == self.session and wire.live(packet)
            and math.tointeger(packet.revision) and wire.version(packet.modVersion) and wire.version(packet.clientVersion) then
            local current = self.clients[id]
            if current and current.owner == owner and current.revision == packet.revision then
                nextClients[id] = current
            else
                local protocol = chooseProtocol(intersect(wire.words(self.config.protocols), wire.words(packet.protocols)))
                local offered = wire.words(packet.features)
                local features = protocol and intersect(hostFeatures, offered) or {}
                nextClients[id] = clientModel(wire, current, id, packet, protocol, features, offered)
                changed = true
            end
        end
    end
    for id, old in pairs(self.clients) do
        local nextEntry = nextClients[id]
        if not nextEntry then changed = true end
        if not nextEntry or nextEntry.owner ~= old.owner then
            wire.write("command/" .. id)
            if old.inflight then finish(old.inflight, "consumer_disconnected") end
            for _, request in ipairs(old.queue) do finish(request, "consumer_disconnected") end
        end
    end
    local previous = self.clients
    self.clients = nextClients
    if changed then self:_trackRestarts(previous) end
    return changed
end

function Service:openingChord()
    local value = self.wheelLayout and self.wheelLayout.opening or "F1"
    if value == "" then return "" end
    local name = self.wire.chord(Keys.canonical(value))
    return name and Keys.controller(self.wire, name) and name or "F1"
end

function Service:reservedForWheel(chord)
    local base = Keys.base(self:openingChord())
    return base ~= nil and Keys.base(chord) == base
end

function Service:assignOpening(value, nativeKeys)
    if not self.wheelLayout then return nil, "binding_missing" end
    local chord = value or "F1"
    if chord ~= "" then
        local normalized, gameKey = Keys.resolve(self.wire, chord)
        if not normalized or self.hasInputFrame == false then return nil, "invalid_chord" end
        chord = normalized
        if chord == self:openingChord() then return true end
        -- F1 retains the legacy default, including precedence over native Macro 1.
        if chord ~= "F1" and nativeKeys and nativeKeys[gameKey] then return nil, "native_binding_conflict" end
        local base = Keys.base(chord)
        for _, action in pairs(self.actions) do
            if action.assigned and Keys.base(action.assigned) == base then
                return nil, "binding_conflict"
            end
        end
    end
    if chord == self:openingChord() then return true end
    local ok, reason = self.wheelLayout:setOpening(chord)
    if ok then self:_routes() end
    return ok, reason
end

-- Overrides using a key unknown to the client are sampled by the host.
-- Never send a new key name to an SDK that would silently keep its old key.
function Service:_override(action, value)
    if value == nil or value == "" then return value end
    local name, gameKey, mods, extended = Keys.resolve(self.wire, value)
    if not name then return nil, "invalid_chord" end
    if name == Keys.canonical(action.default) then return action.default end
    if extended then
        if self.hasInputFrame == false then return nil, "invalid_chord" end
        return name, nil, { keyName=gameKey, modifiers=mods, id=action.fullId,
            chord=name, owner=action.client.owner, gen=action.gen }
    end
    if not action.client.features["bindings.1.controllerKeys"] then
        return nil, "Update this mod's CaretakerKit client"
    end
    return name
end

function Service:_routes()
    local wire = self.wire
    local actions, allocated = {}, {}
    for _, entry in pairs(self.clients) do
        for _, action in pairs(entry.actions) do
            actions[action.fullId] = action
            action.page, action.image = nil, nil
        end
        for _, pageId in ipairs(sortedKeys(entry.pages)) do
            local page = entry.pages[pageId]
            for actionId in pairs(page.buttons) do
                local action = entry.actions[actionId]
                if action and not action.page then
                    action.page = page.label
                    action.image = page.images and page.images[actionId]
                end
            end
        end
    end
    local order = sortedKeys(actions)
    local samples, prior = {}, {}
    for _, sample in ipairs(self.hostSamples or {}) do prior[sample.id] = sample end
    local function assign(action, requested, sample)
        local canonical = Keys.canonical(requested)
        if requested == "" then
            action.assigned, action.routeStatus = "", "ok"
        elseif self:reservedForWheel(requested) or allocated[canonical] then
            action.assigned, action.routeStatus = "", "conflict"
        else
            action.assigned, action.routeStatus = requested, "ok"
            allocated[canonical] = action.fullId
            if sample then
                -- Unrelated settings and value updates also rebuild routes.
                -- Preserve the edge detector only for an unchanged registration.
                local old = prior[sample.id]
                if old and old.owner == sample.owner and old.gen == sample.gen and old.chord == sample.chord then
                    sample = old
                end
                action.hostSample = sample
                samples[#samples+1] = sample
            end
        end
    end
    for _, id in ipairs(order) do
        local action = actions[id]
        action.assigned, action.routeStatus, action.hostSample = nil, nil, nil
        if action.default then
            local configured, _, sample = self:_override(action, self.overrides[id])
            if configured ~= nil then assign(action, configured, sample) end
        end
    end
    for _, id in ipairs(order) do
        local action = actions[id]
        if action.default and action.assigned == nil then assign(action, action.default) end
    end
    self.hostSamples = samples
    self.actions, self.actionOrder = actions, order
    if self.wheelLayout then
        local ok, reason = self.wheelLayout:sync(actions, order)
        if not ok then self.config.log(reason) end
    end
    for id, entry in pairs(self.clients) do
        local fields = { owner = entry.owner, session = self.session, revision = entry.revision,
            status = entry.protocol and "ok" or "no_common_protocol", protocol = entry.protocol,
            hostVersion = self.config.version, recommendedClient = self.config.recommendedClient,
            features = table.concat(sortedKeys(entry.features), ",") }
        for actionId, action in pairs(entry.actions) do
            if action.default then
                local chord = action.hostSample and "" or action.assigned
                fields["r." .. actionId] = wire.encode({ chord = chord, status = action.routeStatus, gen = action.gen })
            end
        end
        wire.write("welcome/" .. id, fields)
    end
    self.modelRevision = self.modelRevision + 1
end

function Service:_grant(entry)
    local wire = self.wire
    local press = wire.read("press/" .. entry.id)
    local sequence = press and math.tointeger(press.seq)
    if not sequence or sequence <= entry.lastPress or press.owner ~= entry.owner or press.session ~= self.session then
        return
    end
    entry.lastPress = sequence
    local action = entry.actions[press.action or ""]
    local granted = action and not (wire.confirming and wire.confirming())
        and not action.hostSample and action.assigned and action.assigned ~= "" and action.assigned == press.chord
        and action.gen == press.gen and wire.live(press) and os.time() - tonumber(press.time) < wire.timeout
    wire.write("grant/" .. entry.id, { owner = entry.owner, session = self.session,
        seq = sequence, status = granted and "ok" or "stale_route" })
end

function Service:_dispatch(entry)
    local wire = self.wire
    local inflight = entry.inflight
    if inflight then
        local result = wire.read("result/" .. entry.id)
        if result and result.owner == entry.owner and result.session == self.session
            and result.seq == tostring(inflight.seq) and wire.label(result.status) then
            if inflight.waitConfirm and result.status == "confirmation_pending" then
                inflight.confirming = true
            elseif inflight.async and result.status == "settings_pending" then
                if not inflight.pending then
                    inflight.pending = true
                    if inflight.progress then pcall(inflight.progress) end
                end
            else
                entry.inflight = nil
                finish(inflight, result.status)
            end
        end
        local limit = inflight.confirming and 15 or (inflight.pending and SETTINGS_TIMEOUT or wire.timeout)
        if entry.inflight and os.time() - inflight.time >= limit then
            entry.inflight = nil
            finish(inflight, "result_unknown")
        end
    end
    if entry.inflight then return end
    local request = table.remove(entry.queue, 1)
    if not request then return end
    local target
    if request.group then target = entry.settings[request.group] else target = entry.actions[request.action] end
    if not target or target.gen ~= request.gen or os.time() - request.time >= wire.timeout then
        finish(request, request.group and "settings_unavailable" or "stale_action")
        return
    end
    self.nextCommand = self.nextCommand + 1
    request.seq = self.nextCommand
    if wire.write("command/" .. entry.id, { owner = entry.owner, session = self.session, seq = request.seq,
        action = request.action, group = request.group, revision = request.revision, changes = request.changes,
        gen = request.gen, source = request.source, time = request.time, choice = request.choice, confirmed = request.confirmed,
        preview = request.preview, refresh = request.refresh }) then
        entry.inflight = request
    else
        finish(request, "transport_error")
    end
end

function Service:previewLanguage(modId, groupId, fieldId, version, language, done)
    local entry = self.clients[modId]
    local group = entry and entry.settings[groupId]
    local field = group and group.byId[fieldId]
    if not field or field.language ~= "1" or self.loading or group.status ~= "ready"
        or version ~= table.concat({entry.owner,group.gen,group.revision},".") then return nil, "settings_unavailable" end
    if #entry.queue >= 16 then return nil, "queue_full" end
    local function receive(status, seq)
        local current = self.clients[modId]
        if status ~= "ok" then return done(status) end
        if not current or current.owner ~= entry.owner then return done("settings_unavailable") end
        local stamp = self.session .. "/" .. seq
        local groups = {}
        for id, live in pairs(current.settings) do
            groups[id] = preferenceGroup(self.wire, current, id, live.gen .. "/" .. live.revision, stamp)
            if not groups[id] then return done("settings_conflict") end
        end
        local actions = self.wire.read("preview-actions/" .. modId)
        if not actions or actions.preview ~= stamp or actions.owner ~= entry.owner then return done("settings_conflict") end
        actions.styles = textStyles(self.wire, current, actions)
        for id, action in pairs(current.actions) do
            local b, h, c = "b." .. id, "h." .. id, "c." .. id
            actions[b] = current.features["ui.1.buttonLabels"] and self.wire.buttonLabel(actions[b]) or nil
            actions[h] = current.features["ui.1.buttonHints"] and self.wire.buttonLabel(actions[h]) or nil
            actions[c] = action.confirm and self.wire.buttonLabel(actions[c]) or nil
        end
        done("ok", groups, actions)
    end
    entry.queue[#entry.queue+1] = {group=groupId,gen=group.gen,revision=group.revision,
        preview=language,done=receive,time=os.time()}
    return true
end

local function queuePollingCommand(self, id, version, pause, done)
    local modId, groupId = id:match("^([^/]+)/([^/]+)$")
    local entry = self.clients[modId]
    local group = entry and entry.settings[groupId]
    if self.loading or not group or version ~= table.concat({entry.owner,group.gen,group.revision}, ".") then
        return nil, "settings_unavailable"
    end
    if pause and (not entry.features["settings.2.pausePolling"] or group.status == "ready") then
        return nil, "settings_unavailable"
    end
    if #entry.queue >= 16 then return nil, "queue_full" end
    -- Older SDKs also reread the backend on an empty delta and skip the writer.
    entry.queue[#entry.queue + 1] = {group=groupId, gen=group.gen, revision=group.revision,
        refresh=pause and "pause" or "1", changes=not pause and "" or nil, time=os.time(), done=done}
    return true
end

function Service:refreshSettings(id, version, done)
    return queuePollingCommand(self, id, version, false, done)
end

function Service:pauseSettings(id, version, done)
    return queuePollingCommand(self, id, version, true, done)
end

function Service:applySettings(modId, groupId, owner, generation, revision, changes, done, progress, choice)
    local entry = self.clients[modId]
    local group = entry and entry.owner == owner and entry.settings[groupId]
    if self.loading or not group or group.gen ~= generation then return nil, "settings_unavailable" end
    if group.revision ~= revision then return nil, "settings_conflict" end
    if choice then
        if group.status ~= "settings_replica_conflict" or group.storage ~= "mirrored"
            or (choice ~= "save" and choice ~= "local") then return nil, "settings_conflict" end
    elseif group.status ~= "ready" then return nil, group.status end
    if #entry.queue >= 16 then return nil, "queue_full" end
    local payload = self.wire.encode(changes)
    if not payload or #payload > 8192 then return nil, "settings_invalid_value" end
    entry.queue[#entry.queue + 1] = { group = groupId, gen = generation, revision = revision,
        changes = payload, done = done, progress = progress, async = group.async, time = os.time(), choice = choice }
    return true
end

function Service:invoke(id, done, source, confirmed)
    local action = self.actions[id]
    if not action or self.loading then return nil, "action_unavailable" end
    if self.wire.confirming and self.wire.confirming() then return nil, "confirmation_busy" end
    source = source or "menu"
    if source == "menu" and confirmed ~= action.confirm then return nil, "confirmation_required" end
    local queue = action.client.queue
    if action.client.inflight and action.client.inflight.waitConfirm then return nil, "confirmation_busy" end
    if #queue >= 16 then return nil, "queue_full" end
    queue[#queue + 1] = { action = action.id, gen = action.gen, done = done, time = os.time(), source = source,
        confirmed = source == "menu" and confirmed or nil, waitConfirm = source == "quickMenu" and action.confirm }
    return true
end

-- Old clients admit only menu and quickMenu commands. Dispatch on this frame
-- or drop the press. A deferred key must never run after a menu or map change.
function Service:hostPress(sample)
    local action = self.actions[sample.id]
    if self.loading or not self.session or not action or action.hostSample ~= sample then return end
    local entry = action.client
    if entry.inflight or #entry.queue > 0 then return end
    local queued = self:invoke(sample.id, function(result)
        if result ~= "ok" then self.config.log(sample.id .. " host shortcut: " .. result) end
    end, "quickMenu")
    if queued then self:_dispatch(entry) end
end

-- A nil assignment restores the consumer's current default. An empty string clears it.
function Service:assign(id, value)
    local action = self.actions[id]
    if not action or not action.default then return nil, "binding_missing" end
    if value and value ~= "" then
        local name, reason = self:_override(action, value)
        if not name then return nil, reason end
        value = name
    end
    local requested = value or action.default
    if requested ~= "" then
        if self:reservedForWheel(requested) then
            return nil, self:openingChord() == "F1" and "F1 opens the quick menu" or "quick_binding_conflict"
        end
        for other, current in pairs(self.actions) do
            if other ~= id and current.assigned and Keys.canonical(current.assigned) == Keys.canonical(requested) then
                return nil, "binding_conflict"
            end
        end
    end
    local previous = self.overrides[id]
    self.overrides[id] = value
    if self.config.saveBindings and not self.config.saveBindings(self.overrides) then
        self.overrides[id] = previous
        return nil, "could not save bindings"
    end
    self.wire.write("overrides", self.overrides)
    self:_routes()
    return true
end

function Service:_announce()
    local now = os.time()
    if self.lastAnnounce == now then return end
    if self.wire.write("host", { session = self.session, time = now, protocols = self.config.protocols,
        hostVersion = self.config.version }) then self.lastAnnounce = now end
end

function Service:pump()
    if not self.session then
        self.session = self.wire.token()
        if not self.session then return end
        self.overrides = self.config.loadBindings and self.config.loadBindings() or self.wire.read("overrides") or {}
        self.config.log("host " .. self.config.version .. " session " .. self.session)
    end
    self:_announce()
    if self:_scan() then self:_routes() end
    if self.wheelLayout then self.wheelLayout:retrySave() end
    if self.loading then return end
    if self.config.saves then self.config.saves:pump(self.session, self.clients) end
    for _, entry in pairs(self.clients) do
        self:_grant(entry)
        self:_dispatch(entry)
    end
end

function Service:cancel()
    for _, sample in ipairs(self.hostSamples or {}) do sample.down, sample.pulse = nil, nil end
    for _, entry in pairs(self.clients) do
        self.wire.write("command/" .. entry.id)
        if entry.inflight then finish(entry.inflight, "cancelled") end
        for _, request in ipairs(entry.queue) do finish(request, "cancelled") end
        entry.inflight, entry.queue = nil, {}
    end
end

function Service:stop()
    self:cancel()
    self.hostSamples = {}
    if self.config.saves then self.config.saves:travel() end
    local published = self.wire.read("host")
    if published and published.session == self.session then self.wire.write("host") end
end

return Service
