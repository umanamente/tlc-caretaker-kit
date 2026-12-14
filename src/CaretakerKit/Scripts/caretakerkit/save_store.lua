local Save = {}
Save.__index = Save

local feature = "settings.1.scoped"
local function guid(value)
    return type(value) == "string" and #value == 32 and value:match("^[0-9a-f]+$") ~= nil
end

local function revision(value)
    return value == "" or guid(value)
end

local function record(wire, bytes)
    local item = wire.decode(bytes)
    if not item or not guid(item.id) or not revision(item.parent) or not item.data or #item.data > 8192
        or (item.base and not revision(item.base)) then return end
    local serial = math.tointeger(item.serial or 0)
    if not serial or serial < 0 or serial >= math.maxinteger then return end
    return item, serial
end

local function document(wire, raw, scope, localFile)
    if raw == "" then return {} end
    local values = raw and wire.decode(raw)
    local world = scope == "world"
    if not values or values.format ~= "1" or (world and not guid(values.world))
        or (not world and values.world) then return end
    for name, bytes in pairs(values) do
        if name ~= "format" and name ~= "world" then
            local modId, groupId = name:match("^([^/]+)/([^/]+)$")
            local item = record(wire, bytes)
            if not wire.identifier(modId) or not wire.identifier(groupId) or not item
                or (item.base and (not world or not localFile)) then return end
        end
    end
    return values
end

function Save.new(wire, native, log)
    return setmetatable({ wire = wire, native = native, log = log, published = {}, confirmed = {}, failures = {},
        restartWorlds = {} }, Save)
end

function Save:travel()
    self.restartWorld = nil
    self.world, self.checkpoint, self.checkpointPoll, self.saving, self.failed = nil, nil, nil, nil, nil
    self.awaitingWorld, self.restoredWorld = true, nil
    self.confirmed, self.failures = {}, {}
    for id in pairs(self.published) do self.wire.write("save-state/" .. id) end
    self.published = {}
end

function Save:syncContext(ctx)
    local world = ctx and ctx.world
    if world == self.world then return end
    self.restartWorld = nil
    self.world, self.checkpoint, self.checkpointPoll = world, nil, nil
    self.confirmed, self.failures, self.saving, self.failed = {}, {}, nil, nil
    self.restoredWorld = self.awaitingWorld and world or nil
    if world then self.awaitingWorld = false end
end

function Save:beginSave(index)
    local ctx = self.native:context()
    if not ctx or not ctx.world or ctx.index ~= index then return end
    self:syncContext(ctx)
    self.saving = { world = ctx.world, index = index,
        worldData = self.native:readWorld(ctx, "world"), profileData = self.native:readWorld(ctx, "profile") }
end

function Save:completeSave(index, success, auto)
    local saving = self.saving
    if not saving or saving.index ~= index then return end
    self.saving = nil
    local ctx = self.native:context()
    if not ctx or saving.world ~= ctx.world then return end
    if success then
        if self.confirmed.world ~= saving.worldData or self.confirmed.profile ~= saving.profileData then
            self.log("settings saved (" .. (auto and "auto" or "manual") .. ")")
        end
        self.confirmed.world = saving.worldData or self.confirmed.world
        self.confirmed.profile = saving.profileData or self.confirmed.profile
        self.failed = nil
        if not self.checkpoint then self.checkpoint = self.native:checkpoint(ctx, true, auto) end
    else
        self.failed = { world = saving.worldData, profile = saving.profileData }
    end
end

function Save:carrier(ctx, scope)
    if not ctx.world then return {} end
    local raw, errorCode = self.native:readWorld(ctx, scope)
    if raw and self.confirmed[scope] == nil and self.restoredWorld == ctx.world then
        self.confirmed[scope] = raw
    end
    local values = document(self.wire, raw, scope)
    return { raw = raw, values = values, error = errorCode or (not values and "settings_invalid_file" or nil) }
end

