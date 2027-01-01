-- The wheel needs actual RGB values for the slot editor. Keep the Classic
-- action palette and any explicit slot/author choices in wheel_view.
local Appearance = {}

local function linear(byte)
    local c = byte / 255
    if c <= .04045 then return c / 12.92 end
    return ((c + .055) / 1.055) ^ 2.4
end

local function slate(hex)
    return {R=linear(tonumber(hex:sub(2,3),16)), G=linear(tonumber(hex:sub(4,5),16)),
        B=linear(tonumber(hex:sub(6,7),16)), A=1}
end

local function palette(face, ink, accent, hover, edge)
    return {face=slate(face), ink=slate(ink), accent=slate(accent), hover=slate(hover),
        edge=slate(edge), slot={face,ink,accent}}
end

local themes = {
    classic = {
        face={R=.028,G=.054,B=.064,A=1}, ink={R=.93,G=.95,B=.91,A=1}, accent={R=1,G=.70,B=.31,A=1},
        edge={R=.28,G=.42,B=.44,A=1}, hover={R=.075,G=.14,B=.15,A=1}, pressed={R=.043,G=.084,B=.094,A=1},
    },
    midnight = palette("#191b1f","#f2f2f6","#e5e7ec","#26282e","#555862"),
    ocean = palette("#132b47","#e6f5ff","#7cdafa","#1a3b5c","#567da3"),
    industrial = palette("#302921","#fff0dd","#ffba66","#483623","#917458"),
    contrast = palette("#000000","#ffffff","#ffe800","#272727","#ffffff"),
}

function Appearance.get(name) return themes[name] or themes.classic end
function Appearance.valid(name) return themes[name] ~= nil end

return Appearance
