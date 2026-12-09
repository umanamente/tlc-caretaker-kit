local Service = {}
Service.__index = Service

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
    if request.done then pcall(request.done, status) end
end

function Service.new(wire, config)
    return setmetatable({ wire = wire, config = config, clients = {}, actions = {}, actionOrder = {},
        wheelLayout = config.wheelLayout, overrides = {}, modelRevision = 0, nextCommand = 0 }, Service)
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

local function clientModel(wire, current, id, packet, protocol, features)
    local entry = { id = id, owner = packet.owner, revision = packet.revision, protocol = protocol,
        clientVersion = packet.clientVersion, modVersion = packet.modVersion, features = features,
        actions = {}, pages = {}, queue = {}, lastPress = 0 }
    if current and current.owner == entry.owner then
        entry.lastPress, entry.queue, entry.inflight = current.lastPress, current.queue, current.inflight
    end
    if not protocol then return entry end
    for key, value in pairs(packet) do
        local actionId = key:match("^a%.(.+)$")
        if actionId and features["actions.1.register"] and wire.identifier(actionId) then
            local action = wire.decode(value)
            if action and wire.label(action.label) and math.tointeger(action.gen)
                and (action.context == "any" or action.context == "gameplay") then
                action.id, action.fullId, action.client = actionId, id .. "/" .. actionId, entry
                action.defaultPinned = action.quick == "1"
                local appearance = features["quickMenu.1.appearance"] and wire.decode(action.appearance)
                local style = appearance and wire.quickStyle(appearance)
                action.quick = features["quickMenu.1.offer"] and (action.defaultPinned or type(style) == "table")
                action.quickStyle = style or {}
                action.quickStyle.text = action.quickStyle.text or initials(action.label)
                action.value = features["ui.1.providerValues"] and wire.label(action.value) or nil
                if not features["bindings.1.route"] or action.canRoute ~= "1"
                    or action.default ~= wire.chord(action.default) then action.default = nil end
                entry.actions[actionId] = action
            end
        end
        local pageId = key:match("^p%.(.+)$")
        if pageId and features["ui.1.registerPage"] and wire.identifier(pageId) then
            local page = wire.decode(value)
            if page and wire.label(page.label) then
                if features["ui.1.rowImages"] and math.tointeger(page.imageRevision) then
                    local images = wire.read("page-images/" .. id .. "/" .. pageId)
                    if images and images.owner == packet.owner and images.revision == page.imageRevision then
                        page.images = {}
                        for button in pairs(wire.words(page.buttons)) do
                            page.images[button] = wire.rowImage(wire.decode(images["a." .. button]))
                        end
                    end
                end
                entry.pages[pageId] = page
            end
        end
    end
    return entry
end

function Service:_scan()
    local wire = self.wire
    local roster = wire.read("roster") or {}
    local nextClients = {}
    local changed = false
    for id, owner in pairs(roster) do
        local packet = wire.identifier(id) and wire.read("client/" .. id)
        if packet and packet.owner == owner and packet.target == self.session and wire.live(packet)
            and math.tointeger(packet.revision) and wire.version(packet.modVersion) and wire.version(packet.clientVersion) then
            local current = self.clients[id]
            if current and current.owner == owner and current.revision == packet.revision then
                nextClients[id] = current
            else
                local protocol = chooseProtocol(intersect(wire.words(self.config.protocols), wire.words(packet.protocols)))
                local features = intersect(wire.words(self.config.features), wire.words(packet.features))
                nextClients[id] = clientModel(wire, current, id, packet, protocol, features)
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
    self.clients = nextClients
    return changed
end

local function reservedForWheel(chord)
    return chord == "F1" or chord:sub(-3) == "+F1"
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
            for actionId in pairs(wire.words(page.buttons)) do
                local action = entry.actions[actionId]
                if action and not action.page then
                    action.page = page.label
                    action.image = page.images and page.images[actionId]
                end
            end
        end
    end
    local order = sortedKeys(actions)
    local function override(action)
        local value = self.overrides[action.fullId]
        if value == "" or (action.client.features["bindings.1.controllerKeys"] and wire.controllerChord(value)) then
            return value
        end
    end
    local function assign(action, requested)
        if requested == "" then
            action.assigned, action.routeStatus = "", "ok"
        elseif reservedForWheel(requested) or allocated[requested] then
            action.assigned, action.routeStatus = "", "conflict"
        else
            action.assigned, action.routeStatus = requested, "ok"
            allocated[requested] = action.fullId
        end
    end
    for _, id in ipairs(order) do
        local action = actions[id]
        local configured = override(action)
        if action.default and configured ~= nil then assign(action, configured) end
    end
    for _, id in ipairs(order) do
        local action = actions[id]
        if action.default and override(action) == nil then assign(action, action.default) end
    end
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
                fields["r." .. actionId] = wire.encode({ chord = action.assigned, status = action.routeStatus, gen = action.gen })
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
    local granted = action and action.assigned and action.assigned ~= "" and action.assigned == press.chord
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
            entry.inflight = nil
            finish(inflight, result.status)
        elseif os.time() - inflight.time >= wire.timeout then
            entry.inflight = nil
            finish(inflight, "result_unknown")
        end
    end
    if entry.inflight then return end
    local request = table.remove(entry.queue, 1)
    if not request then return end
    local action = entry.actions[request.action]
    if not action or action.gen ~= request.gen or os.time() - request.time >= wire.timeout then
        finish(request, "stale_action")
        return
    end
    self.nextCommand = self.nextCommand + 1
    request.seq = self.nextCommand
    if wire.write("command/" .. entry.id, { owner = entry.owner, session = self.session, seq = request.seq,
        action = action.id, gen = action.gen, source = request.source, time = request.time }) then
        entry.inflight = request
    else
        finish(request, "transport_error")
    end
end

function Service:invoke(id, done, source)
    local action = self.actions[id]
    if not action or self.loading then return nil, "action_unavailable" end
    local queue = action.client.queue
    if #queue >= 16 then return nil, "queue_full" end
    queue[#queue + 1] = { action = action.id, gen = action.gen, done = done, time = os.time(), source = source or "menu" }
    return true
end

-- A nil assignment restores the consumer's current default. An empty string clears it.
function Service:assign(id, value)
    local action = self.actions[id]
    if not action or not action.default then return nil, "binding_missing" end
    if value and value ~= "" then
        local name, key, modifiers = self.wire.chord(value)
        if not name or not key or not modifiers or not self.wire.controllerChord(name) then
            return nil, "invalid_chord"
        end
        if not action.client.features["bindings.1.controllerKeys"] then return nil, "Update this mod's CaretakerKit client" end
        value = name
    end
    local requested = value or action.default
    if requested ~= "" then
        if reservedForWheel(requested) then return nil, "F1 opens the quick menu" end
        for other, current in pairs(self.actions) do
            if other ~= id and current.assigned == requested then return nil, "binding_conflict" end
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
    for _, entry in pairs(self.clients) do
        self:_grant(entry)
        self:_dispatch(entry)
    end
end

function Service:cancel()
    for _, entry in pairs(self.clients) do
        self.wire.write("command/" .. entry.id)
        if entry.inflight then finish(entry.inflight, "cancelled") end
        for _, request in ipairs(entry.queue) do finish(request, "cancelled") end
        entry.inflight, entry.queue = nil, {}
    end
end

function Service:stop()
    self:cancel()
    local published = self.wire.read("host")
    if published and published.session == self.session then self.wire.write("host") end
end

return Service
