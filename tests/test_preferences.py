import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
import unittest

from test_prototype import CLIENT, ROOT, Engine


SCHEMA = '''
    api = assert(sdk.connect({modId="test.preferences", modVersion="1.0.0"}))
    spec = {
        label = "Sample",
        fields = {
            {id="enabled", label="Enabled", type="boolean", default=true, legacyAction="enabled"},
            {id="number", label="Number", type="number", default=1.25, min=0, max=2, step=0.25},
            {id="text", label="Text", type="string", default="sample"},
            {id="mode", label="Mode", type="enum", default="auto",
                options={{id="auto", label="Auto"},{id="manual", label="Manual"}}},
        },
    }
'''


class PreferencesTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "CaretakerKit/mods/test.preferences/general.json"

    def consumer(self):
        lua = self.engine.sandbox()
        lua.globals().profile = str(self.root)
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute('os.getenv = function(name) if name == "LOCALAPPDATA" then return profile end end')
        lua.execute(SCHEMA)
        return lua

    def test_local_defaults_saved_values_and_restart_without_host(self):
        lua = self.consumer()
        lua.execute('''
            prefs = assert(api.settings.define("general",spec))
            assert(prefs:get("enabled") == true)
            assert(prefs:get("number") == 1.25)
            assert(prefs:get("text") == "sample")
            assert(prefs:get("mode") == "auto")
        ''')
        self.assertFalse((self.root / "CaretakerKit").exists())
        lua.execute(r'''
            assert(prefs:apply({enabled=false, number=0, text="雪 \" , : % \\", mode="manual"}))
            assert(prefs:set("text", ""))
            assert(not prefs:set("number", 0.2))
            api:disconnect()
        ''')
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")),
                         {"schemaVersion": 1, "enabled": False, "number": 0, "text": "", "mode": "manual"})
        lua = self.consumer()
        lua.execute('''
            prefs = assert(api.settings.define("general",spec))
            local enabled, status = prefs:get("enabled")
            assert(status == "ready" and enabled == false)
            assert(prefs:get("number") == 0)
            assert(prefs:get("text") == "")
            assert(prefs:get("mode") == "manual")
        ''')

    def test_future_or_invalid_document_stays_intact_and_missing_target_recovers(self):
        self.path.parent.mkdir(parents=True)
        for text, reason in [
            ('{"schemaVersion":2,"enabled":false}', "settings_schema_version"),
            ('{"schemaVersion":1,"enabled":"false"}', "settings_invalid_value"),
            ('{"schemaVersion":1,"enabled":tru}', "settings_invalid_file"),
        ]:
            with self.subTest(reason=reason):
                self.path.write_text(text, encoding="utf-8")
                lua = self.consumer()
                lua.execute('prefs = assert(api.settings.define("general",spec))')
                self.assertEqual(lua.eval('function() return prefs:get("enabled") end')(), (True, reason))
                self.assertEqual(lua.eval('function() return prefs:set("enabled", false) end')(), (None, reason))
                self.assertEqual(self.path.read_text(encoding="utf-8"), text)
        self.path.unlink()
        previous = r'{"schemaVersion":1,"enabled":false,"future":"\uD83D\uDE00","unknown":null,"large":18446744073709551615}'
        Path(str(self.path) + ".bak").write_text(previous, encoding="utf-8")
        lua = self.consumer()
        lua.execute('''
            prefs = assert(api.settings.define("general",spec))
            assert(prefs:get("enabled") == false)
            assert(prefs:set("number",0.75))
        ''')
        document = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((document["future"], document["unknown"], document["number"]), ("😀", None, 0.75))
        self.assertEqual(document["large"], 18446744073709551615)

    def test_typed_domains_and_an_existing_off_grid_value(self):
        lua = self.consumer()
        lua.execute('''
            local saved = {radius=37.25}
            local writes = 0
            local group = assert(api.settings.define("typed",{label="Typed",storage={
                read=function() return saved end,
                apply=function(delta)
                    writes=writes+1
                    for k,v in pairs(delta) do saved[k]=v end
                    return true
                end}, fields={
                    {id="radius",label="Radius",valueType="integer",default=35,
                     domain={kind="choices",values={35,40,45,50}},ui={widget="slider"},
                     acceptStored=function(n) return n>=35 and n<=50 end},
                    {id="amount",label="Amount",valueType="number",default=0.25,
                     domain={kind="range",min=0.25,max=3,step=0.5},ui={widget="slider"}},
                    {id="letters",label="Letters",valueType="string",multiple=true,default={},
                     domain={kind="choices",values={"a","b","c"}},ui={widget="checkboxes"}},
                    {id="name",label="Name",valueType="string",default="Hi",
                     validate=function(v) return #v>=2,"Too short" end}},
                validate=function(v) return not (v.radius==50 and v.amount==0.75),"Too far" end}))
            assert(group:get("radius")==37.25)
            assert(group:set("letters",{"c","a"}))
            assert(table.concat(group:get("letters"),",")=="a,c" and saved.radius==37.25)
            assert(not group:set("letters",{"b","b"}))
            assert(not group:set("amount",0.5))
            assert(not group:set("radius",39))
            assert(not group:set("radius",40.5))
            local ok,reason=group:set("name","A")
            assert(not ok and reason=="Too short")
            ok,reason=group:apply({radius=50,amount=0.75})
            assert(not ok and reason=="Too far" and writes==1)
            assert(group:set("radius",45) and saved.radius==45)
        ''')

    def test_paged_localized_choices_and_draft_language_use_the_host_protocol(self):
        host = self.engine.host(features="settings.1.define,settings.2.fields,actions.1.register")
        lua = self.consumer()
        lua.execute('''
            local lang = assert(api.i18n.define({sourceLocale="fr",gameLanguage=function() return "ru_RU" end,
                catalogs={en={missing="English fallback"},ru={mode="Russian",help="Help RU"},
                         fr={mode="French",help="Help FR",source="Source fallback"}},
                picker={bind="general.language",widget="segments"}}))
            assert(lang:text("missing")=="English fallback" and lang:text("source")=="Source fallback")
            local values = {}
            for i=1,157 do values[i]={id="item"..i,label="Choice "..i} end
            prefs = assert(api.settings.define("general",{label="General",storage="session",fields={
                {id="mode",valueType="string",default="item150",label=lang:key("mode"),description=lang:key("help"),
                 domain={kind="choices",values=values},ui={widget="select"}}}}))
            assert(api.actions.register("open",{label=lang:key("mode"),run=function() end}))
        ''')
        self.engine.ticks()
        host.execute('''
            local entry = service.clients["test.preferences"]
            local g = assert(entry.settings.general)
            assert(#g.byId.mode.options==157 and g.byId.mode.options[157].id=="item157")
            assert(g.byId.mode.label=="Russian" and g.byId.language.language=="1")
            assert(service:previewLanguage(entry.id,g.id,"language",entry.owner.."."..g.gen.."."..g.revision,"fr",
                function(status,groups,actions)
                    result=status
                    if groups then projected=groups.general.byId.mode; action=actions["a.open"] end
                end))
        ''')
        self.engine.ticks()
        self.assertEqual(host.globals().result, "ok")
        host.execute('assert(projected.label=="French" and projected.description=="Help FR" and #projected.options==157 and action=="French")')
        lua.execute('assert(prefs:get("language")=="auto" and prefs:get("mode")=="item150")')
        host.execute('assert(service.clients["test.preferences"].settings.general.byId.mode.label=="Russian")')
        lua.execute('assert(prefs:set("language","fr"))')
        self.engine.ticks()
        host.execute('assert(service.clients["test.preferences"].settings.general.byId.mode.description=="Help FR")')

    def test_large_group_can_negotiate_paging_from_its_first_advertisement(self):
        host = self.engine.host(features="settings.1.define,settings.2.fields")
        lua = self.consumer()
        lua.execute('''
            local fields,options={},{}
            for i=1,12 do options[i]={id="id"..i,label=string.rep("x",150)..i} end
            for i=1,24 do fields[i]={id="f"..i,label="Field "..i,type="enum",default="id1",options=options} end
            prefs=assert(api.settings.define("many",{label="Many",storage="session",fields=fields}))
        ''')
        self.engine.ticks()
        host.execute('''
            local g=service.clients["test.preferences"].settings.many
            assert(#g.fields==24 and #g.fields[24].options==12)
            part="preferences/test.preferences/many/f24/1"
            assert(service.wire.read(part).owner)
        ''')
        lua.execute("assert(prefs:unregister())")
        self.engine.ticks()
        host.execute('assert(not service.wire.read(part).owner and not service.clients["test.preferences"].settings.many)')

    def test_always_visible_is_an_optional_boolean_on_the_wire(self):
        host = self.engine.host(features="settings.1.define,settings.2.fields")
        lua = self.consumer()
        lua.execute('''
            spec.fields[1].tags = {"debug"}
            spec.fields[1].alwaysVisible = "false"
            assert(not api.settings.define("bad",spec))
            spec.fields[1].alwaysVisible = true
            spec.storage = "session"
            assert(api.settings.define("general",spec))
        ''')
        self.engine.ticks()
        host.execute('''
            local fields=service.clients["test.preferences"].settings.general.byId
            assert(fields.enabled.alwaysVisible=="1" and fields.enabled.tags=="debug")
            assert(fields.number.alwaysVisible==nil)
        ''')

    SLIDER = '''
        function slider(ui, domain)
            return {label="Cabinet",storage="session",fields={{id="capacity",label="Capacity",valueType="integer",default=300,
                domain=domain or {kind="range",min=50,max=3000},ui=ui}}}
        end
        stops = {50,300,500,1000,3000}
    '''

    def test_slider_stops_and_typed_values_reach_a_capable_host(self):
        host = self.engine.host(features="settings.1.define,settings.2.fields,settings.2.sliderInput")
        lua = self.consumer()
        lua.execute(self.SLIDER + 'prefs=assert(api.settings.define("cabinet",slider({widget="slider",stops=stops,editable=true})))')
        self.engine.ticks()
        host.execute('''
            field=service.clients["test.preferences"].settings.cabinet.byId.capacity
            assert(field.widget=="slider" and field.stops=="50,300,500,1000,3000" and field.editable=="1")
        ''')
        # Stops guide the slider. The domain still accepts everything between them.
        lua.execute('''
            assert(prefs:set("capacity",750) and prefs:get("capacity")==750)
            assert(not prefs:set("capacity",750.5) and not prefs:set("capacity",3001))
        ''')

    def test_slider_with_typed_values_is_a_number_input_on_older_hosts(self):
        for features, widget in (("settings.1.define,settings.2.fields", "input"), ("settings.1.define", None)):
            with self.subTest(features=features):
                self.engine = Engine()
                host = self.engine.host(features=features)
                lua = self.consumer()
                lua.execute(self.SLIDER + 'prefs=assert(api.settings.define("cabinet",slider({widget="slider",stops=stops,editable=true})))')
                self.engine.ticks()
                host.execute('entry=service.clients["test.preferences"]; field=entry.settings.cabinet.byId.capacity')
                self.assertEqual(host.eval("field.widget"), widget)
                host.execute('''
                    assert(field.type=="number" and field.min=="50" and field.max=="3000")
                    assert(field.stops==nil and field.editable==nil and entry.requested["settings.2.sliderInput"])
                ''')

    def test_slider_options_reject_invalid_declarations(self):
        lua = self.consumer()
        lua.execute(self.SLIDER + '''
            local many={}
            for i=1,33 do many[i]=49+i end
            many[33]=3000
            local bad={
                {widget="slider",editable="yes"}, {widget="input",editable=true}, {stops=stops}, {widget="slider",stops=50},
                {widget="slider",stops={50}}, {widget="slider",stops={50,500}}, {widget="slider",stops={100,3000}},
                {widget="slider",stops={50,500,300,3000}}, {widget="slider",stops={50,50,3000}},
                {widget="slider",stops={50,100.5,3000}}, {widget="slider",stops={50,"100",3000}}, {widget="slider",stops=many},
            }
            for i,ui in ipairs(bad) do
                local group,reason=api.settings.define("bad",slider(ui))
                assert(not group and reason=="invalid_settings_widget",i)
            end
            local group,reason=api.settings.define("bad",slider({widget="slider",editable=true},{kind="choices",values={100,300}}))
            assert(not group and reason=="invalid_settings_widget")
            assert(api.settings.define("plain",slider({widget="slider",editable=true})))
            assert(api.settings.define("stops",slider({widget="slider",stops=stops})))
        ''')

    def test_hidden_language_picker_falls_back_to_mod_source(self):
        lua = self.consumer()
        lua.execute('''
            local L=assert(api.i18n.define({sourceLocale="de",picker=false,catalogs={de={a="Deutsch"},fr={a="Français"}},
                gameLanguage=function() return "ja-JP" end}))
            assert(L:key("a").resolve()=="Deutsch" and L.group==nil)
        ''')

    def test_retry_reads_the_provider_and_never_invokes_its_writer(self):
        host = self.engine.host(features="settings.1.define")
        lua = self.consumer()
        lua.execute('''
            saves, reads = 0, 0
            spec.storage = {
                read=function()
                    reads=reads+1
                    if broken then error("private path") end
                    if not recovered then return nil,"settings_read_failed" end
                    return {text="recovered"}
                end,
                apply=function() saves=saves+1; return true end
            }
            prefs=assert(api.settings.define("general",spec))
        ''')
        self.engine.ticks()
        host.execute('''
            function retry()
                local g=service.clients["test.preferences"].settings.general
                return service:refreshSettings(g.fullId,table.concat({g.client.owner,g.gen,g.revision},"."),
                    function(status) reply=status end)
            end
            assert(not service:refreshSettings("test.preferences/general","0.0.0",function() end))
            assert(retry())
        ''')
        self.engine.ticks()
        self.assertEqual(host.globals().reply,"settings_read_failed")
        lua.execute("broken=true")
        host.execute("assert(retry())")
        self.engine.ticks()
        self.assertEqual(host.globals().reply,"settings_provider_error")
        host.execute("assert(retry())")
        lua.execute("broken=false; recovered=true")
        self.engine.ticks()
        self.assertEqual(host.globals().reply,"ok")
        self.assertEqual(lua.eval('prefs:get("text")'),("recovered","ready"))
        self.assertEqual(lua.globals().saves,0)

    def test_stop_blocks_group_reads_until_retry_while_sibling_keeps_polling(self):
        host = self.engine.host(features="settings.1.define,settings.2.pausePolling")
        lua = self.consumer()
        lua.execute('''
            reads, siblingReads = 0, 0
            spec.storage = { read=function()
                reads=reads+1
                if recovered then return {text="new value"} end
                return nil,"settings_waiting_account"
            end, apply=function() error("unexpected write") end }
            prefs = assert(api.settings.define("general",spec))
            spec.storage = { read=function() siblingReads=siblingReads+1; return {} end,
                apply=function() error("unexpected write") end }
            sibling = assert(api.settings.define("sibling",spec))
        ''')
        self.engine.ticks()
        host.execute('''
            function command(method,id)
                local g=service.clients["test.preferences"].settings[id]
                return method(service,g.fullId,table.concat({g.client.owner,g.gen,g.revision},"."),
                    function(status) reply=status end)
            end
            assert(not command(service.pauseSettings,"sibling"))
            assert(command(service.pauseSettings,"general"))
        ''')
        self.engine.ticks()
        self.assertEqual(host.globals().reply, "ok")
        paused_at, sibling_at = lua.eval("reads,siblingReads")
        lua.execute('assert(prefs:isPollingPaused() and not sibling:isPollingPaused()); recovered=true; prefs:reload()')
        for _ in range(3):
            self.engine.now += 1
            self.engine.ticks()
        self.assertEqual(lua.globals().reads, paused_at)
        self.assertGreater(lua.globals().siblingReads, sibling_at)
        self.assertEqual(lua.eval('select(2,prefs:get("text"))'), "settings_polling_paused")
        host.execute('assert(command(service.refreshSettings,"general"))')
        self.engine.ticks()
        self.assertEqual(lua.eval('prefs:get("text")'), ("new value", "ready"))
        self.assertGreater(lua.globals().reads, paused_at)
        resumed_at = lua.globals().reads
        self.engine.now += 1
        self.engine.ticks()
        self.assertGreater(lua.globals().reads, resumed_at)

    def test_group_migrates_primary_and_backup_without_changing_bytes(self):
        old = self.root / "CaretakerKit-test.preferences~~general.json"
        primary = b'{"schemaVersion":1,"enabled":false,"unknown":null}\r\n'
        backup = b'{"schemaVersion":1,"enabled":true}'
        old.write_bytes(primary)
        old.with_suffix(".json.bak").write_bytes(backup)
        lua = self.consumer()
        lua.execute('prefs = assert(api.settings.define("general",spec)); assert(prefs:get("enabled") == false)')
        self.assertEqual(self.path.read_bytes(), primary)
        self.assertEqual(self.path.with_suffix(".json.bak").read_bytes(), backup)
        self.assertFalse(old.exists())
        self.assertFalse(old.with_suffix(".json.bak").exists())

    def test_new_backup_wins_over_a_divergent_old_primary(self):
        old = self.root / "CaretakerKit-test.preferences~~general.json"
        old.write_bytes(b'{"schemaVersion":1,"enabled":true}')
        self.path.parent.mkdir(parents=True)
        self.path.with_suffix(".json.bak").write_bytes(b'{"schemaVersion":1,"enabled":false}')
        lua = self.consumer()
        lua.execute('prefs = assert(api.settings.define("general",spec)); assert(prefs:get("enabled") == false)')
        self.assertTrue(old.is_file())
        self.assertFalse(self.path.exists())

    def test_migration_retries_an_interrupted_backup_move(self):
        old = self.root / "CaretakerKit-test.preferences~~general.json.bak"
        old.write_bytes(b'{"schemaVersion":1,"enabled":false}')
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b'{"schemaVersion":1,"enabled":true}')
        lua = self.consumer()
        lua.execute('prefs = assert(api.settings.define("general",spec)); assert(prefs:get("enabled") == true)')
        self.assertFalse(old.exists())
        self.assertEqual(self.path.with_suffix(".json.bak").read_bytes(), b'{"schemaVersion":1,"enabled":false}')

    def test_path_components_distinguish_case_reserved_names_and_trailing_dots(self):
        lua = self.consumer()
        for mod in ("con", "Con", "nul.txt", "trailing.", "regular", "a" * 64, "A" * 64):
            lua.globals().testId = mod
            lua.execute('''local m = assert(sdk.connect({modId=testId,modVersion="1.0.0"}))
                local g = assert(m.settings.define("aux",spec))
                assert(g:set("text",testId))''')
        paths = list((self.root / "CaretakerKit/mods").glob("*/*.json"))
        self.assertEqual({json.loads(path.read_bytes())["text"] for path in paths},
                         {"con", "Con", "nul.txt", "trailing.", "regular", "a" * 64, "A" * 64})

    def test_invalid_old_backup_does_not_block_the_migrated_primary(self):
        backup = self.root / "CaretakerKit-test.preferences~~general.json.bak"
        backup.write_bytes(b"damaged")
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b'{"schemaVersion":1,"enabled":false}')
        lua = self.consumer()
        lua.execute('prefs = assert(api.settings.define("general",spec))')
        self.assertEqual(lua.eval('prefs:get("enabled")'), (False, "ready"))
        self.assertEqual(backup.read_bytes(), b"damaged")

    def test_profile_with_no_representable_alias_reports_the_path_error(self):
        lua = self.consumer()
        lua.globals().profile = str(self.root / "profile-?")
        lua.execute('io.popen = function() return nil end; prefs = assert(api.settings.define("general",spec))')
        self.assertEqual(lua.eval('prefs:get("enabled")'), (True, "settings_path_unavailable"))
        self.assertEqual(lua.eval('prefs:set("enabled",false)'), (None, "settings_path_unavailable"))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_locked_writer_keeps_current_data_and_reclaims_stale_ticket(self):
        if sys.platform != "win32":
            self.skipTest("Windows file sharing")
        lua = self.consumer()
        lua.execute('prefs = assert(api.settings.define("general",spec)); assert(prefs:set("text","before"))')
        held = self.path.with_suffix(".json.lock")
        held.write_bytes(b"interrupted")
        with held.open("rb"):
            self.assertEqual(lua.eval('function() return prefs:set("text","after") end')(),
                             (None, "settings_conflict"))
            self.assertEqual(json.loads(self.path.read_bytes())["text"], "before")
        lua.execute('assert(prefs:set("text","after"))')
        self.assertFalse(held.exists())
        self.assertEqual(json.loads(self.path.read_bytes())["text"], "after")

    def test_file_write_failure_keeps_saved_value(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('{"schemaVersion":1,"number":1}', encoding="utf-8")
        Path(str(self.path) + ".tmp").mkdir()
        lua = self.consumer()
        lua.execute('''
            prefs = assert(api.settings.define("general",spec))
            local saved, reason = prefs:set("number", 2)
            assert(not saved and reason == "settings_write_failed")
            assert(prefs:get("number") == 1)
        ''')
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["number"], 1)

    def test_provider_through_browser_model_and_single_apply(self):
        host = self.engine.host(features="actions.1.register,settings.1.define")
        lua = self.consumer()
        lua.execute('''
            values, saves, notices = {enabled=false, number=0, text="", mode="auto"}, 0, 0
            spec.storage = {
                read = function() return values end,
                apply = function(changes)
                    saves = saves + 1
                    for key, value in pairs(changes) do values[key] = value end
                    return true
                end,
            }
            assert(api.actions.register("enabled", {label="Old action", run=function() error("legacy action") end}))
            prefs = assert(api.settings.define("general",spec))
            assert(prefs:onChanged(function() notices = notices + 1 end))
        ''')
        host.globals().viewClass = host.execute(
            (ROOT / "src/CaretakerKit/Scripts/caretakerkit/mod_settings.lua").read_text(encoding="utf-8")
        )
        host.execute('''
            browser = {ExecuteJavascript=function(_,script) lastScript=script end, IsValid=function() return true end}
            view = setmetatable({browser=browser},viewClass)
            screen = {name="pause", modsView=view}
            menu = {service=service, _close=function() closed=true end}
        ''')
        self.engine.ticks()
        model = self.browser_model(host)
        group = model["preferences"][0]
        self.assertTrue(model["actions"][0]["replaced"])
        self.assertFalse(group["fields"][0]["value"])
        self.assertEqual([f["value"] for f in group["fields"]], [False, 0, "", "auto"])
        version = group["version"]
        desired = "雪 %20 | : , '"
        changes = ",".join(f"test.preferences/general/{field}:{version}:{quote(value, safe='')}"
                           for field, value in (("enabled", "true"), ("text", desired), ("mode", "manual")))
        host.globals().draft = changes
        host.execute("view:apply(menu,screen,1,draft); view:applyNext(menu,screen)")
        self.engine.ticks()
        host.execute("view:applyNext(menu,screen); view:applyNext(menu,screen)")
        self.assertTrue(host.globals().closed)
        self.assertEqual(lua.eval("values.text"), desired)
        self.assertEqual(lua.eval("saves"), 1)
        self.assertEqual(lua.eval("notices"), 1)
        host.execute("view:apply(menu,screen,2,draft)")
        self.assertIn('ckModsResult(2,false', host.globals().lastScript)
        self.assertEqual(lua.eval("saves"), 1)

    def test_provider_conflict_between_client_publications(self):
        host = self.engine.host(features="settings.1.define")
        lua = self.consumer()
        lua.execute('''
            values, saves = {}, 0
            spec.storage = {
                read = function() return values end,
                apply = function() saves = saves + 1; return true end,
            }
            prefs = assert(api.settings.define("general",spec))
        ''')
        self.engine.ticks()
        host.execute('''
            local client = service.clients["test.preferences"]
            local group = client.settings.general
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                { number="0" }, function(status) replied=status end))
        ''')
        lua.execute("values.number=2")
        self.engine.ticks()
        self.assertEqual(host.globals().replied, "settings_conflict")
        self.assertEqual(lua.eval("saves"), 0)

    def test_optional_ini_patches_only_mapped_values_and_preserves_file_structure(self):
        ini_path = self.root / "settings.ini"
        source = (b"\xef\xbb\xbf; title\r\ndebug = OFF ; comment\r\nunknown=0042\r\n"
                  b"[General]\r\ncaption = \"old; value\" # keep\r\nend=stay")
        ini_path.write_bytes(source)
        lua = self.consumer()
        lua.globals().iniPath = str(ini_path)
        lua.globals().ini = lua.execute((ROOT / "sdk/CaretakerKitIni.lua").read_text(encoding="utf-8"))
        lua.execute('''
            local codec = assert(ini.codec({
                enabled = {key="debug", type="boolean"},
                text = {section="General", key="caption"},
                number = {section="Extra", key="multiplier", type="number"},
            }))
            spec.storage = assert(sdk.settingsFile(iniPath, codec))
            prefs = assert(api.settings.define("general", spec))
            assert(prefs:get("enabled") == false and prefs:get("text") == "old; value")
            assert(prefs:apply({enabled=true, text=[[雪; "quoted"]], number=0.75}))
        ''')
        self.assertEqual(ini_path.read_bytes(),
                         (b"\xef\xbb\xbf; title\r\ndebug = ON ; comment\r\nunknown=0042\r\n[General]\r\n"
                          + 'caption = "雪; \\"quoted\\"" # keep\r\n'.encode()
                          + b"end=stay\r\n[Extra]\r\nmultiplier=0.75\r\n"))
        broken = b"debug=ON\r\nDEBUG=OFF\r\n"
        ini_path.write_bytes(broken)
        lua.execute('''
            local ok, reason = prefs:reload()
            assert(not ok and reason == "settings_invalid_file")
            assert(not prefs:set("enabled", false))
        ''')
        self.assertEqual(ini_path.read_bytes(), broken)

    def test_custom_codec_uses_original_file_and_rejects_lossy_encode(self):
        path = self.root / "custom.txt"
        path.write_bytes(b"custom:0")
        lua = self.consumer()
        lua.globals().customPath = str(path)
        lua.execute('''
            spec.storage = assert(sdk.settingsFile(customPath, {
                decode = function(bytes) return {enabled=bytes=="custom:1"}, false end,
                encode = function(changes, doc)
                    assert(doc == false)
                    return misleading and "custom:0" or (changes.enabled and "custom:1" or "custom:0")
                end,
            }))
            prefs = assert(api.settings.define("general",spec))
            misleading = true
            assert(not prefs:set("enabled", true))
        ''')
        self.assertEqual(path.read_bytes(), b"custom:0")
        lua.execute('misleading=false; assert(prefs:set("enabled", true))')
        self.assertEqual(path.read_bytes(), b"custom:1")

    def test_import_preserves_source_and_runs_once_even_with_defaults(self):
        legacy = self.root / "legacy.ini"
        legacy.write_bytes(b"enabled=false\r\nnumber=0\r\ntext=\r\n")
        original = legacy.read_bytes()
        lua = self.consumer()
        lua.globals().legacyPath = str(legacy)
        lua.globals().ini = lua.execute((ROOT / "sdk/CaretakerKitIni.lua").read_text(encoding="utf-8"))
        lua.execute('''
            local codec = assert(ini.codec({enabled={type="boolean"}, number={type="number"}, text={}}))
            local legacy = assert(sdk.settingsFile(legacyPath, codec))
            reads = 0
            spec.importFrom = function()
                reads = reads + 1
                return legacy.read()
            end
            prefs = assert(api.settings.define("general",spec))
            assert(prefs:get("enabled") == false and prefs:get("number") == 0 and prefs:get("text") == "")
            assert(prefs:reload() and reads == 1)
            assert(prefs:set("enabled", true))
            assert(prefs:reload() and reads == 1)
        ''')
        self.assertEqual(legacy.read_bytes(), original)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")),
                         {"schemaVersion": 1, "enabled": True, "number": 0, "text": ""})
        lua = self.consumer()
        lua.execute('''
            spec.importFrom = function() error("must not import again") end
            prefs = assert(api.settings.define("general",spec))
            assert(prefs:get("enabled") == true and prefs:get("number") == 0 and prefs:get("text") == "")
        ''')
        lua = self.consumer()
        lua.execute('''
            reads = 0
            spec.importFrom = function() reads=reads+1; return {enabled=true} end
            prefs = assert(api.settings.define("defaults",spec))
            assert(prefs:reload() and reads == 1)
        ''')
        default_path = self.path.with_name("defaults.json")
        self.assertEqual(json.loads(default_path.read_text(encoding="utf-8"))["enabled"], True)

    def test_invalid_import_never_replaces_a_source_or_existing_target(self):
        lua = self.consumer()
        lua.execute('''
            spec.importFrom = function() return {number=200} end
            prefs = assert(api.settings.define("general",spec))
            local ready, reason = prefs:reload()
            assert(not ready and reason == "settings_import_invalid" and not prefs:set("number",0))
        ''')
        self.assertFalse(self.path.exists())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text('{"schemaVersion":2,"number":1}', encoding="utf-8")
        lua.execute('''
            local ready, reason = prefs:reload()
            assert(not ready and reason == "settings_schema_version")
        ''')
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["schemaVersion"], 2)

    def test_restart_diff_uses_first_ready_values_before_opening_and_survives_reconnect(self):
        host = self.engine.host(features="settings.1.define,settings.2.fields")
        lua = self.consumer()
        lua.execute('''
            spec.fields[1].restart, spec.fields[3].restart = true, true
            values = {enabled=false, text=""}
            spec.storage = {
                read=function() if available then return values end return nil, "settings_loading" end,
                apply=function(changes)
                    if reject then return nil, "settings_write_failed" end
                    for k,v in pairs(changes) do values[k]=v end
                    return true
                end
            }
            prefs = assert(api.settings.define("general", spec))
        ''')
        self.engine.ticks()
        host.execute('''
            local Settings = require("caretakerkit.mod_settings")
            view = setmetatable({browser={ExecuteJavascript=function(_,js) lastScript=js end}},Settings)
            screen,menu = {name="title"},{service=service}
        ''')

        def expect(count):
            self.engine.ticks()
            self.assertEqual(host.eval("service.restartCount"), count)

        self.assertEqual(host.eval("service.restartCount"), 0)
        lua.execute("available=true; assert(prefs:reload())")
        expect(0)
        lua.execute('reject=true; assert(not prefs:set("enabled",true))')
        expect(0)
        lua.execute('reject=false; assert(prefs:apply({enabled=true,text="abc",number=2}))')
        expect(2)
        fields = self.browser_model(host)["preferences"][0]["fields"]
        self.assertEqual([f["restartFrom"] for f in fields], ["false", None, "", None])
        self.assertEqual([f["value"] for f in fields], [True, 2, "abc", "auto"])
        lua.execute('assert(prefs:set("text","def"))')
        expect(2)
        lua.execute('assert(prefs:set("enabled",false))')
        expect(1)
        lua.execute("prefs:unregister()")
        expect(0)
        lua.execute('prefs=assert(api.settings.define("general",spec))')
        expect(1)
        lua.execute('assert(prefs:set("text",""))')
        expect(0)
        lua.execute('assert(prefs:set("text","next run"))')
        expect(1)
        self.engine.stop_host(host)
        host = self.engine.host(features="settings.1.define,settings.2.fields")
        expect(0)
        lua.execute('assert(prefs:set("text",""))')
        expect(1)
        self.assertEqual(host.eval('service.clients["test.preferences"].settings.general.byId.text.restartFrom'), "next run")

    def async_consumer(self, restart=False):
        lua = self.consumer()
        lua.globals().restart = restart
        lua.execute('''
            committed, writes = {}, 0
            spec.fields[2].restart = restart
            spec.async = true
            spec.storage = {
                read = function() return committed end,
                apply = function(changes, _, callback)
                    writes = writes + 1
                    complete, accepted = callback, changes
                    return "pending"
                end,
            }
            prefs = assert(api.settings.define("general",spec))
        ''')
        return lua

    def test_async_waits_for_authoritative_receipt_and_reports_progress_once(self):
        host = self.engine.host(features="settings.1.define,settings.1.async")
        lua = self.async_consumer(restart=True)
        self.engine.ticks()
        self.queue_async(host)
        self.engine.ticks()
        self.assertEqual(host.globals().progressCount, 1)
        self.assertEqual(host.eval("service.restartCount"), 0)
        self.assertIsNone(host.globals().status)
        self.engine.now += 4
        self.engine.ticks()
        self.assertIsNone(host.globals().status)
        lua.execute('''
            assert(prefs:get("number") == 1.25)
            local ok, reason = prefs:set("number", 0)
            assert(not ok and reason == "settings_busy")
            committed.number = accepted.number
            complete(true)
            complete(false, "duplicate")
        ''')
        self.engine.ticks()
        self.assertEqual((host.globals().status, host.globals().progressCount, lua.globals().writes), ("ok", 1, 1))
        self.assertEqual(host.eval('service.clients["test.preferences"].settings.general.byId.number.value'), "0")
        self.assertEqual(host.eval("service.restartCount"), 1)

    def test_async_timeout_does_not_replay_and_old_host_sees_only_sync_settings(self):
        old_host = self.engine.host(features="settings.1.define")
        lua = self.async_consumer()
        self.engine.ticks()
        self.assertIsNone(old_host.eval('service.clients["test.preferences"].settings.general'))
        self.engine.stop_host(old_host)
        host = self.engine.host(features="settings.1.define,settings.1.async")
        self.engine.ticks()
        self.queue_async(host)
        for _ in range(32):
            self.engine.ticks()
            self.engine.now += 1
        self.assertEqual(host.globals().status, "result_unknown")
        lua.execute("committed.number=accepted.number; complete(true)")
        self.engine.ticks()
        self.assertEqual((host.globals().status, lua.globals().writes), ("result_unknown", 1))

    @staticmethod
    def queue_async(host):
        host.execute('''
            progressCount = 0
            local client = service.clients["test.preferences"]
            local group = client.settings.general
            assert(service:applySettings(client.id, group.id, client.owner, group.gen, group.revision,
                {number="0"}, function(result) status=result end, function() progressCount=progressCount+1 end))
        ''')

    @staticmethod
    def browser_model(host):
        host.execute("view:update(menu,screen)")
        return json.loads(host.globals().lastScript.removeprefix("window.ckModsUpdate(")[:-1])


class ScopedPreferencesTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for profile in ("A", "B"):
            (self.root / profile).mkdir()
        self.host = self.engine.host(features="settings.1.define,settings.1.async,settings.1.scoped,settings.2.pausePolling")
        source = ROOT / "src/CaretakerKit/Scripts/caretakerkit"
        self.host.globals().Save = self.host.execute((source / "save_store.lua").read_text(encoding="utf-8"))
        self.host.globals().Files = self.host.execute((source / "save_native.lua").read_text(encoding="utf-8"))
        self.host.globals().root = self.root.as_posix()
        self.host.execute('''

            native = { worldProfiles={}, worlds={}, saves={}, profile="A", count=0, readFile=Files.readFile }
            function native.replaceFile(path, staged, expected)
                local saved, reason = Files.replaceFile(path, staged, expected)
                if saved and path:match("%.profile%.ck$") then
                    native.profileWrites = (native.profileWrites or 0) + 1
                end
                return saved, reason
            end
            native.defaultReplace = native.replaceFile
            function native:context()
                return { key=root.."/"..self.profile, localPrefix=root.."/CaretakerKit."..self.profile,
                    world=self.world, index=0 }
            end
            function native:checkpoint()
                return self.anchor
            end
            function native:readWorld(ctx, scope)
                local data = scope == "profile" and self.worldProfiles or self.worlds
                return data[ctx.world] or ""
            end
            function native:writeWorld(ctx, expected, raw, scope)
                if self.fail and scope == "world" then return nil,self.fail end
                assert(self:readWorld(ctx,scope) == expected)
                if scope == "profile" then
                    self.worldProfiles[ctx.world] = raw
                else
                    self.worldWrites = (self.worldWrites or 0) + 1
                    self.worlds[ctx.world] = raw
                end
                return true
            end
            function native:guid()
                self.count = self.count + 1
                return string.format("%032x",self.count)
            end
            saves = Save.new(service.wire,native,print)
            service.config.saves = saves
            function loadWorld(profile, worldName, slot)
                saves:travel()
                native.profile = profile
                native.world = worldName and profile.."/"..worldName

                if native.world then
                    local key = profile.."/"..slot
                    local stored = native.saves[key] or {}
                    native.worlds[native.world],native.worldProfiles[native.world] = stored.world,stored.profile
                    if not native.anchors then native.anchors={} end
                    if not native.anchors[key] then native.anchors[key] = native:guid() end
                    native.anchor = not native.noAnchor and native.anchors[key] or nil
                end
            end
            function gameSave(slot, success, auto)
                saves:beginSave(0)
                if success then
                    native.saves[native.profile.."/"..slot] = {
                        world=native.worlds[native.world], profile=native.worldProfiles[native.world],
                    }
                end
                saves:completeSave(0,success,auto)
            end
        ''')
        self.lua = self.consumer()

    def consumer(self):
        lua = self.engine.sandbox()
        lua.globals().sdk = lua.execute(CLIENT)
        lua.execute(SCHEMA)
        lua.execute('''
            spec.storage, spec.scope = "mirrored", "profile"
            profile = assert(api.settings.define("profile",spec))
            spec.scope = "world"
            worldPrefs = assert(api.settings.define("world",spec))
            spec.storage = "save"
            nativeOnly = assert(api.settings.define("native",spec))
            snapshots = {}
            assert(worldPrefs:onChanged(function(p)
                table.insert(snapshots, { p:get("text") })
            end))
        ''')
        self.engine.ticks()
        return lua

    def change(self, group, value):
        self.lua.globals().newText = value
        self.lua.execute(f'''
            receipt = nil
            assert({group}:apply({{text=newText}}, nil, function(ok,reason) receipt=ok and "ok" or reason end) == "pending")
        ''')
        self.engine.ticks()
        self.assertEqual(self.lua.globals().receipt, "ok")

    def switch(self, profile, world, slot):
        self.host.globals().loadWorld(profile, world, slot)
        self.engine.ticks()

    def test_restart_baselines_are_isolated_by_profile_and_world(self):
        self.lua.execute('''
            spec.fields[3].restart = true
            spec.storage, spec.scope = "mirrored", "profile"
            profile = assert(api.settings.define("profile",spec))
            spec.scope = "world"
            worldPrefs = assert(api.settings.define("world",spec))
        ''')
        self.engine.ticks()
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "first world")
        self.change("profile", "first account")
        self.assertEqual(self.host.eval("service.restartCount"), 2)
        self.host.globals().gameSave("manual", True, False)
        self.switch("A", "second", "second")
        self.assertEqual(self.host.eval("service.restartCount"), 1)
        self.switch("B", "first", "manual")
        self.assertEqual(self.host.eval("service.restartCount"), 0)
        self.switch("A", "first", "manual")
        self.assertEqual(self.host.eval("service.restartCount"), 2)
        self.change("worldPrefs", "sample")
        self.change("profile", "sample")
        self.assertEqual(self.host.eval("service.restartCount"), 0)

    def test_unrelated_registration_cannot_seed_a_new_profile_with_stale_values(self):
        self.lua.execute('''
            spec.fields[3].restart = true
            spec.storage, spec.scope = "mirrored", "profile"
            profile = assert(api.settings.define("profile",spec))
        ''')
        self.engine.ticks()
        self.change("profile", "old profile")
        self.assertEqual(self.host.eval("service.restartCount"), 1)
        self.host.globals().loadWorld("B", "second", "manual")
        self.host.execute("tick()")
        # Delay the settings provider while another mod joins.
        other = self.engine.demo("Beta")
        for _ in range(5):
            other.execute("tick()")
            self.host.execute("tick()")
        self.assertEqual(self.host.eval("service.restartCount"), 0)
        self.engine.ticks()
        self.assertEqual(self.host.eval("service.restartCount"), 0)
        self.change("profile", "new profile")
        self.assertEqual(self.host.eval('service.clients["test.preferences"].settings.profile.byId.text.restartFrom'), "sample")

    def test_paused_world_group_is_skipped_by_save_broker_until_retry(self):
        self.host.execute('''
            function worldCommand(method)
                local g=service.clients["test.preferences"].settings.world
                assert(method(service,g.fullId,table.concat({g.client.owner,g.gen,g.revision},"."), function() end))
            end
            worldCommand(service.pauseSettings)
        ''')
        self.engine.ticks()
        self.switch("A", "first", "manual")
        self.change("profile", "edited during pause")
        self.assertEqual(self.lua.eval('select(2,worldPrefs:get("text"))'), "settings_polling_paused")
        self.host.execute('assert(not service.wire.read("save-state/test.preferences/world").owner)')
        self.assertEqual(self.lua.eval('nativeOnly:get("text")'), ("sample", "ready"))
        self.host.execute('worldCommand(service.refreshSettings)')
        self.engine.ticks()
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))

    def test_documented_scope_recipe_observes_only_ready_world_data(self):
        recipe = ROOT / "docs/developers/examples/scoped_settings.lua"
        self.lua.globals().defineScoped = self.lua.execute(recipe.read_text(encoding="utf-8"))
        self.lua.execute("""
            applied = {}
            exampleProfile, exampleWorld = defineScoped(api, function(value) table.insert(applied, value) end)
        """)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("#applied"), 0)
        self.switch("A", "beacon", "manual")
        self.assertIs(self.lua.eval("applied[#applied]"), False)
        self.lua.execute("""
            assert(exampleWorld:apply({enabled=true}, nil, function(ok) confirmed=ok end) == "pending")
        """)
        self.engine.ticks()
        self.assertIs(self.lua.eval("confirmed and applied[#applied]"), True)
        self.assertEqual(self.lua.eval("exampleWorld:persistence()"), ("staged", "world"))
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("exampleWorld:persistence()"), ("saved", "world"))

    def test_two_profiles_two_worlds_and_restoration_without_a_menu(self):
        self.assertEqual(self.lua.eval('select(2, profile:get("text"))'), "ready")
        self.assertEqual(self.lua.eval('select(2, worldPrefs:get("text"))'), "settings_loading")
        self.change("profile", "profile A")
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "world A1 manual")
        self.change("nativeOnly", "native-only")
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.assertEqual(len(list(self.root.glob("CaretakerKit.A.0*.ck"))), 1)
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("saved", "world"))
        self.assertEqual(len(list(self.root.glob("CaretakerKit.A.0*.ck"))), 1)
        self.change("worldPrefs", "world A1 auto")
        self.host.globals().gameSave("auto", True, True)
        self.engine.ticks()
        self.change("nativeOnly", "discard this")
        self.switch("A", "second", "second")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("profile A", "ready"))
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))
        self.change("worldPrefs", "world A2")
        self.host.globals().gameSave("second", True, False)
        self.switch("B", "first", "manual")
        self.change("profile", "profile B")
        self.change("worldPrefs", "world B1")
        self.host.globals().gameSave("manual", True, False)
        self.lua.execute("api:disconnect()")
        self.engine.states.remove(self.lua)
        self.host.globals().saves.travel(self.host.globals().saves)
        self.lua = self.consumer()
        self.switch("B", "first", "manual")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("profile B", "ready"))
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("world B1", "ready"))
        for world, slot, value in (("first", "manual", "world A1 manual"),
                                   ("first", "auto", "world A1 auto"), ("second", "second", "world A2")):
            self.switch("A", world, slot)
            self.assertEqual(self.lua.eval('profile:get("text")'), ("profile A", "ready"))
            self.assertEqual(self.lua.eval('worldPrefs:get("text")'), (value, "ready"))
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('nativeOnly:get("text")'), ("native-only", "ready"))

    def test_failed_save_and_stale_write_cannot_cross_world_transition(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "not saved")
        self.host.globals().gameSave("manual", False, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("save_failed", "world"))
        self.lua.execute('''
            assert(worldPrefs:apply({text="late"}, nil, function(ok,reason) late=reason end) == "pending")
        ''')
        self.switch("A", "second", "second")
        self.assertEqual(self.lua.globals().late, "settings_conflict")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("not saved", "ready"))

    def replace_profile_record(self, data, follow=False):
        replace = self.host.eval("""function(data,follow)
            local wire = service.wire
            local entries = wire.decode(native.worldProfiles[native.world])
            local row = wire.decode(entries["test.preferences/profile"])
            row.parent, row.id, row.data = follow and row.id or "", native:guid(), data
            row.serial = tonumber(row.serial) + 1
            entries["test.preferences/profile"] = wire.encode(row)
            native.worldProfiles[native.world] = wire.encode(entries)
        end""")
        replace(json.dumps(data), follow)
        self.engine.ticks()

    def diverge_profile(self):
        self.replace_profile_record({"schemaVersion": 1, "text": "from save"})

    def test_mirrored_profile_divergence_has_explicit_choices(self):
        self.switch("A", "first", "manual")
        self.change("profile", "from local")
        self.diverge_profile()
        self.assertEqual(self.lua.eval('select(2,profile:get("text"))'), "settings_replica_conflict")
        self.lua.execute('''
            assert(profile:resolve("local", function(ok,reason) resolved=ok end) == "pending")
        ''')
        self.engine.ticks()
        self.assertTrue(self.lua.globals().resolved)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("from local", "ready"))
        self.diverge_profile()
        self.lua.execute('''
            assert(profile:resolve("save", function(ok,reason) resolved=ok end) == "pending")
        ''')
        self.engine.ticks()
        self.assertTrue(self.lua.globals().resolved)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("from save", "ready"))

    def test_corrupt_profile_local_file_is_preserved(self):
        path = self.root / "CaretakerKit.A.profile.ck"
        self.change("profile", "valid")
        path.write_bytes(b"corrupt")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('profile:get("text")'), ("sample", "settings_invalid_file"))
        self.assertEqual(self.lua.eval('profile:set("text","other")'), (None, "settings_invalid_file"))
        self.assertEqual(path.read_bytes(), b"corrupt")

    def test_menu_reports_staged_world_and_can_resolve_a_profile_replica(self):
        self.switch("A", "first", "manual")
        self.host.globals().Settings = self.host.execute(
            (ROOT / "src/CaretakerKit/Scripts/caretakerkit/mod_settings.lua").read_text(encoding="utf-8")
        )
        self.host.execute('''
            browser = {ExecuteJavascript=function(_,script) lastScript=script end, IsValid=function() return true end}
            view = setmetatable({browser=browser},Settings)
            screen = {name="pause", modsView=view}
            menu = {service=service, _close=function() closed=true end}
            function version(id)
                local client = service.clients["test.preferences"]
                local group = client.settings[id]
                return table.concat({client.owner,group.gen,group.revision},".")
            end
            view:apply(menu,screen,1,"test.preferences/world/text:"..version("world")..":changed")
            view:applyNext(menu,screen)
        ''')
        self.engine.ticks()
        self.host.execute("view:applyNext(menu,screen); view:applyNext(menu,screen)")
        self.assertIsNone(self.host.globals().closed)
        self.assertIn("ckModsResult(1,true", self.host.globals().lastScript)
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.change("profile", "from local")
        self.diverge_profile()
        self.host.execute('''
            view:command(menu,screen,2,"resolvePreference","test.preferences/profile",version("profile").."/save")
        ''')
        self.engine.ticks()
        self.assertIn("ckModsResult(2,true", self.host.globals().lastScript)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("from save", "ready"))

    def test_new_scoped_declaration_on_older_host_keeps_local_settings(self):
        self.engine.stop_host(self.host)
        old_host = self.engine.host(features="settings.1.define,settings.1.async")
        self.lua.execute('''
            spec.scope, spec.storage = nil, "session"
            assert(api.settings.define("session",spec):set("text","legacy"))
        ''')
        self.engine.ticks()
        self.assertIsNone(old_host.eval('service.clients["test.preferences"].settings.profile'))
        self.assertEqual(old_host.eval('service.clients["test.preferences"].settings.session.byId.text.value'), "legacy")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("sample", "settings_storage_unavailable"))

    def test_scoped_declarations_validate_scope_and_keep_local_file_compatibility(self):
        self.lua.execute('''
            spec.storage, spec.scope = "save", nil
            local rejected, reason = api.settings.define("invalid",spec)
            assert(not rejected and reason=="invalid_settings_scope")
            spec.scope = "slot"
            rejected, reason = api.settings.define("invalid",spec)
            assert(not rejected and reason=="invalid_settings_scope")
            spec.storage, spec.scope = "local", "world"
            rejected, reason = api.settings.define("invalid",spec)
            assert(not rejected and reason=="invalid_settings_scope")
            os.getenv = function(name) if name=="LOCALAPPDATA" then return localRoot end end
            spec.scope = nil
        ''')
        self.lua.globals().localRoot = self.root.as_posix()
        local_file = self.root / "CaretakerKit-test.preferences~~profile.json"
        baseline = b'{"schemaVersion":1,"text":"existing legacy file"}'
        local_file.write_bytes(baseline)
        self.change("profile", "new scoped file")
        self.assertEqual(local_file.read_bytes(), baseline)
        self.lua.execute('localPrefs = assert(api.settings.define("profile",spec))')
        self.assertEqual(self.lua.eval('localPrefs:get("text")'), ("existing legacy file", "ready"))

    def test_parallel_world_groups_preserve_typed_values_and_each_other(self):
        self.switch("A", "first", "manual")
        self.lua.execute('''
            assert(worldPrefs:apply({enabled=false,number=0,text="",mode="manual"}) == "pending")
            assert(nativeOnly:apply({text="separate"}) == "pending")
        ''')
        self.engine.ticks()
        self.assertEqual(self.host.eval("native.worldWrites"), 2)
        self.host.globals().gameSave("manual", True, False)
        self.switch("A", "first", "manual")
        get = self.lua.eval("function(key) return worldPrefs:get(key) end")
        for key, expected in (("enabled", False), ("number", 0), ("text", ""), ("mode", "manual")):
            self.assertEqual(get(key), (expected, "ready"))
        self.assertEqual(self.lua.eval('nativeOnly:get("text")'), ("separate", "ready"))
        mirror = next(self.root.glob("CaretakerKit.A.0*.ck"))
        self.assertIn(b"test.preferences/world", mirror.read_bytes())
        self.assertNotIn(b"test.preferences/native", mirror.read_bytes())

    def test_active_save_allows_local_edits_and_confirms_only_captured_revisions(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "first")
        self.host.execute("saves:beginSave(0); saves:completeSave(1,true,false)")
        self.change("worldPrefs", "during save")
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("local_saved", "world"))
        self.assertIn("first", self.host.eval("native.worlds[native.world]"))
        self.change("profile", "allowed")
        self.assertEqual(self.lua.eval("profile:persistence()"), ("local_saved", "profile"))
        self.host.execute("saves:completeSave(0,true,false)")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("during save", "ready"))
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.assertEqual(self.lua.eval("profile:persistence()"), ("staged_local", "profile"))
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("saved", "world"))

    def test_map_pre_hook_immediately_revokes_world_values_and_old_callback(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "previous world")
        self.lua.execute('''
            assert(worldPrefs:apply({text="late"},nil,function(_,err) result=err end) == "pending")
            world.pre()
            assert(select(2,worldPrefs:get("text")) == "settings_loading")
            assert(worldPrefs:get("text") == "sample")
        ''')
        self.assertEqual(self.lua.globals().result, "cancelled")
        self.host.globals().loadWorld("A", "second", "second")
        self.lua.execute("world.post()")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))
        self.assertEqual(self.host.eval("native.worldWrites"), 1)

    def test_first_unsaved_edit_replays_after_restart_only_for_the_same_checkpoint(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "first draft")
        self.change("worldPrefs", "durable draft")
        self.change("nativeOnly", "memory only")
        self.assertIsNone(self.host.eval('native.saves["A/manual"]'))
        self.lua.execute("api:disconnect()")
        self.engine.states.remove(self.lua)
        self.host.execute("native.world=nil; saves=Save.new(service.wire,native,print); service.config.saves=saves")
        self.lua = self.consumer()
        self.switch("B", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))
        self.switch("A", "second", "other")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("sample", "ready"))
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("durable draft", "ready"))
        self.assertEqual(self.lua.eval('nativeOnly:get("text")'), ("sample", "ready"))
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.assertIn("durable draft", self.host.eval("native.worlds[native.world]"))
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("saved", "world"))
        mirror = next(self.root.glob("CaretakerKit.A.0*.ck"))
        self.assertNotIn(b"base=", mirror.read_bytes())
        self.assertIn("durable draft", self.host.eval('native.saves["A/manual"].world'))

    def test_pending_world_edit_conflicts_with_a_different_committed_revision(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "old")
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.change("worldPrefs", "new")
        self.host.globals().gameSave("auto", True, True)
        self.engine.ticks()
        self.change("worldPrefs", "pending")
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('select(2, worldPrefs:get("text"))'), "settings_replica_conflict")
        self.assertEqual(self.lua.eval('worldPrefs:resolve("save")'), "pending")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("old", "ready"))
        self.switch("A", "first", "auto")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("new", "ready"))
        self.change("worldPrefs", "keep local")
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:resolve("local")'), "pending")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("keep local", "ready"))
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.assertIn('"text": "old"', self.host.eval('native.saves["A/manual"].world'))

    def test_new_world_waits_for_a_real_stock_checkpoint_before_mirroring(self):
        self.host.execute("native.noAnchor=true")
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:set("text","unbound")'), (None, "settings_world_anchor"))
        self.assertEqual(list(self.root.glob("*.ck")), [])
        self.host.execute('native.anchor=string.rep("1",32)')
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.change("worldPrefs", "bound")
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))

    def test_reloading_the_broker_does_not_confirm_a_pending_edit_in_memory(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "pending")
        mirror = next(self.root.glob("CaretakerKit.A.0*.ck"))
        self.assertIn(b"base=", mirror.read_bytes())
        self.host.execute("saves=Save.new(service.wire,native,print); service.config.saves=saves")
        self.engine.ticks()
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))
        self.assertIn(b"base=", mirror.read_bytes())
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("pending", "ready"))

    def test_unconfirmed_native_write_leaves_local_value_and_waits_for_reload(self):
        self.switch("A", "first", "manual")
        self.change("worldPrefs", "first")
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.host.execute('native.fail="result_unknown"')
        self.change("worldPrefs", "uncertain")
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("local_saved", "world"))
        self.change("worldPrefs", "newer local")
        self.assertEqual(self.host.eval("native.worldWrites"), 1)
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("newer local", "ready"))
        self.assertEqual(self.lua.eval('nativeOnly:set("text","retry")'), (None, "result_unknown"))
        self.host.execute("native.fail=nil")
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('worldPrefs:get("text")'), ("newer local", "ready"))
        self.assertEqual(self.lua.eval("worldPrefs:persistence()"), ("staged_local", "world"))

    def test_transport_rejects_stale_or_mismatched_writes_and_deduplicates_receipts(self):
        self.host.execute('''
            wire = service.wire
            view = wire.read("save-state/test.preferences/profile")
            function submit(overrides)
                local packet = { session=view.session, owner=view.owner, gen=view.gen, seq=wire.token(),
                    stamp=view.stamp, time=os.time(), data='{"schemaVersion":1,"text":"submitted"}' }
                for key,value in pairs(overrides) do packet[key]=value end
                wire.write("save-request/test.preferences/profile",packet)
                return packet.seq
            end
        ''')
        for changes in ({"session": "9000"}, {"owner": "9000"}, {"gen": "9000"},
                        {"time": self.engine.now - 3}, {"time": self.engine.now + 2}, {"seq": "not a sequence"}):
            with self.subTest(changes=changes):
                self.host.globals().submit(self.host.table_from(changes))
                self.engine.ticks()
                self.assertIsNone(self.host.eval("native.profileWrites"))
                self.assertIsNone(self.host.eval('wire.read("save-reply/test.preferences/profile")'))
        stale = self.host.globals().submit(self.host.table_from({"stamp": "9000"}))
        self.engine.ticks()
        self.assertEqual(self.host.eval('wire.read("save-reply/test.preferences/profile").status'), "settings_conflict")
        self.assertEqual(self.host.eval('wire.read("save-reply/test.preferences/profile").seq'), stale)
        self.assertIsNone(self.host.eval("native.profileWrites"))
        seq = self.host.globals().submit(self.host.table_from({}))
        self.engine.ticks(20)
        self.assertEqual(self.host.eval('wire.read("save-reply/test.preferences/profile").seq'), seq)
        self.assertEqual(self.host.eval('wire.read("save-reply/test.preferences/profile").status'), "ok")
        self.assertEqual(self.host.eval("native.profileWrites"), 1)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("submitted", "ready"))

    def test_profile_fast_forwards_local_copy_and_recovers_previous_file(self):
        path = self.root / "CaretakerKit.A.profile.ck"
        self.switch("A", "first", "manual")
        self.change("profile", "before")
        before = path.read_bytes()
        self.replace_profile_record({"schemaVersion": 1, "text": "ahead"}, follow=True)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("ahead", "ready"))
        self.assertNotEqual(path.read_bytes(), before)
        self.assertEqual(path.with_suffix(".ck.bak").read_bytes(), before)
        path.unlink()
        self.engine.ticks()
        self.assertEqual(self.lua.eval('profile:get("text")'), ("ahead", "ready"))
        self.assertIn(b"ahead", path.read_bytes())

    def test_profile_local_edit_is_carried_into_the_next_ordinary_save(self):
        self.change("profile", "previous")
        path = self.root / "CaretakerKit.A.profile.ck"
        self.assertEqual(self.lua.eval("profile:persistence()"), ("local_saved", "profile"))
        self.assertTrue(path.exists())
        self.assertEqual(list(self.root.rglob("*.sav")), [])
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval("profile:persistence()"), ("staged_local", "profile"))
        self.host.globals().gameSave("manual", True, False)
        self.engine.ticks()
        self.assertEqual(self.lua.eval("profile:persistence()"), ("saved", "profile"))
        path.unlink()
        self.switch("A", None, "")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("sample", "ready"))
        self.switch("A", "first", "manual")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("previous", "ready"))
        self.assertEqual(self.lua.eval("profile:persistence()"), ("saved", "profile"))
        self.assertTrue(path.exists())

    def test_existing_profile_mirror_can_be_read_and_left_as_an_import_source(self):
        self.change("profile", "previous format")
        current = self.root / "CaretakerKit.A.profile.ck"
        legacy = self.root / "A" / "CaretakerKit.profile.ck"
        original = current.read_bytes()
        current.rename(legacy)
        self.engine.ticks()
        self.assertEqual(self.lua.eval('profile:get("text")'), ("previous format", "ready"))
        self.change("profile", "current format")
        self.assertIn(b"current format", current.read_bytes())
        self.assertEqual(legacy.read_bytes(), original)

    def test_unknown_fields_survive_edits_and_future_schema_prevents_publication(self):
        self.switch("A", "first", "manual")
        self.change("profile", "before")
        self.replace_profile_record({"schemaVersion": 1, "text": "legacy", "unknown": "preserve"}, follow=True)
        self.change("profile", "changed")
        self.assertIn('"unknown": "preserve"', self.host.eval('native.worldProfiles[native.world]'))
        self.replace_profile_record({"schemaVersion": 2, "text": "future"}, follow=True)
        before = self.host.eval('native.worldProfiles[native.world]')
        self.assertEqual(self.lua.eval('select(2,profile:get("text"))'), "settings_schema_version")
        self.assertEqual(self.lua.eval('profile:set("text","new")'), (None, "settings_schema_version"))
        self.assertEqual(self.host.eval('native.worldProfiles[native.world]'), before)

    def test_scoped_payload_group_and_aggregate_limits_leave_prior_groups_intact(self):
        self.lua.execute('''
            spec.storage,spec.scope = "save","profile"
            spec.fields = {}
            for i=1,8 do spec.fields[i] = {id="f"..i,label="F"..i,type="string",default=""} end
            large = assert(api.settings.define("large",spec))
            for i=1,4 do assert(api.settings.define("bulk"..i,spec)) end
        ''')
        self.engine.ticks()
        self.lua.execute('''
            local changes = {}
            for i=1,8 do changes["f"..i] = string.rep('"',192) end
            local written, reason = large:apply(changes)
            assert(not written and reason=="settings_save_limit")
        ''')
        self.engine.ticks()
        self.assertIsNone(self.host.eval("native.profileWrites"))
        submit = self.host.eval('''function(i,size)
            local wire, id = service.wire,"test.preferences/bulk"..i
            local view = wire.read("save-state/"..id)
            local json = '{"schemaVersion":1,"f1":"fixture"}'
            wire.write("save-request/"..id,{session=view.session,owner=view.owner,gen=view.gen,stamp=view.stamp,
                seq=wire.token(),time=os.time(),data=json..string.rep(" ",size-#json)})
        end''')
        status = self.host.eval('''function(i)
            return service.wire.read("save-reply/test.preferences/bulk"..i).status
        end''')
        for i in range(1, 4):
            submit(i, 8192)
            self.engine.ticks()
            self.assertEqual(status(i), "ok")
        prior = (self.root / "CaretakerKit.A.profile.ck").read_bytes()
        for size in (8192, 8193):
            with self.subTest(size=size):
                submit(4, size)
                self.engine.ticks()
                self.assertEqual(status(4), "settings_save_limit")
                self.assertEqual((self.root / "CaretakerKit.A.profile.ck").read_bytes(), prior)
                self.assertEqual(self.host.eval("native.profileWrites"), 3)

    def test_two_mods_can_use_the_same_group_id_in_a_profile(self):
        another = self.engine.sandbox()
        another.globals().sdk = another.execute(CLIENT)
        another.execute(SCHEMA.replace("test.preferences", "test.second"))
        another.execute('''
            spec.storage, spec.scope = "save", "profile"
            profile = assert(api.settings.define("profile",spec))
        ''')
        self.engine.ticks()
        self.lua.execute('assert(profile:set("text","first mod") == "pending")')
        another.execute('assert(profile:set("text","second mod") == "pending")')
        self.engine.ticks()
        self.assertEqual(self.lua.eval('profile:get("text")'), ("first mod", "ready"))
        self.assertEqual(another.eval('profile:get("text")'), ("second mod", "ready"))
        self.switch("B", None, "")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("sample", "ready"))
        self.assertEqual(another.eval('profile:get("text")'), ("sample", "ready"))
        self.switch("A", None, "")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("first mod", "ready"))
        self.assertEqual(another.eval('profile:get("text")'), ("second mod", "ready"))

    def test_invalid_local_replica_is_rejected_without_touching_native_data(self):
        self.switch("A", "first", "manual")
        path = self.root / "CaretakerKit.A.profile.ck"
        self.change("profile", "native")
        mutate = self.host.eval('''function(raw)
            local wire = service.wire
            local entries = wire.decode(raw)
            local row = wire.decode(entries["test.preferences/profile"])
            row.id, row.data = native:guid(), '{"schemaVersion":1,"number":200}'
            entries["test.preferences/profile"] = wire.encode(row)
            return wire.encode(entries)
        end''')
        path.write_text(mutate(path.read_text(encoding="utf-8")), encoding="utf-8")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('select(2,profile:get("text"))'), "settings_replica_conflict")
        self.assertEqual(self.lua.eval('profile:resolve("local")'), (None, "settings_invalid_value"))
        self.assertEqual(self.host.eval("native.profileWrites"), 1)
        before = self.host.eval("native.worldProfiles[native.world]")
        self.assertEqual(self.lua.eval('profile:resolve("save")'), "pending")
        self.engine.ticks()
        self.assertEqual(self.lua.eval('profile:get("text")'), ("native", "ready"))
        self.assertEqual(self.host.eval("native.worldProfiles[native.world]"), before)

    def test_failed_local_publication_cleans_temporary_file_and_leaves_game_unchanged(self):
        path = self.root / "CaretakerKit.A.profile.ck"
        self.switch("A", "first", "manual")
        self.host.execute("""
            native.replaceFile = function() return nil,"settings_write_failed" end
        """)
        self.lua.execute("""
            assert(profile:apply({text="failed"},nil,function(_,err) result=err end) == "pending")
        """)
        self.engine.ticks()
        self.assertEqual(self.lua.globals().result, "settings_write_failed")
        self.assertEqual(self.lua.eval('profile:get("text")'), ("sample", "ready"))
        self.assertEqual(list(self.root.glob("*.ck*")), [])
        self.assertIsNone(self.host.eval("native.worldProfiles[native.world]"))
        self.host.execute("native.replaceFile=native.defaultReplace")
        self.change("profile", "committed")
        self.assertIn(b"committed", path.read_bytes())
        self.assertEqual(list(self.root.glob("*.ck*")), [path])

    def test_lost_scoped_receipt_times_out_without_replaying_the_write(self):
        self.change("profile", "existing")
        self.host.execute("service.config.saves=nil")
        self.lua.execute('''
            assert(profile:apply({text="too late"}, nil, function(ok,reason) result=reason end) == "pending")
        ''')
        self.engine.ticks()
        self.assertIsNone(self.lua.globals().result)
        self.engine.now += 3
        self.host.execute("service.config.saves=saves")
        self.engine.ticks()
        self.assertEqual(self.lua.globals().result, "result_unknown")
        self.assertEqual(self.host.eval("native.profileWrites"), 1)
        self.assertEqual(self.lua.eval('profile:get("text")'), ("existing", "ready"))
        self.change("profile", "new request")
        self.assertEqual(self.host.eval("native.profileWrites"), 2)
