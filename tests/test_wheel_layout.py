from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_prototype import CLIENT, Engine, ROOT


LAYOUT = (ROOT / "src/CaretakerKit/Scripts/caretakerkit/wheel_layout.lua").read_text(encoding="utf-8")
FEATURES = "actions.1.register,quickMenu.1.offer,quickMenu.1.appearance"


class WheelLayoutTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.lua = self.engine.sandbox()
        self.lua.globals().Layout = self.lua.execute(LAYOUT)
        self.lua.execute('''
            local saved
            writes = 0
            function openLayout()
                return Layout.new(function() return saved end, function(fields)
                    if readOnly then return false end
                    saved = fields
                    writes = writes + 1
                    return true
                end)
            end
            function add(n)
                local actions, order = {}, {}
                for i = 1, n do
                    local id = "mod/action" .. i
                    actions[id] = {quick=true}
                    table.insert(order, id)
                end
                return actions, order
            end
            wheel = openLayout()
        ''')

    def test_transfer_swap_move_replace_and_tray_round_trip(self):
        self.lua.execute('''
            local actions, ids = add(4)
            local a,b,c,d = table.unpack(ids)
            actions[c].defaultPinned, actions[d].defaultPinned = false, false
            actions[a].quickStyle = {foreground="#ABCDEF"}
            assert(wheel:setSize(4)); assert(wheel:sync(actions,ids))
            assert(wheel:setColor(1,"#012345")); assert(wheel:setColor(2,"#FEDCBA"))
            local function move(source,target,id)
                local before, rev = writes, wheel.revision
                assert(wheel:transfer(4,rev,source,target,id))
                assert(writes == before+1 and wheel.revision == rev+1)
            end
            move(1,2,a); assert(wheel.slots[1]==b and wheel.slots[2]==a)
            assert(wheel.colors[1]=="#012345" and wheel.colors[2]=="#FEDCBA")
            assert(wheel.catalog[wheel.slots[2]].quickStyle.foreground=="#ABCDEF")
            move(2,3,a); assert(not wheel.slots[2] and wheel.slots[3]==a and wheel.colors[2]=="#FEDCBA")
            move(0,1,c); assert(wheel.slots[1]==c and wheel.known[b])
            move(0,4,b); move(3,0,a)
            local rev, before = wheel.revision, writes
            assert(wheel:transfer(4,rev,1,1,c)); assert(wheel:transfer(4,rev,0,0,d))
            assert(wheel.revision==rev and writes==before)
            wheel=openLayout(); assert(wheel:sync(actions,ids))
            assert(wheel.slots[1]==c and wheel.slots[4]==b and not wheel.slots[2] and not wheel.slots[3])
            assert(wheel.known[a] and wheel.known[d] and wheel.colors[1]=="#012345" and wheel.colors[2]=="#FEDCBA")
        ''')

    def test_transfer_rejects_stale_membership_and_failed_write_without_partial_changes(self):
        self.lua.execute('''
            local actions, ids = add(3)
            local a,b,c = table.unpack(ids)
            actions[c].defaultPinned=false
            assert(wheel:setSize(4)); assert(wheel:sync(actions,ids))
            local rev, before = wheel.revision, writes
            assert(not wheel:transfer(8,rev,1,2,a)); assert(not wheel:transfer(4,rev-1,1,2,a))
            assert(not wheel:transfer(4,rev,1,2,b)); assert(not wheel:transfer(4,rev,3,2,c))
            assert(not wheel:transfer(4,rev,0,3,a)); assert(not wheel:transfer(4,rev,0,1,"new/action"))
            assert(not wheel:transfer(4,rev,0,5,c)); assert(not wheel:transfer(4,rev,1.5,4,a))
            assert(not wheel:transfer(4,rev,1,nil,a)); assert(not wheel:transfer(4,rev,0,1,""))
            local slots, known = wheel.slots, wheel.known
            readOnly=true
            assert(not wheel:transfer(4,rev,1,2,a)); assert(not wheel:transfer(4,rev,0,2,c))
            assert(wheel.slots==slots and wheel.known==known and writes==before and wheel.revision==rev)
            assert(openLayout().slots[1]==a and openLayout().slots[2]==b)
            readOnly=false
            assert(wheel:transfer(4,rev,0,2,c))
            assert(not wheel:transfer(4,rev,0,2,c) and not wheel:transfer(4,wheel.revision,0,3,c))
            assert(wheel.slots[2]==c and wheel.revision==rev+1 and writes==before+1)
        ''')

    def test_transfer_offline_assignments_and_catalog_changes_without_layout_revision(self):
        self.lua.execute('''
            local actions, ids = add(3)
            local a,b,c = table.unpack(ids)
            actions[c].defaultPinned=false
            assert(wheel:setSize(4)); assert(wheel:sync(actions,ids))
            local rev=wheel.revision
            actions[a], actions[c]=nil,nil; assert(wheel:sync(actions,{b}))
            assert(wheel.revision==rev and not wheel:transfer(4,rev,0,1,c))
            assert(wheel:transfer(4,rev,1,0,a)); assert(not wheel.slots[1])
            assert(not wheel:transfer(4,wheel.revision,0,2,a))
            actions[a]={quick=false}; assert(wheel:sync(actions,{a,b}))
            assert(not wheel:transfer(4,wheel.revision,0,1,a))
            actions[a].quick=true; wheel=openLayout(); assert(wheel:sync(actions,{a,b}))
            assert(not wheel.slots[1] and wheel:transfer(4,wheel.revision,0,1,a))
        ''')

    def test_growth_compass_diagonals_and_shrink_requires_explicit_assignment(self):
        self.lua.execute('''
            assert(wheel.size == 8)
            assert(wheel:setSize(4)); local actions, order = add(4)
            assert(wheel:sync(actions, order)); assert(wheel:setSize(8))
            for i=1,4 do assert(wheel.slots[i*2-1] == order[i] and wheel.slots[i*2] == nil) end
            actions, order = add(8); assert(wheel:sync(actions, order))
            local eight = wheel.slots
            assert(wheel:setColor(2, "#dAbBaB"))
            assert(wheel:setSize(12))
            for i,slot in ipairs({1,3,4,6,7,9,10,12}) do assert(wheel.slots[slot] == eight[i]) end
            assert(wheel.colors[3] == "#DABBAB")
            assert(wheel:setSize(8)); wheel=openLayout(); assert(wheel:sync(actions, order))
            for i=1,4 do assert(wheel.slots[i*2-1] == order[i] and wheel.slots[i*2] == nil) end
            assert(wheel:assign(2, order[8])); assert(wheel.slots[2] == order[8])
            assert(wheel:setSize(4)); assert(wheel:setSize(12))
            for i=1,4 do assert(wheel.slots[3*(i-1)+1] == order[i]) end
        ''')

    def test_unavailable_slots_and_late_arrivals_never_move_existing_actions(self):
        self.lua.execute('''
            local actions, order = add(3)
            actions[order[1]].quickStyle = {direction="E"}
            actions[order[2]].quickStyle = {direction="E"}
            actions[order[3]].defaultPinned = false
            wheel:sync(actions, order)
            assert(wheel.slots[3]==order[1] and wheel.slots[1]==order[2] and not wheel.slots[5])
            assert(wheel:assign(8,order[3]))
            local old=actions[order[1]]; actions[order[1]]=nil
            assert(wheel:sync(actions, {order[2],order[3]})); wheel=openLayout()
            actions["new/mod"]={quick=true,quickStyle={direction="E"}}
            assert(wheel:sync(actions, {"new/mod",order[2],order[3]}))
            assert(wheel.slots[3]==order[1] and wheel.slots[5]=="new/mod" and wheel.slots[8]==order[3])
            actions[order[1]]=old; assert(wheel:sync(actions,order))
            assert(wheel:assign(2,order[1])); assert(not wheel.slots[3] and wheel.slots[2]==order[1])
            assert(wheel:assign(2,nil)); wheel=openLayout(); wheel:sync(actions,order)
            assert(wheel.slots[2]==nil and wheel.slots[3]==nil)
        ''')

    def test_persistence_failures_and_invalid_edits(self):
        self.lua.execute('''
            local actions, order = add(12); readOnly=true
            assert(not wheel:sync(actions,order)); assert(wheel.slots[1] and wheel.slots[8])
            assert(not wheel:setSize(4)); assert(wheel.size==8)
            assert(not wheel:assign(1, nil)); assert(wheel.slots[1]==order[1])
            assert(not wheel:setColor(2, "#bad") and not wheel:setColor(2, "#ffffff"))
            assert(not wheel:setPresentation("list")); assert(wheel.presentation=="wheel")
            readOnly=false; os.time=function() return 1000 end; wheel:retrySave()
            wheel = openLayout(); assert(wheel.slots[1]==order[1])
            assert(not wheel:assign(0,order[1]) and not wheel:assign(1.5,nil))
            assert(not wheel:assign(2,"unknown/action") and not wheel:setSize(3))
            assert(wheel:setColor(1,"#abcdef")); assert(wheel:setColor(1,nil))
        ''')

    def test_real_file_round_trip_preserves_manual_holes_and_slot_colors(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "wheel.ck"
            self.lua.globals().filePath = path.as_posix()
            self.lua.globals().Store = self.lua.execute(
                (ROOT / "src/CaretakerKit/Scripts/caretakerkit/binding_store.lua").read_text(encoding="utf-8")
            )
            self.lua.globals().wire = self.lua.execute(CLIENT)["_wire"]
            self.lua.execute('''
                loadWheel,saveWheel=Store.wheel(wire,filePath)
                wheel=Layout.new(loadWheel,saveWheel)
                actions,order=add(12); assert(wheel:sync(actions,order))
                assert(wheel:setSize(12)); assert(wheel:transfer(12,wheel.revision,3,0,assert(wheel.slots[3])))
                assert(wheel:setColor(3,"#5C452B"))
                assert(wheel:setPresentation("list"))
                wheel=Layout.new(loadWheel,saveWheel); assert(wheel:sync(actions,order))
                assert(wheel.size==12 and wheel.presentation=="list")
                assert(wheel.slots[3]==nil and wheel.colors[3]=="#5C452B")
            ''')
            path.write_bytes(b"incomplete")
            self.lua.execute('''
                wheel=Layout.new(loadWheel,saveWheel); assert(wheel:sync(actions,order))
                assert(wheel.size==12 and wheel.presentation=="wheel")
                assert(wheel.slots[3]==nil and wheel.colors[3]=="#5C452B")
            ''')

    def test_legacy_wheel_file_upgrades_to_eight_colored_pages_and_recovers_backup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "wheel.ck"
            self.lua.globals().filePath = path.as_posix()
            self.lua.globals().wire = self.lua.execute(CLIENT)["_wire"]
            self.lua.execute('''
                local Store = require("caretakerkit.binding_store")
                local _, saveLegacy = Store.new(wire, filePath)
                assert(saveLegacy({size=8, ["slot.1"]="mod1/action1", opening="Ctrl+F9"}))
                loadWheel, saveWheel = Store.wheel(wire, filePath)
                wheel = Layout.new(loadWheel, saveWheel)
                assert(wheel.opening == "Ctrl+F9" and wheel.slots[1] == "mod1/action1")
                local actions, order = {}, {}
                for i = 1, 64 do
                    local id = ("mod%d/action%d"):format(1+(i-1)//24, 1+(i-1)%24)
                    order[i], actions[id] = id, {quick=true}
                end
                assert(wheel:sync(actions, order))
                local draft = wheel:draft()
                for page = 1, 8 do
                    assert(draft:choosePage(page))
                    for slot = 1, 8 do assert(draft:setColor(slot, "#446688")) end
                end
                assert(wheel:applyDraft(draft, wheel.revision))
                function checkReload()
                    local restored = Layout.new(loadWheel, saveWheel)
                    assert(restored:pageCount() == 8 and restored.opening == "Ctrl+F9")
                    for page = 1, 8 do
                        local slots, colors = restored:pageSlots(page)
                        local expected = wheel:pageSlots(page)
                        for slot = 1, 8 do
                            assert(slots[slot] == expected[slot] and colors[slot] == "#446688")
                        end
                    end
                end
                checkReload()
                assert(wheel:setPresentation("list"))
                assert(not wire.encode(loadWheel()))
            ''')
            path.write_bytes(b"incomplete")
            self.lua.execute('checkReload()')

    def test_full_layout_exceeding_wire_byte_limit_survives_restart(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "wheel.ck"
            self.lua.globals().filePath = path.as_posix()
            self.lua.globals().wire = self.lua.execute(CLIENT)["_wire"]
            self.lua.execute('''
                local load, save = require("caretakerkit.binding_store").wheel(wire, filePath)
                local snapshot = {setCount=12, activeSet=12}
                for set = 1, 12 do
                    local prefix = "set." .. set .. "."
                    snapshot[prefix.."pages"], snapshot[prefix.."size"] = 32, 12
                    for page = 1, 32 do
                        for slot = 1, 12 do
                            local base = prefix .. page .. "."
                            snapshot[base.."slot."..slot] = ("mod%d/action%d"):format(page,slot)
                            snapshot[base.."color."..slot] = "#ABCDEF"
                        end
                    end
                end
                assert(save(snapshot))
                local restored = Layout.new(load, save)
                assert(#restored.sets == 12 and restored.activeSet == 12)
                for set = 1, 12 do
                    assert(restored:chooseSet(set))
                    assert(restored:pageCount() == 32)
                    for page = 1, 32 do
                        local slots, colors = restored:pageSlots(page)
                        for slot = 1, 12 do
                            assert(slots[slot] == ("mod%d/action%d"):format(page,slot))
                            assert(colors[slot] == "#ABCDEF")
                        end
                    end
                end
            ''')
            self.assertGreater(path.stat().st_size, 32768)

    def test_pointer_mode_migrates_without_moving_actions_and_survives_other_edits(self):
        self.lua.execute('''
            local snapshot={size="12", confirm="release", gesture="hold", opening="Ctrl+F9", ["slot.10"]="mod/west",
                ["color.10"]="#AABBCC", unassigned="mod/hidden"}
            local writes=0
            local function load() return snapshot end
            local function save(fields)
                if readOnly then return false end
                writes=writes+1; snapshot=fields; return true
            end
            local layout=Layout.new(load,save)
            assert(layout.pointerMode=="sector" and layout:setPointerMode("sector") and writes==0)
            assert(layout:setPointerMode("labels") and writes==1 and layout.revision==1)
            assert(not layout:setPointerMode("bad") and layout.pointerMode=="labels" and writes==1)
            readOnly=true
            assert(not layout:setPointerMode("sector") and layout.pointerMode=="labels" and layout.revision==1)
            readOnly=false
            assert(layout:setColor(1,"#000000"))
            layout=Layout.new(load,save)
            assert(layout.pointerMode=="labels" and layout.opening=="Ctrl+F9" and layout.size==12)
            assert(not snapshot.confirm and not snapshot.gesture)
            assert(layout.colors[10]=="#AABBCC" and layout.slots[10]=="mod/west" and layout.known["mod/hidden"])
            assert(layout:setPointerMode("sector") and Layout.new(load,save).pointerMode=="sector")
            snapshot.pointerMode="unrecognized"
            layout=Layout.new(load,save)
            assert(layout.pointerMode=="sector" and layout.slots[10]=="mod/west")
        ''')

    def test_default_set_follows_kit_language_and_an_explicit_name_survives(self):
        self.lua.execute("""
            local values = {}
            local function load() return values end
            local function save(fields) values = fields; return true end
            local locale = require("caretakerkit.locale")
            local layout = Layout.new(load, save)
            assert(layout:setDisplayName(1) == "Default")
            locale.language = "ru"
            assert(layout:setDisplayName(1) == locale.text("Default"))
            assert(layout:setPointerMode("labels") and values["set.1.name"] == nil)
            assert(layout:nameSet("Personal", false))
            locale.language = "fr"
            assert(Layout.new(load, save):setDisplayName(1) == "Personal")
        """)

    def test_legacy_set_overflow_and_named_set_survive_disconnect_and_restart(self):
        self.lua.execute("""
            local values={size="4", confirm="release", pointerMode="labels",
                ["slot.2"]="mod/action1", ["color.2"]="#ABC123", unassigned="mod/action2"}
            local function load() return values end
            local function save(fields) values=fields; return true end
            local layout=Layout.new(load,save)
            local actions,order=add(7)
            assert(layout:sync(actions,order) and layout:pageCount()==2)
            assert(layout.slots[2]==order[1] and layout.colors[2]=="#ABC123")
            assert(not layout:locations()[order[2]])
            assert(layout:locations()[order[7]].page==2)
            local baseline=layout.revision
            local draft=layout:draft()
            assert(draft:nameSet("На борту",true))
            assert(not draft:nameSet("Default",false))
            assert(draft:nameSet("На палубе",false))
            assert(draft:setSize(12) and draft:assign(4,order[1]))
            assert(draft:addPage() and draft:assign(6,order[1]) and not draft:pageSlots(1)[4])
            assert(draft:setColor(6,"#def456") and draft:setPresentation("list"))
            assert(layout.activeSet==1 and layout:applyDraft(draft,baseline))
            actions[order[1]]=nil
            layout=Layout.new(load,save)
            assert(layout:sync(actions,{}) and layout.activeSet==2 and layout.page==1 and layout.size==12)
            assert(layout.sets[2].name=="На палубе" and layout.presentation=="list")
            assert(layout.pointerMode=="labels")
            assert(layout:choosePage(2) and layout.slots[6]==order[1] and layout.colors[6]=="#DEF456")
            actions[order[1]]={quick=true}
            assert(layout:sync(actions,order) and layout.slots[6]==order[1])
            assert(layout:chooseSet(1) and layout.slots[2]==order[1] and layout.colors[2]=="#ABC123")
        """)

    def test_appearance_crosses_real_sdk_wire_and_old_host(self):
        host = self.engine.host(features=FEATURES)
        lua = self.lua
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute('''
            mod = assert(sdk.connect({modId="colors",modVersion="1.0.0"}))
            function make(id, label)
                return assert(mod.actions.register(id,{label=label,run=function() end}))
            end
            a=make("a","Настройки лебёдки")
            b=make("b","Запасное действие")
            c=make("c","PaintManager")
            assert(mod.quickMenu.offer(a,{text="СЕТЬ",icon="/MyMod/UI/T_Net.T_Net",
                background="#4c321f",foreground="#ffe120",direction="E"}))
            assert(mod.quickMenu.offer(b,{defaultPinned=false}))
            assert(mod.quickMenu.offer(c))
            for _, bad in ipairs({{text="TooLong"},{text="    "},{background="#123"},
                {foreground="cerulean"},{icon="C:/file.png"},{direction="Z"}}) do
                assert(not mod.quickMenu.offer(a,bad))
            end
        ''')
        self.engine.ticks()
        host.execute('''
            local a = service.actions["colors/a"]; assert(a.quick and a.defaultPinned)
            assert(a.quickStyle.text=="СЕТЬ" and a.quickStyle.icon=="/MyMod/UI/T_Net.T_Net")
            assert(a.quickStyle.background=="#4C321F" and a.quickStyle.foreground=="#FFE120")
            assert(a.quickStyle.direction=="E")
            local b = service.actions["colors/b"]; assert(b.quick and not b.defaultPinned)
            assert(b.quickStyle.text=="Зд")
            assert(service.actions["colors/c"].quickStyle.text=="PM")
        ''')
        self.engine.stop_host(host)
        older = self.engine.host(features="actions.1.register,quickMenu.1.offer")
        self.engine.ticks()
        older.execute('''
            assert(service.actions["colors/a"].quick and not service.actions["colors/b"].quick)
            assert(service.actions["colors/a"].quickStyle.icon==nil)
        ''')


if __name__ == "__main__":
    unittest.main()