function Save:localDocument(ctx, scope, world)
    local path = ctx.localPrefix .. "." .. (world or "profile") .. ".ck"
    local raw = self.native.readFile(path)
    local source = raw
    if raw == "" then
        source = self.native.readFile(path .. ".bak")
        if source == "" and scope == "profile" then
            -- The earlier local profile mirror is an import source only.
            source = self.native.readFile(ctx.key .. "/CaretakerKit.profile.ck")
        end
    end
    local values = document(self.wire, source, scope, true)
    if world and values and values.world and values.world ~= world then values = nil end
    return { path = path, raw = raw, values = values,
        error = not source and "settings_read_failed" or (not values and "settings_invalid_file" or nil) }
end

local function encodeChange(wire, values, id, item, world)
    local changed = { format = "1", world = world }
    for key, value in pairs(values) do changed[key] = value end
    changed[id] = item
    return wire.encode(changed)
end

function Save:writeLocal(disk, name, item, world)
    local raw = encodeChange(self.wire, disk.values, name, item, world)
    if not raw then return nil, "settings_save_limit" end
    local token = self.native:guid()
    if not token then return nil, "settings_write_failed" end
    local stage = disk.path .. "." .. token .. ".tmp"
    local file = io.open(stage, "wb")
    if not file then return nil, "settings_write_failed" end
    local written, closed = file:write(raw), file:close()
    local saved, reason
    if written and closed and self.native.readFile(stage) == raw then
        saved, reason = self.native.replaceFile(disk.path, stage, disk.raw)
    end
    if not saved then os.remove(stage); return nil, reason or "settings_write_failed" end
    disk.raw, disk.values[name], disk.values.world = raw, item, world
    return true
end

function Save:writeCarrier(ctx, scope, carrier, id, item, world)
    if self.saving then return nil, "settings_busy" end
    local lock = self.failures[scope]
    if lock and lock.reason == "result_unknown" then return nil, lock.reason end
    if lock and lock.raw == carrier.raw and lock.id == id and lock.item == item then return nil, lock.reason end
    local raw = encodeChange(self.wire, carrier.values, id, item, world)
    if not raw then return nil, "settings_save_limit" end
    local saved, reason = self.native:writeWorld(ctx, carrier.raw, raw, scope)
    if not saved then
        self.failures[scope] = { raw = carrier.raw, id = id, item = item, reason = reason or "settings_write_failed" }
        return nil, reason or "settings_write_failed"
    end
    self.failures[scope] = nil
    carrier.raw, carrier.values[id], carrier.values.world = raw, item, world
    return true
end

local function stateFor(ctx, scope, row, persistence)
    return { status = "ready", data = row and row.data or "", id = row and row.id or "",
        context = scope == "world" and ctx.world or ctx.key, persistence = persistence }
end

local function conflict(view, localRow)
    view.status, view.localData, view.localId = "settings_replica_conflict", localRow.data, localRow.id
    return view
end

function Save:persistence(scope, carrier, id, row, localCopy)
    if not row then return "default" end
    local persisted = document(self.wire, self.confirmed[scope], scope)
    local saved = persisted and record(self.wire, persisted[id])
    if saved and saved.id == row.id then return "saved" end
    if self.failed and self.failed[scope] == carrier.raw then return "save_failed" end
    return localCopy and "staged_local" or "staged"
end

