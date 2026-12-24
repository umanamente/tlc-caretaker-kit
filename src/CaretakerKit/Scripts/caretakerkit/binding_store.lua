local Store = {}

function Store.new(codec, path)
    local backup, temporary = path .. ".bak", path .. ".tmp"

    local function read(name)
        local file = io.open(name, "rb")
        if not file then return end
        local bytes = file:read(codec.maxBytes + 1)
        file:close()
        local values = codec.decode(bytes)
        if not values or values.format ~= "1" then return end
        values.format = nil
        return values
    end

    local function load()
        return read(path) or read(backup) or {}
    end

    local function save(values)
        local fields = { format = "1" }
        for id, value in pairs(values) do fields[id] = value end
        local bytes = codec.encode(fields)
        if not bytes then return false end
        local file = io.open(temporary, "wb")
        if not file then return false end
        local written = file:write(bytes)
        local closed = file:close()
        if not written or not closed then return false end
        if read(path) then
            os.remove(backup)
            if not os.rename(path, backup) then return false end
        else
            os.remove(path)
        end
        if os.rename(temporary, path) then return true end
        os.rename(backup, path)
        return false
    end

    return load, save
end

function Store.wheel(wire, path)
    -- 12 sets of 32 pages with 12 slots each can carry 9,216 assignment/color fields.
    -- Allow room for full-length action IDs, set metadata and unassigned actions.
    return Store.new(wire.recordCodec(2 * 1024 * 1024, 10000), path)
end

-- The settings page owns the format of the mod-list layout. Kit stores its text as one field.
Store.maxModList = 64 * 1024
function Store.modListCodec(wire)
    return wire.recordCodec(Store.maxModList + 1024, 4)
end

return Store
