-- Recognize a small set of verifiable Lua callback shapes. Unrecognized code stays unknown.
local Context = {}

local function body(tokens, start)
    if not start or tokens[start] ~= "(" or tokens[start+1] ~= ")" then return end
    local depth = 1
    for i=start+2,math.min(#tokens, start+220) do
        local t = tokens[i]
        if t=="function" or t=="if" or t=="do" or t=="repeat" then depth=depth+1
        elseif t=="end" or t=="until" then
            depth=depth-1
            if depth==0 then return table.concat(tokens, " ", start+2, i-1) end
        end
    end
end

-- These handlers explicitly acquire UI-only input for their windows. Match their
-- guarded operation as well as the mod and file, so revised handlers can fall back.
local ocGate = "if not self . window then return end "
local deferred = "ExecuteInGameThread ( function ( ) self : guard ( function ( ) "
local finish = " end ) end )"
local generation = "local generation = self . generation "
local organized = {
    [ocGate..deferred.."self : close_window ( )"..finish]="back",
    [ocGate..generation..deferred.."if generation = = self . generation then widgets . submit ( self . window ) end"..finish]="select",
    [ocGate..generation..deferred.."if generation ~ = self . generation then return end if self . kind = = \"chest\" and not self : chest_valid ( ) then self : clear_chest ( ) ; return end widgets . click ( self . window )"..finish]="click",
}
local uiOperations = {
    RemoveFromParent="back", close="back", submit="select", confirm="select", click="click",
    NavigateToNext="navigate", NavigateToPrevious="navigate", focusNext="navigate", focusPrevious="navigate",
    ScrollToStart="scroll", ScrollToEnd="scroll", SetScrollOffset="scroll",
}

function Context.reader(tokens, mod, file, writes, checkpoint)
    local functions, depth = {}, 0
    for i, token in ipairs(tokens) do
        if checkpoint and i % 512 == 0 then checkpoint() end
        if token=="function" and tokens[i-1]=="local" and tokens[i+2]=="(" then
            local name=tokens[i+1]
            if depth~=0 or functions[name]~=nil or writes[name] then functions[name]=false else functions[name]=i+2 end
        end
        if token=="function" or token=="if" or token=="do" or token=="repeat" then depth=depth+1
        elseif token=="end" or token=="until" then depth=depth-1 end
    end
    local human = mod:lower()=="humanbuilder" and file:lower()=="scripts/main.lua"
    local source = human and table.concat(tokens," ") or ""
    local closesWindow = human and source:find('cmd = = "close" then local ui = require ( "ui" ) if ui . isOpen ( ) then ui . close ( ) end elseif',1,true)
    local opensWindow = human and source:find('cmd = = "window" then require ( "window" ) . toggle ( ) elseif',1,true)
    local isOverlay = mod:lower()=="organizedcaretaker" and file:lower()=="scripts/overlay.lua"
    return function(callback)
        if not callback then return end
        local start = tokens[callback]=="function" and callback+1 or functions[tokens[callback]]
        if start and tokens[callback]~="function" and start>callback then return end
        local code = body(tokens,start)
        if not code then return end
        local forwarded = code:match("^([%w_]+) %( %)$")
        if forwarded and functions[forwarded] and functions[forwarded]<start then code = body(tokens,functions[forwarded]) or code end
        if closesWindow and code=='enqueue ( "close" )' then return "modal","back" end
        if opensWindow and code=='enqueue ( "window" )' then return "global",nil,"Open window" end
        if isOverlay and organized[code] then return "modal",organized[code] end
        code = code:match("^ExecuteInGameThread %( function %( %) (.+) end %)$") or code

        -- Require the guard to dominate the whole operation and the operation to
        -- target the same widget. An open window alone does not guarantee focus.
        local receiver, guard, rest = code:match("^if not ([%w_]+) [:.] ([%w_]+) %( %) then return end (.+)$")
        if not receiver then
            receiver,rest = code:match("^if not ([%w_]+) then return end (.+)$")
        end
        local focused = guard=="HasKeyboardFocus" or guard=="HasFocusedDescendants"
        if receiver and (guard==nil or guard=="isOpen" or guard=="IsOpen" or guard=="IsInViewport" or focused) then
            local target, method = rest:match("^([%w_]+) [:.] ([%w_]+) %( [%w_. %-]*%)$")
            if target==receiver and uiOperations[method] then
                return focused and "focused" or "window", uiOperations[method]
            end
        end

        -- An unconditional engine operation has observable effects without an open
        -- window. Do not infer this from an arbitrary callback or function name.
        local worldAction = code:match("^if [%w_]+ %. bShowMouseCursor then return end (.+)$")
        local toolAction = code:match("^if not [%w_]+ : IsEquipped %( %) then return end (.+)$")
        local action = worldAction or toolAction or code
        local variable,rhs = action:match("^([%w_]+) = not ([%w_]+)$")
        if (variable and variable==rhs) or action:match('^[%w_]+ : ExecuteConsoleCommand %( "[^"]*" %)$') or
           action:match('^[%w_]+ : ExecuteConsoleCommand %( [%w_]+ , "[^"]*" , [%w_]+ %)$') then
            if toolAction then return "tool" end
            return worldAction and "world" or "global"
        end
    end
end

-- Sample only on opening or refreshing the tab, in the game thread. Raw UE4SS
-- listeners can fire behind another mod's window, even when Slate focus moves.
function Context.openWindows()
    local open = {}
    local ok, held = pcall(function() return ModRef:GetSharedVariable("HumanBuilder.inputLocked") end)
    open.humanbuilder = ok and held==true
    for _,class in ipairs({"WBP_OC_PageShell_C","WBP_CC_LogisticsPanel_C","WBP_CC_StoragePanel_v2_C"}) do
        local found, visible = pcall(function()
            for _,w in ipairs(FindAllOf(class) or {}) do
                if w:IsValid() and w:IsInViewport() and w:IsVisible() then return true end
            end
        end)
        if found and visible then open.organizedcaretaker=true; break end
    end
    return open
end

return Context