function Save:profile(ctx, group, carrier)
    local id, wire = group.fullId, self.wire
    local disk = self:localDocument(ctx, "profile")
    local nativeItem = carrier.values and carrier.values[id]
    local nativeRow, nativeSerial = record(wire, nativeItem)
    if not disk.values then return { status = disk.error }, disk end
    local item = disk.values[id]
    local row, serial = record(wire, item)
    if nativeRow and (not row or (row.id ~= nativeRow.id and
        (row.id == nativeRow.parent or (row.data == nativeRow.data and serial <= nativeSerial)))) then
        if not self:writeLocal(disk, id, nativeItem) then
            return stateFor(ctx, "profile", row or nativeRow, "mirror_error"), disk
        end
        item, row, serial = nativeItem, nativeRow, nativeSerial
    end
    if not row then
        if carrier.error then return { status = carrier.error }, disk end
        return stateFor(ctx, "profile", nil, "default"), disk
    end
    if nativeRow and nativeRow.id ~= row.id and nativeRow.data ~= row.data and group.storage == "mirrored"
        and nativeRow.parent ~= row.id and row.parent ~= nativeRow.id and nativeSerial >= serial then
        return conflict(stateFor(ctx, "profile", nativeRow, "saved"), row), disk
    end
    if not carrier.values then return stateFor(ctx, "profile", row, "local_saved"), disk end
    if (not nativeRow or nativeRow.id ~= row.id) and not self:writeCarrier(ctx, "profile", carrier, id, item) then
        return stateFor(ctx, "profile", row, "local_saved"), disk
    end
    return stateFor(ctx, "profile", row, self:persistence("profile", carrier, id, row, true)), disk
end

function Save:worldView(ctx, group, carrier)
    if not ctx.world then return { status = "settings_loading" } end
    if not carrier.values then return { status = carrier.error } end
    local id, wire = group.fullId, self.wire
    local item = carrier.values[id]
    local row = record(wire, item)
    local world = carrier.values.world or self.checkpoint
    if group.storage == "save" then
        local state = stateFor(ctx, "world", row, self:persistence("world", carrier, id, row, false))
        local lock = self.failures.world
        if lock and lock.reason == "result_unknown" then state.status = lock.reason end
        return state, nil, world
    end
    if not world then
        local state = stateFor(ctx, "world", row, "default")
        state.status = "settings_world_anchor"
        return state
    end
    local disk = self:localDocument(ctx, "world", world)
    local localRow = disk.values and record(wire, disk.values[id])
    if localRow and localRow.base then
        if row and row.id == localRow.id then
            local status = self:persistence("world", carrier, id, row, true)
            if status == "saved" and not self:writeLocal(disk, id, item, world) then status = "mirror_error" end
            return stateFor(ctx, "world", row, status), disk, world
        end
        local loaded = row and row.id or ""
        if localRow.base ~= loaded and localRow.parent ~= loaded then
            return conflict(stateFor(ctx, "world", row, "saved"), localRow), disk, world
        end
        localRow.base = nil
        if self:writeCarrier(ctx, "world", carrier, id, wire.encode(localRow), world) then
            return stateFor(ctx, "world", localRow, "staged_local"), disk, world
        end
        return stateFor(ctx, "world", localRow, "local_saved"), disk, world
    end
    local status = self:persistence("world", carrier, id, row, true)
    if not disk.values or (item and status == "saved" and item ~= disk.values[id]
            and not self:writeLocal(disk, id, item, world)) then status = "mirror_error" end
    return stateFor(ctx, "world", row, status), disk, world
end

function Save:apply(ctx, group, request, view, disk, carrier, world)
    if request.stamp ~= view.stamp then return "settings_conflict" end
    local id, scope, choice = group.fullId, group.scope, request.choice
    local wire = self.wire
    local nativeItem = carrier.values and carrier.values[id]
    local current, serial = record(wire, nativeItem)
    if choice then
        if view.status ~= "settings_replica_conflict" or (choice ~= "save" and choice ~= "local") then
            return "settings_conflict"
        end
        if choice == "save" then
            local saved, reason = self:writeLocal(disk, id, nativeItem, world)
            return saved and "ok" or reason
        end
    elseif view.status ~= "ready" then
        return view.status
    end
    if disk and not disk.values then return disk.error end
    if not disk and self.saving then return "settings_busy" end
    local bytes = choice == "local" and view.localData or request.data
    if not bytes or bytes == "" or #bytes > 8192 or bytes:find("%z") or not utf8.len(bytes) then
        return "settings_save_limit"
    end
    local uid = self.native:guid()
    if not uid then return "settings_write_failed" end
    local captured = current and current.id or ""
    local localRow, localSerial
    if disk then localRow, localSerial = record(wire, disk.values[id]) end
    local row = { id = uid, parent = localRow and localRow.id or captured, data = bytes }
    if scope == "profile" then
        row.serial = math.max(serial or 0, localSerial or 0) + 1
        if row.serial >= math.maxinteger then return "settings_save_limit" end
    else
        world = world or self.native:guid()
        if not world then return "settings_write_failed" end
        if disk then
            row.parent = captured
            row.base = not choice and localRow and localRow.base or captured
        end
    end
    local item = wire.encode(row)
    if not item then return "settings_save_limit" end
    local saved, reason
    if disk then
        saved, reason = self:writeLocal(disk, id, item, world)
    else
        saved, reason = self:writeCarrier(ctx, scope, carrier, id, item, world)
    end
    return saved and "ok" or reason or "settings_write_failed"
