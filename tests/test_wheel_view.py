import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from lupa.lua54 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
VIEW = ROOT / "src/CaretakerKit/Scripts/caretakerkit/wheel_view.lua"


def chromium_binary():
    for name in ("google-chrome", "chromium", "chrome", "msedge"):
        if path := shutil.which(name):
            return path
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if directory := os.environ.get(variable):
            for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                path = Path(directory, name)
                if path.is_file():
                    return path


class WheelViewTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().scripts_dir = VIEW.parents[1].as_posix()
        self.lua.globals().view_path = VIEW.as_posix()
        self.lua.execute('''
            package.path = scripts_dir .. '/?.lua;' .. package.path
            local noOp=function() end
            local function widget()
                return setmetatable({IsValid=function() return true end, AddChildToCanvas=function() return widget() end,
                    GetTitleText=function(self) return rawget(self,"title") or "" end,
                    LoadString=function(self,html) self.html=html end,
                    ExecuteJavascript=function(self,code) self.js=code end}, {__index=function() return noOp end})
            end
            StaticFindObject=widget
            StaticConstructObject=widget
            FName=function(name) return name end
            EObjectFlags={RF_Transient=0}
            menu={serial=0,_object=widget}
            service={actions={a={quick=true,label=[[A </script> & "quoted"]],quickStyle={text="PM"}}},
                actionOrder={"a"},modelRevision=1,wheelLayout={slots={"a"},colors={},size=8,confirm="click",revision=1}}
            View=assert(loadfile(view_path))()
            mount=function(options) return View.new(menu,{tree=widget(),pc=widget()},widget(),service,options) end
            function labelTitle(v,boxes)
                return string.format("CKH|%.2f|%.2f|140|51.8|%s",v.logicalWidth/2,v.logicalHeight/2,table.concat(boxes,";"))
            end
        ''')

    def test_whole_viewport_directions_hole_and_screen_edge(self):
        self.lua.execute('''
            local v=mount({scale=.5})
            assert(v.width==440 and v.height==154)
            for _,n in ipairs({4,8,12}) do
                service.wheelLayout.size=n
                for i=1,n do
                    local a=2*math.pi*(i-1)/n
                    assert(v:hit(50*math.sin(a),-50*math.cos(a))==i)
                end
            end
            assert(v:hit(0,0)==0 and v:hit(0,25)==0 and v:hit(0,71)==7)
            assert(v:hit(-220,0)==10 and v:hit(220,0)==4 and v:hit(221,0)==nil)
        ''')

    def test_full_height_and_aspect_safe_viewport(self):
        self.lua.execute('''
            for _,resolution in ipairs({{1920,1080},{1920,1200},{3440,1440},{1280,1024},{360,800}}) do
                local w,h=table.unpack(resolution)
                local v=mount(View.viewport(w,h))
                assert(math.abs(v.width-w)<.001 and math.abs(v.height-h)<.001)
                local tall=(v.radius+13)*v.scale
                assert(tall<=h/2 and v.logicalWidth>=470-.001)
                if w/h >= 1.6 then assert(math.abs(tall+v.scale-h/2)<.001) end
                assert(v:hit(w/2,0)==3 and v:hit(0,-h/2)==1)
                assert(v:hit(0,0)==0 and v:hit(w/2+1,0)==nil)
            end
        ''')

    def test_native_pointer_prioritizes_only_measured_label(self):
        self.lua.execute('''
            local v=mount({width=880,height=308,scale=2})
            for i=1,8 do service.wheelLayout.slots[i]="mod"..i end
            local boxes={"100,860,1000,1100","7800,860,8700,1100","7800,1200,8700,1300","7800,1600,8700,1700",
                "7800,2000,8700,2100","100,2000,1000,2100","100,1600,1000,1700","100,1200,1000,1300"}
            v.browser.title=labelTitle(v,boxes)
            v:pump()
            assert(v.boardRadius==140 and #v.labelRects==8)
            local function hitAt(x,y,mode) return v:hit((x-440)*2,(y-154)*2,mode) end
            assert(hitAt(50,98,"sector")==7 and hitAt(50,98,"labels")==1)
            assert(hitAt(830,98,"labels")==2 and hitAt(830,120,"labels")==3)
            assert(hitAt(440,154,"labels")==0)
            boxes[1]="2000,860,2500,1100";v.browser.title=labelTitle(v,boxes)
            v:pump()
            assert(hitAt(50,98,"labels")==7 and hitAt(225,98,"labels")==1)
        ''')

    def test_reject_transient_cef_bounds_then_accept_complete_layout(self):
        self.lua.execute('''
            local v=mount({width=492.8,height=308})
            service.wheelLayout.size=4
            for i=1,4 do service.wheelLayout.slots[i]="mod"..i end
            local boxes={"53,118,874,448","4050,118,4938,448","4050,2600,4938,2810","-20,2600,874,2810"}
            local validTitle=labelTitle(v,boxes)
            local bad={"-2303,-2215,5733,288", boxes[2],boxes[3],boxes[4]}
            for _,report in ipairs({"CKP",labelTitle(v,bad),labelTitle(v,{boxes[1],boxes[2]}),
                labelTitle(v,{boxes[1],boxes[2],boxes[3],boxes[2]})}) do
                v.browser.title=report;v:pump();v:pump()
                assert(not v.boardRadius and not v.labelRects and rawget(v.browser,"html")==nil)
            end
            v.browser.title=validTitle;v:pump()
            assert(v.boardRadius==140 and #v.labelRects==4)
            assert(v.labelRects[2][3]==v.logicalWidth and v.labelRects[4][1]==0)
            assert(v:hit(25-v.logicalWidth/2,20-154,"labels")==1)
            v.browser.title=labelTitle(v,bad);v:pump()
            assert(not v.boardRadius and not v.labelRects)
            assert(v:hit(25-v.logicalWidth/2,20-154,"labels")~=1)
            v.browser.title=validTitle;v:pump()
            assert(v.boardRadius==140 and v:hit(25-v.logicalWidth/2,20-154,"labels")==1)
        ''')

    def test_sparse_labels_stay_at_assigned_indices_and_empty_wheel_becomes_ready(self):
        self.lua.execute('''
            local v=mount({width=880,height=308})
            local layout=service.wheelLayout
            for _,n in ipairs({4,8,12}) do
                local reserved=n//2+1
                layout.size,layout.slots=n,{[reserved]="offline",[n]="a"}
                layout.revision=layout.revision+1
                local boxes={}
                for i=1,n do boxes[i]="-" end
                boxes[reserved]="7800,2000,8700,2100";boxes[n]="100,1200,1000,1300"
                v.browser.title=labelTitle(v,boxes);v:pump()
                assert(v.boardRadius==140 and v.labelRects[1]==nil and v.labelRects[reserved] and v.labelRects[n])
                assert(v:hit(50-440,125-154,"labels")==n)
                assert(v:hit(830-440,205-154,"labels")==reserved)
                layout.slots={};layout.revision=layout.revision+1
                v:pump();assert(not v.boardRadius and not v.labelRects)
                boxes[reserved],boxes[n]="-","-"
                v.browser.title=labelTitle(v,boxes);v:pump()
                assert(v.boardRadius==140 and next(v.labelRects)==nil)
                layout.slots[n]="a";layout.revision=layout.revision+1
                v:pump();assert(not v.boardRadius and not v.labelRects)
                boxes[n]="100,1200,1000,1300"
                v.browser.title=labelTitle(v,boxes);v:pump()
                assert(v.boardRadius==140 and v:hit(50-440,125-154,"labels")==n)
            end
        ''')

    def test_empty_cell_renders_neutrally_and_regains_its_color_when_assigned(self):
        browser = chromium_binary()
        if not browser:
            self.skipTest("Rendering computed SVG fills requires Chrome, Chromium, or Edge")
        self.lua.execute('service.wheelLayout.size=12; service.wheelLayout.colors[10]="#353A53"')
        for mode in ("hud", "settings"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                self.lua.globals().render_mode = mode
                page, occupied, cleared = self.lua.execute('''
                    local layout=service.wheelLayout
                    local v=mount({mode=render_mode,width=932,height=780})
                    v:pump()
                    layout.slots[10],layout.slots[1]=layout.slots[1],nil
                    local occupied=v:_model()
                    layout.slots[1],layout.slots[10]=layout.slots[10],nil
                    return v.browser.html,occupied,v:_model()
                ''')
                probe = """
                    const cell=i=>document.querySelector('.ck-wheel [data-cell="'+i+'"]');
                    const fill=i=>getComputedStyle(cell(i)).fill;
                    const colors=[fill(10),fill(11)];
                    window.ckWheelUpdate(OCCUPIED);
                    colors.push(fill(10));
                    window.ckWheelUpdate(CLEARED);
                    colors.push(fill(10));
                    if (document.getElementById('ck-frame').dataset.mode==='settings') {
                        cell(10).dispatchEvent(new MouseEvent('click',{bubbles:true}));
                        colors.push(document.getElementById('ck-custom-color').value);
                    }
                    document.getElementById('test-fills').textContent=JSON.stringify(colors);
                """.replace("OCCUPIED", occupied).replace("CLEARED", cleared)
                document = Path(directory, "wheel.html")
                document.write_text(page.replace("</body>", '<output id="test-fills"></output><script>'
                                                 + probe + "</script></body>"), encoding="utf-8")
                result = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                                         "--user-data-dir=" + str(Path(directory, "profile")), "--dump-dom",
                                         document.as_uri()], capture_output=True, check=True, timeout=30)
                output = re.search(rb'<output id="test-fills">([^<]*)</output>', result.stdout)
                self.assertTrue(output and output[1], "The wheel did not report computed SVG fills")
                neutral = "rgb(33, 50, 56)"
                expected = [neutral, neutral, "rgb(53, 58, 83)", neutral]
                if mode == "settings":
                    expected.append("#353A53")
                self.assertEqual(json.loads(output[1]), expected)

    def test_local_document_and_command_ack(self):
        self.lua.execute('''
            v=mount({mode="settings",width=932,height=780})
            service.wheelLayout.revision=42
            v:pump()
            assert(v.browser.html:find('"revision":42',1,true))
            assert(not v.browser.html:find("A </script>",1,true))
            assert(v.browser.html:find('<b>4 slots</b>',1,true) and v.browser.html:find('window.ckSettingsMount=',1,true))
            assert(not v.browser.html:find('/*__CK_',1,true))
            v.browser.title="CKW|466|330|140|1|1|color|8%2F2|%23AABBCC"
            local name,arg,value=v:pollCommand()
            assert(name=="color" and arg=="8/2" and value=="#AABBCC")
            assert(v.editing and v.browser.js=="window.ckWheelAck(1)")
            assert(v:pollCommand()==nil)
            v.browser.title="CKW|466|330|140|0|0|||"
            v:select(4);v:pump()
            assert(not v.editing and v.browser.js=="window.ckWheelSelect(4)")
            v:destroy()
            assert(v.browser==nil)
        ''')

    def test_theme_follows_hud_and_editor_without_replacing_slot_colors(self):
        for mode in ("hud", "settings"):
            self.lua.globals().mode = mode
            self.lua.execute("""
                service.theme="ocean"
                service.wheelLayout.colors={}
                service.actions.a.quickStyle={text="PM"}
                v=mount({mode=mode,width=932,height=780})
            """)
            model = json.loads(self.lua.eval("v:_model()"))
            self.assertEqual(model["theme"], "ocean")
            self.assertEqual(model["slots"][0]["fill"], "#132b47")
            self.lua.execute('service.actions.a.quickStyle.foreground="#FFAACC"; service.wheelLayout.colors[1]="#563412"')
            slot = json.loads(self.lua.eval("v:_model()"))["slots"][0]
            self.assertEqual((slot["ink"],slot["fill"]), ("#FFAACC","#563412"))

    def test_settings_tray_uses_action_appearance_and_active_wheel_revision(self):
        self.lua.execute('''
            v=mount({mode="settings",width=932,height=780})
            service.actions.a.quickStyle.background="#112233"
            service.actions.a.quickStyle.foreground="#FFEEDD"
            service.wheelLayout.colors[1]="#ABCDEF"
            service.wheelLayout.revision=8
        ''')
        model = json.loads(self.lua.eval('v:_model()'))
        self.assertEqual(model["revision"], 8)
        self.assertEqual(model["slots"][0]["fill"], "#ABCDEF")
        self.assertEqual(model["catalog"], [{
            "id": "a", "label": 'A </script> & "quoted"', "text": "PM",
            "fill": "#112233", "ink": "#FFEEDD", "line": "#8f979f", "icon": None, "useIcon": False,
        }])

    def test_author_texture_uses_same_marker_and_hides_under_editor(self):
        self.lua.execute('''
            local original=StaticFindObject
            local texture={IsValid=function() return true end,IsA=function(_,path) return path=="/Script/Engine.Texture2D" end}
            StaticFindObject=function(path) return path=="/Game/UI/Art.Art" and texture or original(path) end
            local make=menu._object
            menu._object=function(menu,state,name)
                local w=make()
                function w:SetVisibility(value) self.visibility=value end
                function w:SetRenderOpacity(value) self.opacity=value end
                function w:SetBrushFromTexture(value) self.texture=value end
                function w:AddChildToCanvas()
                    local s=make()
                    function s:SetPosition(p) self.position=p end
                    return s
                end
                return w
            end
            local appearance=service.actions.a.quickStyle
            appearance.icon="/Game/UI/Art.Art"
            local trayID="demo/spare"
            service.actions[trayID]={quick=true,label="Spare",quickStyle={icon=appearance.icon,text="SP"}}
            table.insert(service.actionOrder,trayID)
            service.actions.b={quick=true,label="B",quickStyle={icon=appearance.icon,text="B"}}
            service.wheelLayout.slots[2]="b"
            local v=mount({mode="settings",width=932,height=710})
            v:pump()
            assert(v.browser.html:find('"useIcon":true',1,true))
            v.browser.title="CKW|466|330|140|0|0|||";v:pump()
            local icon=v.icons[1]
            assert(icon.image.texture==texture and icon.image.visibility==3)
            assert(icon.slot.position.X==466 and math.abs(icon.slot.position.Y-(330-140*.716))<.001)
            local base="CKW|466|330|140|0|0|||"
            v.browser.title=base.."|1|2|a";v:pump()
            assert(icon.image.opacity==.32 and v.icons[2].image.visibility==1)
            assert(v.icons[0].image.texture==texture and v.icons[0].image.visibility==3 and v.icons[0].image.opacity==1)
            assert(v.icons[0].slot.position.X>466 and v.icons[0].slot.position.Y<330)
            v.browser.title=base.."|1|3|a";v:pump()
            assert(v.icons[2].image.visibility==3 and math.abs(v.icons[0].slot.position.Y-330)<.001)
            v.browser.title=base.."|1|0|a";v:pump()
            assert(icon.image.opacity==.32 and v.icons[0].image.visibility==1)
            v.browser.title=base.."|0|1|demo%2Fspare";v:pump()
            assert(icon.image.visibility==1 and v.icons[0].slot.position.X==466 and v.icons[0].image.opacity==1)
            v.browser.title=base.."|1|2|stale";v:pump()
            assert(not v.icons[0] and icon.image.visibility==3 and icon.image.opacity==1 and v.icons[2].image.visibility==3)
            v.browser.title="CKW|466|330|140|0|7|select|8%2F2||1|2|a"
            local name,arg=v:pollCommand()
            assert(name=="select" and arg=="8/2" and v.browser.js=="window.ckWheelAck(7)")
            v.browser.title="CKW|466|330|140|1|0|||";v:pump()
            assert(icon.image.visibility==1 and not v.icons[0])
            appearance.icon=nil;v:update();v:pump()
            assert(not v.icons[1] and v.browser.js:find('"useIcon":false',1,true))
        ''')
