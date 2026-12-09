import unittest

from test_prototype import Engine, ROOT


MODULES = ROOT / "src/CaretakerKit/Scripts/caretakerkit"


class WheelSettingsTest(unittest.TestCase):
    def setUp(self):
        self.lua = Engine().sandbox()
        self.lua.execute("package.preload['caretakerkit.wheel_view'] = function() return {} end")
        self.lua.globals().settings = self.lua.execute((MODULES / "wheel_settings.lua").read_text(encoding="utf-8"))
        self.lua.globals().Layout = self.lua.execute((MODULES / "wheel_layout.lua").read_text(encoding="utf-8"))
        self.lua.execute("""
            saves = 0
            layout = Layout.new(nil, function()
                if readOnly then return false end
                saves = saves + 1
                return true
            end)
            local actions = {['demo/ping'] = {quick=true}}
            layout:sync(actions, {'demo/ping'})
            menu = {service={wheelLayout=layout, actions=actions, modelRevision=4},
                _showMods=function() left=true end}
            view = {
                select=function(_,i) selected=i end,
                update=function() updates=updates+1 end,
                message=function(_,s) message=s end
            }
            updates=0
            state={frameworkView=view, modelRevision=4, layoutRevision=layout.revision}
            function send(name,arg,value)
                view.pollCommand=function() return name,arg,value end
                settings.pump(menu,state)
            end
        """)

    def test_resize_then_late_slot_command_and_reassignment_stay_in_draft(self):
        self.lua.execute("""
            send('select','8/1'); assert(selected==1)
            send('select','8/0'); assert(not selected)
            local before = saves
            send('size','12')
            local draft = view.draft
            assert(layout.size==8 and draft.size==12)
            send('assign','8/2','demo/ping')
            assert(draft.slots[1]=='demo/ping' and not draft.slots[2] and message~='')
            send('assign','12/2','demo/ping')
            assert(draft.slots[2]=='demo/ping' and not draft.slots[1] and message=='')
            send('color','12/2','#abc123'); assert(draft.colors[2]=='#ABC123')
            assert(saves==before and layout.slots[1]=='demo/ping' and not layout.colors[2])
            send('apply','labels')
            assert(left and saves==before+1 and layout.size==12 and layout.colors[2]=='#ABC123')
            assert(layout.pointerMode=='labels' and layout.slots[2]=='demo/ping')
        """)

    def test_adding_selecting_and_renaming_sets_and_pages_is_transactional(self):
        self.lua.execute("""
            local before=saves
            send("newSet","Travel")
            send("renameSet","Deck")
            send("newPage")
            send("assign","8/2","demo/ping")
            send("page","1")
            assert(view.draft.activeSet==2 and view.draft.page==1 and not view.draft.slots[2])
            assert(layout.activeSet==1 and saves==before)
            send("presentation","list")
            send("apply","labels")
            assert(left and saves==before+1 and layout.activeSet==2 and layout.sets[2].name=="Deck")
            assert(layout:pageCount()==2 and layout:pageSlots(2)[2]=="demo/ping")
            assert(layout.presentation=="list")
        """)

    def test_save_failure_keeps_draft_and_revert_restores_without_closing(self):
        self.lua.execute("""
            menu.service.actions['demo/ping']=nil
            send('assign','8/3','demo/ping')
            assert(not layout.slots[3] and message~='')
            readOnly=true
            send('size','4'); assert(layout.size==8 and view.draft.size==4 and message=='')
            send('apply','labels')
            assert(layout.pointerMode=='sector' and not left and message~='')
            assert(view.draft.size==4)
            send('revert'); assert(layout.size==8 and view.draft.size==8 and not left and message=='')
            local before = saves
            send('size','4')
            send('back'); assert(left and saves==before and layout.size==8)
            local previous=updates
            send(nil); assert(updates==previous)
            menu.service.modelRevision=5
            send(nil); assert(updates==previous+1)
        """)

    def test_drag_command_is_atomic_and_only_success_changes_selection(self):
        self.lua.execute("""
            local other = 'demo/other'
            local actions = menu.service.actions
            actions[other] = {quick=true, defaultPinned=false}
            assert(layout:sync(actions, {'demo/ping', other}))
            send('select','8/4'); assert(selected==4)
            local function drag(source,target,id,rev)
                send('transfer', ('8/%d/%d/%d'):format(rev or view.draft.revision,source,target), id)
            end
            local draft = view.draft
            local rev = draft.revision
            local before = saves
            readOnly=true
            drag(0,1,other)
            assert(selected==1 and message=='' and draft.revision==rev+1 and draft.slots[1]==other)
            drag(1,2,other,rev); assert(message~='' and selected==1 and not draft.slots[2])
            drag(1,2,other); assert(message=='' and selected==2 and draft.slots[2]==other)
            actions[other]=nil
            drag(2,0,other); assert(not draft.slots[2] and message=='' and selected==2)
            drag(0,1,other); assert(not draft.slots[1] and message~='')
            drag(0,3,'demo/ping'); assert(draft.slots[3]=='demo/ping' and selected==3)
            rev=draft.revision
            for _, arg in ipairs({'8/1/0', '8/1/-1/2', '8/1/0/2/6', '4/1/0/2'}) do
                send('transfer',arg,'demo/ping')
                assert(message~='' and selected==3 and draft.revision==rev)
            end
            assert(saves==before and layout.slots[1]=='demo/ping')
            readOnly=false
            send('apply','sector')
            assert(left and saves==before+1 and layout.slots[3]=='demo/ping')
        """)

    def test_commit_rejects_snapshot_changed_during_edit(self):
        self.lua.execute("""
            send('size','12')
            local id = 'demo/late'
            menu.service.actions[id] = { quick=true }
            layout:sync(menu.service.actions, {'demo/ping', id})
            local before = saves
            send('apply','labels')
            assert(not left and message~='' and saves==before and layout.size==8 and layout.known[id])
            send('revert')
            assert(view.draft.known[id] and view.draft.size==8 and not left)
        """)