end

local function stateFields(view, session, owner, gen)
    return { session = session, owner = owner, gen = gen, status = view.status, data = view.data,
        localData = view.localData, persistence = view.persistence }
end

function Save:pump(session, clients)
    local wire, groups = self.wire, {}
    for _, entry in pairs(clients) do
        if entry.features[feature] then
            for _, group in pairs(entry.settings) do
                if group.scope and group.status ~= "settings_polling_paused" then groups[group.fullId] = group end
            end
        end
    end
    for id in pairs(self.published) do
        if not groups[id] then
            wire.write("save-state/" .. id)
            self.published[id] = nil
        end
    end
    if not next(groups) then return end
    local ctx = self.native:context()
    self:syncContext(ctx)
    if self.world and not self.checkpoint and self.checkpointPoll ~= os.time() then
        self.checkpoint, self.checkpointPoll = self.native:checkpoint(ctx), os.time()
    end
    local carriers = {}
    for id, group in pairs(groups) do
        local entry, scope = group.client, group.scope
        local carrier = carriers[scope] or (ctx and self:carrier(ctx, scope))
        carriers[scope] = carrier
        local function publish()
            local view, disk, world
            if not ctx then view = { status = "settings_loading" }
            elseif scope == "profile" then view, disk = self:profile(ctx, group, carrier)
            else view, disk, world = self:worldView(ctx, group, carrier) end
            local fields = stateFields(view, session, entry.owner, group.gen)
            local fingerprint = wire.encode(fields)
            local previous = self.published[id]
            if not previous or previous.fingerprint ~= fingerprint or previous.context ~= view.context
                or previous.id ~= view.id or previous.localId ~= view.localId then
                -- A new world can acquire a persistent ID after the first edit.
                -- Keep its original in-memory identity when that happens and on reload.
                local restartContext = view.context
                if scope == "world" and view.context then
                    local key = world and (ctx.key .. "/" .. world)
                    self.restartWorld = self.restartWorld or self.restartWorlds[key] or {}
                    if key then self.restartWorlds[key] = self.restartWorld end
                    restartContext = self.restartWorld
                end
                self.published[id] = { stamp = wire.token(), fingerprint = fingerprint, context = view.context,
                    id = view.id, localId = view.localId, restartContext = restartContext }
                fields.stamp = self.published[id].stamp
                wire.write("save-state/" .. id, fields)
            end
            view.stamp = self.published[id].stamp
            return view, disk, world
        end
        local view, disk, world = publish()
        local reply, request = wire.read("save-reply/" .. id), wire.read("save-request/" .. id)
        if wire.live(request) and os.time() - tonumber(request.time) < wire.timeout
            and request.session == session and request.owner == entry.owner and request.gen == group.gen
            and math.tointeger(request.seq) and (not reply or reply.seq ~= request.seq) then
            local result = self:apply(ctx, group, request, view, disk, carrier or {}, world)
            publish()
            wire.write("save-reply/" .. id, { session = session, owner = entry.owner, gen = group.gen,
                seq = request.seq, status = result })
        end
    end
end

return Save
